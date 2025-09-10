#!/usr/bin/env python3
"""
Сервис для работы с базой данных.
Оптимизированная работа с пулом соединений.
"""

import json
import logging
from contextlib import asynccontextmanager
from datetime import date, datetime
from typing import List, Dict, Any, Optional

import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor

from config import config

logger = logging.getLogger(__name__)


class DatabaseService:
    """Сервис для работы с базой данных с пулом соединений."""
    
    def __init__(self):
        self._connection_pool = None
        self._initialize_pool()
    
    def _initialize_pool(self):
        """Инициализирует пул соединений."""
        try:
            self._connection_pool = psycopg2.pool.ThreadedConnectionPool(
                minconn=1,
                maxconn=config.database.pool_size,
                dsn=config.database.url,
                cursor_factory=RealDictCursor
            )
            logger.info(f"Database pool initialized with {config.database.pool_size} connections")
        except Exception as e:
            logger.error(f"Failed to initialize database pool: {e}")
            raise
    
    @asynccontextmanager
    async def get_connection(self):
        """Контекстный менеджер для получения соединения из пула."""
        conn = None
        try:
            conn = self._connection_pool.getconn()
            yield conn
        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            if conn:
                self._connection_pool.putconn(conn)
    
    def ensure_user_exists(self, telegram_id: int) -> None:
        """Создает пользователя если не существует."""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO users (telegram_id) VALUES (%s) ON CONFLICT (telegram_id) DO NOTHING;",
                    (telegram_id,)
                )
                conn.commit()
    
    def create_pass_request(self, request_number: str, visit_date: str, corp: str, 
                          visitors: str, status: str, purpose: str, created_by: int) -> int:
        """Создает заявку в БД."""
        self.ensure_user_exists(created_by)
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                visit_date_obj = datetime.strptime(visit_date, "%d.%m.%Y").date()
                cur.execute(
                    "INSERT INTO passes (request_number, visit_date, corp, visitors, status, purpose, created_by) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id;",
                    (request_number, visit_date_obj, corp, visitors, status, purpose, created_by)
                )
                db_id = cur.fetchone()["id"]
                conn.commit()
                return db_id
    
    def update_pass_request_visitors(self, db_id: int, visitors: str) -> None:
        """Обновляет список посетителей в заявке."""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE passes SET visitors = %s WHERE id = %s", (visitors, db_id))
                conn.commit()
    
    def get_user_requests(self, user_id: int) -> List[Dict[str, Any]]:
        """Получает заявки пользователя."""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, request_number, visit_date, corp, visitors, status, purpose, created_at "
                    "FROM passes WHERE created_by = %s ORDER BY created_at DESC;",
                    (user_id,)
                )
                rows = cur.fetchall()
                return [
                    {
                        "db_id": row["id"],
                        "number": row["request_number"],
                        "date": row["visit_date"].strftime("%d.%m.%Y"),
                        "corp": row["corp"],
                        "visitors": row["visitors"],
                        "status": row["status"],
                        "purpose": row["purpose"],
                        "created_at": row["created_at"].strftime("%d.%m.%Y %H:%M")
                    }
                    for row in rows
                ]
    
    def delete_pass_request_by_number(self, request_number: str, created_by: int) -> None:
        """Удаляет заявку по номеру."""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM passes WHERE request_number = %s AND created_by = %s;",
                    (request_number, created_by)
                )
                conn.commit()
    
    def save_delayed_request(self, telegram_id: int, request_data: dict) -> int:
        """Сохраняет отложенную заявку."""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                visit_date_str = request_data.get("visit_date")
                visit_date = datetime.strptime(visit_date_str, "%Y-%m-%d").date() if visit_date_str else date.today()
                cur.execute(
                    "INSERT INTO delayed_requests (telegram_id, visit_date, request_data) "
                    "VALUES (%s, %s, %s) RETURNING id;",
                    (telegram_id, visit_date, json.dumps(request_data, ensure_ascii=False))
                )
                request_id = cur.fetchone()["id"]
                conn.commit()
                return request_id
    
    def get_delayed_requests(self) -> List[Dict[str, Any]]:
        """Получает все отложенные заявки."""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, telegram_id, visit_date, request_data, status, created_at "
                    "FROM delayed_requests ORDER BY created_at DESC;"
                )
                rows = cur.fetchall()
                return [
                    {
                        "id": row["id"],
                        "telegram_id": row["telegram_id"],
                        "visit_date": row["visit_date"].strftime("%d.%m.%Y"),
                        "request_data": row["request_data"],
                        "status": row["status"],
                        "created_at": row["created_at"].strftime("%d.%m.%Y %H:%M")
                    }
                    for row in rows
                ]
    
    def get_delayed_request_by_id(self, request_id: int) -> Optional[Dict[str, Any]]:
        """Получает отложенную заявку по ID."""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, telegram_id, visit_date, request_data, status, created_at "
                    "FROM delayed_requests WHERE id = %s;",
                    (request_id,)
                )
                row = cur.fetchone()
                if row:
                    return {
                        "id": row["id"],
                        "telegram_id": row["telegram_id"],
                        "visit_date": row["visit_date"].strftime("%d.%m.%Y"),
                        "request_data": row["request_data"],
                        "status": row["status"],
                        "created_at": row["created_at"].strftime("%d.%m.%Y %H:%M")
                    }
                return None
    
    def update_delayed_request_visitors(self, request_id: int, visitors: List[str]) -> None:
        """Обновляет посетителей в отложенной заявке."""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                visitors_json = json.dumps(visitors, ensure_ascii=False)
                cur.execute(
                    "UPDATE delayed_requests SET request_data = jsonb_set(request_data, '{visitors}', %s) WHERE id = %s;",
                    (visitors_json, request_id)
                )
                conn.commit()
    
    def update_delayed_request_date(self, request_id: int, new_date: str) -> None:
        """Обновляет дату в отложенной заявке."""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                visit_date = datetime.strptime(new_date, "%Y-%m-%d").date()
                cur.execute(
                    "UPDATE delayed_requests SET visit_date = %s, "
                    "request_data = jsonb_set(request_data, '{visit_date}', '\"%s\"') WHERE id = %s;",
                    (visit_date, visit_date.strftime("%Y-%m-%d"), request_id)
                )
                conn.commit()
    
    def update_delayed_request_corps(self, request_id: int, corps: List[str]) -> None:
        """Обновляет корпуса в отложенной заявке."""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                corps_json = json.dumps(corps, ensure_ascii=False)
                cur.execute(
                    "UPDATE delayed_requests SET request_data = jsonb_set(request_data, '{corps}', %s) WHERE id = %s;",
                    (corps_json, request_id)
                )
                conn.commit()
    
    def delete_delayed_request(self, request_id: int) -> None:
        """Удаляет отложенную заявку."""
        with self.get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM delayed_requests WHERE id = %s;", (request_id,))
                conn.commit()
    
    def close_pool(self):
        """Закрывает пул соединений."""
        if self._connection_pool:
            self._connection_pool.closeall()
            logger.info("Database pool closed")


# Глобальный экземпляр сервиса
db_service = DatabaseService()
