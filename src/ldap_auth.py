import logging
import os
import requests

LDAP_SERVICE_HOST = os.environ.get("LDAP_SERVICE_HOST")
LDAP_SERVICE_PORT = os.environ.get("LDAP_SERVICE_PORT")

if not LDAP_SERVICE_HOST or not LDAP_SERVICE_PORT:
    raise ValueError("LDAP_SERVICE_HOST and LDAP_SERVICE_PORT environment variables are required")

# Базовый URL для LDAP сервиса
LDAP_BASE_URL = f"http://{LDAP_SERVICE_HOST}:{LDAP_SERVICE_PORT}"
LDAP_INFO_URL = f"{LDAP_BASE_URL}/info/tg_id"   # Единая точка входа LDAP-сервиса




def fetch_given_name(tg_id: int, *, timeout: float = 3.0) -> str | None:
    """
    Возвращает givenName по Telegram-ID или None при любой ошибке.

    tg_id   – int  (например 825281826)
    timeout – сек., сколько ждать ответ сервера
    """
    try:
        r = requests.get(LDAP_INFO_URL, params={"id": tg_id}, timeout=timeout)
        if r.ok:
            return r.json().get("givenName")
    except Exception as e:
        logging.warning("LDAP lookup failed for %s: %s", tg_id, e)
    
    return None

def is_user_in_group(tg_id: int, group: str = "BotUser", timeout: float = 3.0) -> bool:
    """
    Проверяет, состоит ли пользователь с данным Telegram ID в указанной группе.
    """
    try:
        # Получаем логин пользователя по tg_id
        r = requests.get(LDAP_INFO_URL, params={"id": tg_id}, timeout=timeout)
        if not r.ok:
            return False
        user_login = r.json().get("sAMAccountName")
        if not user_login:
            return False
        # Проверяем группу
        resp = requests.get(f"{LDAP_BASE_URL}/info/user", params={"login": user_login, "group": group}, timeout=timeout)
        if resp.ok:
            data = resp.json()
            # Если ответ содержит информацию о группе, считаем, что пользователь в группе
            return bool(data)
        return False
    except Exception as e:
        logging.warning("LDAP group check failed for %s: %s", tg_id, e)
        return False


def fetch_display_name(tg_id: int, *, timeout: float = 3.0) -> str | None:
    """
    Возвращает displayName по Telegram-ID или None при любой ошибке.
    Используется для админки.

    tg_id   – int  (например 825281826)
    timeout – сек., сколько ждать ответ сервера
    """
    try:
        r = requests.get(LDAP_INFO_URL, params={"id": tg_id}, timeout=timeout)
        if r.ok:
            return r.json().get("displayName")
    except Exception as e:
        logging.warning("LDAP displayName lookup failed for %s: %s", tg_id, e)
    
    return None