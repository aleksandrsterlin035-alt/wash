from datetime import datetime, date
# db_handler.py (обновлённый)
import os
import psycopg2
import json
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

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


def create_pass_request_in_db(request_number: str, visit_date: str, corp: str, visitors: str, status: str,
                              purpose: str, created_by: int) -> int:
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
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("UPDATE passes SET visitors = %s WHERE id = %s", (visitors, db_id))
    conn.commit()
    cur.close()
    conn.close()


def get_user_requests_from_db(user_id: int):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, request_number, visit_date, corp, visitors, status, purpose, created_at "
        "FROM passes WHERE created_by = %s ORDER BY created_at DESC;",
        (user_id,)
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()
    requests = []
    for r in rows:
        requests.append({
            'db_id': r[0],
            'number': r[1],
            'date': r[2].strftime('%d.%m.%Y'),
            'corp': r[3],
            'visitors': r[4],
            'status': r[5],
            'purpose': r[6],
            'created_at': r[7].strftime('%d.%m.%Y %H:%M')
        })
    return requests


def get_request_by_number_from_db(request_number: str, user_id: int):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, request_number, visit_date, corp, visitors, status, purpose, created_at "
        "FROM passes WHERE request_number = %s AND created_by = %s;",
        (request_number, user_id)
    )
    row = cur.fetchone()
    cur.close()
    conn.close()
    if row:
        return {
            'db_id': row[0],
            'number': row[1],
            'date': row[2].strftime('%d.%m.%Y'),
            'corp': row[3],
            'visitors': row[4],
            'status': row[5],
            'purpose': row[6],
            'created_at': row[7].strftime('%d.%m.%Y %H:%M')
        }
    return None


def update_pass_request_after_submission(db_id: int, request_number: str, status: str, request_uuid: str):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "UPDATE passes SET request_number = %s, status = %s, request_uuid = %s WHERE id = %s;",
        (request_number, status, request_uuid, db_id)
    )
    conn.commit()
    cur.close()
    conn.close()


def delete_pass_request_by_number(request_number: str, created_by: int):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM passes WHERE request_number = %s AND created_by = %s;",
        (request_number, created_by)
    )
    conn.commit()
    cur.close()
    conn.close()

#=====================================================================================================================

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
    logger.info(f"Удалена отложенная заявка: id={id}")

def mark_delayed_request_as_processed(id: int):
    """Отмечает отложенную заявку как обработанную"""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("UPDATE delayed_requests SET status = 'processed' WHERE id = %s;", (id,))
    conn.commit()
    cur.close()
    conn.close()
    logger.info(f"Отложенная заявка отмечена как обработанная: id={id}")


# Обновление посетителей в отложенной заявке по id
def update_delayed_request_visitors(request_id: int, visitors: list[str]):
    conn = get_db_connection()
    cur = conn.cursor()
    # Сохраняем список как JSON-строку
    visitors_json = json.dumps(visitors, ensure_ascii=False)
    cur.execute(
        "UPDATE delayed_requests SET request_data = jsonb_set(request_data, '{visitors}', %s) WHERE id = %s;",
        (visitors_json, request_id)
    )
    conn.commit()
    cur.close()
    conn.close()
    logger.info(f"Обновлены посетители отложенной заявки: request_id={request_id}, visitors={visitors}")


# Сохраняет отложенную заявку в таблицу delayed_requests
def save_delayed_request(telegram_id: int, request_data: dict) -> int:
    """
    Сохраняет отложенную заявку в таблицу delayed_requests.
    Возвращает ID созданной записи.
    Отложенная заявка – данные сохраняются в БД для последующего создания.
    При этом на сайте заявка ещё не создаётся, и uuid не получаем.
    delayed_request_id = db_handler.save_delayed_request(user_id, {
        "visit_date": visit_date_str,
        "corps": selected_uuids,
        "visitors": data.get("visitors", []),
        "other_data": {}
    })
    """
    conn = get_db_connection()
    cur = conn.cursor()
    visit_date_str = request_data.get("visit_date")
    visit_date = datetime.strptime(visit_date_str, "%Y-%m-%d").date() if visit_date_str else date.today()
    cur.execute(
        """
        INSERT INTO delayed_requests (telegram_id, visit_date, request_data)
        VALUES (%s, %s, %s)
        RETURNING id;
        """,
        (telegram_id, visit_date, json.dumps(request_data, ensure_ascii=False))
    )
    request_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()
    logger.info(
        f"Сохранена отложенная заявка: telegram_id={telegram_id}, visit_date={visit_date}, request_id={request_id}")
    return request_id


# Получение всех отложенных заявок (в упрощённом формате для фоновой проверки)
def get_all_delayed_requests():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, telegram_id, visit_date, request_data FROM delayed_requests WHERE status = 'pending';")
    rows = cur.fetchall()
    cur.close()
    conn.close()

    delayed_requests = []
    for row in rows:
        request_id, telegram_id, visit_date, request_data = row
        delayed_requests.append({
            "id": request_id,
            "user_id": telegram_id,
            "visit_date": visit_date.strftime("%Y-%m-%d"),
            "corps": request_data.get("corps", []),
            "corps_names": request_data.get("corps_names", []),
            "visitors": request_data.get("visitors", [])
        })
    logger.info(f"Получено {len(delayed_requests)} отложенных заявок со статусом 'pending'")
    return delayed_requests


# Получение всех записей из таблицы delayed_requests
def get_delayed_requests_from_db():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, telegram_id, visit_date, request_data, status, created_at FROM delayed_requests WHERE status = 'pending' ORDER BY created_at DESC;"
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()
    delayed_requests = []
    for r in rows:
        delayed_requests.append({
            'id': r[0],
            'telegram_id': r[1],
            'visit_date': r[2].strftime('%Y-%m-%d'),  # Используем стандартный формат
            'request_data': r[3],
            'status': r[4],
            'created_at': r[5].strftime('%d.%m.%Y %H:%M')
        })
    return delayed_requests


# Получение отложенной заявки по telegram_id
def get_delayed_requests_from_db_by_id(telegram_id: int):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, telegram_id, visit_date, request_data, status, created_at FROM delayed_requests WHERE telegram_id = %s ORDER BY created_at DESC LIMIT 1;",
        (telegram_id,)
    )
    row = cur.fetchone()
    cur.close()
    conn.close()
    if row:
        return {
            'id': row[0],
            'telegram_id': row[1],
            'visit_date': row[2].strftime('%d.%m.%Y'),
            'request_data': row[3],
            'status': row[4],
            'created_at': row[5].strftime('%d.%m.%Y %H:%M')
        }
    return None

def get_delayed_request_by_db_id(request_id: int):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, telegram_id, visit_date, request_data, status, created_at FROM delayed_requests WHERE id = %s;",
        (request_id,)
    )
    row = cur.fetchone()
    cur.close()
    conn.close()
    if row:
        return {
            'id': row[0],
            'telegram_id': row[1],
            'visit_date': row[2].strftime('%d.%m.%Y'),
            'request_data': row[3],
            'status': row[4],
            'created_at': row[5].strftime('%d.%m.%Y %H:%M')
        }
    return None


# Обновление даты посещения в отложенной заявке
def update_delayed_request_date(request_id: int, new_date: str):
    conn = get_db_connection()
    cur = conn.cursor()
    visit_date = datetime.strptime(new_date, "%Y-%m-%d").date()
    cur.execute(
        "UPDATE delayed_requests SET visit_date = %s, request_data = jsonb_set(request_data, '{visit_date}', '\"%s\"') WHERE id = %s;" %
        (visit_date.strftime('%Y-%m-%d'), visit_date.strftime('%Y-%m-%d'), request_id)
    )
    conn.commit()
    cur.close()
    conn.close()
    logger.info(f"Обновлена дата в отложенной заявке: request_id={request_id}, new_date={visit_date}")

# Обновление корпусов в отложенной заявке
def update_delayed_request_corps(request_id: int, corps: list[str]):
    conn = get_db_connection()
    cur = conn.cursor()
    corps_json = json.dumps(corps, ensure_ascii=False)
    cur.execute(
        "UPDATE delayed_requests SET request_data = jsonb_set(request_data, '{corps}', %s) WHERE id = %s;",
        (corps_json, request_id)
    )
    conn.commit()
    cur.close()
    conn.close()
    logger.info(f"Обновлены корпуса в отложенной заявке: request_id={request_id}, corps={corps}")


def get_all_requests_with_creators():
    """Получает все заявки с информацией о создателях для админки"""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT p.id, p.request_number, p.visit_date, p.corp, p.visitors, p.status, p.purpose, "
        "p.created_at, p.created_by, u.telegram_id "
        "FROM passes p "
        "LEFT JOIN users u ON p.created_by = u.telegram_id "
        "ORDER BY p.created_at DESC;"
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()
    
    requests = []
    for r in rows:
        requests.append({
            'db_id': r[0],
            'number': r[1],
            'date': r[2].strftime('%d.%m.%Y') if r[2] else 'не указана',
            'corp': r[3],
            'visitors': r[4],
            'status': r[5],
            'purpose': r[6],
            'created_at': r[7].strftime('%d.%m.%Y %H:%M') if r[7] else 'не указано',
            'created_by': r[8],
            'telegram_id': r[9]
        })
    return requests