#!/usr/bin/env python3
"""
Сервис для управления пользовательскими сессиями.
Оптимизированное хранение и очистка данных пользователей.
"""

import asyncio
import logging
import time
from typing import Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from config import config

logger = logging.getLogger(__name__)


@dataclass
class UserSession:
    """Данные пользовательской сессии."""
    user_id: int
    created_at: datetime = field(default_factory=datetime.now)
    last_activity: datetime = field(default_factory=datetime.now)
    data: Dict[str, Any] = field(default_factory=dict)
    
    def is_expired(self, timeout_seconds: int) -> bool:
        """Проверяет, истекла ли сессия."""
        return (datetime.now() - self.last_activity).total_seconds() > timeout_seconds
    
    def update_activity(self):
        """Обновляет время последней активности."""
        self.last_activity = datetime.now()
    
    def get(self, key: str, default: Any = None) -> Any:
        """Получает значение по ключу."""
        self.update_activity()
        return self.data.get(key, default)
    
    def set(self, key: str, value: Any):
        """Устанавливает значение по ключу."""
        self.update_activity()
        self.data[key] = value
    
    def pop(self, key: str, default: Any = None) -> Any:
        """Удаляет и возвращает значение по ключу."""
        self.update_activity()
        return self.data.pop(key, default)
    
    def clear(self):
        """Очищает все данные сессии."""
        self.data.clear()
        self.update_activity()


class SessionService:
    """Сервис для управления пользовательскими сессиями."""
    
    def __init__(self):
        self._sessions: Dict[int, UserSession] = {}
        self._cleanup_task: Optional[asyncio.Task] = None
        self._start_cleanup_task()
    
    def _start_cleanup_task(self):
        """Запускает задачу очистки устаревших сессий."""
        if not self._cleanup_task or self._cleanup_task.done():
            self._cleanup_task = asyncio.create_task(self._cleanup_expired_sessions())
    
    async def _cleanup_expired_sessions(self):
        """Периодически очищает устаревшие сессии."""
        while True:
            try:
                await asyncio.sleep(300)  # Проверяем каждые 5 минут
                current_time = datetime.now()
                expired_users = []
                
                for user_id, session in self._sessions.items():
                    if session.is_expired(config.bot.session_timeout):
                        expired_users.append(user_id)
                
                for user_id in expired_users:
                    del self._sessions[user_id]
                    logger.info(f"Session expired for user {user_id}")
                
                if expired_users:
                    logger.info(f"Cleaned up {len(expired_users)} expired sessions")
                    
            except Exception as e:
                logger.error(f"Error in session cleanup: {e}")
    
    def get_session(self, user_id: int) -> UserSession:
        """Получает или создает сессию пользователя."""
        if user_id not in self._sessions:
            self._sessions[user_id] = UserSession(user_id=user_id)
            logger.debug(f"Created new session for user {user_id}")
        return self._sessions[user_id]
    
    def get_user_data(self, user_id: int) -> Dict[str, Any]:
        """Получает данные пользователя."""
        return self.get_session(user_id).data
    
    def set_user_data(self, user_id: int, key: str, value: Any):
        """Устанавливает данные пользователя."""
        self.get_session(user_id).set(key, value)
    
    def get_user_value(self, user_id: int, key: str, default: Any = None) -> Any:
        """Получает значение из данных пользователя."""
        return self.get_session(user_id).get(key, default)
    
    def clear_user_session(self, user_id: int):
        """Очищает сессию пользователя."""
        if user_id in self._sessions:
            del self._sessions[user_id]
            logger.info(f"Cleared session for user {user_id}")
    
    def clear_user_data(self, user_id: int):
        """Очищает данные пользователя, но оставляет сессию."""
        if user_id in self._sessions:
            self._sessions[user_id].clear()
            logger.info(f"Cleared data for user {user_id}")
    
    def get_active_sessions_count(self) -> int:
        """Возвращает количество активных сессий."""
        return len(self._sessions)
    
    def get_memory_usage(self) -> Dict[str, Any]:
        """Возвращает информацию об использовании памяти."""
        total_data_size = sum(len(session.data) for session in self._sessions.values())
        return {
            "active_sessions": len(self._sessions),
            "total_data_entries": total_data_size,
            "oldest_session": min(
                (session.created_at for session in self._sessions.values()),
                default=None
            ),
            "newest_session": max(
                (session.created_at for session in self._sessions.values()),
                default=None
            )
        }
    
    def cleanup_all_sessions(self):
        """Очищает все сессии (для тестирования или аварийной ситуации)."""
        count = len(self._sessions)
        self._sessions.clear()
        logger.warning(f"Cleaned up all {count} sessions")
    
    def stop_cleanup_task(self):
        """Останавливает задачу очистки."""
        if self._cleanup_task and not self._cleanup_task.done():
            self._cleanup_task.cancel()


# Глобальный экземпляр сервиса
session_service = SessionService()
