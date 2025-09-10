#!/usr/bin/env python3
"""
🤖 *PassesBot* - Система управления заявками на пропуск

📋 *Функционал:*
  ✨ Создание заявки (выбор даты и корпусов)
  ✏️ Редактирование заявки (дата, корпуса, посетители)
  👥 Добавление/удаление посетителей с автокомплитом
  📤 Отправка заявки на согласование
  🗑️ Удаление заявки
  📊 Просмотр сведений по заявке
  📦 Пакетное добавление посетителей
  ⏰ Отложенные заявки (автоматическое создание)

🎯 *Особенности:*
  • Интуитивный интерфейс с эмодзи
  • Автоматическое переподключение к EU
  • Подробное логирование операций
  • Админ-панель для супервайзеров
  • Поддержка регулярных заявок

🔧 *Технологии:*
  • Python 3.12
  • python-telegram-bot
  • PostgreSQL
  • BeautifulSoup4
  • Requests

📝 *Версия:* 2.0.0
👨‍💻 *Разработчик:* AI Assistant
"""

import logging
import random
import os
import asyncio
import re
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
from ldap_auth import fetch_given_name, fetch_display_name, is_user_in_group
# Импорт календаря для выбора даты (inline‑календарь)
from telegramcalendar_2 import create_new_calendar
from telegramcalendar_1 import create_calendar
from constants import *


# Токен бота
BOT_TOKEN = os.environ.get("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN environment variable is required")

# Хранение данных сессии пользователей
user_data = {}

def clear_user_data(user_id: int):
    """
    Полностью очищает данные пользователя.
    Используется при начале новой заявки или возврате в главное меню.
    """
    user_data[user_id] = {}
    logging.info(f"Данные пользователя {user_id} очищены")

# Настройка красивого логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - 🤖 %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

# Список супервайзеров (ID пользователей с правами администратора)
# Получить ID можно из переменной окружения SUPERVISOR_IDS (через запятую)
# или добавить временно вывод ID в сообщение об ошибке прав
SUPERVISOR_IDS = os.environ.get("SUPERVISOR_IDS", "")
SUPERVISORS = [int(id.strip()) for id in SUPERVISOR_IDS.split(",") if id.strip()] if SUPERVISOR_IDS else []

# Инициализация обработчика заявок
eu_handler = EUHandler()


def is_supervisor(user_id: int) -> bool:
    """Проверяет, является ли пользователь супервайзером"""
    return user_id in SUPERVISORS


def get_user_display_name(user_id: int) -> str:
    """Получает displayName пользователя из LDAP для админки"""
    try:
        display_name = fetch_display_name(user_id)
        return display_name if display_name else f"Пользователь {user_id}"
    except Exception as e:
        logging.warning(f"Ошибка получения displayName для {user_id}: {e}")
        return f"Пользователь {user_id}"


def _create_admin_back_keyboard() -> InlineKeyboardMarkup:
    """Создает стандартную клавиатуру с кнопкой 'Назад' для админки"""
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("🔙 Назад", callback_data="admin_menu")
    ]])


def _create_admin_navigation_keyboard() -> InlineKeyboardMarkup:
    """Создает клавиатуру навигации для админки"""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔙 Назад", callback_data="admin_menu")],
        [InlineKeyboardButton("📊 Все заявки", callback_data="admin_all_requests")]
    ])


def _create_main_menu_keyboard(user_id: int) -> InlineKeyboardMarkup:
    """Создает клавиатуру главного меню с учетом прав пользователя"""
    keyboard = [
        [InlineKeyboardButton("📝 Создать заявку", callback_data="start_request")],
        [InlineKeyboardButton("🔍 Найти заявку по номеру", callback_data="find_requests_by_number")],
        [InlineKeyboardButton("📋 Мои заявки", callback_data="my_requests")]
    ]
    
    # Добавляем кнопку админки для супервайзеров
    if is_supervisor(user_id):
        keyboard.append([InlineKeyboardButton("⚙️ Админ-меню", callback_data="admin_menu")])
    
    return InlineKeyboardMarkup(keyboard)


async def add_visitor_to_request(user_id: int, visitor_label: str, visitor_id: str, is_delayed: bool = False) -> bool:
    """
    Добавляет посетителя в заявку (обычную или отложенную).
    
    Args:
        user_id: ID пользователя
        visitor_label: Имя посетителя для отображения
        visitor_id: ID посетителя в системе
        is_delayed: True для отложенной заявки, False для обычной
    
    Returns:
        bool: True если добавление прошло успешно
    """
    # Обновляем данные пользователя
    user_data[user_id].setdefault(VISITOR_MAPPING, {})[visitor_label] = visitor_id
    visitor_list = list(user_data[user_id][VISITOR_MAPPING].keys())
    user_data[user_id][VISITORS] = visitor_list
    
    if is_delayed:
        # Для отложенной заявки
        if delayed_id := user_data[user_id].get(DELAYED_REQUEST_ID):
            db_handler.update_delayed_request_visitors(delayed_id, visitor_list)
        return True
    
    # Для обычной заявки
    request_uuid = user_data[user_id].get(REQUEST_UUID)
    if not request_uuid:
        return False
    
    if not eu_handler.add_visitor_by_id(request_uuid, visitor_id):
        return False
    
    # Обновляем базу данных
    if db_id := user_data[user_id].get(DB_REQUEST_ID):
        visitors_str = "\n".join("👤 " + v for v in visitor_list)
        db_handler.update_pass_request_visitors(db_id, visitors_str)
    
    return True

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


async def show_main_menu(query):
    await query.edit_message_text(
        "🏠 *Главное меню*\n\nВыберите нужное действие:",
        reply_markup=_create_main_menu_keyboard(query.from_user.id),
        parse_mode='Markdown'
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    given_name = fetch_given_name(user_id)
    if not given_name or not is_user_in_group(user_id):
        await update.message.reply_text(
            f"Извините, у вас нет прав работать с ботом (вы не состоите в группе BotUser). Ваш telegram id: {user_id}"
        )
        return

    user_data.pop(user_id, None)
    user_data[user_id] = {}

    greet = f"👋 *Добро пожаловать, {given_name}!*\n\n🎯 Система управления заявками на пропуск готова к работе.\n\nВыберите нужное действие:"
    reply_markup = _create_main_menu_keyboard(user_id)

    if update.message:
        await update.message.reply_text(greet, reply_markup=reply_markup, parse_mode='Markdown')
    else:
        await update.callback_query.edit_message_text(greet, reply_markup=reply_markup, parse_mode='Markdown')



async def create_request_entrypoint(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    
    # Очищаем данные от предыдущих заявок при начале создания новой
    clear_user_data(user_id)
    
    keyboard = [
        [InlineKeyboardButton("📄 Разовая заявка", callback_data=SINGLE_REQUEST)],
        [InlineKeyboardButton("🗓️ Регулярная заявка", callback_data=REGULAR_REQUEST)],
        [InlineKeyboardButton("🔙 Назад", callback_data="go_back")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(
        "📋 *Создание заявки*\n\nВыберите тип заявки:",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )



# Новый обработчик выбора типа заявки (single/regular)
async def handle_request_type_selection(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == SINGLE_REQUEST:
        await start_single_request(update, context)
    elif data == REGULAR_REQUEST:
        await start_regular_request(update, context)


# Заглушка для одиночной заявки
async def start_single_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    
    # Очищаем данные от предыдущих заявок
    clear_user_data(user_id)
    user_data[user_id][REQUEST_TYPE] = SINGLE_REQUEST
    
    await query.edit_message_text(
        "📅 *Разовая заявка*\n\nВыберите дату посещения:",
        reply_markup=create_calendar(),
        parse_mode='Markdown'
    )

# Заглушка для регулярной заявки
async def start_regular_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    
    # Очищаем данные от предыдущих заявок
    clear_user_data(user_id)
    user_data[user_id][REQUEST_TYPE] = REGULAR_REQUEST
    user_data[user_id][VISITE_DATE] = []

    await query.edit_message_text(
        "🗓️ *Регулярная заявка*\n\nВыберите даты посещения:",
        reply_markup=create_new_calendar(),
        parse_mode='Markdown'
    )

async def single_request_calendar_callback(update:Update):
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

async def regular_request_calendar_callback(update:Update):
    query = update.callback_query
    data = query.data  # Формат: ACTION;year;month;day
    action, year, month, day = data.split(";")
    year, month, day = int(year), int(month), int(day)
    user_id = query.from_user.id
    if not user_data[user_id][VISITE_DATE]:
        user_data[user_id][VISITE_DATE] = []
    if action == "IGNORE":
        await query.answer()
    elif action == "DAY":
        visit_date = datetime(year, month, day).date()
        choosed_visit_date= visit_date.strftime("%Y-%m-%d")
        if choosed_visit_date in user_data[user_id][VISITE_DATE]:
            user_data[user_id][VISITE_DATE].remove(choosed_visit_date)
        else:
            user_data[user_id][VISITE_DATE].append(visit_date.strftime("%Y-%m-%d"))
        await query.edit_message_text("Выберите дату посещения:", reply_markup=create_new_calendar(selected_dates=set(user_data[user_id][VISITE_DATE])))
    elif action == "PREV-MONTH":
        current = datetime(year, month, 1)
        prev = current - timedelta(days=1)
        await query.edit_message_reply_markup(reply_markup=create_new_calendar(prev.year, prev.month, selected_dates=set(user_data[user_id][VISITE_DATE])))
    elif action == "NEXT-MONTH":
        current = datetime(year, month, 1)
        next_date = current + timedelta(days=31)
        await query.edit_message_reply_markup(reply_markup=create_new_calendar(next_date.year, next_date.month, selected_dates=set(user_data[user_id][VISITE_DATE])))
    else:
        await query.answer("Something went wrong!")


# Обработка выбора даты из календаря
async def process_calendar_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    data = query.data  # Формат: ACTION;year;month;day
    action, year, month, day = data.split(";")
    year, month, day = int(year), int(month), int(day)
    if user_data[user_id][REQUEST_TYPE] == SINGLE_REQUEST:
        await single_request_calendar_callback(update)
    else:
        await regular_request_calendar_callback(update)

# Хендлер для "Готово" — продолжает создание заявки, используя список дат
async def calendar_done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    visit_dates = user_data.get(user_id, {}).get(VISITE_DATE, [])
    if not visit_dates:
        await query.edit_message_text("Вы не выбрали ни одной даты.")
        return
    # TODO - добавить обработчик выбора одной даты

    # Для совместимости с остальной логикой: используем только первую дату как visit_date
    user_data[user_id][VISITE_DATES] = visit_dates
    user_data[user_id][VISITE_DATE] = visit_dates[0]

    #разделим даты на отложенные и неотложенные заявки
    from datetime import date as _date
    from datetime import datetime as dt
    dates = user_data[user_id][VISITE_DATES]
    today = _date.today()
    non_delayed_dates = [d for d in dates if (dt.strptime(d, "%Y-%m-%d").date() - today).days <= 7]
    delayed_dates = [d for d in dates if (dt.strptime(d, "%Y-%m-%d").date() - today).days > 7]
    user_data[user_id]["non_delayed_dates"] = non_delayed_dates
    user_data[user_id]["delayed_dates"] = delayed_dates

    # Можно добавить доп. обработку, если нужно поддерживать несколько дат сразу
    # Очищаем временный список дат, если требуется
    await query.edit_message_text(f"Вы выбрали даты: {', '.join(visit_dates)}")
    # Переходим к выбору корпусов
    user_data[user_id][CORPS] = []
    #await show_corps_menu(query, user_id)
    await start_bulk_add(update, context)


async def show_corps_menu(query, user_id):
    buttons = []
    for code, full_name in corp_code_to_full.items():
        label = f"✅ {full_name}" if code in user_data[user_id].get(CORPS, []) else f"⬜ {full_name}"
        buttons.append([InlineKeyboardButton(label, callback_data=f"toggle_corp:{code}")])
    buttons.append([InlineKeyboardButton("✅ Готово", callback_data="finish_corps")])
    buttons.append([InlineKeyboardButton("🔙 Назад", callback_data="go_back")])
    selected = [corp_code_to_full[code] for code in user_data[user_id].get(CORPS, []) if code in corp_code_to_full]
    
    selected_text = ", ".join(selected) if selected else "—"
    text = f"🏢 *Выбор корпусов*\n\nВыберите корпуса для посещения (можно несколько):\n\n📋 *Выбрано:* {selected_text}"
    
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode='Markdown')


async def toggle_corp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    code = query.data.split(":", 1)[1]
    if CORPS not in user_data[user_id]:
        user_data[user_id][CORPS] = []
    if code in user_data[user_id][CORPS]:
        user_data[user_id][CORPS].remove(code)
    else:
        user_data[user_id][CORPS].append(code)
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
    if not user_data.get(user_id, {}).get(CORPS):
        # показываем alert и остаёмся в меню выбора корпусов
        await query.answer("⚠️ Сначала выберите хотя бы один корпус.", show_alert=True)
        return

    # --- Регулярная заявка: отдельная обработка ---
    if data.get(REQUEST_TYPE) == REGULAR_REQUEST:
        # Сразу показываем сведения по заявке
        await show_request_details(update, context)
        return

    visit_date_str = data.get(VISITE_DATE)
    if not visit_date_str:
        await query.edit_message_text("❌ *Ошибка:* Дата не указана.")
        return
    try:
        admit_start = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
    except Exception:
        await query.edit_message_text("❌ *Ошибка:* Неверный формат даты.")
        return

    selected_full = [corp_code_to_full[code] for code in data.get(CORPS, []) if code in corp_code_to_full]
    selected_uuids = [corp_full_to_uuid[full] for full in selected_full if full in corp_full_to_uuid]

    # Если до визита осталось <= 7 дней – создаём заявку сразу
    if (admit_start - date.today()).days <= 7:
        success, html_answer = eu_handler.create_real_pass_request(admit_start, selected_uuids)
        if not success or not html_answer:
            await query.edit_message_text("❌ *Ошибка при создании заявки!*\n\nПопробуйте позже или обратитесь к администратору.")
            return
        request_uuid = eu_handler.extract_uuid_from_html(html_answer)
        if not request_uuid:
            await query.edit_message_text("❌ *Ошибка:* Не удалось найти UUID заявки в ответе сервера.")
            logging.error(html_answer)
            return
        data[REQUEST_UUID] = request_uuid
        eu_handler.open_request_page(request_uuid)
        details = eu_handler.parse_request_details(html_answer)
        if not details.get(NUMBER) or not details.get(STATUS) or not details.get(VISITE_DATE):
            await query.edit_message_text("❌ *Ошибка:* Не удалось извлечь данные заявки (номер, статус или дату).")
            return
        data[NUMBER] = details[NUMBER]
        visit_purpose = "участие в совещании"
        visitors_text = "\n".join("👤 " + v for v in data.get(VISITORS, []))
        try:
            db_id = db_handler.create_pass_request_in_db(
                details[NUMBER],
                details[VISITE_DATE],
                ", ".join(selected_full),
                visitors_text,
                details[STATUS],
                visit_purpose,
                user_id
            )
        except Exception as e:
            logging.error("Ошибка сохранения заявки в БД: %s", e)
            await query.edit_message_text("Ошибка сохранения заявки в базе данных.")
            return
        data[DB_REQUEST_ID] = db_id
        
        # Сохраняем важные данные для отображения
        important_data = {
            REQUEST_TYPE: data.get(REQUEST_TYPE),
            REQUEST_UUID: data.get(REQUEST_UUID),
            DB_REQUEST_ID: data.get(DB_REQUEST_ID),
            NUMBER: data.get(NUMBER),
            VISITE_DATE: data.get(VISITE_DATE),
            CORPS: data.get(CORPS),
            VISITORS: data.get(VISITORS)
        }
        
        # Очищаем все данные пользователя
        clear_user_data(user_id)
        
        # Восстанавливаем только важные данные для отображения
        user_data[user_id].update(important_data)
        
        # Автоматически показываем сведения по заявке
        await show_request_details(update, context)
    else:
        # Отложенная заявка – данные сохраняются в БД для последующего создания.
        # При этом на сайте заявка ещё не создаётся, и uuid не получаем.

        request_payload = {
            VISITE_DATE: visit_date_str,
            CORPS: selected_uuids,
            VISITORS: data.get(VISITORS, []),
            "other_data": {}
        }
        delayed_request_id = db_handler.save_delayed_request(user_id, request_payload)

        data[DELAYED_REQUEST_ID] = delayed_request_id
        keyboard = [
            [InlineKeyboardButton("👥 Добавить посетителей", callback_data="add_visitors_list")],
            [InlineKeyboardButton("📋 Сведения по заявке", callback_data="show_request_details")],
            [InlineKeyboardButton("🔙 Главное меню", callback_data="go_back")]
        ]
        await query.edit_message_text(
            "⏰ *Заявка сохранена как отложенная*\n\n"
            "📅 Заявка будет автоматически создана, когда до посещения останется неделя.\n"
            "👥 Вы можете добавить посетителей или просмотреть сведения по заявке.",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )

async def create_request_on_server(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = user_data[user_id]
    all_dates = data.get(VISITE_DATES, [])
    created_ids = []

    selected_full = [corp_code_to_full[code] for code in data.get(CORPS, []) if code in corp_code_to_full]
    selected_uuids = [corp_full_to_uuid[full] for full in selected_full if full in corp_full_to_uuid]

    for date_str in all_dates:
        if date_str not in data:
            data[date_str] = {}
        admit_start = datetime.strptime(date_str, "%Y-%m-%d").date()
        if (admit_start - date.today()).days <= 7:
            success, html_answer = eu_handler.create_real_pass_request(admit_start, selected_uuids)
            if not success or not html_answer:
                await query.edit_message_text("Ошибка при создании заявки!")
                return
            request_uuid = eu_handler.extract_uuid_from_html(html_answer)
            if not request_uuid:
                await query.edit_message_text("Не удалось найти uuid заявки в ответе.")
                logging.error(html_answer)
                return
            data[REQUEST_UUID] = request_uuid
            eu_handler.open_request_page(request_uuid)
            details = eu_handler.parse_request_details(html_answer)
            if not details.get(NUMBER) or not details.get(STATUS) or not details.get(VISITE_DATE):
                await query.edit_message_text("Не удалось извлечь номер, статус или дату заявки.")
                return
            data[date_str][NUMBER] = details[NUMBER]
            visit_purpose = "участие в совещании"
            visitors_text = "\n".join("👤 " + v for v in data.get(VISITORS, []))
            try:
                db_id = db_handler.create_pass_request_in_db(
                    details[NUMBER],
                    details[VISITE_DATE],
                    ", ".join(selected_full),
                    visitors_text,
                    details[STATUS],
                    visit_purpose,
                    user_id
                )
            except Exception as e:
                logging.error("Ошибка сохранения заявки в БД: %s", e)
                await query.edit_message_text("Ошибка сохранения заявки в базе данных.")
                return
            data[DB_REQUEST_ID] = db_id
            # ===================================================================================================
            visitor_mapping = user_data[user_id].get(VISITOR_MAPPING, {})
            for visitor_label, visitor_id in visitor_mapping.items():
                if eu_handler.add_visitor_by_id(request_uuid, visitor_id):
                    user_data[user_id].setdefault(VISITOR_MAPPING, {})[visitor_label] = visitor_id
                    visitor_list = list(user_data[user_id][VISITOR_MAPPING].keys())
                    user_data[user_id][VISITORS] = visitor_list
                    if db_id := user_data[user_id].get(DB_REQUEST_ID):
                        db_handler.update_pass_request_visitors(
                            db_id, "\n".join("👤 " + v for v in visitor_list)
                        )
                    user_data[user_id].setdefault(BULK_ADDED, []).append(visitor_label)
        else:
            request_payload = {
                VISITE_DATE: date_str,
                CORPS: selected_uuids,
                VISITORS: data.get(VISITORS, []),
                "other_data": {}
            }
            delayed_request_id = db_handler.save_delayed_request(user_id, request_payload)
            created_ids.append(delayed_request_id)
    # Показываем итоговое меню с кнопками для дальнейших действий
    keyboard = [
        [InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")],
        [InlineKeyboardButton("Главное меню", callback_data="go_back")]
    ]
    await query.edit_message_text(
        "Создание заявок завершено. Выберите дальнейшее действие:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# ===== Обработка добавления посетителя =====
async def add_visitor_autocomplete(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user_data[user_id][STATE] = STATE_WAIT_PARTIAL_NAME
    await query.edit_message_text(
        "Введите часть ФИО (пример: Дротенко Алексей). Если посетитель не найден, Вам будет предложено зарегистрировать нового посетителя.",
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton("Назад к созданию заявки", callback_data="show_request_details")]])
    )


async def handle_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_chat.id
    text = update.message.text.strip()
    if user_id not in user_data:
        await update.message.reply_text("Сессия потеряна. Используйте /start")
        return
    state = user_data[user_id].get(STATE)
    if state == STATE_BULK_WAIT_LIST:
        lines = text.splitlines()
        if not lines:
            await update.message.reply_text("Список пуст.")
            return
        user_data[user_id][BULK_LIST] = [line.strip() for line in lines if line.strip()]
        user_data[user_id][BULK_INDEX] = 0
        user_data[user_id][BULK_ADDED] = []
        await process_bulk_next_visitor(update, context, user_id)
        return
    if state == STATE_WAIT_PARTIAL_NAME:
        visit_date_str = user_data[user_id].get(VISITE_DATE)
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
                visitor_id = visitor_data.get(PERSON_ID)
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
                user_data[user_id][PENDING_VISITOR] = visitor_data
            else:
                parts = text.split()
                if len(parts) >= 3:
                    # Если введено полное ФИО, пытаемся создать посетителя
                    user_data[user_id][PENDING_NEW_VISITOR] = text
                    user_data[user_id][STATE] = STATE_CREATE_NEW_VISITOR
                    # Автоматически создаем посетителя
                    lastname, firstname = parts[0], parts[1]
                    middlename = parts[2] if len(parts) >= 3 else ""
                    ok = eu_handler.create_visitor(lastname, firstname, middlename)
                    if ok:
                        await asyncio.sleep(1)
                        suggestions = eu_handler.search_visitors_by_api(text)
                        if suggestions:
                            visitor = next(
                                (s for s in suggestions if s.get("label", "").split(",")[0].strip().lower() == text.lower()),
                                suggestions[0])
                            visitor_id = visitor.get(PERSON_ID)
                            visitor_label = visitor.get("label", text).split(",")[0]
                            
                            # Добавляем посетителя в отложенную заявку
                            user_data[user_id].setdefault(VISITOR_MAPPING, {})[visitor_label] = visitor_id
                            visitor_list = list(user_data[user_id].get(VISITOR_MAPPING, {}).keys())
                            user_data[user_id][VISITORS] = visitor_list
                            delayed_id = user_data[user_id].get(DELAYED_REQUEST_ID)
                            if delayed_id:
                                db_handler.update_delayed_request_visitors(delayed_id, visitor_list)
                            
                            await show_request_details_message(update, context)
                        else:
                            await update.message.reply_text("Не удалось найти созданного посетителя в базе.")
                    else:
                        await update.message.reply_text("Ошибка создания посетителя.")
                    user_data[user_id][STATE] = None
                else:
                    await update.message.reply_text(
                        "Введите ФИО корректно (Фамилия Имя Отчество). Пример: Иванов Иван Иванович",
                        reply_markup=InlineKeyboardMarkup(
                            [[InlineKeyboardButton("Назад к созданию заявки", callback_data="show_request_details")]])
                    )
                    user_data[user_id][STATE] = STATE_WAIT_PARTIAL_NAME
            return
        else:
            # Обычная заявка: старое поведение через request_uuid
            request_uuid = user_data[user_id].get(REQUEST_UUID)
            if not request_uuid:
                await update.message.reply_text("Не найден uuid заявки.")
                return
            suggestions = eu_handler.search_visitors_by_api(text)
            logging.debug(f"Подсказки: {suggestions}")
            if suggestions:
                visitor_data = suggestions[0]
                visitor_id = visitor_data.get(PERSON_ID)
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

                user_data[user_id][PENDING_VISITOR] = visitor_data
            else:
                parts = text.split()
                if len(parts) >= 3:
                    # Если введено полное ФИО, пытаемся создать посетителя
                    user_data[user_id][PENDING_NEW_VISITOR] = text
                    user_data[user_id][STATE] = STATE_CREATE_NEW_VISITOR
                    # Автоматически создаем посетителя
                    lastname, firstname = parts[0], parts[1]
                    middlename = parts[2] if len(parts) >= 3 else ""
                    ok = eu_handler.create_visitor(lastname, firstname, middlename)
                    if ok:
                        await asyncio.sleep(1)
                        suggestions = eu_handler.search_visitors_by_api(text)
                        if suggestions:
                            visitor = next(
                                (s for s in suggestions if s.get("label", "").split(",")[0].strip().lower() == text.lower()),
                                suggestions[0])
                            visitor_id = visitor.get(PERSON_ID)
                            visitor_label = visitor.get("label", text).split(",")[0]
                            
                            # Добавляем посетителя в обычную заявку
                            add_ok = eu_handler.add_visitor_by_id(request_uuid, visitor_id)
                            if add_ok:
                                user_data[user_id].setdefault(VISITOR_MAPPING, {})[visitor_label] = visitor_id
                                visitor_list = list(user_data[user_id].get(VISITOR_MAPPING, {}).keys())
                                user_data[user_id][VISITORS] = visitor_list
                                db_id = user_data[user_id].get(DB_REQUEST_ID)
                                if db_id:
                                    visitors_str = "\n".join("👤 " + v for v in visitor_list)
                                    db_handler.update_pass_request_visitors(db_id, visitors_str)
                                
                                await show_request_details_message(update, context)
                            else:
                                await update.message.reply_text("Ошибка добавления посетителя в заявку.")
                        else:
                            await update.message.reply_text("Не удалось найти созданного посетителя в базе.")
                    else:
                        await update.message.reply_text("Ошибка создания посетителя.")
                    user_data[user_id][STATE] = None
                else:
                    await update.message.reply_text(
                        "Введите ФИО корректно (Фамилия Имя Отчество). Пример: Иванов Иван Иванович",
                        reply_markup=InlineKeyboardMarkup(
                            [[InlineKeyboardButton("Назад к созданию заявки", callback_data="show_request_details")]])
                    )
                    user_data[user_id][STATE] = STATE_WAIT_PARTIAL_NAME
            return
    elif state == STATE_CREATE_NEW_VISITOR:
        parts = text.split()
        if len(parts) < 2:
            await update.message.reply_text(
                "Введите ФИО корректно (минимум Фамилия Имя). Пример: Иванов Иван",
                reply_markup=InlineKeyboardMarkup(
                    [[InlineKeyboardButton("Назад к созданию заявки", callback_data="show_request_details")]])
            )
            return
        lastname, firstname = parts[0], parts[1]
        middlename = parts[2] if len(parts) >= 3 else ""
        ok = eu_handler.create_visitor(lastname, firstname, middlename)
        if ok:
            suggestions = eu_handler.search_visitors_by_api(lastname)
            if suggestions:
                visitor_id = suggestions[0].get(PERSON_ID)
                visitor_label = suggestions[0].get("label", f"{lastname} {firstname}")
                request_uuid = user_data[user_id].get(REQUEST_UUID)
                if not request_uuid:
                    await update.message.reply_text("Не найден uuid заявки.")
                    return
                add_ok = eu_handler.add_visitor_by_id(request_uuid, visitor_id)
                if add_ok:
                    user_data[user_id].setdefault(VISITOR_MAPPING, {})[visitor_label] = visitor_id
                    visitor_list = list(user_data[user_id].get(VISITOR_MAPPING, {}).keys())
                    user_data[user_id][VISITORS] = visitor_list
                    db_id = user_data[user_id].get(DB_REQUEST_ID)
                    if db_id:
                        visitors_str = "\n".join("👤 " + v for v in visitor_list)
                        db_handler.update_pass_request_visitors(db_id, visitors_str)
                    # Автоматически показываем сведения по заявке
                    await show_request_details(update, context)
                else:
                    await update.message.reply_text("Ошибка добавления нового посетителя в заявку!")
            else:
                await update.message.reply_text("Не удалось найти нового посетителя в базе.")
        else:
            await update.message.reply_text("Ошибка создания нового посетителя!")
        user_data[user_id][STATE] = None
        return
    else:
        await update.message.reply_text("Я вас не понимаю, используйте кнопки, если кнопок нет, напишите /start, также можете написать оператору @KenHHHH.")


async def confirm_add_visitor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    pending = user_data[user_id].get(PENDING_VISITOR)
    if not pending:
        await query.edit_message_text("Нет данных о посетителе.")
        return

    visitor_id = pending.get(PERSON_ID)
    visitor_label = pending.get("label", "Неизвестный").split(",")[0]
    visit_date_str = user_data[user_id].get(VISITE_DATE)
    if not visit_date_str:
        await query.edit_message_text("Дата заявки не указана.")
        return
    admit_start = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
    days_left = (admit_start - date.today()).days

    is_delayed = days_left > 7
    
    if await add_visitor_to_request(user_id, visitor_label, visitor_id, is_delayed):
        # Автоматически показываем сведения по заявке
        await show_request_details(update, context)
    else:
        await query.edit_message_text("Ошибка добавления посетителя.")


async def decline_add_visitor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user_data[user_id][STATE] = None
    await query.edit_message_text(
        "Сведения по заявке",
        reply_markup=InlineKeyboardMarkup(
            [[InlineKeyboardButton("Сведения по заявке", callback_data="show_request_details")]])
    )


async def confirm_create_new_visitor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    pending_text = user_data[user_id].get(PENDING_NEW_VISITOR)
    if not pending_text:
        await query.edit_message_text("Нет данных для создания нового посетителя.")
        return
    parts = pending_text.split()
    lastname, firstname = parts[0], parts[1]
    middlename = parts[2] if len(parts) > 2 else ""
    ok = eu_handler.create_visitor(lastname, firstname, middlename)
    if ok:
        await asyncio.sleep(1)
        suggestions = eu_handler.search_visitors_by_api(pending_text)
        if suggestions:
            visitor = next(
                (s for s in suggestions if s.get("label", "").split(",")[0].strip().lower() == pending_text.lower()),
                suggestions[0])
            visitor_id = visitor.get(PERSON_ID)
            visitor_label = visitor.get("label", pending_text).split(",")[0]
            request_uuid = user_data[user_id].get(REQUEST_UUID)

            visit_date_str = user_data[user_id].get(VISITE_DATE)
            admit_start = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
            days_left = (admit_start - date.today()).days

            if days_left > 7:
                user_data[user_id].setdefault(VISITOR_MAPPING, {})[visitor_label] = visitor_id
                visitor_list = list(user_data[user_id].get(VISITOR_MAPPING, {}).keys())
                user_data[user_id][VISITORS] = visitor_list
                delayed_id = user_data[user_id].get(DELAYED_REQUEST_ID)
                if delayed_id:
                    db_handler.update_delayed_request_visitors(delayed_id, visitor_list)
                # Автоматически показываем сведения по заявке
                await show_request_details(update, context)
            else:
                add_ok = eu_handler.add_visitor_by_id(request_uuid, visitor_id)
                if add_ok:
                    user_data[user_id].setdefault(VISITOR_MAPPING, {})[visitor_label] = visitor_id
                    visitor_list = list(user_data[user_id].get(VISITOR_MAPPING, {}).keys())
                    user_data[user_id][VISITORS] = visitor_list
                    db_id = user_data[user_id].get(DB_REQUEST_ID)
                    if db_id:
                        visitors_str = "\n".join("👤 " + v for v in visitor_list)
                        db_handler.update_pass_request_visitors(db_id, visitors_str)
                    # Автоматически показываем сведения по заявке
                    await show_request_details(update, context)
                else:
                    await query.edit_message_text("Ошибка добавления нового посетителя в заявку!")
        else:
            await query.edit_message_text("Не удалось найти нового посетителя в базе.")
    else:
        await query.edit_message_text("Ошибка создания нового посетителя!")
    user_data[user_id][STATE] = None


async def decline_create_new_visitor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    await query.edit_message_text("Введите ФИО нового посетителя, мы добавим его в базу (Фамилия Имя Отчество):")
    user_data[user_id][STATE] = STATE_CREATE_NEW_VISITOR


async def submit_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = user_data[user_id]
    request_uuid = data.get(REQUEST_UUID)
    if not request_uuid:
        await query.edit_message_text("Заявка не найдена.")
        return
    ok = eu_handler.submit_request(request_uuid)
    if ok:
        updated_html = eu_handler.get_request_ok_status(request_uuid)
        details = eu_handler.parse_request_details(updated_html)
        visitors = details.get(VISITORS, [])
        visitors_text = "\n".join("👤 " + v for v in visitors) if visitors else "нет"
        text = (
            f"Номер заявки: {details.get('number', 'не найден')}\n"
            f"Статус: {details.get('status', 'не найден')}\n"
            f"Дата посещения: {details.get('visit_date', 'не найдена')}\n"
            f"Дата создания: {details.get('creation_date', 'не найдена')}\n"
            f"Корпуса: {details.get('facility', 'не указаны')}\n"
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


async def show_my_requests(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Клавиатура «Мои заявки».

    • Обычные:  «№<номер> (<дата>)»
    • Отложенные: «<дата> (отложена)»
    """
    user_id = update.effective_chat.id
    query = update.callback_query
    await query.answer()
    try:
        db_rows = db_handler.get_user_requests_from_db(user_id)
    except Exception as e:
        logging.error("Ошибка получения заявок из БД: %s", e)
        await query.edit_message_text("❌ *Ошибка получения заявок из базы данных.*")
        return

    actual_requests: list[dict] = []
    for row in db_rows:
        info = eu_handler.find_request_by_number(str(row[NUMBER]))
        if not info or not info.number:
            db_handler.delete_pass_request_by_number(row[NUMBER], user_id)
            continue
        visit_date = info.visit_date or row["date"]
        actual_requests.append({NUMBER: row[NUMBER], VISITE_DATE: visit_date})

    try:
        delayed_requests = db_handler.get_delayed_requests_from_db()
    except Exception as e:
        logging.error("Ошибка получения отложенных заявок из БД: %s", e)
        delayed_requests = []

    keyboard: list[list[InlineKeyboardButton]] = []

    for r in actual_requests:
        btn_text = f"📋 №{r['number']} ({r['visit_date']})"
        keyboard.append([InlineKeyboardButton(btn_text,
                                              callback_data=f"search_request:{r['number']}")])

    if delayed_requests:
        keyboard.append([InlineKeyboardButton("⏰ — Отложенные заявки —", callback_data="none")])
        for dr in delayed_requests:
            btn_text = f"⏰ {dr['visit_date']} (отложена)"
            keyboard.append([InlineKeyboardButton(btn_text,
                                                  callback_data=f"show_request_details:{dr['id']}")])

    keyboard.append([InlineKeyboardButton("🔙 Главное меню", callback_data="go_back")])

    if not actual_requests and not delayed_requests:
        await query.edit_message_text(
            "📭 *У вас нет заявок*\n\nСоздайте новую заявку, чтобы начать работу.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Главное меню",
                                                                     callback_data="go_back")]]),
            parse_mode='Markdown'
        )
        return

    await query.edit_message_text(
        "📋 *Мои заявки*\n\nВыберите заявку для просмотра:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )


async def search_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    req_number = query.data.split(":", 1)[1]
    result = eu_handler.find_request_by_number(req_number)
    if not result:
        await query.edit_message_text(
            "🔍 *Заявка не найдена*\n\nПроверьте номер заявки и попробуйте снова.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Главное меню", callback_data="go_back")]]),
            parse_mode='Markdown'
        )
        return
    persons_list = result.persons if result.persons else []
    persons_text = "\n".join("👤 " + p for p in persons_list) if persons_list else "нет"
    text = (
        f"📋 *Заявка №{req_number}*\n\n"
        f"📊 **Статус:** {result.status}\n"
        f"📅 **Дата посещения:** {result.visit_date}\n"
        f"📝 **Дата создания:** {result.creation_date}\n"
        f"🏢 **Корпуса:** {result.facility}\n"
        f"👥 **Посетители:**\n{persons_text}"
    )
    # Определяем, можно ли отправить заявку на согласование
    can_submit = result.status == "Создается"
    
    keyboard = []
    
    # Добавляем кнопки действий только для заявок со статусом "Создается"
    if can_submit:
        keyboard.append([InlineKeyboardButton("📤 Отправить на согласование", callback_data=f"submit_request_from_list:{req_number}")])
        keyboard.append([InlineKeyboardButton("🗑️ Удалить заявку", callback_data=f"delete_request_from_list:{req_number}")])
    
    keyboard.extend([
        [InlineKeyboardButton("🔙 Назад", callback_data="my_requests")],
        [InlineKeyboardButton("🏠 Главное меню", callback_data="go_back")]
    ])
    
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')


async def go_back(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    # Очищаем данные пользователя при возврате в главное меню
    user_id = query.from_user.id
    clear_user_data(user_id)
    
    await show_main_menu(query)


async def submit_request_from_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отправляет заявку на согласование из списка 'Мои заявки'"""
    query = update.callback_query
    await query.answer()
    
    try:
        # Извлекаем номер заявки из callback_data
        parts = query.data.split(":", 1)
        if len(parts) != 2:
            await query.edit_message_text("❌ Неверные данные.")
            return
        
        req_number = parts[1]
        
        # Находим заявку в EU
        result = eu_handler.find_request_by_number(req_number)
        if not result:
            await query.edit_message_text(
                "❌ *Заявка не найдена*\n\nПроверьте номер заявки и попробуйте снова.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔙 Назад к заявкам", callback_data="my_requests")]
                ]),
                parse_mode='Markdown'
            )
            return
        
        # Проверяем статус заявки
        if result.status != "Создается":
            await query.edit_message_text(
                f"❌ *Заявка не может быть отправлена*\n\n"
                f"📊 Статус: {result.status}\n\n"
                f"Отправить на согласование можно только заявки со статусом 'Создается'.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔙 Назад к заявкам", callback_data="my_requests")]
                ]),
                parse_mode='Markdown'
            )
            return
        
        # Получаем UUID заявки для отправки
        request_uuid = result.uuid
        if not request_uuid:
            await query.edit_message_text(
                "❌ *Не удалось получить UUID заявки*\n\n"
                "Заявка не содержит UUID. Попробуйте просмотреть детали заявки и отправить оттуда.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔙 Назад к заявкам", callback_data="my_requests")]
                ]),
                parse_mode='Markdown'
            )
            return
        
        # Отправляем заявку на согласование
        success = eu_handler.submit_request(request_uuid)
        
        if success:
            await query.edit_message_text(
                "✅ *Заявка успешно отправлена на согласование!*\n\n"
                f"📋 Номер заявки: {req_number}\n"
                f"📊 Статус: отправлена на согласование\n\n"
                "🔙 Возвращаемся к списку заявок...",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("📋 Мои заявки", callback_data="my_requests")]
                ]),
                parse_mode='Markdown'
            )
        else:
            await query.edit_message_text(
                "❌ *Ошибка при отправке заявки*\n\n"
                "Не удалось отправить заявку на согласование. Попробуйте еще раз.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔙 Назад к заявкам", callback_data="my_requests")]
                ]),
                parse_mode='Markdown'
            )
            
    except Exception as e:
        logging.error(f"Ошибка при отправке заявки из списка: {e}")
        await query.edit_message_text(
            "❌ *Ошибка при отправке заявки*\n\n"
            "Произошла непредвиденная ошибка. Попробуйте еще раз.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 Назад к заявкам", callback_data="my_requests")]
            ]),
            parse_mode='Markdown'
        )


async def delete_request_from_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Удаляет заявку из списка 'Мои заявки'"""
    query = update.callback_query
    await query.answer()
    
    try:
        # Извлекаем номер заявки из callback_data
        parts = query.data.split(":", 1)
        if len(parts) != 2:
            await query.edit_message_text("❌ Неверные данные.")
            return
        
        req_number = parts[1]
        
        # Находим заявку в EU
        result = eu_handler.find_request_by_number(req_number)
        if not result:
            await query.edit_message_text(
                "❌ *Заявка не найдена*\n\nПроверьте номер заявки и попробуйте снова.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔙 Назад к заявкам", callback_data="my_requests")]
                ]),
                parse_mode='Markdown'
            )
            return
        
        # Проверяем статус заявки
        if result.status != "Создается":
            await query.edit_message_text(
                f"❌ *Заявка не может быть удалена*\n\n"
                f"📊 Статус: {result.status}\n\n"
                f"Удалить можно только заявки со статусом 'Создается'.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔙 Назад к заявкам", callback_data="my_requests")]
                ]),
                parse_mode='Markdown'
            )
            return
        
        # Показываем подтверждение удаления
        keyboard = [
            [InlineKeyboardButton("✅ Да, удалить", callback_data=f"confirm_delete_from_list:{req_number}")],
            [InlineKeyboardButton("❌ Отмена", callback_data="my_requests")]
        ]
        
        await query.edit_message_text(
            f"🗑️ *Подтверждение удаления*\n\n"
            f"Вы действительно хотите удалить заявку №{req_number}?\n\n"
            f"📅 Дата: {result.visit_date}\n"
            f"👥 Посетители: {len(result.persons) if result.persons else 0}\n\n"
            f"⚠️ Это действие нельзя отменить!",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
        
    except Exception as e:
        logging.error(f"Ошибка при подготовке удаления заявки из списка: {e}")
        await query.edit_message_text(
            "❌ *Ошибка при подготовке удаления*\n\n"
            "Произошла непредвиденная ошибка. Попробуйте еще раз.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 Назад к заявкам", callback_data="my_requests")]
            ]),
            parse_mode='Markdown'
        )


async def confirm_delete_from_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Подтверждает удаление заявки из списка"""
    query = update.callback_query
    await query.answer()
    
    try:
        # Извлекаем номер заявки из callback_data
        parts = query.data.split(":", 1)
        if len(parts) != 2:
            await query.edit_message_text("❌ Неверные данные.")
            return
        
        req_number = parts[1]
        
        # Находим заявку в EU
        result = eu_handler.find_request_by_number(req_number)
        if not result:
            await query.edit_message_text(
                "❌ *Заявка не найдена*\n\nПроверьте номер заявки и попробуйте снова.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔙 Назад к заявкам", callback_data="my_requests")]
                ]),
                parse_mode='Markdown'
            )
            return
        
        # Получаем UUID заявки для удаления
        request_uuid = result.uuid
        if not request_uuid:
            await query.edit_message_text(
                "❌ *Не удалось получить UUID заявки*\n\n"
                "Заявка не содержит UUID. Попробуйте просмотреть детали заявки и удалить оттуда.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔙 Назад к заявкам", callback_data="my_requests")]
                ]),
                parse_mode='Markdown'
            )
            return
        
        # Удаляем заявку
        success = eu_handler.delete_request(request_uuid)
        
        if success:
            await query.edit_message_text(
                "✅ *Заявка успешно удалена!*\n\n"
                f"📋 Номер заявки: {req_number}\n"
                f"🗑️ Статус: удалена\n\n"
                "🔙 Возвращаемся к списку заявок...",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("📋 Мои заявки", callback_data="my_requests")]
                ]),
                parse_mode='Markdown'
            )
        else:
            await query.edit_message_text(
                "❌ *Ошибка при удалении заявки*\n\n"
                "Не удалось удалить заявку. Попробуйте еще раз.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔙 Назад к заявкам", callback_data="my_requests")]
                ]),
                parse_mode='Markdown'
            )
            
    except Exception as e:
        logging.error(f"Ошибка при удалении заявки из списка: {e}")
        await query.edit_message_text(
            "❌ *Ошибка при удалении заявки*\n\n"
            "Произошла непредвиденная ошибка. Попробуйте еще раз.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 Назад к заявкам", callback_data="my_requests")]
            ]),
            parse_mode='Markdown'
        )


async def start_bulk_add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user_data[user_id][STATE] = STATE_BULK_WAIT_LIST
    await query.edit_message_text(
        "👥 *Добавление посетителей*\n\n"
        "Введите список посетителей, по одному на строку:\n\n"
        "💡 *Пример:*\n"
        "Иванов Иван Иванович\n"
        "Петров Петр Петрович\n"
        "Сидоров Сидор Сидорович",
        parse_mode='Markdown'
    )


async def process_bulk_next_visitor(update: Update, context: ContextTypes.DEFAULT_TYPE, user_id):
    bulk_list = user_data[user_id].get(BULK_LIST, [])
    index = user_data[user_id].get(BULK_INDEX, 0)
    if index >= len(bulk_list):
        if user_data[user_id].get(REQUEST_TYPE) == REGULAR_REQUEST:
            # Переходим к выбору корпусов
            await show_corps_menu(update.callback_query, user_id)
            return
        else:
            # Автоматически показываем сведения по заявке
            await show_request_details(update, context)
        user_data[user_id].pop(BULK_LIST, None)
        user_data[user_id].pop(BULK_INDEX, None)
        user_data[user_id].pop(BULK_ADDED, None)
        user_data[user_id][STATE] = None
        return
    visitor_name = user_data[user_id][BULK_LIST][index]
    suggestions = eu_handler.search_visitors_by_api(visitor_name)
    buttons = []
    if suggestions:
        for s in suggestions:
            label = s.get("label", "Неизвестный").split(",")[0]
            buttons.append([InlineKeyboardButton(label, callback_data=f"bulk_select:{index}:{s.get('person_id')}")])
    buttons.append([InlineKeyboardButton("Я не нашел нужное ФИО", callback_data=f"bulk_register:{index}")])
    buttons.append([InlineKeyboardButton("Не добавлять в список посетителей", callback_data=f"bulk_skip:{index}")])
    text_msg = f"Обработка посетителей:\n{visitor_name}"
    await context.bot.send_message(chat_id=user_id, text=text_msg, reply_markup=InlineKeyboardMarkup(buttons))


async def show_request_details_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Показывает сведения по заявке через сообщение (для вызова из handle_text_input)
    """
    user_id = update.message.from_user.id

    # --- REGULAR REQUEST handling (show summary and exit) ---
    if user_data[user_id].get(REQUEST_TYPE) == REGULAR_REQUEST:
        added_dates = user_data[user_id].get(VISITE_DATES, [])
        corps_codes = user_data[user_id].get(CORPS, [])
        visitors = user_data[user_id].get(VISITORS, [])
        
        # Форматируем даты для отображения
        formatted_dates = []
        for date_str in added_dates:
            try:
                date_obj = datetime.strptime(date_str, "%Y-%m-%d")
                formatted_dates.append(date_obj.strftime("%d.%m.%Y"))
            except:
                formatted_dates.append(date_str)
        
        # Получаем названия корпусов
        corps_names = [corp_code_to_full[code] for code in corps_codes if code in corp_code_to_full]
        corps_text = ", ".join(corps_names) if corps_names else "не выбраны"
        
        visitors_text = "\n".join("👤 " + v for v in visitors) if visitors else "нет"
        
        text = (
            f"Тип заявки: регулярная\n"
            f"Статус: создана в базе данных\n"
            f"Количество заявок: {len(added_dates)}\n"
            f"Даты посещения: {', '.join(formatted_dates)}\n"
            f"Корпуса: {corps_text}\n"
            f"Посетители:\n{visitors_text}"
        )
        keyboard = [
            [InlineKeyboardButton("Изменить дату", callback_data="start_edit_request_date")],
            [InlineKeyboardButton("Изменить корпус", callback_data="start_edit_request_corp")],
            [InlineKeyboardButton("Изменить посетителей", callback_data="modify_visitors")],
            [InlineKeyboardButton("Создать заявку на ЭУ", callback_data="create_request_on_server")],
            [InlineKeyboardButton("Удалить заявку", callback_data="delete_request")],
            [InlineKeyboardButton("Главное меню", callback_data="go_back")]
        ]
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
        return

    visit_date_str = user_data[user_id].get(VISITE_DATE)
    if not visit_date_str:
        await update.message.reply_text("Дата заявки не указана.")
        return
    admit_start = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
    days_left = (admit_start - date.today()).days
    if days_left > 7:
        delayed = db_handler.get_delayed_requests_from_db_by_id(user_id)
        if not delayed:
            await update.message.reply_text("Отложенная заявка не найдена в базе.")
            return

        request_data = delayed.get("request_data", {})
        visit_date = delayed.get(VISITE_DATE)
        corps = request_data.get(CORPS, [])
        corps_names = [k for k, v in corp_full_to_uuid.items() if v in corps]
        visitors = request_data.get(VISITORS, [])
        visitors_text = "\n".join("👤 " + v for v in visitors) if visitors else "нет"
        text = (
            f"Статус: отложена\n"
            f"Дата посещения: {visit_date}\n"
            f"Корпуса: {', '.join(corps_names)}\n"
            f"Посетители:\n{visitors_text}"
        )
        keyboard = [
            [InlineKeyboardButton("Изменить дату", callback_data="start_edit_request_date")],
            [InlineKeyboardButton("Изменить корпус", callback_data="start_edit_request_corp")],
            [InlineKeyboardButton("Изменить посетителей", callback_data="modify_visitors")],
            [InlineKeyboardButton("Удалить заявку", callback_data="delete_request")],
            [InlineKeyboardButton("Главное меню", callback_data="go_back")]
        ]
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        request_uuid = user_data[user_id].get(REQUEST_UUID)
        if not request_uuid:
            await update.message.reply_text("Заявка не найдена.")
            return

        updated_html = eu_handler.get_request_ok_status(request_uuid)
        details = eu_handler.parse_request_details(updated_html)
        visitors = details.get(VISITORS, [])
        visitors_text = "\n".join("👤 " + v for v in visitors) if visitors else "нет"
        text = (
            f"Номер заявки: {details.get('number', 'не найден')}\n"
            f"Статус: {details.get('status', 'не найден')}\n"
            f"Дата посещения: {details.get('visit_date', 'не найдена')}\n"
            f"Дата создания: {details.get('creation_date', 'не найдена')}\n"
            f"Корпуса: {details.get('facility', 'не указаны')}\n"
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
        await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))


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

    # --- REGULAR REQUEST handling (show summary and exit) ---
    if user_data[user_id].get(REQUEST_TYPE) == REGULAR_REQUEST:
        added_dates = user_data[user_id].get(VISITE_DATES, [])
        corps_codes = user_data[user_id].get(CORPS, [])
        visitors = user_data[user_id].get(VISITORS, [])
        
        # Форматируем даты для отображения
        formatted_dates = []
        for date_str in added_dates:
            try:
                date_obj = datetime.strptime(date_str, "%Y-%m-%d")
                formatted_dates.append(date_obj.strftime("%d.%m.%Y"))
            except:
                formatted_dates.append(date_str)
        
        # Получаем названия корпусов
        corps_names = [corp_code_to_full[code] for code in corps_codes if code in corp_code_to_full]
        corps_text = ", ".join(corps_names) if corps_names else "не выбраны"
        
        visitors_text = "\n".join("👤 " + v for v in visitors) if visitors else "нет"
        
        text = (
            f"Тип заявки: регулярная\n"
            f"Статус: создана в базе данных\n"
            f"Количество заявок: {len(added_dates)}\n"
            f"Даты посещения: {', '.join(formatted_dates)}\n"
            f"Корпуса: {corps_text}\n"
            f"Посетители:\n{visitors_text}"
        )
        keyboard = [
            [InlineKeyboardButton("Изменить дату", callback_data="start_edit_request_date")],
            [InlineKeyboardButton("Изменить корпус", callback_data="start_edit_request_corp")],
            [InlineKeyboardButton("Изменить посетителей", callback_data="modify_visitors")],
            [InlineKeyboardButton("Создать заявку на ЭУ", callback_data="create_request_on_server")],
            [InlineKeyboardButton("Удалить заявку", callback_data="delete_request")],
            [InlineKeyboardButton("Главное меню", callback_data="go_back")]
        ]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
        return

    parts = query.data.split(":", 1)
    request_id = int(parts[1]) if len(parts) == 2 and parts[1].isdigit() else None

    if request_id:
        delayed = db_handler.get_delayed_request_by_db_id(request_id)
        if not delayed:
            await query.edit_message_text("Отложенная заявка не найдена в базе.")
            return

        # Сохраняем visit_date и delayed_request_id в user_data
        visit_date = delayed.get(VISITE_DATE)
        user_data[user_id][VISITE_DATE] = datetime.strptime(visit_date, "%d.%m.%Y").strftime(
            "%Y-%m-%d") if "." in visit_date else visit_date
        user_data[user_id][DELAYED_REQUEST_ID] = delayed["id"]

        request_data = delayed.get("request_data", {})
        corps = request_data.get(CORPS, [])
        visitors = request_data.get(VISITORS, [])
        visitors_text = "\n".join("👤 " + v for v in visitors) if visitors else "нет"
        text = (
            f"Статус: отложена\n"
            f"Дата посещения: {visit_date}\n"
            f"Корпуса: {', '.join(corps)}\n"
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

    visit_date_str = user_data[user_id].get(VISITE_DATE)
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
        visit_date = delayed.get(VISITE_DATE)
        corps = request_data.get(CORPS, [])
        corps_names = [k for k, v in corp_full_to_uuid.items() if v in corps]
        visitors = request_data.get(VISITORS, [])
        visitors_text = "\n".join("👤 " + v for v in visitors) if visitors else "нет"
        text = (
            f"Статус: отложена\n"
            f"Дата посещения: {visit_date}\n"
            f"Корпуса: {', '.join(corps_names)}\n"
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
        request_uuid = user_data[user_id].get(REQUEST_UUID)
        if not request_uuid:
            await query.edit_message_text("Заявка не найдена.")
            return

        updated_html = eu_handler.get_request_ok_status(request_uuid)
        details = eu_handler.parse_request_details(updated_html)
        visitors = details.get(VISITORS, [])
        visitors_text = "\n".join("👤 " + v for v in visitors) if visitors else "нет"
        text = (
            f"Номер заявки: {details.get('number', 'не найден')}\n"
            f"Статус: {details.get('status', 'не найден')}\n"
            f"Дата посещения: {details.get('visit_date', 'не найдена')}\n"
            f"Дата создания: {details.get('creation_date', 'не найдена')}\n"
            f"Корпуса: {details.get('facility', 'не указаны')}\n"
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
# Функция для показа сведений по заявке (полное меню редактирования)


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

    visit_date_str = user_data[user_id].get(VISITE_DATE)
    if not visit_date_str:
        await query.edit_message_text("Дата заявки не указана.")
        return

    admit_start = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
    days_left = (admit_start - date.today()).days

    if days_left > 7:
        delayed_id = user_data[user_id].get(DELAYED_REQUEST_ID)
        if not delayed_id:
            await query.edit_message_text("Отложенная заявка не найдена.")
            return
        delayed = db_handler.get_delayed_request_by_db_id(delayed_id)
        visit_date = delayed.get(VISITE_DATE)
        if visit_date:
            try:
                d = datetime.strptime(visit_date, "%d.%m.%Y")
                user_data[user_id][EDIT_DATE] = d.strftime("%Y-%m-%d")
            except Exception:
                user_data[user_id][EDIT_DATE] = date.today().strftime("%Y-%m-%d")
        else:
            user_data[user_id][EDIT_DATE] = date.today().strftime("%Y-%m-%d")
    else:
        # Обычная заявка
        request_uuid = user_data[user_id].get(REQUEST_UUID)
        if not request_uuid:
            await query.edit_message_text("Заявка не найдена.")
            return
        updated_html = eu_handler.get_request_ok_status(request_uuid)
        details = eu_handler.parse_request_details(updated_html)
        current_date = details.get(VISITE_DATE, "")
        if current_date:
            try:
                d = datetime.strptime(current_date, "%d.%m.%Y")
                user_data[user_id][EDIT_DATE] = d.strftime("%Y-%m-%d")
            except Exception:
                user_data[user_id][EDIT_DATE] = date.today().strftime("%Y-%m-%d")
        else:
            user_data[user_id][EDIT_DATE] = date.today().strftime("%Y-%m-%d")

    today = date.today()
    dates = [(today + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7) if
             (today + timedelta(days=i)).weekday() != 6]
    buttons = []
    for d in dates:
        label = datetime.strptime(d, "%Y-%m-%d").strftime("%d-%m-%Y")
        if d == user_data[user_id][EDIT_DATE]:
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
    user_data[user_id][EDIT_DATE] = date_str
    today = date.today()
    dates = [(today + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7) if
             (today + timedelta(days=i)).weekday() != 6]
    buttons = []
    for d in dates:
        label = datetime.strptime(d, "%Y-%m-%d").strftime("%d-%m-%Y")
        if d == user_data[user_id][EDIT_DATE]:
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
    new_date = user_data[user_id].get(EDIT_DATE)
    if (datetime.strptime(new_date, "%Y-%m-%d").date() - date.today()).days > 7:
        delayed_id = user_data[user_id].get(DELAYED_REQUEST_ID)
        if delayed_id:
            db_handler.update_delayed_request_date(delayed_id, new_date)
            await show_request_details(update, context)
            return
    request_uuid = user_data[user_id].get(REQUEST_UUID)
    updated_html = eu_handler.get_request_ok_status(request_uuid)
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

    visit_date_str = user_data[user_id].get(VISITE_DATE)
    if not visit_date_str:
        await query.edit_message_text("Дата заявки не указана.")
        return
    admit_start = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
    days_left = (admit_start - date.today()).days

    if days_left > 7:
        delayed_id = user_data[user_id].get(DELAYED_REQUEST_ID)
        if not delayed_id:
            await query.edit_message_text("Отложенная заявка не найдена.")
            return
        delayed = db_handler.get_delayed_request_by_db_id(delayed_id)
        request_data = delayed.get("request_data", {})
        corps_uuids = request_data.get(CORPS, [])
        current_corps = []
        for code, full in corp_code_to_full.items():
            if corp_full_to_uuid.get(full) in corps_uuids:
                current_corps.append(code)
        user_data[user_id][EDIT_CORPS] = current_corps
        user_data[user_id][EDIT_DATE] = visit_date_str
        await edit_show_corps_menu(query, user_id)
    else:
        # Обычная заявка
        request_uuid = user_data[user_id].get(REQUEST_UUID)
        if not request_uuid:
            await query.edit_message_text("Заявка не найдена.")
            return
        updated_html = eu_handler.get_request_ok_status(request_uuid)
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
        user_data[user_id][EDIT_CORPS] = current_corps
        current_date = details.get(VISITE_DATE, "")
        if current_date:
            d = datetime.strptime(current_date, "%d.%m.%Y")
            user_data[user_id][EDIT_DATE] = d.strftime("%Y-%m-%d")
        else:
            user_data[user_id][EDIT_DATE] = date.today().strftime("%Y-%m-%d")
        await edit_show_corps_menu(query, user_id)


async def edit_show_corps_menu(query, user_id):
    buttons = []
    for code, full_name in corp_code_to_full.items():
        label = f"✅ {full_name}" if code in user_data[user_id].get(EDIT_CORPS, []) else f"⬜ {full_name}"
        buttons.append([InlineKeyboardButton(label, callback_data=f"edit_toggle_corp:{code}")])
    buttons.append([InlineKeyboardButton("✅ Готово", callback_data="edit_corps_done")])
    buttons.append([InlineKeyboardButton("🔙 Назад", callback_data="show_request_details")])
    selected = [corp_code_to_full[code] for code in user_data[user_id].get(EDIT_CORPS, []) if
                code in corp_code_to_full]
    
    selected_text = ", ".join(selected) if selected else "—"
    text = f"🏢 *Редактирование корпусов*\n\nВыберите корпуса для посещения (можно несколько):\n\n📋 *Выбрано:* {selected_text}"
    
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode='Markdown')


async def edit_toggle_corp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    code = query.data.split(":", 1)[1]
    if EDIT_CORPS not in user_data[user_id]:
        user_data[user_id][EDIT_CORPS] = []
    if code in user_data[user_id][EDIT_CORPS]:
        user_data[user_id][EDIT_CORPS].remove(code)
    else:
        user_data[user_id][EDIT_CORPS].append(code)
    await edit_show_corps_menu(query, user_id)


async def edit_corps_done(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Подтверждает изменение корпусов и обновляет заявку (дата остается прежней).
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    new_corps = user_data[user_id].get(EDIT_CORPS, [])
    if not new_corps:
        await query.answer("Сначала выберите хотя бы один корпус.", show_alert=True)
        return
    new_date = user_data[user_id].get(EDIT_DATE)
    if (datetime.strptime(new_date, "%Y-%m-%d").date() - date.today()).days > 7:
        delayed_id = user_data[user_id].get(DELAYED_REQUEST_ID)
        if delayed_id:
            selected_full = [corp_code_to_full[code] for code in new_corps if code in corp_code_to_full]
            selected_uuids = [corp_full_to_uuid[full] for full in selected_full if full in corp_full_to_uuid]
            db_handler.update_delayed_request_corps(delayed_id, selected_uuids)
            await show_request_details(update, context)
            return
    request_uuid = user_data[user_id].get(REQUEST_UUID)
    if not request_uuid:
        await query.edit_message_text("Заявка не найдена.")
        return
    selected_full = [corp_code_to_full[code] for code in new_corps if code in corp_code_to_full]
    selected_uuids = [corp_full_to_uuid[full] for full in selected_full if full in corp_full_to_uuid]
    updated_html = eu_handler.get_request_ok_status(request_uuid)
    details = eu_handler.parse_request_details(updated_html)
    purpose = details.get("purpose", "участие в совещании")
    org_name = details.get("org_name", 'Региональный учебно-научный центр "Безопасность"')
    ok = eu_handler.edit_request(request_uuid, new_date, purpose, org_name, "", selected_uuids)
    if ok:
        await show_request_details(update, context)
    else:
        await query.edit_message_text("Ошибка при редактировании корпусов заявки.")





async def delete_visitor_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    mapping = user_data[user_id].get(VISITOR_MAPPING, {})
    if not mapping:
        await query.edit_message_text(
            "👥 *Нет посетителей для удаления*\n\nВ заявке нет посетителей, которых можно удалить.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📋 Сведения по заявке", callback_data="show_request_details")],
                [InlineKeyboardButton("🏠 Главное меню", callback_data="go_back")]
            ]),
            parse_mode='Markdown'
        )
        return
    buttons = []
    for fio, person_id in mapping.items():
        buttons.append([InlineKeyboardButton(f"🗑️ Удалить {fio}", callback_data=f"delete_visitor:{person_id}")])
    buttons.append([InlineKeyboardButton("📋 Сведения по заявке", callback_data="show_request_details")])
    buttons.append([InlineKeyboardButton("🏠 Главное меню", callback_data="go_back")])
    await query.edit_message_text(
        "🗑️ *Удаление посетителей*\n\nВыберите посетителя для удаления:",
        reply_markup=InlineKeyboardMarkup(buttons),
        parse_mode='Markdown'
    )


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
    user_data[user_id][VISITE_DATE] = date_str
    user_data[user_id][CORPS] = []
    await query.edit_message_reply_markup(reply_markup=None)
    await show_corps_menu(query, user_id)


PAGE_SIZE = 10  # сколько заявок показывать на одной странице


async def start_find_requests_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Показывает первые PAGE_SIZE заявок с сайта EU (№ и дата).
    Кнопки: «Далее»/«Назад», «Главное меню».
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user_data.setdefault(user_id, {})
    reqs = eu_handler.get_requests_list()
    reqs.sort(
        key=lambda r: datetime.strptime(r.creation_date, "%d.%m.%Y"),
        reverse=True
    )
    user_data[user_id][FINDREQ_LIST] = reqs
    await show_find_requests_page(query, user_id, page=0)


async def show_find_requests_page(query, user_id: int, page: int):
    reqs: list = user_data[user_id][FINDREQ_LIST]
    start = page * PAGE_SIZE
    end = start + PAGE_SIZE
    slice_ = reqs[start:end]

    keyboard = []
    for r in slice_:
        btn_text = f"№{r.number} ({r.visit_date})"
        keyboard.append([InlineKeyboardButton(btn_text,
                                              callback_data=f"search_request_nored:{r.number}")])

    nav_row = []
    if page > 0:
        nav_row.append(InlineKeyboardButton("⬅️ Назад", callback_data=f"findreq_page:{page - 1}"))
    if end < len(reqs):
        nav_row.append(InlineKeyboardButton("Далее ➡️", callback_data=f"findreq_page:{page + 1}"))
    if nav_row:
        keyboard.append(nav_row)

    keyboard.append([InlineKeyboardButton("🏠 Главное меню", callback_data="go_back")])

    await query.edit_message_text(
        f"🔍 *Поиск заявок*\n\nВыберите заявку для просмотра (страница {page + 1}):",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )
    user_data[user_id][FINDREQ_CURR] = page


async def search_request_nored(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    req_number = query.data.split(":", 1)[1]

    result = eu_handler.find_request_by_number(req_number)
    if not result:
        await query.edit_message_text(
            "Заявка не найдена.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Главное меню", callback_data="go_back")]])
        )
        return

    persons = "\n".join("👤 " + p for p in (result.persons or [])) or "нет"
    text = (
        f"📋 *Заявка №{req_number}*\n\n"
        f"📊 **Статус:** {result.status}\n"
        f"📅 **Дата посещения:** {result.visit_date}\n"
        f"📝 **Дата создания:** {result.creation_date}\n"
        f"🏢 **Корпуса:** {result.facility}\n"
        f"👥 **Посетители:**\n{persons}"
    )
    page = user_data.get(user_id, {}).get(FINDREQ_CURR, 0)
    keyboard = [
        [InlineKeyboardButton("🔙 Назад", callback_data=f"findreq_page:{page}")],
        [InlineKeyboardButton("🏠 Главное меню", callback_data="go_back")]
    ]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')


async def paginate_find_requests_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    if FINDREQ_LIST not in user_data.get(user_id, {}):
        await start_find_requests_menu(update, context)
        return

    page = int(query.data.split(":")[1])
    await show_find_requests_page(query, user_id, page)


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
            "🔍 *Заявка не найдена*\n\nПроверьте номер заявки и попробуйте снова.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🏠 Главное меню", callback_data="go_back")]]),
            parse_mode='Markdown'
        )
        return
    persons_list = result.persons if result.persons else []
    persons_text = "\n".join("👤 " + p for p in persons_list) if persons_list else "нет"
    text = (
        f"📋 *Заявка №{req_number}*\n\n"
        f"📊 **Статус:** {result.status}\n"
        f"📅 **Дата посещения:** {result.visit_date}\n"
        f"📝 **Дата создания:** {result.creation_date}\n"
        f"🏢 **Корпуса:** {result.facility}\n"
        f"👥 **Посетители:**\n{persons_text}"
    )
    keyboard = [
        [InlineKeyboardButton("✏️ Редактировать", callback_data="show_request_details")],
        [InlineKeyboardButton("🏠 Главное меню", callback_data="go_back")]
    ]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')


async def delete_visitor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = user_data[user_id]
    person_id = query.data.split(":", 1)[1]

    visit_date_str = data.get(VISITE_DATE)
    admit_start = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
    days_left = (admit_start - date.today()).days

    mapping = user_data[user_id].get(VISITOR_MAPPING, {})
    for fio, pid in list(mapping.items()):
        if pid == person_id:
            del mapping[fio]
    visitor_list = list(mapping.keys())
    data[VISITORS] = visitor_list

    if days_left > 7:
        delayed_id = data.get(DELAYED_REQUEST_ID)
        if delayed_id:
            db_handler.update_delayed_request_visitors(delayed_id, visitor_list)
        await query.edit_message_text(
            "✅ *Посетитель удалён*\n\nЗаявка является отложенной.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📋 Сведения по заявке", callback_data="show_request_details")],
                [InlineKeyboardButton("🏠 Главное меню", callback_data="go_back")]
            ]),
            parse_mode='Markdown'
        )
    else:
        request_uuid = data.get(REQUEST_UUID)
        if not request_uuid:
            await query.edit_message_text("Заявка не найдена.")
            return
        ok = eu_handler.delete_visitor(request_uuid, person_id)
        if ok:
            db_id = data.get(DB_REQUEST_ID)
            if db_id:
                visitors_str = "\n".join("👤 " + v for v in visitor_list)
                db_handler.update_pass_request_visitors(db_id, visitors_str)
            await query.edit_message_text(
                "✅ *Посетитель удалён*\n\nПосетитель успешно удалён из заявки.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("📋 Сведения по заявке", callback_data="show_request_details")],
                    [InlineKeyboardButton("🏠 Главное меню", callback_data="go_back")]
                ]),
                parse_mode='Markdown'
            )
        else:
            await query.edit_message_text(
                "❌ *Ошибка удаления посетителя*\n\nНе удалось удалить посетителя из заявки.",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("📋 Сведения по заявке", callback_data="show_request_details")],
                    [InlineKeyboardButton("🏠 Главное меню", callback_data="go_back")]
                ]),
                parse_mode='Markdown'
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
    request_uuid = data.get(REQUEST_UUID)
    delayed_id = data.get(DELAYED_REQUEST_ID)

    if request_uuid:
        # Удаление обычной заявки
        ok = eu_handler.delete_request(request_uuid)
        if ok:
            db_number = data.get(NUMBER)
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
    visitor_name = user_data[user_id][BULK_LIST][index]

    suggestions = eu_handler.search_visitors_by_api(visitor_name)
    visitor_label = next(
        (s.get("label", visitor_name).split(",")[0] for s in suggestions
         if s.get(PERSON_ID) == visitor_id),
        visitor_name
    )

    visit_date = datetime.strptime(user_data[user_id][VISITE_DATE], "%Y-%m-%d").date()
    days_left = (visit_date - date.today()).days

    # Определяем тип заявки и добавляем посетителя
    is_delayed = days_left > 7 or user_data[user_id].get(REQUEST_TYPE) == REGULAR_REQUEST
    
    if await add_visitor_to_request(user_id, visitor_label, visitor_id, is_delayed):
        user_data[user_id].setdefault(BULK_ADDED, []).append(visitor_label)
        status_text = " (отложенная)" if days_left > 7 else ""
        await query.edit_message_text(f"Добавлен{status_text}: {visitor_label}")
    else:
        await query.edit_message_text("Ошибка добавления посетителя.")
        user_data[user_id][BULK_INDEX] = index + 1
        await process_bulk_next_visitor(update, context, user_id)
        return

    # --- переходим к следующему в списке -------------------------------------
    user_data[user_id][BULK_INDEX] = index + 1
    await process_bulk_next_visitor(update, context, user_id)


async def bulk_register(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    parts = query.data.split(":")
    if len(parts) < 2:
        await query.edit_message_text("Неверные данные.")
        return

    index = int(parts[1])
    user_id = query.from_user.id
    visitor_name = user_data[user_id][BULK_LIST][index]
    fio = visitor_name.split()

    if len(fio) < 2:
        await query.edit_message_text(
            "Введите полное ФИО (Фамилия Имя Отчество). Пример: Кузнецова Анна Петровна",
            reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton("Назад к созданию заявки", callback_data="show_request_details")]])
        )
        user_data[user_id][STATE] = STATE_WAIT_PARTIAL_NAME
        return

    lastname, firstname = fio[0], fio[1]
    middlename = fio[2] if len(fio) > 2 else ""

    if not eu_handler.create_visitor(lastname, firstname, middlename):
        await query.edit_message_text("Ошибка регистрации нового посетителя.")
        return

    await asyncio.sleep(1)
    suggestions = eu_handler.search_visitors_by_api(visitor_name)
    if not suggestions:
        await query.edit_message_text("Не удалось найти нового посетителя в базе.")
        return

    visitor = next(
        (s for s in suggestions if s.get("label", "").split(",")[0].strip().lower() == visitor_name.lower()),
        suggestions[0]
    )
    visitor_id = visitor.get(PERSON_ID)
    visitor_label = visitor.get("label", visitor_name).split(",")[0]

    visit_date = datetime.strptime(user_data[user_id][VISITE_DATE], "%Y-%m-%d").date()
    days_left = (visit_date - date.today()).days

    # Определяем тип заявки и добавляем посетителя
    is_delayed = days_left > 7 or user_data[user_id].get(REQUEST_TYPE) == REGULAR_REQUEST
    
    if await add_visitor_to_request(user_id, visitor_label, visitor_id, is_delayed):
        user_data[user_id].setdefault(BULK_ADDED, []).append(visitor_label)
        status_text = " (отложенная)" if days_left > 7 else ""
        await query.edit_message_text(f"Зарегистрирован и добавлен{status_text}: {visitor_label}")
    else:
        await query.edit_message_text("Ошибка добавления зарегистрированного посетителя.")
        return

    user_data[user_id][BULK_INDEX] = index + 1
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
    await query.edit_message_text(f"Посетитель пропущен: {user_data[user_id][BULK_LIST][index]}")
    user_data[user_id][BULK_INDEX] = index + 1
    await process_bulk_next_visitor(update, context, user_id)


async def smart_check_delayed_requests(context):
    now = datetime.now()
    global next_window

    if next_window["start"] <= now <= next_window["end"]:
        await check_delayed_requests_periodically()

        # После выполнения создаём новое окно
        base_hour = random.randint(8, 16)  # Старт 8–16
        start_minute = random.randint(0, 59)
        start_time = datetime.combine(date.today(), time(hour=base_hour, minute=start_minute))

        # Окончание окна не более чем через 1 час
        end_time = start_time + timedelta(minutes=random.randint(30, 59))
        end_time = min(end_time, datetime.combine(date.today(), time(hour=18)))

        next_window["start"] = start_time
        next_window["end"] = end_time

        logging.info(f"🔁 Установлено новое рабочее окно: {next_window['start'].time()} — {next_window['end'].time()}")


async def _check_supervisor_rights(query, user_id: int) -> bool:
    """Проверяет права супервайзера и показывает сообщение об ошибке если нет прав"""
    if not is_supervisor(user_id):
        await query.edit_message_text("У вас нет прав для доступа к админ-меню.")
        return False
    return True


async def admin_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает админское меню"""
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    if not await _check_supervisor_rights(query, user_id):
        return
    
    keyboard = [
        [InlineKeyboardButton("📊 Все заявки", callback_data="admin_all_requests")],
        [InlineKeyboardButton("👥 Заявки по пользователям", callback_data="admin_users_requests")],
        [InlineKeyboardButton("🔙 Главное меню", callback_data="go_back")]
    ]
    
    await query.edit_message_text(
        "⚙️ *Админ-меню*\n\nВыберите действие для управления системой:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )


async def admin_all_requests(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает все заявки с группировкой по пользователям"""
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    if not await _check_supervisor_rights(query, user_id):
        return
    
    try:
        requests = db_handler.get_all_requests_with_creators()
        
        if not requests:
            await query.edit_message_text(
                "📊 *Все заявки*\n\nЗаявок не найдено.",
                reply_markup=_create_admin_back_keyboard(),
                parse_mode='Markdown'
            )
            return
        
        # Группируем заявки по пользователям для summary
        user_summary = {}
        for req in requests:
            creator_id = req['created_by']
            if creator_id not in user_summary:
                user_summary[creator_id] = {
                    'name': get_user_display_name(creator_id),
                    'count': 0,
                    'last_request': None,
                    'statuses': {}
                }
            user_summary[creator_id]['count'] += 1
            
            # Отслеживаем статусы
            status = req['status']
            user_summary[creator_id]['statuses'][status] = user_summary[creator_id]['statuses'].get(status, 0) + 1
            
            # Последняя заявка
            if not user_summary[creator_id]['last_request'] or req['created_at'] > user_summary[creator_id]['last_request']:
                user_summary[creator_id]['last_request'] = req['created_at']
        
        # Сортируем по количеству заявок
        sorted_users = sorted(user_summary.items(), key=lambda x: x[1]['count'], reverse=True)
        
        # Формируем summary текст
        text = "📊 *Все заявки - Сводка по пользователям*\n\n"
        total_requests = len(requests)
        text += f"📈 *Всего заявок:* {total_requests}\n"
        text += f"👥 *Активных пользователей:* {len(sorted_users)}\n\n"
        
        for i, (user_id, stats) in enumerate(sorted_users[:15], 1):
            text += f"**{i}. {stats['name']}** - {stats['count']} заявок\n"
            
            # Показываем статусы
            status_text = []
            for status, count in stats['statuses'].items():
                status_text.append(f"{status}: {count}")
            if status_text:
                text += f"   📊 Статусы: {', '.join(status_text)}\n"
            
            # Последняя заявка
            if stats['last_request']:
                text += f"   🕐 Последняя: {stats['last_request']}\n"
            text += "\n"
        
        if len(sorted_users) > 15:
            text += f"\n... и еще {len(sorted_users) - 15} пользователей"
        
        await query.edit_message_text(
            text,
            reply_markup=_create_admin_back_keyboard(),
            parse_mode='Markdown'
        )
        
    except Exception as e:
        logging.error(f"Ошибка при получении заявок: {e}")
        await query.edit_message_text(
            "❌ *Ошибка при получении данных о заявках*",
            reply_markup=_create_admin_back_keyboard(),
            parse_mode='Markdown'
        )


async def admin_user_requests(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает заявки конкретного пользователя"""
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    if not await _check_supervisor_rights(query, user_id):
        return
    
    try:
        # Извлекаем ID пользователя из callback_data
        parts = query.data.split(":", 1)
        if len(parts) != 2:
            await query.edit_message_text("❌ Неверные данные.")
            return
        
        target_user_id = int(parts[1])
        
        # Получаем все заявки
        requests = db_handler.get_all_requests_with_creators()
        
        # Фильтруем заявки по пользователю
        user_requests = [req for req in requests if req['created_by'] == target_user_id]
        
        if not user_requests:
            await query.edit_message_text(
                "👤 *Заявки пользователя*\n\nУ выбранного пользователя нет заявок.",
                reply_markup=_create_admin_back_keyboard(),
                parse_mode='Markdown'
            )
            return
        
        # Получаем имя пользователя
        user_name = get_user_display_name(target_user_id)
        
        # Сортируем заявки по дате создания (новые сначала)
        user_requests.sort(key=lambda x: x['created_at'], reverse=True)
        
        # Формируем текст с заявками пользователя
        text = f"👤 *Заявки пользователя: {user_name}*\n\n"
        text += f"📊 *Всего заявок:* {len(user_requests)}\n\n"
        
        for i, req in enumerate(user_requests[:15], 1):  # Показываем первые 15 заявок
            text += f"**{i}. Заявка №{req['number']}**\n"
            text += f"📅 Дата посещения: {req['date']}\n"
            text += f"📊 Статус: {req['status']}\n"
            text += f"🕐 Создана: {req['created_at']}\n\n"
        
        if len(user_requests) > 15:
            text += f"\n... и еще {len(user_requests) - 15} заявок"
        
        # Создаем клавиатуру
        keyboard = [
            [InlineKeyboardButton("🔙 К списку пользователей", callback_data="admin_users_requests")],
            [InlineKeyboardButton("🏠 Админ-меню", callback_data="admin_menu")]
        ]
        
        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
        
    except Exception as e:
        logging.error(f"Ошибка при получении заявок пользователя: {e}")
        await query.edit_message_text(
            "❌ *Ошибка при получении заявок пользователя*",
            reply_markup=_create_admin_back_keyboard(),
            parse_mode='Markdown'
        )





async def admin_users_requests(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает список пользователей для выбора"""
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    if not await _check_supervisor_rights(query, user_id):
        return
    
    try:
        requests = db_handler.get_all_requests_with_creators()
        
        # Группируем заявки по пользователям
        user_stats = {}
        for req in requests:
            creator_id = req['created_by']
            if creator_id not in user_stats:
                user_stats[creator_id] = {
                    'name': get_user_display_name(creator_id),
                    'count': 0,
                    'last_request': None
                }
            user_stats[creator_id]['count'] += 1
            if not user_stats[creator_id]['last_request'] or req['created_at'] > user_stats[creator_id]['last_request']:
                user_stats[creator_id]['last_request'] = req['created_at']
        
        # Сортируем по количеству заявок
        sorted_users = sorted(user_stats.items(), key=lambda x: x[1]['count'], reverse=True)
        
        if not sorted_users:
            await query.edit_message_text(
                "👥 *Заявки по пользователям*\n\nПользователей не найдено.",
                reply_markup=_create_admin_back_keyboard(),
                parse_mode='Markdown'
            )
            return
        
        # Создаем кнопки для каждого пользователя
        keyboard = []
        for creator_id, stats in sorted_users[:20]:  # Показываем топ-20 пользователей
            button_text = f"👤 {stats['name']} ({stats['count']} заявок)"
            keyboard.append([InlineKeyboardButton(button_text, callback_data=f"admin_user_requests:{creator_id}")])
        
        if len(sorted_users) > 20:
            keyboard.append([InlineKeyboardButton(f"📄 Показать еще {len(sorted_users) - 20} пользователей", callback_data="admin_users_requests_more")])
        
        keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data="admin_menu")])
        
        text = "👥 *Заявки по пользователям*\n\nВыберите пользователя для просмотра его заявок:"
        
        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
        
    except Exception as e:
        logging.error(f"Ошибка при получении списка пользователей: {e}")
        await query.edit_message_text(
            "❌ *Ошибка при получении списка пользователей*",
            reply_markup=_create_admin_back_keyboard(),
            parse_mode='Markdown'
        )


async def admin_users_requests_more(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает дополнительных пользователей"""
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    if not await _check_supervisor_rights(query, user_id):
        return
    
    try:
        requests = db_handler.get_all_requests_with_creators()
        
        # Группируем заявки по пользователям
        user_stats = {}
        for req in requests:
            creator_id = req['created_by']
            if creator_id not in user_stats:
                user_stats[creator_id] = {
                    'name': get_user_display_name(creator_id),
                    'count': 0,
                    'last_request': None
                }
            user_stats[creator_id]['count'] += 1
            if not user_stats[creator_id]['last_request'] or req['created_at'] > user_stats[creator_id]['last_request']:
                user_stats[creator_id]['last_request'] = req['created_at']
        
        # Сортируем по количеству заявок
        sorted_users = sorted(user_stats.items(), key=lambda x: x[1]['count'], reverse=True)
        
        # Создаем кнопки для следующих пользователей
        keyboard = []
        for creator_id, stats in sorted_users[20:40]:  # Показываем пользователей 21-40
            button_text = f"👤 {stats['name']} ({stats['count']} заявок)"
            keyboard.append([InlineKeyboardButton(button_text, callback_data=f"admin_user_requests:{creator_id}")])
        
        if len(sorted_users) > 40:
            keyboard.append([InlineKeyboardButton(f"📄 Показать еще {len(sorted_users) - 40} пользователей", callback_data="admin_users_requests_more_2")])
        
        keyboard.append([InlineKeyboardButton("🔙 К первым пользователям", callback_data="admin_users_requests")])
        keyboard.append([InlineKeyboardButton("🏠 Админ-меню", callback_data="admin_menu")])
        
        text = "👥 *Заявки по пользователям (продолжение)*\n\nВыберите пользователя для просмотра его заявок:"
        
        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
        
    except Exception as e:
        logging.error(f"Ошибка при получении дополнительных пользователей: {e}")
        await query.edit_message_text(
            "❌ *Ошибка при получении дополнительных пользователей*",
            reply_markup=_create_admin_back_keyboard(),
            parse_mode='Markdown'
        )


def main():
    application = ApplicationBuilder().token(BOT_TOKEN).build()
    # Начальное значение для рандомного рабочего окна (например, в первые 8:00–12:00 — проверка каждые 20 минут)
    application.job_queue.run_repeating(
        lambda ctx: asyncio.create_task(smart_check_delayed_requests(ctx)),
        interval=1200,  # 20 минут
        first=0
    )
    application.add_handler(CommandHandler("start", start))
    # Создание заявки — команда или кнопка "Создать заявку"
    application.add_handler(CommandHandler("create_request", create_request_entrypoint))
    
    # Универсальный обработчик для неожиданных команд
    application.add_handler(MessageHandler(filters.COMMAND, handle_unexpected_command))
    application.add_handler(CallbackQueryHandler(create_request_entrypoint, pattern="^start_request$"))
    # Обработка выбора типа заявки (одиночная/регулярная)
    application.add_handler(CallbackQueryHandler(handle_request_type_selection, pattern="^(single_request|regular_request)$"))
    # (Оставляем старый обработчик для multi_date_request, если используется где-то ещё)
    #application.add_handler(CallbackQueryHandler(start_request, pattern="^start_request$"))
    application.add_handler(CallbackQueryHandler(pick_date, pattern="^pick_date:"))
    application.add_handler(CallbackQueryHandler(toggle_corp, pattern="^toggle_corp:"))
    application.add_handler(CallbackQueryHandler(finish_corps, pattern="^finish_corps$"))
    # Календарь: выбор нескольких дат
    application.add_handler(
        CallbackQueryHandler(process_calendar_callback, pattern="^(DAY|PREV-MONTH|NEXT-MONTH|IGNORE);"))
    # application.add_handler(CallbackQueryHandler(calendar_add_more, pattern="^calendar_add_more$"))
    application.add_handler(CallbackQueryHandler(calendar_done, pattern="^calendar_done$"))
    # Работа с посетителями
    application.add_handler(CallbackQueryHandler(add_visitor_autocomplete, pattern="^add_visitor_autocomplete$"))
    application.add_handler(CallbackQueryHandler(find_request_by_number, pattern="^find_request_by_number$"))
    application.add_handler(CallbackQueryHandler(confirm_add_visitor, pattern="^confirm_add:"))
    application.add_handler(CallbackQueryHandler(decline_add_visitor, pattern="^decline_add$"))
    application.add_handler(CallbackQueryHandler(confirm_create_new_visitor, pattern="^confirm_create_new$"))
    application.add_handler(CallbackQueryHandler(decline_create_new_visitor, pattern="^decline_create_new$"))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_input))
    # Раздел "Мои заявки"
    application.add_handler(CallbackQueryHandler(search_request_nored, pattern="^search_request_nored:"))
    application.add_handler(CallbackQueryHandler(start_find_requests_menu, pattern="^find_requests_by_number$"))
    application.add_handler(CallbackQueryHandler(paginate_find_requests_menu, pattern="^findreq_page:\\d+$"))
    application.add_handler(CallbackQueryHandler(show_my_requests, pattern="^my_requests$"))
    application.add_handler(CallbackQueryHandler(search_request, pattern="^search_request:"))
    # Действия с заявками из списка "Мои заявки"
    application.add_handler(CallbackQueryHandler(submit_request_from_list, pattern="^submit_request_from_list:"))
    application.add_handler(CallbackQueryHandler(delete_request_from_list, pattern="^delete_request_from_list:"))
    application.add_handler(CallbackQueryHandler(confirm_delete_from_list, pattern="^confirm_delete_from_list:"))
    # Редактирование заявки – полное меню
    application.add_handler(CallbackQueryHandler(show_request_details, pattern="^show_request_details(:\\d+)?$"))
    application.add_handler(CallbackQueryHandler(create_request_on_server, pattern="^create_request_on_server$"))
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
    # (Календарь перенесён выше)
    
    # Админские обработчики
    application.add_handler(CallbackQueryHandler(admin_menu, pattern="^admin_menu$"))
    application.add_handler(CallbackQueryHandler(admin_all_requests, pattern="^admin_all_requests$"))
    application.add_handler(CallbackQueryHandler(admin_users_requests, pattern="^admin_users_requests$"))
    application.add_handler(CallbackQueryHandler(admin_user_requests, pattern="^admin_user_requests:"))
    application.add_handler(CallbackQueryHandler(admin_users_requests_more, pattern="^admin_users_requests_more$"))
    
    # Универсальный обработчик для неожиданных callback_query
    application.add_handler(CallbackQueryHandler(handle_unexpected_callback))
    
    application.run_polling(drop_pending_updates=True)


# ===== Обработка неожиданных callback_query =====
async def handle_unexpected_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик для неожиданных callback_query"""
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("Я вас не понимаю, используйте кнопки, если кнопок нет, напишите /start, также можете написать оператору @KenHHHH.")


# ===== Обработка неожиданных команд =====
async def handle_unexpected_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик для неожиданных команд"""
    await update.message.reply_text("Я вас не понимаю, используйте кнопки, если кнопок нет, напишите /start, также можете написать оператору @KenHHHH.")


# ===== Умная периодическая проверка отложенных заявок с рабочими окнами =====
next_window = {
    "start": datetime.combine(date.today(), time(hour=8)),
    "end": datetime.combine(date.today(), time(hour=12))
}


# ===== Периодическая проверка отложенных заявок =====
async def check_delayed_requests_periodically():
    current_hour = datetime.now().hour
    if current_hour < 8 or current_hour > 18:  # Расширяем рабочее окно до 18:00
        logging.info("check_delayed_requests_periodically: вне рабочего окна 8-18.")
        return
    try:
        delayed_requests = db_handler.get_delayed_requests_from_db()
        today = date.today()
        logging.info(f"Проверка отложенных заявок: найдено {len(delayed_requests)} заявок")
        
        for request in delayed_requests:
            try:
                visit_date_str = request[VISITE_DATE]
                # Теперь дата всегда в формате YYYY-MM-DD
                visit_date = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
                days_left = (visit_date - today).days
                
                logging.info(f"Отложенная заявка {request['id']}: до визита {days_left} дней")
                
                if days_left <= 7:
                    logging.info(f"Создаем отложенную заявку {request['id']} (до визита {days_left} дней)")
                    
                    # Проверяем авторизацию и переподключаемся при необходимости
                    if not eu_handler.is_authorized:
                        logging.info("Сессия EU истекла, выполняем переподключение...")
                        eu_handler.reconnect()
                    
                    selected_uuids = request["request_data"].get(CORPS, [])
                    user_id = request["telegram_id"]
                    
                    success, html_answer = eu_handler.create_real_pass_request(visit_date, selected_uuids)
                    if not success or not html_answer:
                        logging.error(f"Ошибка при создании отложенной заявки {request['id']}")
                        continue
                    
                    request_uuid = eu_handler.extract_uuid_from_html(html_answer)
                    
                    if request_uuid:
                        eu_handler.open_request_page(request_uuid)
                        details = eu_handler.parse_request_details(html_answer)
                        
                        # Добавляем посетителей
                        visitors_list = request["request_data"].get(VISITORS, [])
                        for vis in visitors_list:
                            try:
                                suggestions = eu_handler.search_visitors_by_api(vis)
                                if suggestions:
                                    visitor_data = suggestions[0]
                                    visitor_id = visitor_data.get(PERSON_ID)
                                    ok = eu_handler.add_visitor_by_id(request_uuid, visitor_id)
                                    if ok:
                                        logging.info(f"Посетитель {vis} успешно добавлен в заявку {request_uuid}")
                                    else:
                                        logging.warning(f"Не удалось добавить посетителя {vis} в заявку {request_uuid}")
                            except Exception as e:
                                logging.error(f"Ошибка добавления посетителя {vis}: {e}")
                        
                        # Отправляем заявку на согласование
                        ok = eu_handler.submit_request(request_uuid)
                        if ok:
                            logging.info(f"Заявка {request_uuid} отправлена на согласование")
                        else:
                            logging.warning(f"Не удалось отправить заявку {request_uuid} на согласование")
                        
                        # Сохраняем в БД
                        visitors_text = "\n".join("👤 " + v for v in visitors_list)
                        corps_names = [k for k, v in corp_full_to_uuid.items() if v in selected_uuids]
                        
                        try:
                            db_handler.create_pass_request_in_db(
                                details[NUMBER],
                                details[VISITE_DATE],
                                ", ".join(corps_names),
                                visitors_text,
                                details[STATUS],
                                "участие в совещании",
                                user_id
                            )
                            # Удаляем отложенную заявку
                            db_handler.delete_delayed_request(request["id"])
                            logging.info(f"Отложенная заявка {request['id']} успешно создана и сохранена в БД")
                        except Exception as e:
                            logging.error(f"Ошибка сохранения заявки в БД: {e}")
                    else:
                        logging.warning(f"Не удалось извлечь uuid при автосоздании заявки {request['id']}")
                        
            except Exception as e:
                logging.error(f"Ошибка обработки отложенной заявки {request.get('id', 'unknown')}: {e}")
                continue
                
    except Exception as e:
        logging.error(f"Ошибка проверки отложенных заявок: {e}")

if __name__ == "__main__":
    main()



