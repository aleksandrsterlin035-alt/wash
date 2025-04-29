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

def create_pass_request_in_db(request_number: str, visit_date: str, corp: str, visitors: str, status: str,
                              purpose: str, created_by: int) -> int:
    """Сохраняет заявку в таблицу passes."""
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
    """Обновляет список посетителей для заявки с заданным ID."""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("UPDATE passes SET visitors = %s WHERE id = %s", (visitors, db_id))
    conn.commit()
    cur.close()
    conn.close()

def get_user_requests_from_db(user_id: int):
    """Извлекает заявки пользователя из БД."""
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
            'visitors': r[3],
            'status': r[4],
            'purpose': r[5],
            'created_at': r[6].strftime('%d.%m.%Y %H:%M')
        })
    return requests

def get_request_by_number_from_db(request_number: str, user_id: int):
    """Извлекает заявку по номеру для указанного пользователя."""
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
    """Удаляет заявку из таблицы passes по номеру и создателю."""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM passes WHERE request_number = %s AND created_by = %s;",
        (request_number, created_by)
    )
    conn.commit()
    cur.close()
    conn.close()

# Новые функции для работы с отложенными заявками

def save_delayed_request(telegram_id: int, request_data: dict) -> int:
    """Сохраняет данные отложенной заявки в таблицу delayed_requests."""
    ensure_user_exists(telegram_id)
    conn = get_db_connection()
    cur = conn.cursor()
    visit_date = datetime.strptime(request_data["visit_date"], "%Y-%m-%d").date()
    cur.execute(
        "INSERT INTO delayed_requests (telegram_id, visit_date, request_data) VALUES (%s, %s, %s) RETURNING id;",
        (telegram_id, visit_date, json.dumps(request_data))
    )
    request_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()
    return request_id

# Удаление отложенной заявки по id
def delete_delayed_request(id: int):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM delayed_requests WHERE id = %s;",
        (id,)
    )
    conn.commit()
    cur.close()
    conn.close()

def get_all_delayed_requests():
    """Извлекает все отложенные заявки со статусом 'pending'."""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, telegram_id, visit_date, request_data, status FROM delayed_requests WHERE status = 'pending';")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    requests = []
    for row in rows:
        requests.append({
            'id': row[0],
            'telegram_id': row[1],
            'visit_date': row[2],
            'data': json.loads(row[3]),
            'status': row[4]
        })
    return requests

def mark_request_as_submitted(request_id: int):
    """Обновляет статус отложенной заявки на 'submitted'."""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("UPDATE delayed_requests SET status = 'submitted' WHERE id = %s;", (request_id,))
    conn.commit()
    cur.close()
    conn.close()