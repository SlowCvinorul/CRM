# HRIS «Персонал»

Базовая информационная система управления персоналом на Flask. В этой итерации реализованы аутентификация и титульная страница; разделы показаны как заглушки для последующей разработки.

## Запуск

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
flask db init
flask db migrate -m "initial"
flask db upgrade
flask create-admin
python run.py
```

Откройте http://localhost:5000 и войдите: `admin` / `admin`.
