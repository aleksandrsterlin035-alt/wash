#!/usr/bin/env python3
"""
Конфигурация приложения.
Централизованное управление настройками.
"""

import os
from dataclasses import dataclass
from typing import Dict, Any


@dataclass
class DatabaseConfig:
    """Конфигурация базы данных."""
    url: str
    pool_size: int = 10
    max_overflow: int = 20
    pool_timeout: int = 30
    pool_recycle: int = 3600


@dataclass
class BotConfig:
    """Конфигурация бота."""
    token: str
    admin_ids: list[int]
    max_requests_per_user: int = 10
    session_timeout: int = 3600  # 1 час


@dataclass
class EUConfig:
    """Конфигурация EU системы."""
    username: str
    password: str
    base_url: str = "https://eu.bmstu.ru"
    timeout: int = 30
    max_retries: int = 3


@dataclass
class LDAPConfig:
    """Конфигурация LDAP."""
    info_url: str
    timeout: float = 3.0
    group_name: str = "BotUser"


@dataclass
class AppConfig:
    """Основная конфигурация приложения."""
    database: DatabaseConfig
    bot: BotConfig
    eu: EUConfig
    ldap: LDAPConfig
    debug: bool = False
    log_level: str = "INFO"


def load_config() -> AppConfig:
    """Загружает конфигурацию из переменных окружения."""
    
    # Проверяем обязательные переменные окружения
    required_vars = [
        "BOT_TOKEN",
        "DATABASE_URL", 
        "EU_USERNAME",
        "EU_PASSWORD",
        "LDAP_SERVICE_HOST",
        "LDAP_SERVICE_PORT"
    ]
    
    missing_vars = [var for var in required_vars if not os.environ.get(var)]
    if missing_vars:
        raise ValueError(f"Missing required environment variables: {', '.join(missing_vars)}")
    
    return AppConfig(
        database=DatabaseConfig(
            url=os.environ.get("DATABASE_URL"),
            pool_size=int(os.environ.get("DB_POOL_SIZE", "10")),
            max_overflow=int(os.environ.get("DB_MAX_OVERFLOW", "20")),
        ),
        bot=BotConfig(
            token=os.environ.get("BOT_TOKEN"),
            admin_ids=[int(x) for x in os.environ.get("ADMIN_IDS", "").split(",") if x],
            max_requests_per_user=int(os.environ.get("MAX_REQUESTS_PER_USER", "10")),
        ),
        eu=EUConfig(
            username=os.environ.get("EU_USERNAME"),
            password=os.environ.get("EU_PASSWORD"),
            timeout=int(os.environ.get("EU_TIMEOUT", "30")),
        ),
        ldap=LDAPConfig(
            info_url=os.environ.get("LDAP_INFO_URL"),
            timeout=float(os.environ.get("LDAP_TIMEOUT", "3.0")),
        ),
        debug=os.environ.get("DEBUG", "false").lower() == "true",
        log_level=os.environ.get("LOG_LEVEL", "INFO"),
    )


# Глобальная конфигурация
config = load_config()
