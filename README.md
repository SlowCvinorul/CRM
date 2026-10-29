# CRM — HRIS «Персонал»

Информационная система управления персоналом на Flask. Поддерживает сотрудников, отделы, должности, отпуска, табель рабочего времени, импорт сотрудников из Excel, отчёты и сводную статистику.

## Запуск

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
flask --app run.py db upgrade
flask --app run.py create-admin
flask --app run.py seed-demo
python run.py
```

Откройте http://localhost:5000. Команда `create-admin` создаёт пользователя `admin` с паролем `admin`.

Роли пользователей можно менять администратору в карточке сотрудника. Если администратор заблокирован, используйте аварийную команду `flask --app run.py make-hr <username>`.

Локальный `.env` и SQLite-база в `data/` не включаются в Git.
