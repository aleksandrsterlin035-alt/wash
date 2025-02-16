import os
import logging
import re
from datetime import datetime, date, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, ContextTypes,
    CallbackQueryHandler, MessageHandler, filters
)
from scud import EUHandler

BOT_TOKEN = os.environ.get('BOT_TOKEN', '8046096739:AAHsZWdjkN73AS-b8EslJUfLwyW3TDxpadE')

user_data = {}
logging.basicConfig(level=logging.DEBUG)

ALLOWED_USER_IDS = {825281826, 695728483, 403054226}

eu_handler = EUHandler()

def has_access(user_id: int) -> bool:
    return user_id in ALLOWED_USER_IDS

# Главное меню
async def show_main_menu(query):
    keyboard = [
        [InlineKeyboardButton("Создать заявку", callback_data="start_request")],
        [InlineKeyboardButton("Найти заявку по номеру", callback_data="find_request_by_number")]
    ]
    await query.edit_message_text("Главное меню. Выберите действие:", reply_markup=InlineKeyboardMarkup(keyboard))

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    if user_id not in ALLOWED_USER_IDS:
        await update.message.reply_text(f"Нет прав. Ваш ID: {user_id}")
        return

    user_data.pop(user_id, None)
    keyboard = [
        [InlineKeyboardButton("Создать заявку", callback_data="start_request")],
        [InlineKeyboardButton("Найти заявку по номеру", callback_data="find_request_by_number")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    if update.message:
        await update.message.reply_text("Привет! Выберите действие:", reply_markup=reply_markup)
    else:
        query = update.callback_query
        await query.edit_message_text("Привет! Выберите действие:", reply_markup=reply_markup)

# 1) Выбор даты
async def start_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user_data[user_id] = {}

    today = date.today()
    dates = [
        (today + timedelta(days=i)).strftime("%Y-%m-%d")
        for i in range(7)
        if (today + timedelta(days=i)).weekday() != 6
    ]
    buttons = []
    for d in dates:
        buttons.append([InlineKeyboardButton(d, callback_data=f"pick_date:{d}")])
    buttons.append([InlineKeyboardButton("Назад в меню", callback_data="go_back")])
    await query.edit_message_text("Выберите дату посещения:", reply_markup=InlineKeyboardMarkup(buttons))

async def pick_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    date_str = query.data.split(":")[1]
    user_data[user_id]['visit_date'] = date_str
    user_data[user_id]['corps'] = []
    await show_corps_menu(query, user_id)

# 2) Выбор корпусов
async def show_corps_menu(query, user_id):
    all_corps = ["ГУК", "УЛК", "Роботоцентр", "НОМТЦ", "СМ+Э", "МТКП", "СК"]
    chosen = set(user_data[user_id]['corps'])

    buttons = []
    for corp in all_corps:
        label = f"✓ {corp}" if corp in chosen else corp
        buttons.append([InlineKeyboardButton(label, callback_data=f"toggle_corp:{corp}")])
    buttons.append([InlineKeyboardButton("Готово", callback_data="finish_corps")])
    buttons.append([InlineKeyboardButton("Назад в меню", callback_data="go_back")])

    text = "Выберите корпуса (можно несколько). Сейчас выбрано: " + (", ".join(chosen) if chosen else "—")
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(buttons))

async def toggle_corp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    corp = query.data.split(":")[1]

    corps_list = user_data[user_id]['corps']
    if corp in corps_list:
        corps_list.remove(corp)
    else:
        corps_list.append(corp)

    await show_corps_menu(query, user_id)

# 3) Создаём заявку, парсим uuid_request
async def finish_corps(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    data = user_data[user_id]
    visit_date_str = data.get('visit_date')
    corps = data.get('corps', [])

    if not visit_date_str:
        await query.edit_message_text("Нет даты!")
        return

    # Создаём заявку
    try:
        visit_date = datetime.strptime(visit_date_str, "%Y-%m-%d").date()
    except:
        await query.edit_message_text("Неверная дата.")
        return

    success, html_answer = eu_handler.create_real_pass_request(visit_date, corps)
    if not success or not html_answer:
        await query.edit_message_text("Ошибка при создании заявки.")
        return

    match = re.search(r'window\.uuid_request\s*=\s*"([^"]+)"', html_answer)
    if not match:
        await query.edit_message_text("Не нашли uuid_request в ответе.")
        return

    request_uuid = match.group(1)
    data['request_uuid'] = request_uuid

    # Открываем страницу заявки
    eu_handler.open_request_page(request_uuid)

    # Предлагаем добавлять посетителей
    keyboard = [
        [InlineKeyboardButton("Добавить посетителя (автокомплит)", callback_data="add_visitor_autocomplete")],
        [InlineKeyboardButton("Назад в меню", callback_data="go_back")]
    ]
    await query.edit_message_text(
        "Заявка создана. Теперь добавим посетителей?",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

# 4) Автокомплит: вводим фамилию
async def add_visitor_autocomplete(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    user_data[user_id]['state'] = 'wait_partial_name'

    await query.edit_message_text(
        "Введите часть фамилии, например: Бурк",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад в меню", callback_data="go_back")]
        ])
    )

# При вводе текста
async def handle_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_chat.id
    text = update.message.text.strip()

    if user_id not in user_data:
        await update.message.reply_text("Сессия потеряна. /start")
        return

    state = user_data[user_id].get('state')
    if state == 'wait_partial_name':
        request_uuid = user_data[user_id].get('request_uuid')
        if not request_uuid:
            await update.message.reply_text("Не найден uuid заявки.")
            return

        # Ищем подходящих людей
        results = eu_handler.search_visitors_by_api(text)
        if not results:
            await update.message.reply_text("Автокомплит не дал результатов.")
            return

        # Берём первого
        visitor_id = results[0].get('person_id')
        if not visitor_id:
            await update.message.reply_text("У первого результата нет person_id.")
            return

        # Добавляем
        ok = eu_handler.add_visitor_by_id(request_uuid, visitor_id)
        if ok:
            # Предлагаем добавить ещё
            keyboard = [
                [InlineKeyboardButton("Добавить ещё", callback_data="add_visitor_autocomplete")],
                [InlineKeyboardButton("Назад в меню", callback_data="go_back")]
            ]
            await update.message.reply_text(
                "Посетитель успешно добавлен! Хотите добавить ещё?",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
        else:
            await update.message.reply_text("Ошибка при добавлении посетителя.")
    else:
        await update.message.reply_text("Неизвестная команда. Используйте /start или кнопки меню.")

# Поиск заявки по номеру (пример)
async def find_request_by_number(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    requests_list = eu_handler.get_requests_list()
    if not requests_list:
        await query.edit_message_text(
            "Нет заявок.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Назад", callback_data="go_back")]])
        )
        return

    keyboard = []
    for r in requests_list:
        btn_text = f"Заявка №{r.number} ({r.status})"
        keyboard.append([InlineKeyboardButton(btn_text, callback_data=f"search_request:{r.number}")])
    keyboard.append([InlineKeyboardButton("Назад", callback_data="go_back")])

    await query.edit_message_text("Выберите заявку:", reply_markup=InlineKeyboardMarkup(keyboard))

async def search_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    req_num = query.data.split(":")[1]
    result = eu_handler.find_request_by_number(req_num)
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
        f"Автор: {result.creator}\n"
        f"Цель визита: {result.purpose}\n"
        f"Отправлена на согласование: {result.sent_for_approval}\n"
        f"Обработал: {result.processed_by}\n"
        f"Примечание: {result.note}\n"
    )
    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("Назад", callback_data="go_back")]])
    )

async def go_back(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await show_main_menu(query)

def main():
    application = ApplicationBuilder().token(BOT_TOKEN).build()

    application.add_handler(CommandHandler("start", start))

    application.add_handler(CallbackQueryHandler(start_request, pattern="^start_request$"))
    application.add_handler(CallbackQueryHandler(pick_date, pattern="^pick_date:"))
    application.add_handler(CallbackQueryHandler(toggle_corp, pattern="^toggle_corp:"))
    application.add_handler(CallbackQueryHandler(finish_corps, pattern="^finish_corps$"))

    # Автокомплит
    application.add_handler(CallbackQueryHandler(add_visitor_autocomplete, pattern="^add_visitor_autocomplete$"))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_input))

    # Поиск заявки
    application.add_handler(CallbackQueryHandler(find_request_by_number, pattern="^find_request_by_number$"))
    application.add_handler(CallbackQueryHandler(search_request, pattern="^search_request:"))

    application.add_handler(CallbackQueryHandler(go_back, pattern="^go_back$"))

    application.run_polling()

if __name__ == "__main__":
    main()