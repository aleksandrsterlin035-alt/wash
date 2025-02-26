import os
import psycopg2
import json

DATABASE_URL = os.environ.get("DATABASE_URL")

def get_db_connection():
    return psycopg2.connect(DATABASE_URL)

def ensure_user_exists(telegram_id: int):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO users (telegram_id) VALUES (%s) ON CONFLICT (telegram_id) DO NOTHING;",
        (telegram_id,)
    )
    conn.commit()
    cur.close()
    conn.close()

def create_pass_request_in_db(request_number: str, visit_date: str, corp: str, visitors: list, status: str, created_by: int) -> int:
    """
    Сохраняет заявку в таблицу passes, используя данные с сайта:
      - request_number: номер заявки (например, "94496")
      - visit_date: дата посещения (строка, например, "28.02.2025")
      - corp: выбранные корпуса (строка)
      - visitors: список посетителей (список строк)
      - status: статус заявки (например, "Одобрена")
      - created_by: telegram_id пользователя
    Возвращает id созданной записи.
    """
    ensure_user_exists(created_by)
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO passes (request_number, visit_date, corp, visitors, status, created_by) "
        "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id;",
        (request_number, visit_date, corp, json.dumps(visitors), status, created_by)
    )
    db_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()
    return db_id

def update_pass_request_visitors(db_id: int, visitors: list):
    """
    Обновляет список посетителей для заявки с id = db_id.
    """
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("UPDATE passes SET visitors = %s WHERE id = %s", (json.dumps(visitors), db_id))
    conn.commit()
    cur.close()
    conn.close()

def get_user_requests_from_db(user_id: int):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT request_number, visit_date, corp, visitors, status, created_at "
        "FROM passes WHERE created_by = %s ORDER BY created_at DESC;",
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
            'status': r[4]
        })
    return requests

def get_request_by_number_from_db(request_number: str, user_id: int):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT request_number, visit_date, corp, visitors, status, created_by, created_at "
        "FROM passes WHERE request_number = %s AND created_by = %s;",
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
            'status': row[4]
        }
    return None