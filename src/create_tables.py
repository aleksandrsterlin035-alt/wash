import os
import psycopg2

DATABASE_URL = os.environ.get("DATABASE_URL")

CREATE_USERS_TABLE = """
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    telegram_id BIGINT UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);
"""

CREATE_PASSES_TABLE = """
CREATE TABLE IF NOT EXISTS passes (
    id SERIAL PRIMARY KEY,
    request_number INTEGER UNIQUE NOT NULL,
    visit_date DATE NOT NULL,
    corp TEXT NOT NULL,
    visitors TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Создана',
    purpose TEXT,
    created_by BIGINT NOT NULL REFERENCES users(telegram_id),
    created_at TIMESTAMP DEFAULT NOW()
);
"""

def create_tables():
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cur = conn.cursor()
        cur.execute(CREATE_USERS_TABLE)
        cur.execute(CREATE_PASSES_TABLE)
        conn.commit()
        print("Таблицы успешно созданы или уже существуют.")
        cur.close()
        conn.close()
    except Exception as e:
        print(f"Ошибка при создании таблиц: {e}")

if __name__ == "__main__":
    create_tables()