VACATION_TYPES = [
    ("annual", "Ежегодный оплачиваемый"),
    ("sick", "Больничный"),
    ("unpaid", "Без сохранения зарплаты"),
    ("maternity", "Декретный"),
    ("study", "Учебный"),
]

VACATION_STATUSES = [
    ("pending", "На согласовании"),
    ("approved", "Одобрен"),
    ("rejected", "Отклонён"),
    ("cancelled", "Отменён"),
]

ENTITY_TYPES_RU = {
    "Employee": "Сотрудник",
    "Vacation": "Отпуск",
    "Department": "Отдел",
    "Position": "Должность",
    "User": "Пользователь",
}

ACTION_RU = {
    "create": "Создание",
    "update": "Изменение",
    "delete": "Удаление",
    "fired": "Увольнение",
    "approve": "Одобрение",
    "reject": "Отклонение",
}
