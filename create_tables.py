import psycopg2
from psycopg2 import sql

# Данные для подключения к базе данных
DATABASE_URL = "postgresql://botuser:botpassword@localhost:5432/botdb"

# SQL-запросы для создания таблиц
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
    visitors JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'Создана',
    created_by BIGINT NOT NULL REFERENCES users(telegram_id),
    created_at TIMESTAMP DEFAULT NOW()
);
"""

def create_tables():
    try:
        # Подключаемся к базе данных
        conn = psycopg2.connect(DATABASE_URL)
        cur = conn.cursor()

        # Создаём таблицы
        cur.execute(CREATE_USERS_TABLE)
        cur.execute(CREATE_PASSES_TABLE)

        # Применяем изменения
        conn.commit()
        print("Таблицы успешно созданы или уже существуют.")

        cur.close()
        conn.close()
    except Exception as e:
        print(f"Ошибка при создании таблиц: {e}")

if __name__ == "__main__":
    create_tables()