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
    from app.blueprints.payments import payments_bp
    from app.blueprints.knowledge import knowledge_bp
    from app.blueprints.chat import chat_bp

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
    app.register_blueprint(payments_bp, url_prefix="/payments")
    app.register_blueprint(knowledge_bp, url_prefix="/knowledge")
    app.register_blueprint(chat_bp, url_prefix="/chat")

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

    @app.cli.command("seed-knowledge")
    def seed_knowledge() -> None:
        """Добавить статьи для адаптации новых сотрудников."""
        from app.models import KnowledgeArticle

        author = db.session.scalar(
            db.select(User)
            .where(User.role.in_(["admin", "hr"]))
            .order_by(User.id)
        )
        if author is None:
            raise click.ClickException(
                "Не найден пользователь с ролью admin или hr. Сначала создайте такого пользователя."
            )

        articles = [
            (
                "Как подать заявку на отпуск", "Отпуска",
                "Откройте личный кабинет под своей учётной записью и перейдите к оформлению заявки на отпуск. Выберите тип отпуска, укажите дату начала и окончания, проверьте введённые данные и при необходимости добавьте комментарий для руководителя или HR.\n\n"
                "Отправьте заявку и следите за её статусом в личном кабинете. Планируйте отпуск заранее: заявка считается согласованной только после одобрения в системе. Если даты нужно изменить, свяжитесь с руководителем и HR до начала отпуска.",
            ),
            (
                "Инструкция по охране труда и технике безопасности", "Адаптация",
                "Поддерживайте порядок на рабочем месте, не загромождайте проходы и выходы, соблюдайте указания по безопасности для своего помещения. Не используйте оборудование с повреждёнными проводами или корпусом; о неисправности сразу сообщите руководителю или ответственному за хозяйственную часть.\n\n"
                "Не перегружайте розетки, отключайте приборы по окончании работы и не оставляйте без присмотра нагревательные устройства. При пожаре предупредите находящихся рядом людей, вызовите экстренные службы по номеру 112 и покиньте здание по ближайшему безопасному пути эвакуации. Не пользуйтесь лифтом и следуйте инструкциям ответственных за эвакуацию.",
            ),
            (
                "Как настроить корпоративную почту и VPN", "IT-инструкции",
                "Запросите корпоративную учётную запись и параметры подключения у IT-службы или через установленный канал поддержки. Для Outlook или Thunderbird добавьте рабочую учётную запись, используя выданный адрес и инструкции IT; не передавайте пароль коллегам и включите многофакторную проверку, если она доступна.\n\n"
                "Для удалённой работы получите у IT-службы ссылку на утверждённый VPN-клиент, конфигурацию и инструкцию для вашей операционной системы. Подключайтесь только с корпоративными данными, проверяйте адрес сервиса и сообщайте в IT о подозрительных запросах на пароль или код подтверждения.",
            ),
            (
                "Правила внутреннего трудового распорядка", "Регламенты",
                "Стандартный график работы — с 9:00 до 18:00. Обеденный перерыв планируется в согласованное с командой время; соблюдайте договорённости подразделения и своевременно предупреждайте руководителя об опоздании, отсутствии или необходимости изменить график.\n\n"
                "Выбирайте аккуратную одежду, соответствующую рабочим встречам и правилам подразделения. Корпоративные ноутбуки, телефоны и аккаунты предназначены прежде всего для рабочих задач: берегите технику, блокируйте экран при уходе и не устанавливайте программы из непроверенных источников.",
            ),
            (
                "Как получить справку с места работы", "Документы",
                "Если справка нужна для банка, визы или другого учреждения, обратитесь в HR-отдел и укажите цель документа, требуемые сведения и желаемый срок получения. Для визовых и иных специальных справок приложите требования принимающей организации, чтобы HR подготовил корректный формат.\n\n"
                "Если в личном кабинете доступна функция формирования справки, проверьте данные перед скачиванием. Не отправляйте документы с персональными данными в открытые чаты; при ошибке в справке сообщите HR, какие сведения нужно уточнить.",
            ),
            (
                "Что делать, если заболел (оформление больничного)", "Отпуска",
                "Как можно раньше сообщите непосредственному руководителю, что заболели и не сможете приступить к работе. Если отсутствие продолжается, поддерживайте связь с руководителем по согласованному каналу и уточните в HR, нужны ли дополнительные сведения для оформления отсутствия.\n\n"
                "После оформления электронного листка нетрудоспособности передайте HR его номер и даты, если они необходимы для учёта. Не публикуйте медицинские документы в общих каналах. После закрытия больничного сообщите HR об этом и согласуйте дату возвращения к работе.",
            ),
            (
                "Как подать заявку на обучение (курсы)", "Развитие",
                "Подберите курс, который связан с вашими рабочими задачами или планом развития. В заявке укажите название и организатора курса, программу, даты, стоимость и ожидаемую пользу для команды; приложите ссылку или коммерческое предложение.\n\n"
                "До оплаты получите согласование руководителя и HR, а также уточните порядок оплаты и требования к подтверждающим документам. После обучения передайте HR сертификат или другой документ о прохождении и поделитесь с командой ключевыми результатами, если это предусмотрено договорённостью.",
            ),
            (
                "Корпоративная культура и ценности компании", "Адаптация",
                "Мы стремимся создавать полезные продукты и добиваться результата совместно. В ежедневной работе ценим ответственность за договорённости, уважение к коллегам, открытость к обратной связи и готовность делиться знаниями. Если задача или срок становятся неясными, обсудите это с командой заранее.\n\n"
                "Во внутреннем чате формулируйте сообщения доброжелательно и по существу, выбирайте подходящий канал и не отправляйте конфиденциальные сведения в общие группы. Учитывайте рабочее время коллег, отмечайте срочность только при реальной необходимости и переходите к личному разговору, если тема требует обсуждения персональных вопросов.",
            ),
            (
                "Как работает система грейдов и премирования", "Финансы",
                "Грейд отражает уровень требований к роли, самостоятельность и масштаб ответственности. Оклад устанавливается с учётом должности, уровня и условий трудового договора; вопросы о своей роли, критериях оценки и пересмотре вознаграждения можно обсудить с руководителем и HR.\n\n"
                "Премирование может зависеть от достижения согласованных KPI, вклада в результаты команды, наставничества или применения новых знаний — конкретные критерии и период оценки определяются правилами компании и условиями подразделения. Для разъяснения начислений обратитесь в HR или бухгалтерию; эта статья не заменяет локальные положения и договорённости.",
            ),
            (
                "Контакты ключевых служб (HR, IT, Бухгалтерия)", "Контакты",
                "По вопросам оформления, отпуска, справок и адаптации обращайтесь в HR-отдел через личный кабинет или внутренний канал «HR». По проблемам с учётной записью, почтой, программами и оборудованием создайте обращение в канал «IT-поддержка»; укажите рабочий контакт и краткое описание проблемы.\n\n"
                "По вопросам расчётных листков и выплат обращайтесь в бухгалтерию через внутренний справочник или канал «Бухгалтерия». Актуальные фамилии, номера кабинетов и внутренние телефоны проверяйте в корпоративном каталоге: состав команд и контакты могут меняться. Не размещайте личные документы и пароли в общих чатах.",
            ),
        ]

        existing = {
            article.title: article
            for article in db.session.scalars(db.select(KnowledgeArticle)).all()
        }
        if existing:
            click.echo("Предупреждение: статьи в Базе знаний уже есть; существующие записи не будут дублироваться.")

        created = 0
        for title, category, content in articles:
            if title in existing:
                continue
            db.session.add(KnowledgeArticle(
                title=title,
                category=category,
                content=content,
                author_id=author.id,
                is_published=True,
            ))
            created += 1

        db.session.commit()
        click.echo(f"Успешно добавлено {created} статей в Базу знаний")

    @app.cli.command("seed-demo")
    def seed_demo() -> None:
        """Заполнить базу демонстрационными отделами, должностями и сотрудниками."""
        from datetime import date, timedelta

        from app.models import Department, Employee, Kpi, KnowledgeArticle, PaymentType, Payroll, Position, Timesheet, Training, Vacation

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
        payment_type_data = [
            ("Оклад", True, True),
            ("Ежемесячная премия", True, True),
            ("Удержание за прогул", False, False),
            ("Надбавка за обучение", True, True),
        ]
        payment_types = {item.name: item for item in db.session.scalars(db.select(PaymentType)).all()}
        for name, is_income, is_ndfl in payment_type_data:
            if name not in payment_types:
                payment_types[name] = PaymentType(name=name, is_income=is_income, is_ndfl=is_ndfl)
                db.session.add(payment_types[name])
        db.session.flush()
        created_payrolls = 0
        for employee_name, amount in (("Иванов Иван Сергеевич", 180000), ("Петрова Анна Викторовна", 155000)):
            employee = employee_by_name.get(employee_name)
            if employee is None:
                continue
            exists = db.session.scalar(db.select(Payroll.id).where(
                Payroll.employee_id == employee.id, Payroll.payment_type_id == payment_types["Оклад"].id,
                Payroll.period_month == today.month, Payroll.period_year == today.year,
            ))
            if exists is None:
                db.session.add(Payroll(employee=employee, payment_type=payment_types["Оклад"], amount=amount,
                                       date=today, period_month=today.month, period_year=today.year,
                                       comment="Демонстрационное начисление"))
                created_payrolls += 1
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
        training_data = [
            ("Иванов Иван Сергеевич", "Вводный инструктаж по технике безопасности", date(2023, 3, 15), "ТБ-001"),
            ("Петрова Анна Викторовна", "Курс молодого бойца", date(2023, 6, 20), None),
        ]
        created_trainings = 0
        for employee_name, course_name, completed_date, certificate_number in training_data:
            employee = employee_by_name.get(employee_name)
            if employee is None:
                continue
            exists = db.session.scalar(db.select(Training.id).where(
                Training.employee_id == employee.id, Training.course_name == course_name,
                Training.completed_date == completed_date,
            ))
            if exists is None:
                db.session.add(Training(employee=employee, course_name=course_name,
                                        completed_date=completed_date,
                                        certificate_number=certificate_number))
                created_trainings += 1
        kpi_data = [
            ("Иванов Иван Сергеевич", "Выполнить план разработки", "10 задач", "achieved", 5, "План выполнен в срок"),
            ("Петрова Анна Викторовна", "Снизить число ошибок интерфейса", "не более 3", "in_progress", None, None),
            ("Кузнецова Мария Олеговна", "Заключить новые договоры", "10 договоров", "in_progress", None, None),
        ]
        created_kpis = 0
        for employee_name, title, target_value, status, score, comment in kpi_data:
            employee = employee_by_name.get(employee_name)
            if employee is None:
                continue
            exists = db.session.scalar(db.select(Kpi.id).where(
                Kpi.employee_id == employee.id, Kpi.title == title,
            ))
            if exists is None:
                db.session.add(Kpi(employee=employee, title=title, target_value=target_value,
                                   period_start=date(today.year, 1, 1), period_end=date(today.year, 12, 31),
                                   status=status, score=score, comment=comment))
                created_kpis += 1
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
            ("manager_petrov", "Петров Петр Менеджер", "manager", "manager", None),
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
            if not user.full_name:
                user.full_name = full_name
        db.session.flush()
        author = db.session.scalar(db.select(User).where(User.role.in_(["admin", "hr"])).order_by(User.id))
        knowledge_data = [
            ("Как подать заявку на отпуск", "Отправьте заявку на отпуск через личный кабинет: выберите тип отпуска, укажите даты и добавьте комментарий при необходимости. После отправки следите за статусом заявки в разделе отпусков.", "Отпуска"),
            ("Инструкция по охране труда", "Перед началом работы ознакомьтесь с правилами охраны труда, инструкциями для своего рабочего места и расположением средств первой помощи. При неисправности оборудования немедленно сообщите руководителю.", "Адаптация"),
            ("Как настроить корпоративную почту", "Войдите в корпоративную почту по адресу, выданному IT-службой. Используйте уникальный пароль и многофакторную аутентификацию, если она доступна. Для настройки почтового клиента обратитесь в IT-службу за параметрами подключения.", "IT"),
            ("Правила внутреннего распорядка", "Сотрудники соблюдают установленный график работы, правила коммуникации и требования информационной безопасности. Отсутствие и изменение рабочего графика необходимо согласовать с руководителем.", "Регламенты"),
        ]
        created_knowledge_articles = 0
        for title, content, category in knowledge_data:
            exists = db.session.scalar(db.select(KnowledgeArticle.id).where(KnowledgeArticle.title == title))
            if exists is None:
                db.session.add(KnowledgeArticle(title=title, content=content, category=category,
                                                author_id=author.id if author else None))
                created_knowledge_articles += 1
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
            f"{created_timesheets} отметок табеля, {created_trainings} записей об обучении, {created_kpis} целей KPI, {created_payrolls} начислений, "
            f"{created_knowledge_articles} статей базы знаний"
        )

    return app
