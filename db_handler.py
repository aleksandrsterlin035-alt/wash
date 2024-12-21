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

def create_pass_request_in_db(visit_date: str, corp: str, visitors: list, created_by: int) -> int:
    ensure_user_exists(created_by)
    conn = get_db_connection()
    cur = conn.cursor()
    import random
    request_number = random.randint(1000, 9999)
    cur.execute(
        "INSERT INTO passes (request_number, visit_date, corp, visitors, status, created_by) "
        "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id;",
        (request_number, visit_date, corp, json.dumps(visitors), 'Создана', created_by)
    )
    cur.fetchone()
    conn.commit()
    cur.close()
    conn.close()
    return request_number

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

def get_request_by_number_from_db(request_number: int, user_id: int):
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