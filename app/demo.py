"""Вымышленные примеры. Загрузка только в пустую базу командой python -m app.demo."""

import sqlite3

from . import service
from .db import DATABASE, connection, initialize

CLIENTS = (
    ("Бюро «Север»", "Алиса Лесная", "Внутренний номер 101"),
    ("Студия «Контур»", "Марк Речной", "Внутренний номер 202"),
    ("Мастерская «Линия»", "Елена Луговая", "Внутренний номер 303"),
)

# Клиент, день декабря, тема, потребность, исход, цена в копейках, решение.
CASES = (
    (0, 1, "Настройка офисной сети", "Объединить два кабинета в одну сеть.", "won",
     8450000, "Проложить кабель и подключить 12 рабочих мест."),
    (1, 2, "Перенос архива", "Перенести архив студии на новый сервер.", "rejected",
     4800000, "Скопировать архив и проверить целостность файлов."),
    (2, 3, "Резервное копирование", "Защитить рабочие чертежи от потери.", "won",
     3675050, "Настроить ежедневное копирование и проверить восстановление."),
    (1, 5, "Видеосвязь в переговорной", "Проводить встречи с удалённой командой.", "won",
     12600000, "Подключить камеру, экран и конференц-микрофон."),
    (0, 6, "Печать в приёмной", "Подключить принтер к двум компьютерам.", "closed", None, None),
    (2, 7, "Модернизация рабочих мест", "Ускорить работу с объёмными чертежами.", "accepted",
     9600000, "Установить накопители и расширить память на четырёх компьютерах."),
    (1, 8, "Почта для команды", "Объединить адреса сотрудников на одном домене.", "pending",
     2450000, "Перенести восемь почтовых ящиков и настроить переадресацию."),
    (0, 9, "Гостевая сеть Wi-Fi", "Отделить трафик посетителей от офисной сети.", "draft",
     3180000, "Настроить отдельную сеть на трёх точках доступа."),
    (2, 10, "Доступ к чертежам", "Открывать актуальные версии файлов из цеха.", "clarifying", None, None),
    (0, 11, "Обновление ноутбуков", "Подготовить ноутбуки к выездной работе.", "clarifying", None, None),
    (1, 15, "Рабочее место дизайнера", "Подключить графический планшет и монитор.", "new", None, None),
    (2, 16, "Диагностика сети", "Выяснить причину обрывов связи в цехе.", "new", None, None),
)


def add_case(db, client_id, day, subject, description, outcome, price, solution):
    def date(offset):
        return f"2026-12-{day + offset:02}"

    request = service.register_request(db, {
        "client_id": client_id, "subject": subject, "description": description, "opened_on": date(0),
    })

    def apply(action, **fields):
        return service.apply_action(db, request["id"], action, fields)

    if outcome == "new":
        return
    apply(service.add_contact, occurred_on=date(1), kind="call",
          comment="Обсудили задачу с контактным лицом. " + description)
    if outcome == "clarifying":
        return
    if outcome == "closed":
        apply(service.close, occurred_on=date(2), comment="Клиент подключил принтер самостоятельно.")
        return
    apply(service.prepare_offer, solution=solution, price_kopecks=str(price),
          terms="Срок выполнения — пять рабочих дней с даты заключения договора.")
    if outcome == "draft":
        return
    apply(service.add_contact, occurred_on=date(2), kind="email",
          comment="Передали клиенту стоимость и условия выполнения работ.")
    apply(service.submit_offer)
    if outcome == "pending":
        return
    if outcome == "rejected":
        apply(service.decide, status="rejected", decision_comment="Перенос отложен до следующего квартала.")
        return
    card = apply(service.decide, status="accepted", decision_comment="Стоимость и сроки согласованы.")
    if outcome == "won":
        apply(service.sign, client_id=client_id, offer_id=card["offer"]["id"],
              number=f"ИТ-26/{day:03}", signed_on=date(4), amount_kopecks=str(price))


def load_demo(path=DATABASE):
    initialize(path)
    with connection(path, write=True) as db:
        # Любая запись в связанной схеме требует клиента. Проверяем и остальные таблицы.
        for table in ("clients", "requests", "interactions", "offers", "contracts"):
            if db.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone():
                return False
        ids = [service.save_client(db, {
            "name": name, "contact_person": person, "contact_details": contact,
        })["id"] for name, person, contact in CLIENTS]
        for index, *case in CASES:
            add_case(db, ids[index], *case)
    return True


if __name__ == "__main__":
    try:
        if load_demo():
            print("Загружены вымышленные данные. Клиентов — 3, обращений — 12, договоров — 3.")
        else:
            print("В базе уже есть записи. Демоданные не добавлены, записи сохранены.")
    except (OSError, sqlite3.Error, service.Conflict, service.MissingRecord) as exc:
        raise SystemExit(f"Демоданные не загружены. Проверьте доступ к базе. {exc}") from exc
