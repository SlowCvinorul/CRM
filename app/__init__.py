from pathlib import Path

import click
from flask import Flask, flash, redirect, request, url_for
from flask_wtf.csrf import CSRFError

from app.config import Config
from app.extensions import csrf, db, login_manager, migrate
from app.models import User


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)

    data_dir = Path(app.root_path).parent / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Войдите в систему, чтобы получить доступ к этой странице."
    login_manager.login_message_category = "info"

    from app.blueprints.auth import auth_bp
    from app.blueprints.main import main_bp
    from app.blueprints.departments import departments_bp
    from app.blueprints.positions import positions_bp
    from app.blueprints.employees import employees_bp
    from app.blueprints.vacations import vacations_bp
    from app.blueprints.reports import reports_bp
    from app.blueprints.dashboard import dashboard_bp
    from app.blueprints.timesheets import timesheets_bp
    from app.blueprints.profile import profile_bp
    from app.blueprints.audit import audit_bp

    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(main_bp, url_prefix="/")
    app.register_blueprint(departments_bp, url_prefix="/departments")
    app.register_blueprint(positions_bp, url_prefix="/positions")
    app.register_blueprint(employees_bp, url_prefix="/employees")
    app.register_blueprint(vacations_bp, url_prefix="/vacations")
    app.register_blueprint(reports_bp, url_prefix="/reports")
    app.register_blueprint(dashboard_bp, url_prefix="/dashboard")
    app.register_blueprint(timesheets_bp, url_prefix="/timesheets")
    app.register_blueprint(profile_bp, url_prefix="/profile")
    app.register_blueprint(audit_bp, url_prefix="/audit")

    @app.errorhandler(CSRFError)
    def handle_csrf_error(error: CSRFError):
        flash("Сессия истекла. Обновите страницу и попробуйте снова.", "warning")
        return redirect(request.referrer or url_for("main.index"))

    @app.errorhandler(403)
    def handle_forbidden(error):
        flash("У вас нет прав для доступа к этой странице", "danger")
        return redirect(url_for("main.index"))

    @login_manager.user_loader
    def load_user(user_id: str) -> User | None:
        return db.session.get(User, int(user_id))

    @app.cli.command("create-admin")
    def create_admin() -> None:
        """Создать администратора по умолчанию."""
        user = db.session.scalar(db.select(User).where(User.username == "admin"))
        if user is not None:
            click.echo("Пользователь admin уже существует.")
            return
        user = User(username="admin", full_name="Администратор", role="admin")
        user.set_password("admin")
        db.session.add(user)
        db.session.commit()
        click.echo("Пользователь admin создан (пароль: admin).")

    @app.cli.command("make-hr")
    @click.argument("username")
    def make_hr(username: str) -> None:
        """Назначить пользователю роль HR."""
        user = db.session.scalar(db.select(User).where(User.username == username))
        if user is None:
            raise click.ClickException(f"Пользователь {username} не найден.")
        user.role = "hr"
        db.session.commit()
        click.echo(f"Пользователю {username} назначена роль HR")

    @app.cli.command("seed-demo")
    def seed_demo() -> None:
        """Заполнить базу демонстрационными отделами, должностями и сотрудниками."""
        from datetime import date, timedelta

        from app.models import Department, Employee, Position, Timesheet, Vacation

        department_data = [
            ("Разработка", "Разработка и сопровождение программных продуктов"),
            ("Продажи", "Работа с клиентами и продажами"),
            ("Маркетинг", "Продвижение продуктов и бренда"),
            ("Бухгалтерия", "Финансовый и бухгалтерский учёт"),
        ]
        position_data = [
            ("Python-разработчик", 100000, 220000),
            ("Frontend-разработчик", 90000, 200000),
            ("Менеджер по продажам", 70000, 150000),
            ("Маркетолог", 80000, 160000),
            ("Бухгалтер", 75000, 140000),
            ("HR-менеджер", 80000, 150000),
        ]
        departments = {item.name: item for item in db.session.scalars(db.select(Department)).all()}
        positions = {item.title: item for item in db.session.scalars(db.select(Position)).all()}
        created_departments = 0
        created_positions = 0
        for name, description in department_data:
            if name not in departments:
                department = Department(name=name, description=description)
                db.session.add(department)
                departments[name] = department
                created_departments += 1
        for title, minimum, maximum in position_data:
            if title not in positions:
                position = Position(title=title, salary_min=minimum, salary_max=maximum)
                db.session.add(position)
                positions[title] = position
                created_positions += 1
        db.session.flush()

        demo_employees = [
            ("Иванов Иван Сергеевич", "Разработка", "Python-разработчик", date(2019, 3, 11), 180000),
            ("Петрова Анна Викторовна", "Разработка", "Frontend-разработчик", date(2020, 6, 15), 155000),
            ("Сидоров Дмитрий Андреевич", "Разработка", "Python-разработчик", date(2021, 9, 1), 165000),
            ("Кузнецова Мария Олеговна", "Продажи", "Менеджер по продажам", date(2019, 11, 20), 120000),
            ("Смирнов Алексей Павлович", "Продажи", "Менеджер по продажам", date(2022, 2, 7), 105000),
            ("Попова Елена Игоревна", "Продажи", "Менеджер по продажам", date(2024, 4, 10), 95000),
            ("Васильева Ольга Дмитриевна", "Маркетинг", "Маркетолог", date(2020, 8, 3), 135000),
            ("Морозов Артём Николаевич", "Маркетинг", "Маркетолог", date(2023, 1, 16), 110000),
            ("Новикова Наталья Сергеевна", "Бухгалтерия", "Бухгалтер", date(2019, 5, 6), 125000),
            ("Фёдоров Михаил Евгеньевич", "Бухгалтерия", "Бухгалтер", date(2021, 12, 1), 100000),
            ("Александрова Ирина Максимовна", "Разработка", "HR-менеджер", date(2025, 2, 3), 115000),
            ("Орлов Сергей Владимирович", "Разработка", "Python-разработчик", date(2025, 7, 14), 140000),
        ]
        existing_names = set(db.session.scalars(db.select(Employee.full_name)).all())
        created_employees = 0
        for full_name, department_name, position_title, hire_date, salary in demo_employees:
            if full_name in existing_names:
                continue
            db.session.add(Employee(
                full_name=full_name,
                department=departments[department_name],
                position=positions[position_title],
                hire_date=hire_date,
                salary=salary,
                status="active",
            ))
            created_employees += 1

        demo_fired_employees = [
            ("Зайцев Павел Игоревич", "Разработка", "Python-разработчик", date(2018, 4, 2), 150000, date(2024, 11, 15)),
            ("Белова Светлана Романовна", "Продажи", "Менеджер по продажам", date(2020, 1, 13), 98000, date(2025, 6, 30)),
            ("Волков Андрей Михайлович", "Маркетинг", "Маркетолог", date(2017, 9, 5), 130000, date(2026, 2, 10)),
        ]
        for full_name, department_name, position_title, hire_date, salary, fired_date in demo_fired_employees:
            employee = db.session.scalar(db.select(Employee).where(Employee.full_name == full_name))
            if employee is None:
                db.session.add(Employee(
                    full_name=full_name, department=departments[department_name],
                    position=positions[position_title], hire_date=hire_date,
                    salary=salary, status="fired", fired_date=fired_date,
                ))
                created_employees += 1
            elif employee.status == "fired" and employee.fired_date is None:
                employee.fired_date = fired_date

        db.session.flush()
        employee_by_name = {
            employee.full_name: employee
            for employee in db.session.scalars(db.select(Employee)).all()
        }
        today = date.today()
        def demo_date(month: int, day: int) -> date:
            try:
                return date(today.year, month, day)
            except ValueError:
                return date(today.year, month, day - 1)

        vacation_data = [
            ("Иванов Иван Сергеевич", "annual", demo_date(6, 10), demo_date(6, 24), "approved"),
            ("Петрова Анна Викторовна", "sick", demo_date(2, 3), demo_date(2, 8), "approved"),
            ("Сидоров Дмитрий Андреевич", "study", demo_date(9, 1), demo_date(9, 12), "pending"),
            ("Кузнецова Мария Олеговна", "annual", demo_date(7, 1), demo_date(7, 14), "approved"),
            ("Смирнов Алексей Павлович", "unpaid", demo_date(3, 15), demo_date(3, 19), "rejected"),
            ("Попова Елена Игоревна", "annual", demo_date(8, 5), demo_date(8, 18), "pending"),
            ("Васильева Ольга Дмитриевна", "maternity", demo_date(1, 12), demo_date(4, 12), "approved"),
            ("Морозов Артём Николаевич", "study", demo_date(10, 20), demo_date(10, 27), "cancelled"),
            ("Новикова Наталья Сергеевна", "sick", demo_date(4, 2), demo_date(4, 6), "approved"),
        ]
        created_vacations = 0
        for employee_name, vacation_type, date_from, date_to, status in vacation_data:
            employee = employee_by_name.get(employee_name)
            if employee is None:
                continue
            exists = db.session.scalar(db.select(Vacation.id).where(
                Vacation.employee_id == employee.id,
                Vacation.date_from == date_from,
                Vacation.date_to == date_to,
                Vacation.vacation_type == vacation_type,
            ))
            if exists:
                continue
            db.session.add(Vacation(
                employee=employee, vacation_type=vacation_type,
                date_from=date_from, date_to=date_to, status=status,
                comment="Демонстрационная запись",
            ))
            created_vacations += 1
        timesheet_names = [
            "Иванов Иван Сергеевич",
            "Петрова Анна Викторовна",
            "Сидоров Дмитрий Андреевич",
        ]
        created_timesheets = 0
        for employee_index, employee_name in enumerate(timesheet_names):
            employee = employee_by_name.get(employee_name)
            if employee is None:
                continue
            for day_offset in range(13, -1, -1):
                work_date = today - timedelta(days=day_offset)
                exists = db.session.scalar(db.select(Timesheet.id).where(
                    Timesheet.employee_id == employee.id,
                    Timesheet.work_date == work_date,
                ))
                if exists:
                    continue
                status = "W" if (day_offset + employee_index) % 2 else "V"
                db.session.add(Timesheet(
                    employee=employee, work_date=work_date, status=status, hours=8,
                ))
                created_timesheets += 1
        # Демонстрационные роли и связанные с ними заявки.
        demo_accounts = [
            ("hr_ivanova", "Иванова Ирина HR", "hr", "hr", None),
            ("manager_petrov", "Петров Пётр", "manager", "manager", None),
            ("emp_sidorov", "Сидоров Дмитрий Андреевич", "employee", "employee", "Сидоров Дмитрий Андреевич"),
        ]
        for username, full_name, role, password, employee_name in demo_accounts:
            user = db.session.scalar(db.select(User).where(User.username == username))
            employee = employee_by_name.get(employee_name) if employee_name else None
            if user is None:
                user = User(username=username, full_name=full_name, role=role,
                            employee=employee, must_change_password=False)
                user.set_password(password)
                db.session.add(user)
            elif employee is not None and user.employee is None:
                user.employee = employee
        pending_specs = [
            ("Иванов Иван Сергеевич", "annual", 10),
            ("Петрова Анна Викторовна", "unpaid", 20),
            ("Сидоров Дмитрий Андреевич", "study", 30),
        ]
        for employee_name, vacation_type, offset in pending_specs:
            employee = employee_by_name.get(employee_name)
            start = today + timedelta(days=offset)
            exists = db.session.scalar(db.select(Vacation.id).where(
                Vacation.employee_id == employee.id if employee else False,
                Vacation.status == "pending", Vacation.date_from == start,
            )) if employee else None
            if employee and exists is None:
                db.session.add(Vacation(employee=employee, vacation_type=vacation_type,
                    date_from=start, date_to=start + timedelta(days=6), status="pending",
                    comment="Демонстрационная заявка"))
        db.session.commit()
        click.echo(
            f"Создано: {created_departments} отделов, {created_positions} должностей, "
            f"{created_employees} сотрудников, {created_vacations} отпусков, "
            f"{created_timesheets} отметок табеля"
        )

    return app
