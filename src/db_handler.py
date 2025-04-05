import os
import psycopg2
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


def create_pass_request_in_db(request_number: str, visit_date: str, corp: str, visitors: str, status: str,
                              purpose: str, created_by: int) -> int:
    """
    Сохраняет заявку в таблицу passes.

    Сохраняемые поля:
      - request_number: Номер заявки
      - visit_date: Дата посещения в формате dd.mm.YYYY
      - corp: Корпуса (строка)
      - visitors: Посетители как многострочная строка (каждая строка начинается с "👤 ")
      - status: Статус заявки
      - purpose: Цель визита
      - created_by: Telegram ID пользователя

    :return: ID созданной записи.
    """
    ensure_user_exists(created_by)
    conn = get_db_connection()
    cur = conn.cursor()
    visit_date_obj = datetime.strptime(visit_date, "%d.%m.%Y").date()
    cur.execute(
        "INSERT INTO passes (request_number, visit_date, corp, visitors, status, purpose, created_by) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id;",
        (request_number, visit_date_obj, corp, visitors, status, purpose, created_by)
    )
    db_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()
    return db_id


def update_pass_request_visitors(db_id: int, visitors: str):
    """
    Обновляет список посетителей для заявки с заданным ID.
    :param visitors: Многострочная строка с посетителями.
    """
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("UPDATE passes SET visitors = %s WHERE id = %s", (visitors, db_id))
    conn.commit()
    cur.close()
    conn.close()


def get_user_requests_from_db(user_id: int):
    """
    Извлекает заявки пользователя из БД.
    :return: Список словарей с данными заявок.
    """
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT request_number, visit_date, corp, visitors, status, purpose, created_at FROM passes WHERE created_by = %s ORDER BY created_at DESC;",
        (user_id,)
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()
    requests = []
    for r in rows:
        requests.append({
            'number': r[0],
            'date': r[1].strftime('%d.%m.%Y'),
            'corp': r[2],
            'visitors': r[3],  # уже многострочная строка с переносами
            'status': r[4],
            'purpose': r[5],
            'created_at': r[6].strftime('%d.%m.%Y %H:%M')
        })
    return requests


def get_request_by_number_from_db(request_number: str, user_id: int):
    """
    Извлекает заявку по номеру для указанного пользователя.
    :return: Словарь с данными заявки, если найден, иначе None.
    """
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT request_number, visit_date, corp, visitors, status, purpose, created_at FROM passes WHERE request_number = %s AND created_by = %s;",
        (request_number, user_id)
    )
    row = cur.fetchone()
    cur.close()
    conn.close()
    if row:
        return {
            'number': row[0],
            'date': row[1].strftime('%d.%m.%Y'),
            'corp': row[2],
            'visitors': row[3],
            'status': row[4],
            'purpose': row[5],
            'created_at': row[6].strftime('%d.%m.%Y %H:%M')
        }
    return None


def delete_pass_request_by_number(request_number: str, created_by: int):
    """
    Удаляет заявку из таблицы passes по номеру и создателю.
    Если request_number равен None, можно реализовать удаление по другим критериям.
    """
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM passes WHERE request_number = %s AND created_by = %s;",
        (request_number, created_by)
    )
    conn.commit()
    cur.close()
    conn.close()