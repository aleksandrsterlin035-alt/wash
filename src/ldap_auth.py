import logging
import requests

LDAP_INFO_URL = "http://10.10.1.125:4569/info/tg_id"   # единая точка входа LDAP-сервиса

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