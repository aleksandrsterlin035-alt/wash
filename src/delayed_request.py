import datetime
import logging
import random
from threading import Timer

import db_handler
from scud import EUHandler

SEND_TIME = datetime.time(
    hour=random.randint(11, 15),
    minute=random.randint(5, 5),
    second=random.randint(0, 59)
)

TIMER_DELAY = 24 * 60 * 60

eu_handler = EUHandler()


def schedule_request(request_id, visit_date, request_data):
    """
    Если до visit_date осталось <= 7 дней, пытаемся создать заявку.
    Функция schedule_request не отправляет сразу заявку, а запускает отправку в SEND_TIME.
    """
    today = datetime.date.today()
    delta = (visit_date - today).days
    logging.info("Проверка отложенной заявки id=%s: осталось %s дней", request_id, delta)
    if delta <= 7:
        # Рассчитываем, через сколько секунд с текущего момента наступит SEND_TIME
        now = datetime.datetime.now()
        send_datetime = datetime.datetime.combine(now.date(), SEND_TIME)
        if now.time() >= SEND_TIME:
            # Если уже позже SEND_TIME, отправляем заявку следующего дня в SEND_TIME
            send_datetime = datetime.datetime.combine(now.date() + datetime.timedelta(days=1), SEND_TIME)
        delay = (send_datetime - now).total_seconds()
        logging.info("Запланирована отправка заявки id=%s через %s секунд (SEND_TIME=%s)", request_id, delay, SEND_TIME)
        Timer(delay, try_create_request, args=[request_id, visit_date, request_data]).start()
    else:
        # Если до визита еще не осталось <= 7 дней, повторяем проверку через TIMER_DELAY секунд
        Timer(TIMER_DELAY, schedule_request, args=[request_id, visit_date, request_data]).start()


def try_create_request(request_id, visit_date, request_data):
    """
    Попытка создания заявки через API.
    Если заявка создаётся успешно, обновляем запись в БД.
    Если нет, повторяем попытку через TIMER_DELAY секунд.
    """
    logging.info("Попытка создания отложенной заявки id=%s", request_id)
    success, html = eu_handler.create_real_pass_request(visit_date, request_data.get("corps", []))
    if success and html:
        import re
        match = re.search(r"/skud/requests/uuid/([0-9a-f-]+)/ok", html)
        if not match:
            match = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", html)
        if match:
            request_uuid = match.group(1)
            db_handler.mark_request_as_submitted(request_id, request_uuid)
            logging.info("Отложенная заявка id=%s успешно создана (uuid=%s)", request_id, request_uuid)
        else:
            logging.error("Не удалось получить uuid для заявки id=%s. Повторная попытка.", request_id)
            Timer(TIMER_DELAY, try_create_request, args=[request_id, visit_date, request_data]).start()
    else:
        logging.error("Ошибка создания заявки id=%s. Повторная попытка.", request_id)
        Timer(TIMER_DELAY, try_create_request, args=[request_id, visit_date, request_data]).start()


def check_delayed_requests():
    """
    Проверяем все отложенные заявки со статусом "pending" и для каждой, если до визита <= 7 дней,
    вызываем schedule_request.
    """
    logging.info("Проверка отложенных заявок")
    requests = db_handler.get_all_delayed_requests()  # функция возвращает заявки со статусом "pending"
    today = datetime.date.today()
    for req in requests:
        visit_date = req["visit_date"]  # предполагаем, что это объект date
        if (visit_date - today).days <= 7:
            schedule_request(req["id"], visit_date, req["data"])
    Timer(TIMER_DELAY, check_delayed_requests).start()


def start_delayed_requests_scheduler():
    """
    Запускаем проверку отложенных заявок так, чтобы в SEND_TIME заявки отправлялись.
    Рассчитываем задержку до ближайшего SEND_TIME и затем запускаем периодическую проверку.
    """
    now = datetime.datetime.now()
    send_datetime = datetime.datetime.combine(now.date(), SEND_TIME)
    if now.time() >= SEND_TIME:
        send_datetime = datetime.datetime.combine(now.date() + datetime.timedelta(days=1), SEND_TIME)
    delay = (send_datetime - now).total_seconds()
    logging.info("Запуск проверки отложенных заявок через %s секунд (SEND_TIME=%s)", delay, SEND_TIME)
    Timer(delay, check_delayed_requests).start()


if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG)
    start_delayed_requests_scheduler()

    while True:
        pass