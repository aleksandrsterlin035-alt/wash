#!/usr/bin/env python3
"""
Улучшенная система логирования.
Структурированное логирование с контекстом и метриками.
"""

import logging
import logging.handlers
import os
import sys
from datetime import datetime
from typing import Any, Dict, Optional
from pathlib import Path

from config import config


class ContextFilter(logging.Filter):
    """Фильтр для добавления контекста в логи."""
    
    def filter(self, record):
        # Добавляем временную метку
        record.timestamp = datetime.now().isoformat()
        
        # Добавляем информацию о процессе
        record.process_name = "PassesBot"
        
        return True


class StructuredFormatter(logging.Formatter):
    """Структурированный форматтер для логов."""
    
    def format(self, record):
        # Базовые поля
        log_data = {
            "timestamp": getattr(record, 'timestamp', datetime.now().isoformat()),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        
        # Добавляем исключение если есть
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        
        # Добавляем дополнительные поля
        if hasattr(record, 'user_id'):
            log_data["user_id"] = record.user_id
        
        if hasattr(record, 'request_id'):
            log_data["request_id"] = record.request_id
        
        if hasattr(record, 'duration'):
            log_data["duration_ms"] = record.duration
        
        if hasattr(record, 'metrics'):
            log_data["metrics"] = record.metrics
        
        # Форматируем как JSON для структурированного логирования
        if config.debug:
            return f"{log_data['timestamp']} [{log_data['level']}] {log_data['logger']}: {log_data['message']}"
        else:
            import json
            return json.dumps(log_data, ensure_ascii=False)


def setup_logging():
    """Настраивает систему логирования."""
    
    # Создаем директорию для логов
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    # Настраиваем уровень логирования
    log_level = getattr(logging, config.log_level.upper(), logging.INFO)
    
    # Создаем корневой логгер
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    
    # Очищаем существующие обработчики
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Консольный обработчик
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_formatter = StructuredFormatter()
    console_handler.setFormatter(console_formatter)
    console_handler.addFilter(ContextFilter())
    root_logger.addHandler(console_handler)
    
    # Файловый обработчик с ротацией
    file_handler = logging.handlers.RotatingFileHandler(
        log_dir / "bot.log",
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=5
    )
    file_handler.setLevel(log_level)
    file_formatter = StructuredFormatter()
    file_handler.setFormatter(file_formatter)
    file_handler.addFilter(ContextFilter())
    root_logger.addHandler(file_handler)
    
    # Отдельный файл для ошибок
    error_handler = logging.handlers.RotatingFileHandler(
        log_dir / "errors.log",
        maxBytes=5 * 1024 * 1024,  # 5MB
        backupCount=3
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(file_formatter)
    error_handler.addFilter(ContextFilter())
    root_logger.addHandler(error_handler)
    
    # Настраиваем логирование для внешних библиотек
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("requests").setLevel(logging.WARNING)
    logging.getLogger("telegram").setLevel(logging.WARNING)
    
    return root_logger


class LoggerMixin:
    """Миксин для добавления логирования в классы."""
    
    @property
    def logger(self):
        """Возвращает логгер для класса."""
        return logging.getLogger(self.__class__.__name__)
    
    def log_user_action(self, user_id: int, action: str, **kwargs):
        """Логирует действие пользователя."""
        extra = {
            'user_id': user_id,
            'action': action,
            **kwargs
        }
        self.logger.info(f"User action: {action}", extra=extra)
    
    def log_request_processing(self, request_id: str, user_id: int, operation: str, duration: float = None):
        """Логирует обработку запроса."""
        extra = {
            'request_id': request_id,
            'user_id': user_id,
            'operation': operation,
        }
        if duration is not None:
            extra['duration'] = duration
        
        self.logger.info(f"Request processing: {operation}", extra=extra)
    
    def log_error(self, error: Exception, context: Dict[str, Any] = None):
        """Логирует ошибку с контекстом."""
        extra = context or {}
        self.logger.error(f"Error: {str(error)}", extra=extra, exc_info=True)
    
    def log_metrics(self, metrics: Dict[str, Any]):
        """Логирует метрики."""
        extra = {'metrics': metrics}
        self.logger.info("Metrics", extra=extra)


def log_function_call(func):
    """Декоратор для логирования вызовов функций."""
    def wrapper(*args, **kwargs):
        logger = logging.getLogger(func.__module__)
        logger.debug(f"Calling {func.__name__} with args={args}, kwargs={kwargs}")
        
        start_time = datetime.now()
        try:
            result = func(*args, **kwargs)
            duration = (datetime.now() - start_time).total_seconds() * 1000
            
            logger.debug(f"Function {func.__name__} completed in {duration:.2f}ms")
            return result
        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds() * 1000
            logger.error(f"Function {func.__name__} failed after {duration:.2f}ms: {e}")
            raise
    
    return wrapper


def log_async_function_call(func):
    """Декоратор для логирования вызовов асинхронных функций."""
    async def wrapper(*args, **kwargs):
        logger = logging.getLogger(func.__module__)
        logger.debug(f"Calling async {func.__name__} with args={args}, kwargs={kwargs}")
        
        start_time = datetime.now()
        try:
            result = await func(*args, **kwargs)
            duration = (datetime.now() - start_time).total_seconds() * 1000
            
            logger.debug(f"Async function {func.__name__} completed in {duration:.2f}ms")
            return result
        except Exception as e:
            duration = (datetime.now() - start_time).total_seconds() * 1000
            logger.error(f"Async function {func.__name__} failed after {duration:.2f}ms: {e}")
            raise
    
    return wrapper


# Глобальный логгер
logger = setup_logging()
