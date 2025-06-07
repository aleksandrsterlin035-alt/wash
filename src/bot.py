#!/usr/bin/env python3
"""
Bot.py.
Telegram-бот для работы с системой заявок.

Функционал:
  - Создание заявки (выбор даты и корпусов)
  - Редактирование заявки (при этом можно изменять только дату и корпуса, остальные поля остаются без изменений)
  - Добавление/удаление посетителей с подтверждением и автокомплитом
  - Отправка заявки на согласование
  - Удаление заявки (с удалением записи из БД)
  - Просмотр сведений по заявке с выводом:
      Номер заявки, Статус, Дата посещения, Дата создания,
      Корпуса, Цель визита, Посетители (каждый с эмодзи "👤" на новой строке)
  - Пакетное добавление посетителей

При выборе заявки в разделе «Мои заявки» отображается краткое резюме с кнопками:
  – «Редактировать» – открывает окно с полной информацией по заявке и меню редактирования,
      где доступны действия:
      • Изменить дату
      • Изменить корпус
      • Изменить посетителей
      • Отправить на согласование
      • Удалить заявку
      • Главное меню
  – «Главное меню»
"""

import logging
import random
import os
import re
import asyncio
from datetime import date, datetime, timedelta, time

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

# Импорт календаря для выбора даты (inline‑календарь)
from telegramcalendar import create_calendar

# Токен бота
BOT_TOKEN = os.environ.get("BOT_TOKEN", "7873511083:AAEXPtKy9yB9slBYUHFG7ZtFJTvaF-hzKmk")

# Хранение данных сессии пользователей
user_data = {}

logging.basicConfig(level=logging.INFO)

# Разрешённые пользователи (Telegram ID)
ALLOWED_USER_IDS = {825281826, 695728483, 403054226, 638028324}

# Инициализация обработчика заявок
eu_handler = EUHandler()

# Словари для сопоставления кодов и полных названий корпусов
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
    return user_id in ALLOWED_USER_IDS

async def show_main_menu(query):
    keyboard = [
        [InlineKeyboardButton("Создать заявку", callback_data="start_request")],
        [InlineKeyboardButton("Найти заявку по номеру", callback_data="find_request_by_number")],
        [InlineKeyboardButton("Мои заявки", callback_data="my_requests")]
    ]
    await query.edit_message_text("Главное меню. Выберите действие:",
                                  reply_markup=InlineKeyboardMarkup(keyboard))

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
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

# ===== Создание заявки (используем inline-календарь для выбора даты) =====
async def start_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user_data[user_id] = {"visitor_mapping": {}}
    await query.edit_message_text("Выберите дату посещения:", reply_markup=create_calendar())

# Обработка выбора даты из календаря
async def process_calendar_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data  # Формат: ACTION;year;month;day
    action, year, month, day = data.split(";")
    year, month, day = int(year), int(month), int(day)
    if action == "IGNORE":
        await query.answer()
    elif action == "DAY":
        visit_date = datetime(year, month, day).date()
        user_id = query.from_user.id
        user_data[user_id]["visit_date"] = visit_date.strftime("%Y-%m-%d")
        await query.edit_message_text(f"Вы выбрали дату: {visit_date.strftime('%d-%m-%Y')}")
        await show_corps_menu(query, user_id)
    elif action == "PREV-MONTH":
        current = datetime(year, month, 1)
        prev = current - timedelta(days=1)
        await query.edit_message_reply_markup(reply_markup=create_calendar(prev.year, prev.month))
    elif action == "NEXT-MONTH":
        current = datetime(year, month, 1)
        next_date = current + timedelta(days=31)
        await query.edit_message_reply_markup(reply_markup=create_calendar(next_date.year, next_date.month))
    else:
        await query.answer("Something went wrong!")

async def show_corps_menu(query, user_id):
    buttons = []
    for code, full_name in corp_code_to_full.items():
        label = f"✓ {full_name}" if code in user_data[user_id].get("corps", []) else full_name
        buttons.append([InlineKeyboardButton(label, callback_data=f"toggle_corp:{code}")])
    buttons.append([InlineKeyboardButton("Готово", callback_data="finish_corps")])
    buttons.append([InlineKeyboardButton("Назад", callback_data="go_back")])
    selected = [corp_code_to_full[code] for code in user_data[user_id].get("corps", []) if code in corp_code_to_full]
    text = "Выберите корпуса (можно несколько). Сейчас выбрано: " + (", ".join(selected) if selected else "—")
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(buttons))

async def toggle_corp(update: Update, context: ContextTypes.DEFAULT_TYPE):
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
    Обработка завершения выбора корпусов. Если до даты визита осталось 7 дней или меньше,
    заявка сразу создаётся через API. Если больше – данные сохраняются как отложенная заявка.
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = user_data[user_id]
    if not user_data.get(user_id, {}).get("corps"):
        # показываем alert и остаёмся в меню выбора корпусов
        await query.answer("Сначала выберите хотя бы один корпус.", show_alert=True)
        return
    visit_date_str = data.get("visit_date")
    if not visit_date_str:
        await query.edit_message_text("Дата не указана.")
        return
    try:
        admit_start = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
    except Exception:
        await query.edit_message_text("Неверный формат даты.")
        return

    selected_full = [corp_code_to_full[code] for code in data.get("corps", []) if code in corp_code_to_full]
    selected_uuids = [corp_full_to_uuid[full] for full in selected_full if full in corp_full_to_uuid]

    # Если до визита осталось <= 7 дней – создаём заявку сразу
    if (admit_start - date.today()).days <= 7:
        success, html_answer = eu_handler.create_real_pass_request(admit_start, selected_uuids)
        if not success or not html_answer:
            await query.edit_message_text("Ошибка при создании заявки!")
            return
        match = re.search(r"/skud/requests/uuid/([0-9a-f-]+)/ok", html_answer)
        if not match:
            match = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", html_answer)
        if not match:
            await query.edit_message_text("Не удалось найти uuid заявки в ответе.")
            logging.error(html_answer)
            return
        request_uuid = match.group(1)
        data["request_uuid"] = request_uuid
        eu_handler.open_request_page(request_uuid)
        details = eu_handler.parse_request_details(html_answer)
        if not details.get("number") or not details.get("status") or not details.get("visit_date"):
            await query.edit_message_text("Не удалось извлечь номер, статус или дату заявки.")
            return
        data["number"] = details["number"]
        visit_purpose = "участие в совещании"
        visitors_text = "\n".join("👤 " + v for v in data.get("visitors", []))
        try:
            db_id = db_handler.create_pass_request_in_db(
                details["number"],
                details["visit_date"],
                ", ".join(selected_full),
                visitors_text,
                details["status"],
                visit_purpose,
                user_id
            )
        except Exception as e:
            logging.error("Ошибка сохранения заявки в БД: %s", e)
            await query.edit_message_text("Ошибка сохранения заявки в базе данных.")
            return
        data["db_request_id"] = db_id
        keyboard = [
            [InlineKeyboardButton("Добавить посетителей", callback_data="add_visitors_list")],
            [InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")]
        ]
        await query.edit_message_text("Заявка создана. Выберите дальнейшее действие:",
                                      reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        # Отложенная заявка – данные сохраняются в БД для последующего создания.
        # При этом на сайте заявка ещё не создаётся, и uuid не получаем.

        request_payload = {
            "visit_date": visit_date_str,
            "corps": selected_uuids,
            "visitors": data.get("visitors", []),
            "other_data": {}
        }
        delayed_request_id = db_handler.save_delayed_request(user_id, request_payload)



        data["delayed_request_id"] = delayed_request_id
        keyboard = [
            [InlineKeyboardButton("Добавить посетителей", callback_data="add_visitors_list")],
            [InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")]
        ]
        await query.edit_message_text("Заявка сохранена как отложенная.\n"
                                      "Она будет автоматически создана, когда до посещения останется неделя.\n"
                                      "Вы можете добавить посетителей.",
                                      reply_markup=InlineKeyboardMarkup(keyboard))

# ===== Обработка добавления посетителя =====
async def add_visitor_autocomplete(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user_data[user_id]["state"] = "wait_partial_name"
    await query.edit_message_text(
        "Введите часть ФИО (пример: Дротенко Алексей). Если посетитель не найден, Вам будет предложено зарегистрировать нового посетителя.",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Назад к созданию заявки", callback_data="show_request_details")]])
    )

async def handle_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_chat.id
    text = update.message.text.strip()
    if user_id not in user_data:
        await update.message.reply_text("Сессия потеряна. Используйте /start")
        return
    state = user_data[user_id].get("state")
    if state == "bulk_wait_list":
        lines = text.splitlines()
        if not lines:
            await update.message.reply_text("Список пуст.")
            return
        user_data[user_id]["bulk_list"] = [line.strip() for line in lines if line.strip()]
        user_data[user_id]["bulk_index"] = 0
        user_data[user_id]["bulk_added"] = []
        await process_bulk_next_visitor(update, context, user_id)
        return
    if state == "wait_partial_name":
        visit_date_str = user_data[user_id].get("visit_date")
        if not visit_date_str:
            await update.message.reply_text("Дата заявки не указана.")
            return
        admit_start = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
        days_left = (admit_start - date.today()).days

        if days_left > 7:
            # Отложенная заявка: ищем только через API без добавления
            suggestions = eu_handler.search_visitors_by_api(text)
            logging.debug(f"Подсказки для отложенных заявок: {suggestions}")
            if suggestions:
                visitor_data = suggestions[0]
                visitor_id = visitor_data.get("person_id")
                visitor_label = visitor_data.get("label", "Неизвестный").split(",")[0]
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("Да", callback_data=f"confirm_add:{visitor_id}")],
                    [InlineKeyboardButton("Нет", callback_data="decline_add")],
                    [InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")]
                ])
                await update.message.reply_text(
                    f"Найден посетитель: {visitor_label}, хотите добавить его в заявку?",
                    reply_markup=keyboard
                )
                user_data[user_id]["pending_visitor"] = visitor_data
            else:
                parts = text.split()
                if len(parts) == 3:
                    keyboard = InlineKeyboardMarkup([
                        [InlineKeyboardButton("Да", callback_data="confirm_create_new")],
                        [InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")]
                    ])
                    await update.message.reply_text(
                        "Посетитель не найден. Добавить его в базу?",
                        reply_markup=keyboard
                    )
                    user_data[user_id]["pending_new_visitor"] = text
                else:
                    await update.message.reply_text(
                        "Посетитель не найден. Давайте добавим его в базу? Введите ФИО нового посетителя (Фамилия Имя Отчество):",
                        reply_markup=InlineKeyboardMarkup(
                            [[InlineKeyboardButton("Назад к созданию заявки", callback_data="show_request_details")]])
                    )
                    user_data[user_id]["state"] = "create_new_visitor"
            return
        else:
            # Обычная заявка: старое поведение через request_uuid
            request_uuid = user_data[user_id].get("request_uuid")
            if not request_uuid:
                await update.message.reply_text("Не найден uuid заявки.")
                return
            suggestions = eu_handler.search_visitors_by_api(text)
            logging.debug(f"Подсказки: {suggestions}")
            if suggestions:
                visitor_data = suggestions[0]
                visitor_id = visitor_data.get("person_id")
                visitor_label = visitor_data.get("label", "Неизвестный").split(",")[0]
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("Да", callback_data=f"confirm_add:{visitor_id}")],
                    [InlineKeyboardButton("Нет", callback_data="decline_add")],
                    [InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")]
                ])
                await update.message.reply_text(
                    f"Найден посетитель: {visitor_label}, хотите добавить его в заявку?",
                    reply_markup=keyboard
                )

                user_data[user_id]["pending_visitor"] = visitor_data
            else:
                parts = text.split()
                if len(parts) == 3:
                    keyboard = InlineKeyboardMarkup([
                        [InlineKeyboardButton("Да", callback_data="confirm_create_new")],
                        [InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")]
                    ])
                    await update.message.reply_text(
                        "Посетитель не найден. Добавить его в базу?",
                        reply_markup=keyboard
                    )
                    user_data[user_id]["pending_new_visitor"] = text
                else:
                    await update.message.reply_text(
                        "Посетитель не найден. Давайте добавим его в базу? Введите ФИО нового посетителя (Фамилия Имя Отчество):",
                        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Назад к созданию заявки", callback_data="show_request_details")]])
                    )
                    user_data[user_id]["state"] = "create_new_visitor"
            return
    elif state == "create_new_visitor":
        parts = text.split()
        if len(parts) < 2:
            await update.message.reply_text(
                "Введите ФИО в формате: Фамилия Имя [Отчество]",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Назад к созданию заявки", callback_data="show_request_details")]])
            )
            return
        lastname, firstname = parts[0], parts[1]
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
                        visitors_str = "\n".join("👤 " + v for v in visitor_list)
                        db_handler.update_pass_request_visitors(db_id, visitors_str)
                    keyboard = InlineKeyboardMarkup([
                        [InlineKeyboardButton("Добавить посетителей", callback_data="add_visitors_list")],
                        [InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")],
                        [InlineKeyboardButton("Отправить на согласование", callback_data="submit_request")]
                    ])
                    await update.message.reply_text(f"{visitor_label} добавлен.", reply_markup=keyboard)
                else:
                    await update.message.reply_text("Ошибка добавления нового посетителя в заявку!")
            else:
                await update.message.reply_text("Не удалось найти нового посетителя в базе.")
        else:
            await update.message.reply_text("Ошибка создания нового посетителя!")
        user_data[user_id]["state"] = None
        return
    else:
        await update.message.reply_text("Неизвестная команда. Используйте меню /start.")

async def confirm_add_visitor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    pending = user_data[user_id].get("pending_visitor")
    if not pending:
        await query.edit_message_text("Нет данных о посетителе.")
        return

    visitor_id = pending.get("person_id")
    visitor_label = pending.get("label", "Неизвестный").split(",")[0]
    visit_date_str = user_data[user_id].get("visit_date")
    if not visit_date_str:
        await query.edit_message_text("Дата заявки не указана.")
        return
    admit_start = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
    days_left = (admit_start - date.today()).days

    if days_left > 7:
        # Отложенная заявка — сохраняем только локально
        user_data[user_id].setdefault("visitor_mapping", {})[visitor_label] = visitor_id
        visitor_list = list(user_data[user_id].get("visitor_mapping", {}).keys())
        user_data[user_id]["visitors"] = visitor_list
        delayed_id = user_data[user_id].get("delayed_request_id")
        if delayed_id:
            visitors_str = "\n".join("👤 " + v for v in visitor_list)
            db_handler.update_delayed_request_visitors(delayed_id, visitor_list)
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("Добавить посетителей", callback_data="add_visitors_list")],
            [InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")]
        ])
        await query.edit_message_text(f"{visitor_label} добавлен в отложенную заявку.", reply_markup=keyboard)
    else:
        # Обычная заявка — добавляем через API
        request_uuid = user_data[user_id].get("request_uuid")
        if not request_uuid:
            await query.edit_message_text("Не найден uuid заявки.")
            return
        ok = eu_handler.add_visitor_by_id(request_uuid, visitor_id)
        if ok:
            user_data[user_id].setdefault("visitor_mapping", {})[visitor_label] = visitor_id
            visitor_list = list(user_data[user_id].get("visitor_mapping", {}).keys())
            user_data[user_id]["visitors"] = visitor_list
            db_id = user_data[user_id].get("db_request_id")
            if db_id:
                visitors_str = "\n".join("👤 " + v for v in visitor_list)
                db_handler.update_pass_request_visitors(db_id, visitors_str)
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("Добавить посетителей", callback_data="add_visitors_list")],
                [InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")],
                [InlineKeyboardButton("Отправить на согласование", callback_data="submit_request")]
            ])
            await query.edit_message_text(f"{visitor_label} добавлен.", reply_markup=keyboard)
        else:
            await query.edit_message_text("Ошибка добавления посетителя.")

async def decline_add_visitor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user_data[user_id]["state"] = None
    await query.edit_message_text(
        "Сведения по заявке",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")]])
    )

async def confirm_create_new_visitor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    pending_text = user_data[user_id].get("pending_new_visitor")
    if not pending_text:
        await query.edit_message_text("Нет данных для создания нового посетителя.")
        return
    parts = pending_text.split()
    lastname, firstname = parts[0], parts[1]
    middlename = parts[2] if len(parts) > 2 else ""
    ok = eu_handler.create_visitor(lastname, firstname, middlename)
    if ok:
        time.sleep(1)
        suggestions = eu_handler.search_visitors_by_api(pending_text)
        if suggestions:
            visitor = next((s for s in suggestions if s.get("label", "").split(",")[0].strip().lower() == pending_text.lower()),
                           suggestions[0])
            visitor_id = visitor.get("person_id")
            visitor_label = visitor.get("label", pending_text).split(",")[0]
            request_uuid = user_data[user_id].get("request_uuid")

            visit_date_str = user_data[user_id].get("visit_date")
            admit_start = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
            days_left = (admit_start - date.today()).days

            if days_left > 7:
                user_data[user_id].setdefault("visitor_mapping", {})[visitor_label] = visitor_id
                visitor_list = list(user_data[user_id].get("visitor_mapping", {}).keys())
                user_data[user_id]["visitors"] = visitor_list
                delayed_id = user_data[user_id].get("delayed_request_id")
                if delayed_id:
                    db_handler.update_delayed_request_visitors(delayed_id, visitor_list)
                keyboard = InlineKeyboardMarkup([
                    [InlineKeyboardButton("Добавить посетителей", callback_data="add_visitors_list")],
                    [InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")]
                ])
                await query.edit_message_text(f"{visitor_label} добавлен в отложенную заявку.", reply_markup=keyboard)
            else:
                add_ok = eu_handler.add_visitor_by_id(request_uuid, visitor_id)
                if add_ok:
                    user_data[user_id].setdefault("visitor_mapping", {})[visitor_label] = visitor_id
                    visitor_list = list(user_data[user_id].get("visitor_mapping", {}).keys())
                    user_data[user_id]["visitors"] = visitor_list
                    db_id = user_data[user_id].get("db_request_id")
                    if db_id:
                        visitors_str = "\n".join("👤 " + v for v in visitor_list)
                        db_handler.update_pass_request_visitors(db_id, visitors_str)
                    keyboard = InlineKeyboardMarkup([
                        [InlineKeyboardButton("Добавить посетителей", callback_data="add_visitors_list")],
                        [InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")],
                        [InlineKeyboardButton("Отправить на согласование", callback_data="submit_request")]
                    ])
                    await query.edit_message_text(f"{visitor_label} добавлен.", reply_markup=keyboard)
                else:
                    await query.edit_message_text("Ошибка добавления нового посетителя в заявку!")
        else:
            await query.edit_message_text("Не удалось найти нового посетителя в базе.")
    else:
        await query.edit_message_text("Ошибка создания нового посетителя!")
    user_data[user_id]["state"] = None

async def decline_create_new_visitor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    await query.edit_message_text("Введите ФИО нового посетителя, мы добавим его в базу (Фамилия Имя Отчество):")
    user_data[user_id]["state"] = "create_new_visitor"

async def submit_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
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
        visitors = details.get("visitors", [])
        visitors_text = "\n".join("👤 " + v for v in visitors) if visitors else "нет"
        text = (
            f"Номер заявки: {details.get('number', 'не найден')}\n"
            f"Статус: {details.get('status', 'не найден')}\n"
            f"Дата посещения: {details.get('visit_date', 'не найдена')}\n"
            f"Дата создания: {details.get('creation_date', 'не найдена')}\n"
            f"Корпуса: {details.get('facility', 'не указаны')}\n"
            f"Цель визита: {details.get('purpose', 'не указана')}\n"
            f"Посетители:\n{visitors_text}"
        )
        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")]]
            )
        )
    else:
        await query.edit_message_text("Ошибка при отправке заявки на согласование.")

# === ЗАМЕНИТЕ ВЕСЬ show_my_requests ===
async def show_my_requests(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Клавиатура «Мои заявки».

    • Обычные:  «№<номер> (<дата>)»
    • Отложенные: «<дата> (отложена)»
    """
    user_id = update.effective_chat.id
    query = update.callback_query
    await query.answer()

    # --- читаем заявки из БД --------------------------------------------------
    try:
        db_rows = db_handler.get_user_requests_from_db(user_id)
    except Exception as e:
        logging.error("Ошибка получения заявок из БД: %s", e)
        await query.edit_message_text("Ошибка получения заявок из базы данных.")
        return

    actual_requests: list[dict] = []
    for row in db_rows:
        # сверяем в EU, сразу берём актуальную дату с сайта
        info = eu_handler.find_request_by_number(str(row["number"]))
        if not info or not info.number:
            db_handler.delete_pass_request_by_number(row["number"], user_id)
            continue
        visit_date = info.visit_date or row["date"]
        actual_requests.append({"number": row["number"], "visit_date": visit_date})

    # --- отложенные -----------------------------------------------------------
    try:
        delayed_requests = db_handler.get_delayed_requests_from_db()
    except Exception as e:
        logging.error("Ошибка получения отложенных заявок из БД: %s", e)
        delayed_requests = []

    # --- собираем клавиатуру --------------------------------------------------
    keyboard: list[list[InlineKeyboardButton]] = []

    for r in actual_requests:
        btn_text = f"№{r['number']} ({r['visit_date']})"
        keyboard.append([InlineKeyboardButton(btn_text,
                                              callback_data=f"search_request:{r['number']}")])

    if delayed_requests:
        keyboard.append([InlineKeyboardButton("— Отложенные заявки —", callback_data="none")])
        for dr in delayed_requests:
            btn_text = f"{dr['visit_date']} (отложена)"
            keyboard.append([InlineKeyboardButton(btn_text,
                                                  callback_data=f"show_request_details:{dr['id']}")])

    keyboard.append([InlineKeyboardButton("Главное меню", callback_data="go_back")])

    if not actual_requests and not delayed_requests:
        await query.edit_message_text(
            "У вас нет заявок.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Главное меню",
                                                                     callback_data="go_back")]])
        )
        return

    await query.edit_message_text("Выберите заявку:", reply_markup=InlineKeyboardMarkup(keyboard))

async def search_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    req_number = query.data.split(":", 1)[1]
    result = eu_handler.find_request_by_number(req_number)
    if not result:
        await query.edit_message_text(
            "Заявка не найдена.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Главное меню", callback_data="go_back")]])
        )
        return
    persons_list = result.persons if result.persons else []
    persons_text = "\n".join("👤 " + p for p in persons_list) if persons_list else "нет"
    text = (
        f"Статус: {result.status}\n"
        f"Дата посещения: {result.visit_date}\n"
        f"Дата создания: {result.creation_date}\n"
        f"Корпуса: {result.facility}\n"
        f"Цель визита: {result.purpose}\n"
        f"На кого:\n{persons_text}"
    )
    keyboard = [
        [InlineKeyboardButton("Редактировать", callback_data="show_request_details")],
        [InlineKeyboardButton("Главное меню", callback_data="go_back")]
    ]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def go_back(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await show_main_menu(query)

async def start_bulk_add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user_data[user_id]["state"] = "bulk_wait_list"
    await query.edit_message_text("Введите список посетителей, по одному на строку:")

async def process_bulk_next_visitor(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id):
    bulk_list = user_data[user_id].get("bulk_list", [])
    index = user_data[user_id].get("bulk_index", 0)
    if index >= len(bulk_list):
        added = user_data[user_id].get("bulk_added", [])
        summary = "Сводная информация по добавленным посетителям:\n" + ("\n".join(added) if added else "Ничего не добавлено.")
        keyboard = InlineKeyboardMarkup([[InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")]])
        await context.bot.send_message(chat_id=user_id, text=summary, reply_markup=keyboard)
        user_data[user_id].pop("bulk_list", None)
        user_data[user_id].pop("bulk_index", None)
        user_data[user_id].pop("bulk_added", None)
        user_data[user_id]["state"] = None
        return
    visitor_name = user_data[user_id]["bulk_list"][index]
    suggestions = eu_handler.search_visitors_by_api(visitor_name)
    buttons = []
    if suggestions:
        for s in suggestions:
            label = s.get("label", "Неизвестный").split(",")[0]
            buttons.append([InlineKeyboardButton(label, callback_data=f"bulk_select:{index}:{s.get('person_id')}")])
    buttons.append([InlineKeyboardButton("Зарегистрировать нового посетителя в базу", callback_data=f"bulk_register:{index}")])
    buttons.append([InlineKeyboardButton("Пропустить", callback_data=f"bulk_skip:{index}")])
    text_msg = f"Обработка посетителей:\n{visitor_name}"
    await context.bot.send_message(chat_id=user_id, text=text_msg, reply_markup=InlineKeyboardMarkup(buttons))

# Функция для показа сведений по заявке (полное меню редактирования)
async def show_request_details(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Показывает полную информацию по заявке с кнопками:
      «Изменить дату», «Изменить корпус», «Изменить посетителей»,
      «Добавить список посетителей», «Отправить на согласование»,
      «Удалить заявку», «Главное меню».
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    parts = query.data.split(":", 1)
    request_id = int(parts[1]) if len(parts) == 2 and parts[1].isdigit() else None

    if request_id:
        delayed = db_handler.get_delayed_request_by_db_id(request_id)
        if not delayed:
            await query.edit_message_text("Отложенная заявка не найдена в базе.")
            return

        # Сохраняем visit_date и delayed_request_id в user_data
        visit_date = delayed.get("visit_date")
        user_data[user_id]["visit_date"] = datetime.strptime(visit_date, "%d.%m.%Y").strftime("%Y-%m-%d") if "." in visit_date else visit_date
        user_data[user_id]["delayed_request_id"] = delayed["id"]

        request_data = delayed.get("request_data", {})
        corps = request_data.get("corps", [])
        corps_names = [k for k, v in corp_full_to_uuid.items() if v in corps]
        visitors = request_data.get("visitors", [])
        visitors_text = "\n".join("👤 " + v for v in visitors) if visitors else "нет"
        text = (
            f"Статус: отложена\n"
            f"Дата посещения: {visit_date}\n"
            f"Корпуса: {', '.join(corps_names)}\n"
            f"Цель визита: участие в совещании\n"
            f"Посетители:\n{visitors_text}"
        )
        keyboard = [
            [InlineKeyboardButton("Изменить дату", callback_data="start_edit_request_date")],
            [InlineKeyboardButton("Изменить корпус", callback_data="start_edit_request_corp")],
            [InlineKeyboardButton("Изменить посетителей", callback_data="modify_visitors")],
            [InlineKeyboardButton("Удалить заявку", callback_data="delete_request")],
            [InlineKeyboardButton("Главное меню", callback_data="go_back")]
        ]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
        return


    visit_date_str = user_data[user_id].get("visit_date")
    if not visit_date_str:
        await query.edit_message_text("Дата заявки не указана.")
        return
    admit_start = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
    days_left = (admit_start - date.today()).days
    if days_left > 7:
        delayed = db_handler.get_delayed_requests_from_db_by_id(user_id)
        if not delayed:
            await query.edit_message_text("Отложенная заявка не найдена в базе.")
            return


        request_data = delayed.get("request_data", {})
        visit_date = delayed.get("visit_date")
        corps = request_data.get("corps", [])
        corps_names = [k for k, v in corp_full_to_uuid.items() if v in corps]
        visitors = request_data.get("visitors", [])
        visitors_text = "\n".join("👤 " + v for v in visitors) if visitors else "нет"
        text = (
            f"Статус: отложена\n"
            f"Дата посещения: {visit_date}\n"
            f"Корпуса: {', '.join(corps_names)}\n"
            f"Цель визита: участие в совещании\n"
            f"Посетители:\n{visitors_text}"
        )
        keyboard = [
            [InlineKeyboardButton("Изменить дату", callback_data="start_edit_request_date")],
            [InlineKeyboardButton("Изменить корпус", callback_data="start_edit_request_corp")],
            [InlineKeyboardButton("Изменить посетителей", callback_data="modify_visitors")],
            [InlineKeyboardButton("Удалить заявку", callback_data="delete_request")],
            [InlineKeyboardButton("Главное меню", callback_data="go_back")]
        ]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        request_uuid = user_data[user_id].get("request_uuid")
        if not request_uuid:
            await query.edit_message_text("Заявка не найдена.")
            return

        updated_html = eu_handler.session.get(f"https://eu.bmstu.ru/skud/requests/uuid/{request_uuid}/ok").text
        details = eu_handler.parse_request_details(updated_html)
        visitors = details.get("visitors", [])
        visitors_text = "\n".join("👤 " + v for v in visitors) if visitors else "нет"
        text = (
            f"Номер заявки: {details.get('number', 'не найден')}\n"
            f"Статус: {details.get('status', 'не найден')}\n"
            f"Дата посещения: {details.get('visit_date', 'не найдена')}\n"
            f"Дата создания: {details.get('creation_date', 'не найдена')}\n"
            f"Корпуса: {details.get('facility', 'не указаны')}\n"
            f"Цель визита: {details.get('purpose', 'не указана')}\n"
            f"Посетители:\n{visitors_text}"
        )
        keyboard = [
            [InlineKeyboardButton("Изменить дату", callback_data="start_edit_request_date")],
            [InlineKeyboardButton("Изменить корпус", callback_data="start_edit_request_corp")],
            [InlineKeyboardButton("Изменить посетителей", callback_data="modify_visitors")],
            [InlineKeyboardButton("Отправить на согласование", callback_data="submit_request")],
            [InlineKeyboardButton("Удалить заявку", callback_data="delete_request")],
            [InlineKeyboardButton("Главное меню", callback_data="go_back")]
        ]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))


# Меню для изменения посетителей
async def modify_visitors(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Меню для изменения посетителей.
    """
    query = update.callback_query
    await query.answer()
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("Добавить посетителей", callback_data="add_visitors_list")],
        [InlineKeyboardButton("Удалить посетителей", callback_data="delete_visitor_menu")],
        [InlineKeyboardButton("Назад", callback_data="show_request_details")]
    ])
    await query.edit_message_text("Выберите действие с посетителями:", reply_markup=keyboard)


# ===== Изменение даты заявки =====
async def start_edit_request_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Запускает процедуру изменения только даты заявки. Работает и для обычных, и для отложенных.
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    visit_date_str = user_data[user_id].get("visit_date")
    if not visit_date_str:
        await query.edit_message_text("Дата заявки не указана.")
        return

    admit_start = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
    days_left = (admit_start - date.today()).days

    if days_left > 7:
        delayed_id = user_data[user_id].get("delayed_request_id")
        if not delayed_id:
            await query.edit_message_text("Отложенная заявка не найдена.")
            return
        delayed = db_handler.get_delayed_request_by_db_id(delayed_id)
        visit_date = delayed.get("visit_date")
        if visit_date:
            try:
                d = datetime.strptime(visit_date, "%d.%m.%Y")
                user_data[user_id]["edit_date"] = d.strftime("%Y-%m-%d")
            except Exception:
                user_data[user_id]["edit_date"] = date.today().strftime("%Y-%m-%d")
        else:
            user_data[user_id]["edit_date"] = date.today().strftime("%Y-%m-%d")
    else:
        # Обычная заявка
        request_uuid = user_data[user_id].get("request_uuid")
        if not request_uuid:
            await query.edit_message_text("Заявка не найдена.")
            return
        updated_html = eu_handler.session.get(f"https://eu.bmstu.ru/skud/requests/uuid/{request_uuid}/ok").text
        details = eu_handler.parse_request_details(updated_html)
        current_date = details.get("visit_date", "")
        if current_date:
            try:
                d = datetime.strptime(current_date, "%d.%m.%Y")
                user_data[user_id]["edit_date"] = d.strftime("%Y-%m-%d")
            except Exception:
                user_data[user_id]["edit_date"] = date.today().strftime("%Y-%m-%d")
        else:
            user_data[user_id]["edit_date"] = date.today().strftime("%Y-%m-%d")

    today = date.today()
    dates = [(today + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7) if (today + timedelta(days=i)).weekday() != 6]
    buttons = []
    for d in dates:
        label = datetime.strptime(d, "%Y-%m-%d").strftime("%d-%m-%Y")
        if d == user_data[user_id]["edit_date"]:
            label = f"✓ {label}"
        buttons.append([InlineKeyboardButton(label, callback_data=f"edit_date_update:{d}")])
    buttons.append([InlineKeyboardButton("Далее", callback_data="edit_date_confirm")])
    buttons.append([InlineKeyboardButton("Отмена", callback_data="show_request_details")])
    await query.edit_message_text("Выберите новую дату посещения:", reply_markup=InlineKeyboardMarkup(buttons))


async def edit_date_update(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обновляет выбранную дату.
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    parts = query.data.split(":", 1)
    if len(parts) < 2:
        await query.edit_message_text("Неверные данные даты.")
        return
    date_str = parts[1]
    user_data[user_id]["edit_date"] = date_str
    today = date.today()
    dates = [(today + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7) if (today + timedelta(days=i)).weekday() != 6]
    buttons = []
    for d in dates:
        label = datetime.strptime(d, "%Y-%m-%d").strftime("%d-%m-%Y")
        if d == user_data[user_id]["edit_date"]:
            label = f"✓ {label}"
        buttons.append([InlineKeyboardButton(label, callback_data=f"edit_date_update:{d}")])
    buttons.append([InlineKeyboardButton("Далее", callback_data="edit_date_confirm")])
    buttons.append([InlineKeyboardButton("Отмена", callback_data="show_request_details")])
    await query.edit_message_text("Выберите новую дату посещения:", reply_markup=InlineKeyboardMarkup(buttons))


async def edit_date_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Подтверждает изменение даты и обновляет заявку (корпуса остаются прежними).
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    new_date = user_data[user_id].get("edit_date")
    if (datetime.strptime(new_date, "%Y-%m-%d").date() - date.today()).days > 7:
        delayed_id = user_data[user_id].get("delayed_request_id")
        if delayed_id:
            db_handler.update_delayed_request_date(delayed_id, new_date)
            await show_request_details(update, context)
            return
    request_uuid = user_data[user_id].get("request_uuid")
    updated_html = eu_handler.session.get(f"https://eu.bmstu.ru/skud/requests/uuid/{request_uuid}/ok").text
    details = eu_handler.parse_request_details(updated_html)
    current_facility = details.get("facility", "")
    current_corps = []
    if current_facility:
        for name in current_facility.split(","):
            name = name.strip()
            for code, full in corp_code_to_full.items():
                if full == name:
                    current_corps.append(code)
                    break
    selected_full = [corp_code_to_full[code] for code in current_corps if code in corp_code_to_full]
    selected_uuids = [corp_full_to_uuid[full] for full in selected_full if full in corp_full_to_uuid]
    purpose = details.get("purpose", "участие в совещании")
    org_name = details.get("org_name", 'Региональный учебно-научный центр "Безопасность"')
    ok = eu_handler.edit_request(request_uuid, new_date, purpose, org_name, "", selected_uuids)
    if ok:
        await show_request_details(update, context)
    else:
        await query.edit_message_text("Ошибка при редактировании даты заявки.")


# ===== Изменение корпусов заявки =====
async def start_edit_request_corp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Запускает процедуру изменения только корпусов заявки.
    Работает и для обычных, и для отложенных заявок.
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    visit_date_str = user_data[user_id].get("visit_date")
    if not visit_date_str:
        await query.edit_message_text("Дата заявки не указана.")
        return
    # Новый блок для days_left
    admit_start = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
    days_left = (admit_start - date.today()).days

    if days_left > 7:
        delayed_id = user_data[user_id].get("delayed_request_id")
        if not delayed_id:
            await query.edit_message_text("Отложенная заявка не найдена.")
            return
        delayed = db_handler.get_delayed_request_by_db_id(delayed_id)
        request_data = delayed.get("request_data", {})
        corps_uuids = request_data.get("corps", [])
        current_corps = []
        for code, full in corp_code_to_full.items():
            if corp_full_to_uuid.get(full) in corps_uuids:
                current_corps.append(code)
        user_data[user_id]["edit_corps"] = current_corps
        user_data[user_id]["edit_date"] = visit_date_str
        await edit_show_corps_menu(query, user_id)
    else:
        # Обычная заявка
        request_uuid = user_data[user_id].get("request_uuid")
        if not request_uuid:
            await query.edit_message_text("Заявка не найдена.")
            return
        updated_html = eu_handler.session.get(f"https://eu.bmstu.ru/skud/requests/uuid/{request_uuid}/ok").text
        details = eu_handler.parse_request_details(updated_html)
        facility = details.get("facility", "")
        current_corps = []
        if facility:
            for name in facility.split(","):
                name = name.strip()
                for code, full in corp_code_to_full.items():
                    if full == name:
                        current_corps.append(code)
                        break
        user_data[user_id]["edit_corps"] = current_corps
        current_date = details.get("visit_date", "")
        if current_date:
            d = datetime.strptime(current_date, "%d.%m.%Y")
            user_data[user_id]["edit_date"] = d.strftime("%Y-%m-%d")
        else:
            user_data[user_id]["edit_date"] = date.today().strftime("%Y-%m-%d")
        await edit_show_corps_menu(query, user_id)


async def edit_show_corps_menu(query, user_id):
    buttons = []
    for code, full_name in corp_code_to_full.items():
        label = f"✓ {full_name}" if code in user_data[user_id].get("edit_corps", []) else full_name
        buttons.append([InlineKeyboardButton(label, callback_data=f"edit_toggle_corp:{code}")])
    buttons.append([InlineKeyboardButton("Готово", callback_data="edit_corps_done")])
    buttons.append([InlineKeyboardButton("Назад", callback_data="show_request_details")])
    selected = [corp_code_to_full[code] for code in user_data[user_id].get("edit_corps", []) if code in corp_code_to_full]
    text = "Выберите корпуса (можно несколько). Сейчас выбрано: " + (", ".join(selected) if selected else "—")
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(buttons))


async def edit_toggle_corp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    code = query.data.split(":", 1)[1]
    if "edit_corps" not in user_data[user_id]:
        user_data[user_id]["edit_corps"] = []
    if code in user_data[user_id]["edit_corps"]:
        user_data[user_id]["edit_corps"].remove(code)
    else:
        user_data[user_id]["edit_corps"].append(code)
    await edit_show_corps_menu(query, user_id)


async def edit_corps_done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Подтверждает изменение корпусов и обновляет заявку (дата остается прежней).
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    new_corps = user_data[user_id].get("edit_corps", [])
    if not new_corps:
        await query.answer("Сначала выберите хотя бы один корпус.", show_alert=True)
        return
    new_date = user_data[user_id].get("edit_date")
    if (datetime.strptime(new_date, "%Y-%m-%d").date() - date.today()).days > 7:
        delayed_id = user_data[user_id].get("delayed_request_id")
        if delayed_id:
            selected_full = [corp_code_to_full[code] for code in new_corps if code in corp_code_to_full]
            selected_uuids = [corp_full_to_uuid[full] for full in selected_full if full in corp_full_to_uuid]
            db_handler.update_delayed_request_corps(delayed_id, selected_uuids)
            await show_request_details(update, context)
            return
    request_uuid = user_data[user_id].get("request_uuid")
    if not request_uuid:
        await query.edit_message_text("Заявка не найдена.")
        return
    selected_full = [corp_code_to_full[code] for code in new_corps if code in corp_code_to_full]
    selected_uuids = [corp_full_to_uuid[full] for full in selected_full if full in corp_full_to_uuid]
    updated_html = eu_handler.session.get(f"https://eu.bmstu.ru/skud/requests/uuid/{request_uuid}/ok").text
    details = eu_handler.parse_request_details(updated_html)
    purpose = details.get("purpose", "участие в совещании")
    org_name = details.get("org_name", 'Региональный учебно-научный центр "Безопасность"')
    ok = eu_handler.edit_request(request_uuid, new_date, purpose, org_name, "", selected_uuids)
    if ok:
        await show_request_details(update, context)
    else:
        await query.edit_message_text("Ошибка при редактировании корпусов заявки.")


# ===== Отправка заявки и удаление, навигация =====
async def submit_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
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
        visitors = details.get("visitors", [])
        visitors_text = "\n".join("👤 " + v for v in visitors) if visitors else "нет"
        text = (
            f"Номер заявки: {details.get('number', 'не найден')}\n"
            f"Статус: {details.get('status', 'не найден')}\n"
            f"Дата посещения: {details.get('visit_date', 'не найдена')}\n"
            f"Дата создания: {details.get('creation_date', 'не найдена')}\n"
            f"Корпуса: {details.get('facility', 'не указаны')}\n"
            f"Цель визита: {details.get('purpose', 'не указана')}\n"
            f"Посетители:\n{visitors_text}"
        )
        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")]]
            )
        )
    else:
        await query.edit_message_text("Ошибка при отправке заявки на согласование.")


async def delete_visitor_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    mapping = user_data[user_id].get("visitor_mapping", {})
    if not mapping:
        await query.edit_message_text(
            "Нет посетителей для удаления.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")],
                [InlineKeyboardButton("Главное меню", callback_data="go_back")]
            ])
        )
        return
    buttons = []
    for fio, person_id in mapping.items():
        buttons.append([InlineKeyboardButton(f"Удалить {fio}", callback_data=f"delete_visitor:{person_id}")])
    buttons.append([InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")])
    buttons.append([InlineKeyboardButton("Главное меню", callback_data="go_back")])
    await query.edit_message_text("Выберите посетителя для удаления:", reply_markup=InlineKeyboardMarkup(buttons))

async def pick_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработка выбора даты из списка.
    В данном варианте вызывается при выборе даты через callback с префиксом "pick_date:".
    Функция извлекает дату, сохраняет её в сессии (user_data) и запускает показ меню выбора корпусов.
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
    user_data[user_id]["corps"] = []
    await query.edit_message_reply_markup(reply_markup=None)
    await show_corps_menu(query, user_id)


async def find_request_by_number(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    При выборе заявки (в разделе "Мои заявки") функция ищет заявку по номеру,
    а затем выводит краткое резюме заявки с кнопками "Редактировать" и "Главное меню".
    """
    query = update.callback_query
    await query.answer()
    req_number = query.data.split(":", 1)[1]
    result = eu_handler.find_request_by_number(req_number)
    if not result:
        await query.edit_message_text(
            "Заявка не найдена.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Главное меню", callback_data="go_back")]])
        )
        return
    persons_list = result.persons if result.persons else []
    persons_text = "\n".join("👤 " + p for p in persons_list) if persons_list else "нет"
    text = (
        f"Статус: {result.status}\n"
        f"Дата посещения: {result.visit_date}\n"
        f"Дата создания: {result.creation_date}\n"
        f"Корпуса: {result.facility}\n"
        f"Цель визита: {result.purpose}\n"
        f"На кого:\n{persons_text}"
    )
    keyboard = [
        [InlineKeyboardButton("Редактировать", callback_data="show_request_details")],
        [InlineKeyboardButton("Главное меню", callback_data="go_back")]
    ]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def delete_visitor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = user_data[user_id]
    person_id = query.data.split(":", 1)[1]

    visit_date_str = data.get("visit_date")
    admit_start = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
    days_left = (admit_start - date.today()).days

    mapping = user_data[user_id].get("visitor_mapping", {})
    for fio, pid in list(mapping.items()):
        if pid == person_id:
            del mapping[fio]
    visitor_list = list(mapping.keys())
    data["visitors"] = visitor_list

    if days_left > 7:
        delayed_id = data.get("delayed_request_id")
        if delayed_id:
            db_handler.update_delayed_request_visitors(delayed_id, visitor_list)
        await query.edit_message_text(
            "Посетитель удалён (отложенная заявка).",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")],
                [InlineKeyboardButton("Главное меню", callback_data="go_back")]
            ])
        )
    else:
        request_uuid = data.get("request_uuid")
        if not request_uuid:
            await query.edit_message_text("Заявка не найдена.")
            return
        ok = eu_handler.delete_visitor(request_uuid, person_id)
        if ok:
            db_id = data.get("db_request_id")
            if db_id:
                visitors_str = "\n".join("👤 " + v for v in visitor_list)
                db_handler.update_pass_request_visitors(db_id, visitors_str)
            await query.edit_message_text(
                "Посетитель удалён.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")],
                    [InlineKeyboardButton("Главное меню", callback_data="go_back")]
                ])
            )
        else:
            await query.edit_message_text(
                "Ошибка удаления посетителя.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")],
                    [InlineKeyboardButton("Главное меню", callback_data="go_back")]
                ])
            )
        if mapping:
            await delete_visitor_menu(update, context)
        else:
            await query.edit_message_text(
                "Все посетители удалены.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("Сведения по заявке",
                                          callback_data="show_request_details")],
                    [InlineKeyboardButton("Главное меню",
                                          callback_data="go_back")]
                ])
            )

async def delete_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = user_data.get(user_id, {})
    request_uuid = data.get("request_uuid")
    delayed_id = data.get("delayed_request_id")

    if request_uuid:
        # Удаление обычной заявки
        ok = eu_handler.delete_request(request_uuid)
        if ok:
            db_number = data.get("number")
            if db_number:
                db_handler.delete_pass_request_by_number(db_number, user_id)
            await query.edit_message_text(
                "Заявка удалена.",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Главное меню", callback_data="go_back")]])
            )
            user_data[user_id] = {}
        else:
            await query.edit_message_text(
                "Ошибка при удалении заявки.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")],
                    [InlineKeyboardButton("Главное меню", callback_data="go_back")]
                ])
            )
    elif delayed_id:
        # Удаление отложенной заявки
        db_handler.delete_delayed_request(delayed_id)
        await query.edit_message_text(
            "Отложенная заявка удалена.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Главное меню", callback_data="go_back")]])
        )
        user_data[user_id] = {}
    else:
        await query.edit_message_text(
            "Заявка не найдена.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")],
                [InlineKeyboardButton("Главное меню", callback_data="go_back")]
            ])
        )

# === ЗАМЕНИТЕ ВЕСЬ bulk_select ===
async def bulk_select(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.split(":")
    if len(parts) < 3:
        await query.edit_message_text("Неверные данные.")
        return

    index = int(parts[1])
    visitor_id = parts[2]
    user_id = query.from_user.id
    visitor_name = user_data[user_id]["bulk_list"][index]

    suggestions = eu_handler.search_visitors_by_api(visitor_name)
    visitor_label = next(
        (s.get("label", visitor_name).split(",")[0] for s in suggestions
         if s.get("person_id") == visitor_id),
        visitor_name
    )

    visit_date = datetime.strptime(user_data[user_id]["visit_date"], "%Y-%m-%d").date()
    days_left = (visit_date - date.today()).days

    # --- добавляем в заявку / mapping / БД -----------------------------------
    if days_left > 7:          # отложенная
        user_data[user_id].setdefault("visitor_mapping", {})[visitor_label] = visitor_id
        visitor_list = list(user_data[user_id]["visitor_mapping"].keys())
        user_data[user_id]["visitors"] = visitor_list
        if delayed := user_data[user_id].get("delayed_request_id"):
            db_handler.update_delayed_request_visitors(delayed, visitor_list)
        await query.edit_message_text(f"Добавлен (отложенная): {visitor_label}")
        user_data[user_id].setdefault("bulk_added", []).append(visitor_label)
    else:                       # обычная
        request_uuid = user_data[user_id].get("request_uuid")
        if not request_uuid:
            await query.edit_message_text("Не найден uuid заявки.")
            return
        if eu_handler.add_visitor_by_id(request_uuid, visitor_id):
            # критично!  — пишем в mapping, чтобы меню удаления работало
            user_data[user_id].setdefault("visitor_mapping", {})[visitor_label] = visitor_id
            visitor_list = list(user_data[user_id]["visitor_mapping"].keys())
            user_data[user_id]["visitors"] = visitor_list
            if db_id := user_data[user_id].get("db_request_id"):
                db_handler.update_pass_request_visitors(
                    db_id, "\n".join("👤 " + v for v in visitor_list)
                )
            await query.edit_message_text(f"Добавлен: {visitor_label}")
            user_data[user_id].setdefault("bulk_added", []).append(visitor_label)
        else:
            await query.edit_message_text("Ошибка добавления посетителя.")

    # --- переходим к следующему в списке -------------------------------------
    user_data[user_id]["bulk_index"] = index + 1
    await process_bulk_next_visitor(update, context, user_id)

# === ЗАМЕНИТЕ ВЕСЬ bulk_register ===
async def bulk_register(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.split(":")
    if len(parts) < 2:
        await query.edit_message_text("Неверные данные.")
        return

    index = int(parts[1])
    user_id = query.from_user.id
    visitor_name = user_data[user_id]["bulk_list"][index]
    fio = visitor_name.split()

    if len(fio) < 2:
        await query.edit_message_text("Неверный формат ФИО.")
        user_data[user_id]["bulk_index"] = index + 1
        await process_bulk_next_visitor(update, context, user_id)
        return

    lastname, firstname = fio[0], fio[1]
    middlename = fio[2] if len(fio) > 2 else ""

    if not eu_handler.create_visitor(lastname, firstname, middlename):
        await query.edit_message_text("Ошибка регистрации нового посетителя.")
        return

    # подождём секунду, чтобы вновь созданный человек появился в поиске
    await asyncio.sleep(1)
    suggestions = eu_handler.search_visitors_by_api(visitor_name)
    if not suggestions:
        await query.edit_message_text("Не удалось найти нового посетителя в базе.")
        return

    visitor = next(
        (s for s in suggestions if s.get("label", "").split(",")[0].strip().lower() == visitor_name.lower()),
        suggestions[0]
    )
    visitor_id = visitor.get("person_id")
    visitor_label = visitor.get("label", visitor_name).split(",")[0]

    visit_date = datetime.strptime(user_data[user_id]["visit_date"], "%Y-%m-%d").date()
    days_left = (visit_date - date.today()).days

    if days_left > 7:          # отложенная
        user_data[user_id].setdefault("visitor_mapping", {})[visitor_label] = visitor_id
        visitor_list = list(user_data[user_id]["visitor_mapping"].keys())
        user_data[user_id]["visitors"] = visitor_list
        if delayed := user_data[user_id].get("delayed_request_id"):
            db_handler.update_delayed_request_visitors(delayed, visitor_list)
        await query.edit_message_text(f"Зарегистрирован и добавлен (отложенная): {visitor_label}")
        user_data[user_id].setdefault("bulk_added", []).append(visitor_label)
    else:                      # обычная
        request_uuid = user_data[user_id].get("request_uuid")
        if not request_uuid:
            await query.edit_message_text("Не найден uuid заявки.")
            return
        if eu_handler.add_visitor_by_id(request_uuid, visitor_id):
            user_data[user_id].setdefault("visitor_mapping", {})[visitor_label] = visitor_id
            visitor_list = list(user_data[user_id]["visitor_mapping"].keys())
            user_data[user_id]["visitors"] = visitor_list
            if db_id := user_data[user_id].get("db_request_id"):
                db_handler.update_pass_request_visitors(
                    db_id, "\n".join("👤 " + v for v in visitor_list)
                )
            await query.edit_message_text(f"Зарегистрирован и добавлен: {visitor_label}")
            user_data[user_id].setdefault("bulk_added", []).append(visitor_label)
        else:
            await query.edit_message_text("Ошибка добавления зарегистрированного посетителя.")

    user_data[user_id]["bulk_index"] = index + 1
    await process_bulk_next_visitor(update, context, user_id)

async def bulk_skip(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.split(":")
    if len(parts) < 2:
        await query.edit_message_text("Неверные данные.")
        return
    index = int(parts[1])
    user_id = query.from_user.id
    await query.edit_message_text(f"Посетитель пропущен: {user_data[user_id]['bulk_list'][index]}")
    user_data[user_id]["bulk_index"] = index + 1
    await process_bulk_next_visitor(update, context, user_id)

async def smart_check_delayed_requests(context):
    now = datetime.now()
    global next_window

    if next_window["start"] <= now <= next_window["end"]:
        await check_delayed_requests_periodically()

        # После выполнения создаём новое окно
        base_hour = random.randint(8, 11)  # Старт 8–11
        start_minute = random.randint(0, 59)
        start_time = datetime.combine(date.today(), time(hour=base_hour, minute=start_minute))

        # Окончание окна не более чем через 1 час
        end_time = start_time + timedelta(minutes=random.randint(30, 59))
        end_time = min(end_time, datetime.combine(date.today(), time(hour=12)))

        next_window["start"] = start_time
        next_window["end"] = end_time

        logging.info(f"🔁 Установлено новое рабочее окно: {next_window['start'].time()} — {next_window['end'].time()}")

def main():
    application = ApplicationBuilder().token(BOT_TOKEN).build()
    # Начальное значение для рандомного рабочего окна (например, в первые 8:00–12:00 — проверка каждые 20 минут)
    application.job_queue.run_repeating(
        lambda ctx: asyncio.create_task(smart_check_delayed_requests(ctx)),
        interval=1200,  # 20 минут
        first=0
    )
    application.add_handler(CommandHandler("start", start))
    # Создание заявки
    application.add_handler(CallbackQueryHandler(start_request, pattern="^start_request$"))
    application.add_handler(CallbackQueryHandler(pick_date, pattern="^pick_date:"))
    application.add_handler(CallbackQueryHandler(toggle_corp, pattern="^toggle_corp:"))
    application.add_handler(CallbackQueryHandler(finish_corps, pattern="^finish_corps$"))
    # Работа с посетителями
    application.add_handler(CallbackQueryHandler(add_visitor_autocomplete, pattern="^add_visitor_autocomplete$"))
    application.add_handler(CallbackQueryHandler(find_request_by_number, pattern="^find_request_by_number$"))
    application.add_handler(CallbackQueryHandler(confirm_add_visitor, pattern="^confirm_add:"))
    application.add_handler(CallbackQueryHandler(decline_add_visitor, pattern="^decline_add$"))
    application.add_handler(CallbackQueryHandler(confirm_create_new_visitor, pattern="^confirm_create_new$"))
    application.add_handler(CallbackQueryHandler(decline_create_new_visitor, pattern="^decline_create_new$"))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_input))
    # Раздел "Мои заявки"
    application.add_handler(CallbackQueryHandler(show_my_requests, pattern="^my_requests$"))
    application.add_handler(CallbackQueryHandler(search_request, pattern="^search_request:"))
    # Редактирование заявки – полное меню
    application.add_handler(CallbackQueryHandler(show_request_details, pattern="^show_request_details(:\\d+)?$"))
    application.add_handler(CallbackQueryHandler(modify_visitors, pattern="^modify_visitors$"))
    # Изменение даты
    application.add_handler(CallbackQueryHandler(start_edit_request_date, pattern="^start_edit_request_date$"))
    application.add_handler(CallbackQueryHandler(edit_date_update, pattern="^edit_date_update:"))
    application.add_handler(CallbackQueryHandler(edit_date_confirm, pattern="^edit_date_confirm$"))
    # Изменение корпусов
    application.add_handler(CallbackQueryHandler(start_edit_request_corp, pattern="^start_edit_request_corp$"))
    application.add_handler(CallbackQueryHandler(edit_toggle_corp, pattern="^edit_toggle_corp:"))
    application.add_handler(CallbackQueryHandler(edit_corps_done, pattern="^edit_corps_done$"))
    # Отправка и удаление заявки, навигация
    application.add_handler(CallbackQueryHandler(submit_request, pattern="^submit_request$"))
    application.add_handler(CallbackQueryHandler(delete_visitor_menu, pattern="^delete_visitor_menu$"))
    application.add_handler(CallbackQueryHandler(delete_visitor, pattern="^delete_visitor:"))
    application.add_handler(CallbackQueryHandler(delete_request, pattern="^delete_request$"))
    application.add_handler(CallbackQueryHandler(go_back, pattern="^go_back$"))
    # Пакетное добавление посетителей
    application.add_handler(CallbackQueryHandler(start_bulk_add, pattern="^add_visitors_list$"))
    application.add_handler(CallbackQueryHandler(bulk_select, pattern="^bulk_select:"))
    application.add_handler(CallbackQueryHandler(bulk_register, pattern="^bulk_register:"))
    application.add_handler(CallbackQueryHandler(bulk_skip, pattern="^bulk_skip:"))
    # Обработчик календаря для выбора даты
    application.add_handler(CallbackQueryHandler(process_calendar_callback, pattern="^(DAY|PREV-MONTH|NEXT-MONTH|IGNORE);"))
    application.run_polling(drop_pending_updates=True)

# ===== Умная периодическая проверка отложенных заявок с рабочими окнами =====
next_window = {
    "start": datetime.combine(date.today(), time(hour=8)),
    "end": datetime.combine(date.today(), time(hour=12))
}

# ===== Периодическая проверка отложенных заявок =====
async def check_delayed_requests_periodically():

    current_hour = datetime.now().hour
    if current_hour < 8 or current_hour > 12:
        logging.info("check_delayed_requests_periodically: вне рабочего окна 11-15.")
        return
    try:
        delayed_requests = db_handler.get_delayed_requests_from_db()
        today = date.today()
        for request in delayed_requests:
            visit_date_str = request["visit_date"]
            visit_date = datetime.strptime(visit_date_str, "%Y-%m-%d").date() if "-" in visit_date_str else datetime.strptime(visit_date_str, "%d.%m.%Y").date()
            days_left = (visit_date - today).days
            if days_left <= 7:
                selected_uuids = request["request_data"].get("corps", [])
                user_id = request["telegram_id"]
                success, html_answer = eu_handler.create_real_pass_request(visit_date, selected_uuids)
                if not success or not html_answer:
                    logging.info("Ошибка при создании заявки из отложенной!")
                    return
                if success and html_answer:
                    match = re.search(r"/skud/requests/uuid/([0-9a-f-]+)/ok", html_answer)
                    if not match:
                        match = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", html_answer)
                    if match:
                        request_uuid = match.group(1)
                        eu_handler.open_request_page(request_uuid)
                        details = eu_handler.parse_request_details(html_answer)
                        visitors_list = request["request_data"].get("visitors", [])
                        for vis in visitors_list:
                            suggestions = eu_handler.search_visitors_by_api(vis)
                            if suggestions:
                                visitor_data = suggestions[0]
                                visitor_id = visitor_data.get("person_id")
                                ok = eu_handler.add_visitor_by_id(request_uuid, visitor_id)
                                logging.info(f"Пользователь с visitor_id = {visitor_id} успешно добавлен в заявку.")
                        ok = eu_handler.submit_request(request_uuid)
                        visitors_text = "\n".join("👤 " + v for v in visitors_list)
                        corps_names = [k for k, v in corp_full_to_uuid.items() if v in selected_uuids]
                        full_name = visitors_text or "—"
                        db_handler.create_pass_request_in_db(
                            details["number"],
                            details["visit_date"],
                            ", ".join(corps_names),
                            visitors_text,
                            details["status"],
                            "участие в совещании",
                            user_id
                        )
                        db_handler.delete_delayed_request(request["id"])
                        logging.info(f"Отложенная заявка {request_uuid} успешно отправлена.")
                    else:
                        logging.warning(f"Не удалось извлечь uuid при автосоздании заявки id={user_id}")
    except Exception as e:
        logging.error(f"Ошибка проверки отложенных заявок: {e}")

async def try_convert_delayed_request(request_id: int):
    try:
        request = db_handler.get_delayed_request_by_db_id(request_id)
        if not request:
            logging.warning(f"Отложенная заявка id={request_id} не найдена.")
            return
        visit_date_str = request["visit_date"]
        visit_date = datetime.strptime(visit_date_str, "%Y-%m-%d").date() if "-" in visit_date_str else datetime.strptime(visit_date_str, "%d.%m.%Y").date()
        selected_uuids = request["request_data"].get("corps", [])
        user_id = request["telegram_id"]
        success, html_answer = eu_handler.create_real_pass_request(visit_date, selected_uuids)
        if not success or not html_answer:
            logging.info("Ошибка при создании заявки из отложенной!")
            return
        if success and html_answer:
            match = re.search(r"/skud/requests/uuid/([0-9a-f-]+)/ok", html_answer) or \
                    re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", html_answer)
            if match:
                request_uuid = match.group(1)
                eu_handler.open_request_page(request_uuid)
                details = eu_handler.parse_request_details(html_answer)
                visitors_list = request["request_data"].get("visitors", [])
                for vis in visitors_list:
                    suggestions = eu_handler.search_visitors_by_api(vis)
                    if suggestions:
                        visitor_data = suggestions[0]
                        visitor_id = visitor_data.get("person_id")
                        ok = eu_handler.add_visitor_by_id(request_uuid, visitor_id)
                        logging.info(f"Пользователь с visitor_id = {visitor_id} успешно добавлен в заявку.")
                visitors_text = "\n".join("👤 " + v for v in visitors_list)
                corps_names = [k for k, v in corp_full_to_uuid.items() if v in selected_uuids]
                full_name = visitors_text or "—"
                db_handler.create_pass_request_in_db(
                    details["number"],
                    details["visit_date"],
                    ", ".join(corps_names),
                    visitors_text,
                    details["status"],
                    "участие в совещании",
                    user_id
                )
                db_handler.delete_delayed_request(request["id"])
                logging.info(f"Отложенная заявка {request_id} успешно отправлена.")
            else:
                logging.warning(f"Не удалось извлечь uuid при автосоздании заявки id={request_id}")
    except Exception as e:
        logging.error(f"Ошибка автосоздания отложенной заявки {request_id}: {e}")

if __name__ == "__main__":
    main()



