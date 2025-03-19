import os
import psycopg2
import json
from datetime import datetime

DATABASE_URL = os.environ.get("DATABASE_URL")


def get_db_connection():
    """Возвращает подключение к базе данных."""
    return psycopg2.connect(DATABASE_URL)


def ensure_user_exists(telegram_id: int):
    """Создает запись пользователя, если её нет."""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO users (telegram_id) VALUES (%s) ON CONFLICT (telegram_id) DO NOTHING;",
        (telegram_id,)
    )
    conn.commit()
    cur.close()
    conn.close()


def create_pass_request_in_db(request_number: str, visit_date: str, corp: str, visitors: list, status: str,
                              created_by: int) -> int:
    """
    Сохраняет заявку в таблицу passes.
    Преобразует дату из формата dd.mm.YYYY в объект date.

    :param request_number: Номер заявки (например, "97094").
    :param visit_date: Дата посещения в формате "dd.mm.YYYY" (например, "25.03.2025").
    :param corp: Выбранные корпуса (строка).
    :param visitors: Список посетителей (список ФИО).
    :param status: Статус заявки (например, "Создана").
    :param created_by: Telegram ID пользователя.
    :return: ID созданной записи.
    """
    ensure_user_exists(created_by)
    conn = get_db_connection()
    cur = conn.cursor()
    visit_date_obj = datetime.strptime(visit_date, "%d.%m.%Y").date()
    cur.execute(
        "INSERT INTO passes (request_number, visit_date, corp, visitors, status, created_by) "
        "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id;",
        (request_number, visit_date_obj, corp, json.dumps(visitors), status, created_by)
    )
    db_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()
    return db_id


def update_pass_request_visitors(db_id: int, visitors: list):
    """
    Обновляет список посетителей для заявки с заданным ID.

    :param db_id: ID записи в таблице passes.
    :param visitors: Список посетителей (список ФИО).
    """
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("UPDATE passes SET visitors = %s WHERE id = %s", (json.dumps(visitors), db_id))
    conn.commit()
    cur.close()
    conn.close()


def get_user_requests_from_db(user_id: int):
    """
    Извлекает заявки пользователя из БД.

    :param user_id: Telegram ID пользователя.
    :return: Список словарей с данными заявок.
    """
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT request_number, visit_date, corp, visitors, status FROM passes WHERE created_by = %s ORDER BY created_at DESC;",
        (user_id,)
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()
    requests = []
    for r in rows:
        # Если поле visitors уже является списком, используем его
        if isinstance(r[3], list):
            visitors = r[3]
        else:
            try:
                visitors = json.loads(r[3]) if r[3] else []
            except Exception:
                visitors = []
        requests.append({
            'number': r[0],
            'date': r[1].strftime('%d.%m.%Y'),
            'corp': r[2],
            'visitors': visitors,
            'status': r[4]
        })
    return requests


def get_request_by_number_from_db(request_number: str, user_id: int):
    """
    Извлекает заявку по номеру для указанного пользователя.

    :param request_number: Номер заявки.
    :param user_id: Telegram ID пользователя.
    :return: Словарь с данными заявки, если найден, иначе None.
    """
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT request_number, visit_date, corp, visitors, status, created_by, created_at FROM passes WHERE request_number = %s AND created_by = %s;",
        (request_number, user_id)
    )
    row = cur.fetchone()
    cur.close()
    conn.close()
    if row:
        try:
            visitors = row[3] if isinstance(row[3], list) else json.loads(row[3]) if row[3] else []
        except Exception:
            visitors = []
        return {
            'number': row[0],
            'date': row[1].strftime('%d.%m.%Y'),
            'corp': row[2],
            'visitors': visitors,
            'status': row[4]
        }
    return None