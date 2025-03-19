"""
Bot.py

Telegram-бот для работы с системой заявок.
Функционал:
- Создание заявки (выбор даты, корпусов)
- Добавление/удаление посетителей (с отображением полного ФИО, полученного из автокомплита)
- Отправка заявки на согласование
- Удаление заявки до отправки
- Просмотр данных заявки

Для работы с базой данных используются функции из db_handler.
"""

import os
import logging
import re
import json
from datetime import datetime, date, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, ContextTypes,
    CallbackQueryHandler, MessageHandler, filters
)
from scud import EUHandler
import db_handler

# Токен бота
BOT_TOKEN = os.environ.get('BOT_TOKEN', '8046096739:AAGUjDwG--6NyABq0sTqb35K1kYky53GLOU')

# Словарь для хранения данных сессии пользователей
user_data = {}

logging.basicConfig(level=logging.DEBUG)
ALLOWED_USER_IDS = {825281826, 695728483, 403054226}
eu_handler = EUHandler()


def has_access(user_id: int) -> bool:
    """
    Проверяет, имеет ли пользователь права для работы с ботом.
    """
    return user_id in ALLOWED_USER_IDS


async def show_main_menu(query):
    """
    Отображает главное меню.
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
    Обработчик команды /start.
    Инициализирует сессию и выводит главное меню.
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
    Обработчик создания заявки.
    Запрашивает выбор даты посещения.
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user_data[user_id] = {}
    # Обнуляем сопоставление посетителей (ФИО -> person_id)
    user_data[user_id]['visitor_mapping'] = {}
    today = date.today()
    dates = [
        (today + timedelta(days=i)).strftime("%Y-%m-%d")
        for i in range(7) if (today + timedelta(days=i)).weekday() != 6
    ]
    buttons = [[InlineKeyboardButton(d, callback_data=f"pick_date:{d}")] for d in dates]
    buttons.append([InlineKeyboardButton("Назад", callback_data="go_back")])
    await query.edit_message_text("Выберите дату посещения:", reply_markup=InlineKeyboardMarkup(buttons))


async def pick_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Сохраняет выбранную дату и переходит к выбору корпусов.
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    date_str = query.data.split(":")[1]
    user_data[user_id]['visit_date'] = date_str
    user_data[user_id]['corps'] = []
    await show_corps_menu(query, user_id)


async def show_corps_menu(query, user_id):
    """
    Отображает меню выбора корпусов.
    """
    all_corps = ["ГУК", "УЛК", "Роботоцентр", "НОМТЦ", "СМ+Э", "МТКП", "СК"]
    chosen = set(user_data[user_id]['corps'])
    buttons = []
    for corp in all_corps:
        label = f"✓ {corp}" if corp in chosen else corp
        buttons.append([InlineKeyboardButton(label, callback_data=f"toggle_corp:{corp}")])
    buttons.append([InlineKeyboardButton("Готово", callback_data="finish_corps")])
    buttons.append([InlineKeyboardButton("Назад", callback_data="go_back")])
    text = "Выберите корпуса (можно несколько). Сейчас выбрано: " + (", ".join(chosen) if chosen else "—")
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(buttons))


async def toggle_corp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Переключает выбор корпуса.
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    corp = query.data.split(":")[1]
    if 'corps' not in user_data[user_id]:
        user_data[user_id]['corps'] = []
    corps_list = user_data[user_id]['corps']
    if corp in corps_list:
        corps_list.remove(corp)
    else:
        corps_list.append(corp)
    await show_corps_menu(query, user_id)


async def finish_corps(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Завершает выбор корпусов, создает заявку, сохраняет её в БД и переходит к дальнейшим действиям.
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = user_data[user_id]
    visit_date_str = data.get('visit_date')
    corps = data.get('corps', [])
    if not visit_date_str:
        await query.edit_message_text("Дата не указана.")
        return
    try:
        visit_date_obj = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
    except Exception:
        await query.edit_message_text("Неверный формат даты.")
        return
    success, html_answer = eu_handler.create_real_pass_request(visit_date_obj, corps)
    if not success or not html_answer:
        await query.edit_message_text("Ошибка при создании заявки!")
        return

    # Извлекаем uuid заявки из HTML-ответа
    match = re.search(r'/skud/requests/uuid/([0-9a-f-]+)/ok', html_answer)
    if not match:
        match = re.search(r'([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})', html_answer)
    if not match:
        await query.edit_message_text("Не удалось найти uuid заявки в ответе.\nHTML:\n" + html_answer)
        return
    request_uuid = match.group(1)
    data['request_uuid'] = request_uuid
    eu_handler.open_request_page(request_uuid)
    details = eu_handler.parse_request_details(html_answer)
    if "number" not in details or "status" not in details or "visit_date" not in details:
        await query.edit_message_text("Не удалось извлечь номер, статус или дату заявки.")
        return

    # Сохраняем заявку в БД
    try:
        db_id = db_handler.create_pass_request_in_db(
            details["number"],
            details["visit_date"],
            ", ".join(corps),
            details.get("visitors", []),
            details["status"],
            user_id
        )
    except Exception as e:
        logging.error("Ошибка сохранения заявки в БД: %s", e)
        await query.edit_message_text("Ошибка сохранения заявки в базе данных.")
        return
    data['db_request_id'] = db_id
    # Изначально список посетителей может быть пустым
    data['visitors'] = details.get("visitors", [])
    keyboard = [
        [InlineKeyboardButton("Добавить посетителя", callback_data="add_visitor_autocomplete")],
        [InlineKeyboardButton("К данным по заявке", callback_data="show_request_details")]
    ]
    await query.edit_message_text("Заявка создана. Выберите дальнейшее действие:",
                                  reply_markup=InlineKeyboardMarkup(keyboard))


async def add_visitor_autocomplete(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Запускает процесс добавления посетителя.
    Запрашивает ввод части фамилии или ФИО нового посетителя.
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user_data[user_id]['state'] = 'wait_partial_name'
    await query.edit_message_text(
        "Введите часть фамилии (пример: Бурк). Если посетитель не найден, введите ФИО нового посетителя (фамилия имя отчество).",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Назад к созданию заявки", callback_data="show_request_details")]])
    )


async def handle_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обрабатывает ввод текста от пользователя для поиска или создания посетителя.
    """
    user_id = update.effective_chat.id
    text = update.message.text.strip()
    if user_id not in user_data:
        await update.message.reply_text("Сессия потеряна. Используйте /start")
        return
    state = user_data[user_id].get('state')
    if state == 'wait_partial_name':
        request_uuid = user_data[user_id].get('request_uuid')
        if not request_uuid:
            await update.message.reply_text("Не найден uuid заявки.")
            return
        suggestions = eu_handler.search_visitors_by_api(text)
        logging.debug(f"Подсказки: {suggestions}")
        if not suggestions:
            user_data[user_id]['state'] = 'create_new_visitor'
            await update.message.reply_text(
                "Посетитель не найден. Введите ФИО нового посетителя (фамилия имя отчество):",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Назад к созданию заявки", callback_data="show_request_details")]])
            )
            return
        # Берем первую подсказку и используем поле "label" как полное ФИО
        visitor_id = suggestions[0].get("person_id")
        visitor_label = suggestions[0].get("label", "Неизвестный")
        if not visitor_id:
            await update.message.reply_text("У первой подсказки нет поля 'person_id'.")
            return
        ok = eu_handler.add_visitor_by_id(request_uuid, visitor_id)
        if ok:
            # Сохраняем сопоставление ФИО -> person_id
            user_data[user_id].setdefault("visitor_mapping", {})[visitor_label] = visitor_id
            # Формируем список посетителей на основе mapping
            visitor_list = list(user_data[user_id].get("visitor_mapping", {}).keys())
            user_data[user_id]['visitors'] = visitor_list
            db_id = user_data[user_id].get('db_request_id')
            if db_id:
                db_handler.update_pass_request_visitors(db_id, visitor_list)
            keyboard = [
                [InlineKeyboardButton("Добавить ещё", callback_data="add_visitor_autocomplete")],
                [InlineKeyboardButton("К данным по заявке", callback_data="show_request_details")],
                [InlineKeyboardButton("Отправить на согласование", callback_data="submit_request")]
            ]
            await update.message.reply_text(f"Посетитель {visitor_label} добавлен! Хотите добавить ещё?",
                                            reply_markup=InlineKeyboardMarkup(keyboard))
        else:
            await update.message.reply_text("Ошибка добавления посетителя!")
    elif state == 'create_new_visitor':
        parts = text.split()
        if len(parts) < 2:
            await update.message.reply_text(
                "Введите ФИО в формате: Фамилия Имя [Отчество]",
                reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Назад к созданию заявки", callback_data="show_request_details")]])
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
                request_uuid = user_data[user_id].get('request_uuid')
                if not request_uuid:
                    await update.message.reply_text("Не найден uuid заявки.")
                    return
                add_ok = eu_handler.add_visitor_by_id(request_uuid, visitor_id)
                if add_ok:
                    user_data[user_id].setdefault("visitor_mapping", {})[visitor_label] = visitor_id
                    # Обновляем список посетителей из mapping
                    visitor_list = list(user_data[user_id].get("visitor_mapping", {}).keys())
                    user_data[user_id]['visitors'] = visitor_list
                    db_id = user_data[user_id].get('db_request_id')
                    if db_id:
                        db_handler.update_pass_request_visitors(db_id, visitor_list)
                    keyboard = [
                        [InlineKeyboardButton("Добавить ещё", callback_data="add_visitor_autocomplete")],
                        [InlineKeyboardButton("К данным по заявке", callback_data="show_request_details")],
                        [InlineKeyboardButton("Отправить на согласование", callback_data="submit_request")]
                    ]
                    await update.message.reply_text(f"Новый посетитель {visitor_label} создан и добавлен!",
                                                    reply_markup=InlineKeyboardMarkup(keyboard))
                else:
                    await update.message.reply_text("Ошибка добавления нового посетителя в заявку!")
            else:
                await update.message.reply_text("Не удалось найти нового посетителя в базе.")
        else:
            await update.message.reply_text("Ошибка создания нового посетителя!")
        user_data[user_id]['state'] = None
    else:
        await update.message.reply_text("Неизвестная команда. Используйте меню /start.")


async def submit_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Отправляет заявку на согласование и выводит итоговую информацию.
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = user_data[user_id]
    request_uuid = data.get('request_uuid')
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
        await query.edit_message_text(text,
                                      reply_markup=InlineKeyboardMarkup(
                                          [[InlineKeyboardButton("К данным по заявке", callback_data="show_request_details")]]
                                      ))
    else:
        await query.edit_message_text("Ошибка при отправке заявки на согласование.")


async def show_my_requests(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Извлекает заявки пользователя из БД и выводит краткую информацию.
    """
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
                # Если поле visitors уже является списком, используем его
                if isinstance(r['visitors'], list):
                    visitors = r['visitors']
                else:
                    visitors = json.loads(r['visitors']) if r['visitors'] else []
            except Exception:
                visitors = []
            line = (f"№{r['number']} | {r['date']} | Посетители: "
                    f"{', '.join(visitors) if visitors else 'нет'}")
            lines.append(line)
        text = "\n".join(lines)
    await update.callback_query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Главное меню", callback_data="go_back")]])
    )


async def find_request_by_number(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Позволяет выбрать заявку из списка по её номеру.
    """
    query = update.callback_query
    await query.answer()
    requests_list = eu_handler.get_requests_list()
    if not requests_list:
        await query.edit_message_text("Нет заявок для выбора.",
                                      reply_markup=InlineKeyboardMarkup(
                                          [[InlineKeyboardButton("Назад", callback_data="go_back")]]
                                      ))
        return
    keyboard = []
    for r in requests_list:
        keyboard.append([InlineKeyboardButton(f"Заявка №{r.number} ({r.status})", callback_data=f"search_request:{r.number}")])
    keyboard.append([InlineKeyboardButton("Назад", callback_data="go_back")])
    await query.edit_message_text("Выберите заявку:", reply_markup=InlineKeyboardMarkup(keyboard))


async def search_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Ищет заявку по номеру и отображает её детали.
    """
    query = update.callback_query
    await query.answer()
    req_number = query.data.split(":")[1]
    result = eu_handler.find_request_by_number(req_number)
    if not result:
        await query.edit_message_text("Заявка не найдена.",
                                      reply_markup=InlineKeyboardMarkup(
                                          [[InlineKeyboardButton("Назад", callback_data="go_back")]]
                                      ))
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
    await query.edit_message_text(text,
                                  reply_markup=InlineKeyboardMarkup(
                                      [[InlineKeyboardButton("Назад", callback_data="go_back")]]
                                  ))


async def show_request_details(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Отображает полную информацию по заявке с кнопками:
    - Отправить на согласование
    - Добавить ещё посетителя
    - Удалить посетителя
    - Удалить заявку
    - Главное меню
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    request_uuid = user_data[user_id].get('request_uuid')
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
    """
    Отображает меню удаления посетителя.
    Показывает список посетителей (из сохраненного mapping) для удаления.
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    mapping = user_data[user_id].get("visitor_mapping", {})
    if not mapping:
        await query.edit_message_text("Нет посетителей для удаления.",
                                      reply_markup=InlineKeyboardMarkup([
                                          [InlineKeyboardButton("К данным по заявке", callback_data="show_request_details")],
                                          [InlineKeyboardButton("Главное меню", callback_data="go_back")]
                                      ]))
        return
    buttons = []
    for fio, person_id in mapping.items():
        buttons.append([InlineKeyboardButton(f"Удалить {fio}", callback_data=f"delete_visitor:{person_id}")])
    buttons.append([InlineKeyboardButton("К данным по заявке", callback_data="show_request_details")])
    buttons.append([InlineKeyboardButton("Главное меню", callback_data="go_back")])
    await query.edit_message_text("Выберите посетителя для удаления:",
                                  reply_markup=InlineKeyboardMarkup(buttons))


async def delete_visitor(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Удаляет выбранного посетителя из заявки и обновляет данные.
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = user_data[user_id]
    request_uuid = data.get('request_uuid')
    if not request_uuid:
        await query.edit_message_text("Заявка не найдена.")
        return
    person_id = query.data.split(":")[1]
    ok = eu_handler.delete_visitor(request_uuid, person_id)
    if ok:
        mapping = user_data[user_id].get("visitor_mapping", {})
        for fio, pid in list(mapping.items()):
            if pid == person_id:
                del mapping[fio]
        visitor_list = list(mapping.keys())
        data['visitors'] = visitor_list
        db_id = data.get('db_request_id')
        if db_id:
            db_handler.update_pass_request_visitors(db_id, visitor_list)
        await query.edit_message_text("Посетитель удалён.",
                                      reply_markup=InlineKeyboardMarkup([
                                          [InlineKeyboardButton("К данным по заявке", callback_data="show_request_details")],
                                          [InlineKeyboardButton("Главное меню", callback_data="go_back")]
                                      ]))
    else:
        await query.edit_message_text("Ошибка удаления посетителя.",
                                      reply_markup=InlineKeyboardMarkup([
                                          [InlineKeyboardButton("К данным по заявке", callback_data="show_request_details")],
                                          [InlineKeyboardButton("Главное меню", callback_data="go_back")]
                                      ]))


async def delete_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Удаляет заявку до отправки на согласование.
    Вызывает метод delete_request класса EUHandler.
    После успешного удаления возвращает пользователя в главное меню.
    """
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    request_uuid = user_data[user_id].get('request_uuid')
    if not request_uuid:
        await query.edit_message_text("Заявка не найдена.")
        return
    ok = eu_handler.delete_request(request_uuid)
    if ok:
        await query.edit_message_text("Заявка удалена.",
                                      reply_markup=InlineKeyboardMarkup([
                                          [InlineKeyboardButton("Главное меню", callback_data="go_back")]
                                      ]))
        user_data[user_id] = {}
    else:
        await query.edit_message_text("Ошибка при удалении заявки.",
                                      reply_markup=InlineKeyboardMarkup([
                                          [InlineKeyboardButton("К данным по заявке", callback_data="show_request_details")],
                                          [InlineKeyboardButton("Главное меню", callback_data="go_back")]
                                      ]))


async def go_back(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Возвращает пользователя в главное меню.
    """
    query = update.callback_query
    await query.answer()
    await show_main_menu(query)


def main():
    """
    Основная функция запуска бота.
    Регистрирует обработчики команд и запускает polling.
    """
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