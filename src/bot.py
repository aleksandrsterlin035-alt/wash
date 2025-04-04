"""
Bot.py.
Telegram-бот для работы с системой заявок.

Функционал:
- Создание заявки (выбор даты, корпусов)
- Добавление/удаление посетителей (с отображением полного ФИО, полученного из автокомплита)
- Отправка заявки на согласование
- Удаление заявки до отправки
- Просмотр данных заявки

Для работы с базой данных используются функции из модуля db_handler.
"""

import json
import logging
import os
import re
from datetime import date, datetime, timedelta

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

import db_handler
from scud import EUHandler

# Получение токена бота
BOT_TOKEN = os.environ.get("BOT_TOKEN", "8046096739:AAGa_KdDAIGLm_vWkJMqKKCtUBrW1EeDv-Y")

# Словарь для хранения данных сессии пользователей
user_data = {}

logging.basicConfig(level=logging.DEBUG)

# Список разрешенных пользователей (Telegram ID)
ALLOWED_USER_IDS = {825281826, 695728483, 403054226}

# Инициализация обработчика заявок
eu_handler = EUHandler()

# Словари для работы с корпусами.
# Отображение коротких кодов в полное название
corp_code_to_full = {
    "CH": "Конгресс-холл (корпус Д/B4)",
    "GUK": "ГУК (МГТУ)",
    "KP": "Квантум парк (корпус B2) (МГТУ)",
    "ULK": "УЛК (МГТУ)",
    "CM": "Цифровой мир (корпус Г/B7) (МГТУ)",
    "RC": "Роботоцентр (МГТУ)",
    "NT": "НОМТЦ (МГТУ)",
    "BM": "Биомед (МГТУ)",
    "SE": "СМ+Э (МГТУ)",
    "ZD": "Зеленый дом (корпус А/B5) (МГТУ)",
    "HL": "Химлаб (МГТУ)",
    "CMD": "Цифровое моделирование (корпус Б/B6) (МГТУ)",
    "MTKP": "МТКП (МГТУ)",
    "DR": "ДОМ РФ (МГТУ)",
    "FIC": "Федеральный испытательный центр (корпус В/B8) (МГТУ)",
    "SK": "СК (МГТУ)"
}
# Преобразование полного названия корпуса в UUID (для запроса)
corp_full_to_uuid = {
    "Конгресс-холл (корпус Д/B4)": "17207053-2a66-4417-a287-76f4767e67f5",
    "ГУК (МГТУ)": "226af5b4-e38a-441c-8c09-81b2ecf190d8",
    "Квантум парк (корпус B2) (МГТУ)": "40fff865-cf63-45e5-95c0-cc43fcd18f59",
    "УЛК (МГТУ)": "47b3a853-6f06-43f3-ac85-6086fc936d9d",
    "Цифровой мир (корпус Г/B7) (МГТУ)": "5e3371e9-e4c4-4c1d-b780-cac88420f75e",
    "Роботоцентр (МГТУ)": "671f1d62-008d-4ea3-89df-174fe6931c93",
    "НОМТЦ (МГТУ)": "6b18f348-2e36-4f37-bc72-b009e18715bc",
    "Биомед (МГТУ)": "7a739b5a-9bae-45b3-a23a-10c45c9d76f5",
    "СМ+Э (МГТУ)": "82ba26d8-d9d5-47f1-bafe-3586227b7fa0",
    "Зеленый дом (корпус А/B5) (МГТУ)": "a012d37e-e919-41d2-8d06-476a6ef8e470",
    "Химлаб (МГТУ)": "ac7b0482-1abb-4ab0-b09c-69b02a875348",
    "Цифровое моделирование (корпус Б/B6) (МГТУ)": "bd53d3b2-a9dc-4b21-95eb-07768db39b44",
    "МТКП (МГТУ)": "d905f4b6-9386-4858-8dd3-e6d9c480b45e",
    "ДОМ РФ (МГТУ)": "da8e8c21-bf52-4090-8e00-13ad3690fa0d",
    "Федеральный испытательный центр (корпус В/B8) (МГТУ)": "e2c41995-23d2-4db2-adda-08415b398688",
    "СК (МГТУ)": "eddf3256-f65c-4242-9110-93e2d4e8fd00"
}


def has_access(user_id: int) -> bool:
    """
    Проверяет, имеет ли пользователь доступ к боту.

    :param user_id: Telegram ID пользователя.
    :return: True, если пользователь разрешен, иначе False.
    """
    return user_id in ALLOWED_USER_IDS


async def show_main_menu(query):
    """
    Отображает главное меню бота.
    """
    keyboard = [
        [InlineKeyboardButton("Создать заявку", callback_data="start_request")],
        [InlineKeyboardButton("Найти заявку по номеру", callback_data="find_request_by_number")],
        [InlineKeyboardButton("Мои заявки", callback_data="my_requests")]
    ]
    await query.edit_message_text("Главное меню. Выберите действие:",
                                  reply_markup=InlineKeyboardMarkup(keyboard))


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Обработчик команды /start: инициализация сессии и вывод главного меню.
    """
    user_id = update.effective_user.id
    if not has_access(user_id):
        await update.message.reply_text(f"Нет прав. Ваш ID: {user_id}")
        return
    user_data.pop(user_id, None)
    keyboard = [
        [InlineKeyboardButton("Создать заявку", callback_data="start_request")],
        [InlineKeyboardButton("Найти заявку по номеру", callback_data="find_request_by_number")],
        [InlineKeyboardButton("Мои заявки", callback_data="my_requests")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    if update.message:
        await update.message.reply_text("Привет! Выберите действие:", reply_markup=reply_markup)
    else:
        query = update.callback_query
        await query.edit_message_text("Привет! Выберите действие:", reply_markup=reply_markup)


async def start_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Запускает процесс создания заявки. Пользователь выбирает дату посещения.
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user_data[user_id] = {"visitor_mapping": {}}
    today = date.today()
    # Формирование дат в формате YYYY-MM-DD для callback_data
    dates = [
        (today + timedelta(days=i)).strftime("%Y-%m-%d")
        for i in range(7) if (today + timedelta(days=i)).weekday() != 6
    ]
    # На кнопках выводим дату в формате DD-MM-YYYY
    buttons = [
        [InlineKeyboardButton(datetime.strptime(d, "%Y-%m-%d").strftime("%d-%m-%Y"),
                              callback_data=f"pick_date:{d}")]
        for d in dates
    ]
    buttons.append([InlineKeyboardButton("Назад", callback_data="go_back")])
    await query.edit_message_text("Выберите дату посещения:", reply_markup=InlineKeyboardMarkup(buttons))


async def pick_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обрабатывает выбор даты.
    Сохраняет выбранную дату посещения и переходит к выбору корпусов.
    Проверяет корректность callback_data.
    """
    query = update.callback_query
    await query.answer()
    parts = query.data.split(":", 1)
    if len(parts) < 2 or not parts[1]:
        await query.edit_message_text("Неверные данные даты.")
        return
    date_str = parts[1]
    user_id = query.from_user.id
    user_data[user_id]["visit_date"] = date_str
    user_data[user_id]["corps"] = []  # список выбранных кодов корпусов
    # Сброс клавиатуры перед установкой новой
    await query.edit_message_reply_markup(reply_markup=None)
    await show_corps_menu(query, user_id)


async def show_corps_menu(query, user_id):
    """
    Отображает меню выбора корпусов.
    Кнопки создаются с использованием коротких кодов, чтобы callback_data удовлетворяла требованиям Telegram.
    """
    buttons = []
    for code, full_name in corp_code_to_full.items():
        label = f"✓ {full_name}" if code in user_data[user_id]["corps"] else full_name
        buttons.append([InlineKeyboardButton(label, callback_data=f"toggle_corp:{code}")])
    buttons.append([InlineKeyboardButton("Готово", callback_data="finish_corps")])
    buttons.append([InlineKeyboardButton("Назад", callback_data="go_back")])
    selected = [corp_code_to_full[code] for code in user_data[user_id]["corps"]]
    text = "Выберите корпуса (можно несколько). Сейчас выбрано: " + (", ".join(selected) if selected else "—")
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(buttons))


async def toggle_corp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обрабатывает переключение выбора корпуса.
    Добавляет или удаляет короткий код корпуса в списке выбранных.
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    code = query.data.split(":", 1)[1]
    if "corps" not in user_data[user_id]:
        user_data[user_id]["corps"] = []
    if code in user_data[user_id]["corps"]:
        user_data[user_id]["corps"].remove(code)
    else:
        user_data[user_id]["corps"].append(code)
    await show_corps_menu(query, user_id)


async def finish_corps(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Завершает выбор корпусов.
    Преобразует выбранные короткие коды в полные названия, затем в UUID,
    отправляет запрос на создание заявки и сохраняет данные в БД.
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = user_data[user_id]
    visit_date_str = data.get("visit_date")
    if not visit_date_str:
        await query.edit_message_text("Дата не указана.")
        return
    try:
        admit_start = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
    except Exception:
        await query.edit_message_text("Неверный формат даты.")
        return

    # Преобразуем выбранные коды в полные названия
    selected_full = [corp_code_to_full[code] for code in data.get("corps", []) if code in corp_code_to_full]
    # Преобразуем полные названия в UUID для формирования запроса
    selected_uuids = [corp_full_to_uuid[full] for full in selected_full if full in corp_full_to_uuid]

    success, html_answer = eu_handler.create_real_pass_request(admit_start, selected_uuids)
    if not success or not html_answer:
        await query.edit_message_text("Ошибка при создании заявки!")
        return

    match = re.search(r"/skud/requests/uuid/([0-9a-f-]+)/ok", html_answer)
    if not match:
        match = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", html_answer)
    if not match:
        await query.edit_message_text("Не удалось найти uuid заявки в ответе.\nHTML:\n" + html_answer)
        return
    request_uuid = match.group(1)
    data["request_uuid"] = request_uuid
    eu_handler.open_request_page(request_uuid)
    details = eu_handler.parse_request_details(html_answer)
    if "number" not in details or "status" not in details or "visit_date" not in details:
        await query.edit_message_text("Не удалось извлечь номер, статус или дату заявки.")
        return

    try:
        db_id = db_handler.create_pass_request_in_db(
            details["number"],
            details["visit_date"],
            ", ".join(selected_full),
            details.get("visitors", []),
            details["status"],
            user_id
        )
    except Exception as e:
        logging.error("Ошибка сохранения заявки в БД: %s", e)
        await query.edit_message_text("Ошибка сохранения заявки в базе данных.")
        return

    data["db_request_id"] = db_id
    data["visitors"] = details.get("visitors", [])
    keyboard = [
        [InlineKeyboardButton("Добавить посетителя", callback_data="add_visitor_autocomplete")],
        [InlineKeyboardButton("К данным по заявке", callback_data="show_request_details")]
    ]
    await query.edit_message_text("Заявка создана. Выберите дальнейшее действие:",
                                  reply_markup=InlineKeyboardMarkup(keyboard))


# Остальные обработчики остаются без изменений

async def add_visitor_autocomplete(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Запускает процесс добавления посетителя с автокомплитом."""
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user_data[user_id]["state"] = "wait_partial_name"
    await query.edit_message_text(
        "Введите часть фамилии (например: Бурк). Если посетитель не найден, введите ФИО нового посетителя (Фамилия Имя Отчество).",
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton("Назад к созданию заявки", callback_data="show_request_details")]]
        )
    )


async def handle_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатывает ввод текста для поиска или создания посетителя."""
    user_id = update.effective_chat.id
    text = update.message.text.strip()
    if user_id not in user_data:
        await update.message.reply_text("Сессия потеряна. Используйте /start")
        return
    state = user_data[user_id].get("state")
    if state == "wait_partial_name":
        request_uuid = user_data[user_id].get("request_uuid")
        if not request_uuid:
            await update.message.reply_text("Не найден uuid заявки.")
            return
        suggestions = eu_handler.search_visitors_by_api(text)
        logging.debug(f"Подсказки: {suggestions}")
        if not suggestions:
            user_data[user_id]["state"] = "create_new_visitor"
            await update.message.reply_text(
                "Посетитель не найден. Введите ФИО нового посетителя (Фамилия Имя Отчество):",
                reply_markup=InlineKeyboardMarkup(
                    [[InlineKeyboardButton("Назад к созданию заявки", callback_data="show_request_details")]]
                )
            )
            return
        visitor_id = suggestions[0].get("person_id")
        visitor_label = suggestions[0].get("label", "Неизвестный")
        if not visitor_id:
            await update.message.reply_text("У первой подсказки нет поля 'person_id'.")
            return
        ok = eu_handler.add_visitor_by_id(request_uuid, visitor_id)
        if ok:
            user_data[user_id].setdefault("visitor_mapping", {})[visitor_label] = visitor_id
            visitor_list = list(user_data[user_id].get("visitor_mapping", {}).keys())
            user_data[user_id]["visitors"] = visitor_list
            db_id = user_data[user_id].get("db_request_id")
            if db_id:
                db_handler.update_pass_request_visitors(db_id, visitor_list)
            keyboard = [
                [InlineKeyboardButton("Добавить ещё", callback_data="add_visitor_autocomplete")],
                [InlineKeyboardButton("К данным по заявке", callback_data="show_request_details")],
                [InlineKeyboardButton("Отправить на согласование", callback_data="submit_request")]
            ]
            await update.message.reply_text(
                f"Посетитель {visitor_label} добавлен! Хотите добавить ещё?",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
        else:
            await update.message.reply_text("Ошибка добавления посетителя!")
    elif state == "create_new_visitor":
        parts = text.split()
        if len(parts) < 2:
            await update.message.reply_text(
                "Введите ФИО в формате: Фамилия Имя [Отчество]",
                reply_markup=InlineKeyboardMarkup(
                    [[InlineKeyboardButton("Назад к созданию заявки", callback_data="show_request_details")]]
                )
            )
            return
        lastname = parts[0]
        firstname = parts[1]
        middlename = parts[2] if len(parts) >= 3 else ""
        ok = eu_handler.create_visitor(lastname, firstname, middlename)
        if ok:
            suggestions = eu_handler.search_visitors_by_api(lastname)
            if suggestions:
                visitor_id = suggestions[0].get("person_id")
                visitor_label = suggestions[0].get("label", f"{lastname} {firstname}")
                request_uuid = user_data[user_id].get("request_uuid")
                if not request_uuid:
                    await update.message.reply_text("Не найден uuid заявки.")
                    return
                add_ok = eu_handler.add_visitor_by_id(request_uuid, visitor_id)
                if add_ok:
                    user_data[user_id].setdefault("visitor_mapping", {})[visitor_label] = visitor_id
                    visitor_list = list(user_data[user_id].get("visitor_mapping", {}).keys())
                    user_data[user_id]["visitors"] = visitor_list
                    db_id = user_data[user_id].get("db_request_id")
                    if db_id:
                        db_handler.update_pass_request_visitors(db_id, visitor_list)
                    keyboard = [
                        [InlineKeyboardButton("Добавить ещё", callback_data="add_visitor_autocomplete")],
                        [InlineKeyboardButton("К данным по заявке", callback_data="show_request_details")],
                        [InlineKeyboardButton("Отправить на согласование", callback_data="submit_request")]
                    ]
                    await update.message.reply_text(
                        f"Новый посетитель {visitor_label} создан и добавлен!",
                        reply_markup=InlineKeyboardMarkup(keyboard)
                    )
                else:
                    await update.message.reply_text("Ошибка добавления нового посетителя в заявку!")
            else:
                await update.message.reply_text("Не удалось найти нового посетителя в базе.")
        else:
            await update.message.reply_text("Ошибка создания нового посетителя!")
        user_data[user_id]["state"] = None
    else:
        await update.message.reply_text("Неизвестная команда. Используйте меню /start.")


async def submit_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отправляет заявку на согласование."""
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = user_data[user_id]
    request_uuid = data.get("request_uuid")
    if not request_uuid:
        await query.edit_message_text("Заявка не найдена.")
        return
    ok = eu_handler.submit_request(request_uuid)
    if ok:
        updated_html = eu_handler.session.get(f"https://eu.bmstu.ru/skud/requests/uuid/{request_uuid}/ok").text
        details = eu_handler.parse_request_details(updated_html)
        text = (
            f"Номер заявки: {details.get('number', 'не найден')}\n"
            f"Статус: {details.get('status', 'не найден')}\n"
            f"Дата посещения: {details.get('visit_date', 'не найдена')}\n"
            f"Посетители: {', '.join(details.get('visitors', [])) if details.get('visitors') else 'нет'}"
        )
        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton("К данным по заявке", callback_data="show_request_details")]]
            )
        )
    else:
        await query.edit_message_text("Ошибка при отправке заявки на согласование.")


async def show_my_requests(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Извлекает заявки пользователя из БД и выводит краткую информацию."""
    user_id = update.effective_chat.id
    try:
        requests_list = db_handler.get_user_requests_from_db(user_id)
    except Exception as e:
        logging.error("Ошибка получения заявок из БД: %s", e)
        await update.callback_query.edit_message_text("Ошибка получения заявок из базы данных.")
        return

    if not requests_list:
        text = "У вас нет заявок."
    else:
        lines = []
        for r in requests_list:
            try:
                if isinstance(r["visitors"], list):
                    visitors = r["visitors"]
                else:
                    visitors = json.loads(r["visitors"]) if r["visitors"] else []
            except Exception:
                visitors = []
            line = f"№{r['number']} | {r['date']} | Посетители: {', '.join(visitors) if visitors else 'нет'}"
            lines.append(line)
        text = "\n".join(lines)
    await update.callback_query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Главное меню", callback_data="go_back")]])
    )


async def find_request_by_number(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Позволяет выбрать заявку по номеру."""
    query = update.callback_query
    await query.answer()
    requests_list = eu_handler.get_requests_list()
    if not requests_list:
        await query.edit_message_text(
            "Нет заявок для выбора.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Назад", callback_data="go_back")]])
        )
        return
    keyboard = []
    for r in requests_list:
        keyboard.append([InlineKeyboardButton(f"Заявка №{r.number} ({r.status})", callback_data=f"search_request:{r.number}")])
    keyboard.append([InlineKeyboardButton("Назад", callback_data="go_back")])
    await query.edit_message_text("Выберите заявку:", reply_markup=InlineKeyboardMarkup(keyboard))


async def search_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Находит заявку по номеру и выводит подробную информацию."""
    query = update.callback_query
    await query.answer()
    req_number = query.data.split(":", 1)[1]
    result = eu_handler.find_request_by_number(req_number)
    if not result:
        await query.edit_message_text(
            "Заявка не найдена.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Назад", callback_data="go_back")]])
        )
        return
    text = (
        f"Номер заявки: {result.number}\n"
        f"Статус: {result.status}\n"
        f"Дата посещения: {result.visit_date}\n"
        f"Дата создания: {result.creation_date}\n"
        f"Корпуса: {result.facility}\n"
        f"Пользователь: {result.creator}\n"
        f"Цель визита: {result.purpose}\n"
        f"Отправлена на согласование: {result.sent_for_approval}\n"
        f"Обработал: {result.processed_by}\n"
        f"Примечание: {result.note}\n"
    )
    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Назад", callback_data="go_back")]])
    )


async def show_request_details(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отображает полную информацию по заявке."""
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    request_uuid = user_data[user_id].get("request_uuid")
    if not request_uuid:
        await query.edit_message_text("Заявка не найдена.")
        return
    updated_html = eu_handler.session.get(f"https://eu.bmstu.ru/skud/requests/uuid/{request_uuid}/ok").text
    details = eu_handler.parse_request_details(updated_html)
    text = (
        f"Номер заявки: {details.get('number', 'не найден')}\n"
        f"Статус: {details.get('status', 'не найден')}\n"
        f"Дата посещения: {details.get('visit_date', 'не найдена')}\n"
        f"Посетители: {', '.join(details.get('visitors', [])) if details.get('visitors') else 'нет'}"
    )
    keyboard = [
        [InlineKeyboardButton("Отправить на согласование", callback_data="submit_request")],
        [InlineKeyboardButton("Добавить ещё посетителя", callback_data="add_visitor_autocomplete")],
        [InlineKeyboardButton("Удалить посетителя", callback_data="delete_visitor_menu")],
        [InlineKeyboardButton("Удалить заявку", callback_data="delete_request")],
        [InlineKeyboardButton("Главное меню", callback_data="go_back")]
    ]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))


async def delete_visitor_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отображает меню удаления посетителя из заявки."""
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    mapping = user_data[user_id].get("visitor_mapping", {})
    if not mapping:
        await query.edit_message_text(
            "Нет посетителей для удаления.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("К данным по заявке", callback_data="show_request_details")],
                [InlineKeyboardButton("Главное меню", callback_data="go_back")]
            ])
        )
        return
    buttons = []
    for fio, person_id in mapping.items():
        buttons.append([InlineKeyboardButton(f"Удалить {fio}", callback_data=f"delete_visitor:{person_id}")])
    buttons.append([InlineKeyboardButton("К данным по заявке", callback_data="show_request_details")])
    buttons.append([InlineKeyboardButton("Главное меню", callback_data="go_back")])
    await query.edit_message_text("Выберите посетителя для удаления:", reply_markup=InlineKeyboardMarkup(buttons))


async def delete_visitor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Удаляет выбранного посетителя из заявки."""
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = user_data[user_id]
    request_uuid = data.get("request_uuid")
    if not request_uuid:
        await query.edit_message_text("Заявка не найдена.")
        return
    person_id = query.data.split(":", 1)[1]
    ok = eu_handler.delete_visitor(request_uuid, person_id)
    if ok:
        mapping = user_data[user_id].get("visitor_mapping", {})
        for fio, pid in list(mapping.items()):
            if pid == person_id:
                del mapping[fio]
        visitor_list = list(mapping.keys())
        data["visitors"] = visitor_list
        db_id = data.get("db_request_id")
        if db_id:
            db_handler.update_pass_request_visitors(db_id, visitor_list)
        await query.edit_message_text(
            "Посетитель удалён.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("К данным по заявке", callback_data="show_request_details")],
                [InlineKeyboardButton("Главное меню", callback_data="go_back")]
            ])
        )
    else:
        await query.edit_message_text(
            "Ошибка удаления посетителя.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("К данным по заявке", callback_data="show_request_details")],
                [InlineKeyboardButton("Главное меню", callback_data="go_back")]
            ])
        )


async def delete_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Удаляет заявку (до отправки на согласование)."""
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    request_uuid = user_data[user_id].get("request_uuid")
    if not request_uuid:
        await query.edit_message_text("Заявка не найдена.")
        return
    ok = eu_handler.delete_request(request_uuid)
    if ok:
        await query.edit_message_text(
            "Заявка удалена.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Главное меню", callback_data="go_back")]])
        )
        user_data[user_id] = {}
    else:
        await query.edit_message_text(
            "Ошибка при удалении заявки.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("К данным по заявке", callback_data="show_request_details")],
                [InlineKeyboardButton("Главное меню", callback_data="go_back")]
            ])
        )


async def go_back(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Возвращает пользователя в главное меню."""
    query = update.callback_query
    await query.answer()
    await show_main_menu(query)


def main():
    """Основная функция запуска бота."""
    application = ApplicationBuilder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(start_request, pattern="^start_request$"))
    application.add_handler(CallbackQueryHandler(pick_date, pattern="^pick_date:"))
    application.add_handler(CallbackQueryHandler(toggle_corp, pattern="^toggle_corp:"))
    application.add_handler(CallbackQueryHandler(finish_corps, pattern="^finish_corps$"))
    application.add_handler(CallbackQueryHandler(add_visitor_autocomplete, pattern="^add_visitor_autocomplete$"))
    application.add_handler(CallbackQueryHandler(find_request_by_number, pattern="^find_request_by_number$"))
    application.add_handler(CallbackQueryHandler(search_request, pattern="^search_request:"))
    application.add_handler(CallbackQueryHandler(show_my_requests, pattern="^my_requests$"))
    application.add_handler(CallbackQueryHandler(submit_request, pattern="^submit_request$"))
    application.add_handler(CallbackQueryHandler(show_request_details, pattern="^show_request_details$"))
    application.add_handler(CallbackQueryHandler(delete_visitor_menu, pattern="^delete_visitor_menu$"))
    application.add_handler(CallbackQueryHandler(delete_visitor, pattern="^delete_visitor:"))
    application.add_handler(CallbackQueryHandler(delete_request, pattern="^delete_request$"))
    application.add_handler(CallbackQueryHandler(go_back, pattern="^go_back$"))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_input))
    application.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()