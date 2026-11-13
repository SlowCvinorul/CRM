from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from io import BytesIO

from flask import abort, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user
from sqlalchemy import or_
from sqlalchemy.orm import joinedload
from openpyxl import Workbook, load_workbook

from app.blueprints.employees import employees_bp
from app.extensions import db
from app.models import Department, Employee, Kpi, PaymentType, Payroll, Position, Training, User
from app.forms import DeleteForm, EmployeeForm
from app.utils import generate_login, generate_temp_password, role_required
from app.services.audit_service import log_action
from app.services.document_service import (
    generate_employment_certificate,
    generate_fire_order,
    generate_hire_order,
)

STATUSES = {"active": "Активен", "vacation": "В отпуске", "fired": "Уволен"}
SORTS = {
    "name_asc": Employee.full_name.asc(),
    "name_desc": Employee.full_name.desc(),
    "hire_asc": Employee.hire_date.asc(),
    "hire_desc": Employee.hire_date.desc(),
    "salary_asc": Employee.salary.asc().nullslast(),
    "salary_desc": Employee.salary.desc().nullslast(),
}


def plural_years(years: int) -> str:
    if 11 <= years % 100 <= 14:
        return f"{years} лет"
    if years % 10 == 1:
        return f"{years} год"
    if years % 10 in (2, 3, 4):
        return f"{years} года"
    return f"{years} лет"


def parse_date(value: str, label: str) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{label}: укажите корректную дату.") from exc


def parse_import_date(value, label: str, required: bool = False) -> date | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise ValueError(f"{label}: дата не указана.")
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(str(value).strip(), "%d.%m.%Y").date()
    except ValueError as exc:
        raise ValueError(f"{label}: дата должна быть в формате ДД.ММ.ГГГГ.") from exc


def prepare_form_choices(form: EmployeeForm) -> tuple[list[Department], list[Position]]:
    departments = db.session.scalars(db.select(Department).order_by(Department.name)).all()
    positions = db.session.scalars(db.select(Position).order_by(Position.title)).all()
    form.department_id.choices = [(0, "Выберите отдел")] + [
        (item.id, item.name) for item in departments
    ]
    form.position_id.choices = [(0, "Выберите должность")] + [
        (item.id, item.title) for item in positions
    ]
    return departments, positions


def form_data(form: EmployeeForm, employee: Employee | None = None):
    departments, positions = prepare_form_choices(form)
    return render_template(
        "employees/form.html", employee=employee,
        form=form, departments=departments, positions=positions,
        statuses=STATUSES, today_iso=date.today().isoformat(),
        plural_years=plural_years,
    )


def save_employee(form: EmployeeForm, employee: Employee | None = None):
    is_new = employee is None
    old_values = None if is_new else {
        "salary": employee.salary,
        "department_id": employee.department_id,
        "position_id": employee.position_id,
    }
    if employee is None:
        employee = Employee()
        db.session.add(employee)
    employee.full_name = form.full_name.data.strip()
    employee.birth_date = form.birth_date.data
    employee.phone = form.phone.data.strip() or None
    employee.email = form.email.data.strip() or None
    employee.department_id = form.department_id.data
    employee.position_id = form.position_id.data
    employee.hire_date = form.hire_date.data
    employee.salary = form.salary.data
    employee.status = form.status.data
    db.session.commit()
    if is_new:
        log_action("create", "Employee", employee.id, f"Добавлен сотрудник {employee.full_name}")
    else:
        changes = []
        if old_values["salary"] != employee.salary:
            changes.append(f"Зарплата изменена с {old_values['salary']} на {employee.salary}")
        if old_values["department_id"] != employee.department_id:
            changes.append(f"Отдел изменён с ID {old_values['department_id']} на ID {employee.department_id}")
        if old_values["position_id"] != employee.position_id:
            changes.append(f"Должность изменена с ID {old_values['position_id']} на ID {employee.position_id}")
        log_action("update", "Employee", employee.id, "; ".join(changes) or "Данные сотрудника обновлены")
    flash("Данные сотрудника сохранены.", "success")
    return redirect(url_for("employees.detail_employee", employee_id=employee.id))


@employees_bp.get("/")
@role_required("admin", "hr")
def list_employees():
    args = request.args
    filters = {key: args.get(key, "").strip() for key in (
        "q", "department", "position", "status", "date_from", "date_to", "sort"
    )}
    try:
        date_from = parse_date(filters["date_from"], "Дата приёма с")
        date_to = parse_date(filters["date_to"], "Дата приёма по")
        if date_from and date_to and date_from > date_to:
            raise ValueError("Дата приёма «с» не может быть позже даты «по».")
    except ValueError as exc:
        flash(str(exc), "danger")
        date_from = date_to = None
    query = db.select(Employee).options(
        joinedload(Employee.department), joinedload(Employee.position)
    ).where(Employee.status.in_(("active", "vacation")))
    if filters["q"]:
        search = f"%{filters['q']}%"
        query = query.where(or_(
            Employee.full_name.ilike(search), Employee.email.ilike(search), Employee.phone.ilike(search)
        ))
    if filters["department"].isdigit():
        query = query.where(Employee.department_id == int(filters["department"]))
    if filters["position"].isdigit():
        query = query.where(Employee.position_id == int(filters["position"]))
    if filters["status"] in ("active", "vacation"):
        query = query.where(Employee.status == filters["status"])
    if date_from:
        query = query.where(Employee.hire_date >= date_from)
    if date_to:
        query = query.where(Employee.hire_date <= date_to)
    sort_key = filters["sort"] if filters["sort"] in SORTS else "name_asc"
    query = query.order_by(SORTS[sort_key], Employee.id.asc())
    page = request.args.get("page", 1, type=int)
    pagination = db.paginate(query, page=max(page, 1), per_page=10, error_out=False)
    departments = db.session.scalars(db.select(Department).order_by(Department.name)).all()
    positions = db.session.scalars(db.select(Position).order_by(Position.title)).all()
    return render_template(
        "employees/list.html", employees=pagination.items, departments=departments,
        positions=positions, current_filters=filters, pagination=pagination, statuses=STATUSES,
        filter_statuses={key: value for key, value in STATUSES.items() if key != "fired"},
        plural_years=plural_years, delete_form=DeleteForm(),
    )


@employees_bp.get("/import/template")
@role_required("admin", "hr")
def import_template():
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Сотрудники"
    sheet.append([
        "ФИО", "Дата рождения (ДД.ММ.ГГГГ)", "Телефон", "Email",
        "Отдел", "Должность", "Дата приёма (ДД.ММ.ГГГГ)", "Зарплата", "Статус",
    ])
    sheet.append([
        "Иванов Иван Иванович", "15.05.1990", "+7 900 123-45-67",
        "ivanov@example.ru", "Разработка", "Python-разработчик",
        "01.03.2024", 90000, "active",
    ])
    sheet.freeze_panes = "A2"
    for column in sheet.columns:
        letter = column[0].column_letter
        width = max(len(str(cell.value or "")) for cell in column)
        sheet.column_dimensions[letter].width = min(width + 3, 38)
    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    return send_file(
        output,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="employee_import_template.xlsx",
    )


@employees_bp.route("/import", methods=["GET", "POST"])
@role_required("admin", "hr")
def import_employees():
    if request.method == "GET":
        return render_template("employees/import.html")

    upload = request.files.get("file")
    if upload is None or not upload.filename:
        flash("Выберите Excel-файл для загрузки.", "warning")
        return redirect(url_for("employees.import_employees"))
    if not upload.filename.lower().endswith(".xlsx"):
        flash("Поддерживаются файлы формата .xlsx.", "warning")
        return redirect(url_for("employees.import_employees"))

    try:
        workbook = load_workbook(upload, read_only=True, data_only=True)
        sheet = workbook.active
    except Exception:
        flash("Не удалось прочитать Excel-файл. Проверьте его формат.", "danger")
        return redirect(url_for("employees.import_employees"))

    departments = {item.name.casefold(): item for item in db.session.scalars(db.select(Department)).all()}
    positions = {item.title.casefold(): item for item in db.session.scalars(db.select(Position)).all()}
    imported = 0
    errors = []
    status_values = {"active", "vacation", "fired"}
    status_labels = {"активен": "active", "в отпуске": "vacation", "уволен": "fired"}

    for row_number, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
        values = list(row) + [None] * max(0, 9 - len(row))
        full_name, birth_value, phone, email, department_name, position_title, hire_value, salary_value, status_value = values[:9]
        if not any(value is not None and str(value).strip() for value in values[:9]):
            continue
        full_name = str(full_name or "").strip()
        department_name = str(department_name or "").strip()
        position_title = str(position_title or "").strip()
        missing = [label for value, label in (
            (full_name, "ФИО"), (department_name, "Отдел"), (position_title, "Должность")
        ) if not value]
        if missing:
            errors.append(f"Строка {row_number}: не заполнено {', '.join(missing)}")
            continue
        if len(full_name) > 200:
            errors.append(f"Строка {row_number}: ФИО длиннее 200 символов")
            continue
        try:
            birth_date = parse_import_date(birth_value, "Дата рождения")
            hire_date = parse_import_date(hire_value, "Дата приёма") or date.today()
            salary = int(float(salary_value)) if salary_value not in (None, "") else None
            status = str(status_value or "active").strip().casefold()
            status = status_labels.get(status, status)
            if status not in status_values:
                raise ValueError("Статус должен быть active, vacation или fired.")
            if salary is not None and salary < 0:
                raise ValueError("Зарплата не может быть отрицательной.")
        except (ValueError, TypeError, OverflowError) as exc:
            errors.append(f"Строка {row_number}: {exc}")
            continue

        department_key = department_name.casefold()
        department = departments.get(department_key)
        if department is None:
            department = Department(name=department_name)
            db.session.add(department)
            departments[department_key] = department
        position_key = position_title.casefold()
        position = positions.get(position_key)
        if position is None:
            position = Position(title=position_title, salary_min=None, salary_max=None)
            db.session.add(position)
            positions[position_key] = position
        db.session.add(Employee(
            full_name=full_name, birth_date=birth_date,
            phone=str(phone).strip() if phone not in (None, "") else None,
            email=str(email).strip() if email not in (None, "") else None,
            department=department, position=position, hire_date=hire_date,
            salary=salary, status=status,
            fired_date=date.today() if status == "fired" else None,
        ))
        imported += 1

    db.session.commit()
    if errors:
        preview = "; ".join(errors[:5])
        if len(errors) > 5:
            preview += "; …"
        flash(f"Успешно импортировано: {imported} сотрудников. Ошибки ({len(errors)} строк): {preview}", "warning")
    else:
        flash(f"Успешно импортировано: {imported} сотрудников.", "success")
    return redirect(url_for("employees.list_employees"))


@employees_bp.get("/archive")
@role_required("admin", "hr")
def archive():
    search = request.args.get("q", "").strip()
    query = db.select(Employee).options(
        joinedload(Employee.department), joinedload(Employee.position)
    ).where(Employee.status == "fired")
    if search:
        query = query.where(Employee.full_name.ilike(f"%{search}%"))
    query = query.order_by(Employee.fired_date.desc().nullslast(), Employee.full_name.asc())
    page = max(request.args.get("page", 1, type=int), 1)
    pagination = db.paginate(query, page=page, per_page=10, error_out=False)
    return render_template(
        "employees/archive.html", employees=pagination.items,
        pagination=pagination, search=search, restore_form=DeleteForm(),
    )


@employees_bp.route("/new", methods=["GET", "POST"])
@role_required("admin", "hr")
def new_employee():
    form = EmployeeForm()
    prepare_form_choices(form)
    if form.validate_on_submit():
        return save_employee(form)
    return form_data(form)


@employees_bp.get("/<int:employee_id>")
@role_required("admin", "hr", "manager")
def detail_employee(employee_id: int):
    employee = db.get_or_404(Employee, employee_id)
    vacations = sorted(employee.vacations, key=lambda item: item.date_from, reverse=True)[:5]
    timesheets = sorted(employee.timesheets, key=lambda item: item.work_date, reverse=True)[:7]
    today = date.today()
    payrolls = [item for item in employee.payrolls if item.period_month == today.month and item.period_year == today.year]
    payroll_total = sum((item.net_amount for item in payrolls), Decimal("0"))
    training_payment_type = db.session.scalar(
        db.select(PaymentType).where(PaymentType.name == "Надбавка за обучение")
    )
    has_education_bonus = bool(training_payment_type and db.session.scalar(db.select(Payroll.id).where(
        Payroll.employee_id == employee.id,
        Payroll.payment_type_id == training_payment_type.id,
        Payroll.period_month == today.month,
        Payroll.period_year == today.year,
    )))
    return render_template(
        "employees/detail.html", employee=employee, statuses=STATUSES,
        plural_years=plural_years, delete_form=DeleteForm(), vacations=vacations,
        timesheets=timesheets, payrolls=payrolls, payroll_total=payroll_total,
        payment_types=db.session.scalars(db.select(PaymentType).order_by(PaymentType.name)).all(),
        salary_payment_type=db.session.scalar(db.select(PaymentType).where(PaymentType.name == "Оклад")),
        training_payment_type=training_payment_type,
        has_education_bonus=has_education_bonus,
        suggested_payment_type_id=request.args.get("payment_type_id", type=int),
        suggested_amount=request.args.get("amount", "5000"),
        current_month=today.month, current_year=today.year,
        kpis=sorted(employee.kpis, key=lambda item: item.period_end, reverse=True),
        kpi_average=(sum(item.score for item in employee.kpis if item.score is not None) /
                     len([item for item in employee.kpis if item.score is not None])
                     if any(item.score is not None for item in employee.kpis) else None),
    )


@employees_bp.post("/<int:employee_id>/kpi/new")
@role_required("admin", "hr", "manager")
def new_kpi(employee_id: int):
    employee = db.get_or_404(Employee, employee_id)
    title = request.form.get("title", "").strip()
    target_value = request.form.get("target_value", "").strip()
    try:
        period_start = parse_date(request.form.get("period_start", ""), "Дата начала")
        period_end = parse_date(request.form.get("period_end", ""), "Дата окончания")
        if not title or len(title) > 200:
            raise ValueError("Укажите название цели длиной не более 200 символов.")
        if len(target_value) > 50:
            raise ValueError("Значение цели не должно превышать 50 символов.")
        if period_start is None or period_end is None:
            raise ValueError("Укажите период цели.")
        if period_start > period_end:
            raise ValueError("Дата начала не может быть позже даты окончания.")
    except ValueError as exc:
        flash(str(exc), "warning")
        return redirect(url_for("employees.detail_employee", employee_id=employee.id))
    db.session.add(Kpi(employee=employee, title=title, target_value=target_value or None,
                       period_start=period_start, period_end=period_end))
    db.session.commit()
    flash("Цель KPI добавлена.", "success")
    return redirect(url_for("employees.detail_employee", employee_id=employee.id))


@employees_bp.post("/<int:employee_id>/kpi/<int:kpi_id>/evaluate")
@role_required("admin", "hr", "manager")
def evaluate_kpi(employee_id: int, kpi_id: int):
    employee = db.get_or_404(Employee, employee_id)
    kpi = db.get_or_404(Kpi, kpi_id)
    if kpi.employee_id != employee.id:
        abort(404)
    status = request.form.get("status", "").strip()
    comment = request.form.get("comment", "").strip()
    try:
        score = int(request.form.get("score", ""))
        if status not in {"in_progress", "achieved", "failed"}:
            raise ValueError("Укажите корректный статус KPI.")
        if score not in range(1, 6):
            raise ValueError("Оценка должна быть от 1 до 5.")
    except (TypeError, ValueError) as exc:
        flash(str(exc) or "Проверьте оценку KPI.", "warning")
        return redirect(url_for("employees.detail_employee", employee_id=employee.id))
    kpi.status, kpi.score, kpi.comment = status, score, comment or None
    db.session.commit()
    flash("Оценка KPI сохранена.", "success")
    return redirect(url_for("employees.detail_employee", employee_id=employee.id))


@employees_bp.post("/<int:employee_id>/kpi/<int:kpi_id>/delete")
@role_required("admin", "hr", "manager")
def delete_kpi(employee_id: int, kpi_id: int):
    employee = db.get_or_404(Employee, employee_id)
    kpi = db.get_or_404(Kpi, kpi_id)
    if kpi.employee_id != employee.id:
        abort(404)
    db.session.delete(kpi)
    db.session.commit()
    flash("Цель KPI удалена.", "success")
    return redirect(url_for("employees.detail_employee", employee_id=employee.id))


@employees_bp.get("/<int:employee_id>/documents/hire_order")
@role_required("admin", "hr")
def hire_order_document(employee_id: int):
    employee = db.get_or_404(Employee, employee_id)
    return send_file(generate_hire_order(employee), mimetype="application/pdf",
                     as_attachment=True, download_name=f"prikaz_priem_{employee.id}.pdf")


@employees_bp.get("/<int:employee_id>/documents/fire_order")
@role_required("admin", "hr")
def fire_order_document(employee_id: int):
    employee = db.get_or_404(Employee, employee_id)
    if employee.status != "fired":
        abort(404)
    return send_file(generate_fire_order(employee), mimetype="application/pdf",
                     as_attachment=True, download_name=f"prikaz_uvolnenie_{employee.id}.pdf")


@employees_bp.get("/<int:employee_id>/documents/employment_certificate")
@role_required("admin", "hr")
def employment_certificate_document(employee_id: int):
    employee = db.get_or_404(Employee, employee_id)
    return send_file(generate_employment_certificate(employee), mimetype="application/pdf",
                     as_attachment=True, download_name=f"spravka_{employee.id}.pdf")


@employees_bp.post("/<int:employee_id>/trainings/new")
@role_required("admin", "hr")
def new_training(employee_id: int):
    employee = db.get_or_404(Employee, employee_id)
    course_name = request.form.get("course_name", "").strip()
    certificate_number = request.form.get("certificate_number", "").strip()
    try:
        completed_date = parse_date(request.form.get("completed_date", ""), "Дата завершения")
        if not course_name or len(course_name) > 200:
            raise ValueError("Укажите название курса длиной не более 200 символов.")
        if completed_date is None:
            raise ValueError("Укажите дату завершения обучения.")
        if len(certificate_number) > 50:
            raise ValueError("Номер сертификата не должен превышать 50 символов.")
    except ValueError as exc:
        flash(str(exc), "warning")
        return redirect(url_for("employees.detail_employee", employee_id=employee.id))

    db.session.add(Training(employee=employee, course_name=course_name,
                            completed_date=completed_date,
                            certificate_number=certificate_number or None))
    db.session.commit()
    flash("Обучение добавлено.", "success")
    return redirect(url_for("employees.detail_employee", employee_id=employee.id))


@employees_bp.post("/<int:employee_id>/payroll/new")
@role_required("admin", "hr")
def new_payroll(employee_id: int):
    employee = db.get_or_404(Employee, employee_id)
    try:
        payment_type_id = int(request.form.get("payment_type_id", ""))
        payment_type = db.get_or_404(PaymentType, payment_type_id)
        amount_value = request.form.get("amount", "").strip()
        if not amount_value and payment_type.name == "Оклад":
            amount_value = str(employee.salary or "")
        amount = Decimal(amount_value.replace(",", ".")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        payroll_date = parse_date(request.form.get("date", ""), "Дата выплаты")
        period_month = int(request.form.get("period_month", ""))
        period_year = int(request.form.get("period_year", ""))
        if amount <= 0 or amount > Decimal("99999999.99"):
            raise ValueError("Сумма должна быть больше нуля.")
        if payroll_date is None:
            raise ValueError("Укажите дату выплаты.")
        if period_month not in range(1, 13) or period_year not in range(2000, 2101):
            raise ValueError("Укажите корректный период начисления.")
    except (ValueError, InvalidOperation) as exc:
        flash(str(exc) or "Проверьте данные начисления.", "warning")
        return redirect(url_for("employees.detail_employee", employee_id=employee.id))
    db.session.add(Payroll(employee=employee, payment_type=payment_type, amount=amount, date=payroll_date,
                            period_month=period_month, period_year=period_year,
                            comment=request.form.get("comment", "").strip()[:200] or None))
    db.session.commit()
    flash("Начисление добавлено.", "success")
    return redirect(url_for("employees.detail_employee", employee_id=employee.id))


@employees_bp.post("/<int:employee_id>/payroll/<int:payroll_id>/delete")
@role_required("admin", "hr")
def delete_payroll(employee_id: int, payroll_id: int):
    employee = db.get_or_404(Employee, employee_id)
    payroll = db.session.scalar(db.select(Payroll).where(
        Payroll.id == payroll_id, Payroll.employee_id == employee.id
    ))
    if payroll is None:
        abort(404)
    db.session.delete(payroll)
    db.session.commit()
    flash("Выплата удалена", "success")
    return redirect(url_for("employees.detail_employee", employee_id=employee.id))


@employees_bp.route("/<int:employee_id>/edit", methods=["GET", "POST"])
@role_required("admin", "hr")
def edit_employee(employee_id: int):
    employee = db.get_or_404(Employee, employee_id)
    form = EmployeeForm(obj=employee)
    prepare_form_choices(form)
    if form.validate_on_submit():
        return save_employee(form, employee)
    return form_data(form, employee)


@employees_bp.post("/<int:employee_id>/delete")
@role_required("admin")
def delete_employee(employee_id: int):
    employee = db.get_or_404(Employee, employee_id)
    if not DeleteForm().validate_on_submit():
        flash("Не удалось проверить форму удаления. Обновите страницу.", "warning")
        return redirect(url_for("employees.detail_employee", employee_id=employee.id))
    employee.status = "fired"
    employee.fired_date = date.today()
    db.session.commit()
    log_action("fired", "Employee", employee.id, f"Сотрудник {employee.full_name} уволен")
    flash("Сотрудник переведён в архив (уволен)", "success")
    return redirect(url_for("employees.list_employees"))


@employees_bp.post("/<int:employee_id>/restore")
@role_required("admin", "hr")
def restore_employee(employee_id: int):
    employee = db.get_or_404(Employee, employee_id)
    if not DeleteForm().validate_on_submit():
        flash("Не удалось проверить форму восстановления. Обновите страницу.", "warning")
        return redirect(url_for("employees.archive"))
    employee.status = "active"
    employee.fired_date = None
    db.session.commit()
    log_action("update", "Employee", employee.id, f"Сотрудник {employee.full_name} восстановлен")
    flash("Сотрудник восстановлен.", "success")
    return redirect(url_for("employees.archive"))


def _can_manage_access() -> bool:
    return current_user.role in {"admin", "hr"}


@employees_bp.post("/<int:employee_id>/create_user")
@role_required("admin", "hr")
def create_user(employee_id: int):
    employee = db.get_or_404(Employee, employee_id)
    if not _can_manage_access():
        flash("Недостаточно прав для управления доступом.", "danger")
        return redirect(url_for("employees.detail_employee", employee_id=employee.id))
    if not DeleteForm().validate_on_submit():
        flash("Не удалось проверить форму. Обновите страницу.", "warning")
        return redirect(url_for("employees.detail_employee", employee_id=employee.id))
    if employee.user is not None:
        flash("Учетная запись уже создана", "warning")
        return redirect(url_for("employees.detail_employee", employee_id=employee.id))
    temp_password = generate_temp_password()
    user = User(username=generate_login(employee.full_name), full_name=employee.full_name,
                role="employee", employee=employee, must_change_password=True)
    user.set_password(temp_password)
    db.session.add(user)
    db.session.commit()
    flash(f"Учетная запись создана! Логин: {user.username}, Временный пароль: {temp_password}. Сообщите их сотруднику.", "success")
    return redirect(url_for("employees.detail_employee", employee_id=employee.id))


@employees_bp.post("/<int:employee_id>/reset_password")
@role_required("admin", "hr")
def reset_password(employee_id: int):
    employee = db.get_or_404(Employee, employee_id)
    if not _can_manage_access():
        flash("Недостаточно прав для управления доступом.", "danger")
        return redirect(url_for("employees.detail_employee", employee_id=employee.id))
    if not DeleteForm().validate_on_submit():
        flash("Не удалось проверить форму. Обновите страницу.", "warning")
        return redirect(url_for("employees.detail_employee", employee_id=employee.id))
    if employee.user is None:
        flash("Учетная запись еще не создана", "warning")
        return redirect(url_for("employees.detail_employee", employee_id=employee.id))
    temp_password = generate_temp_password()
    employee.user.set_password(temp_password)
    employee.user.must_change_password = True
    db.session.commit()
    flash(f"Временный пароль для {employee.user.username}: {temp_password}", "success")
    return redirect(url_for("employees.detail_employee", employee_id=employee.id))


@employees_bp.post("/<int:employee_id>/change_role")
@role_required("admin", "hr")
def change_role(employee_id: int):
    employee = db.get_or_404(Employee, employee_id)
    if employee.user is None:
        flash("У сотрудника нет учетной записи.", "warning")
        return redirect(url_for("employees.detail_employee", employee_id=employee.id))
    if current_user.id == employee.user.id:
        flash("Вы не можете изменить свою собственную роль", "danger")
        return redirect(url_for("employees.detail_employee", employee_id=employee.id))
    role = request.form.get("role", "").strip()
    if role not in {"employee", "manager", "hr", "admin"}:
        flash("Выбрана недопустимая роль.", "danger")
        return redirect(url_for("employees.detail_employee", employee_id=employee.id))
    if current_user.role == "hr" and role not in {"employee", "manager"}:
        flash("У вас нет прав назначать эту роль", "danger")
        return redirect(url_for("employees.detail_employee", employee_id=employee.id))
    employee.user.role = role
    db.session.commit()
    flash("Роль успешно изменена", "success")
    return redirect(url_for("employees.detail_employee", employee_id=employee.id))
