import os
import logging
import datetime
import random
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, ContextTypes,
    CallbackQueryHandler, MessageHandler, filters)
from scud import EUHandler
from scud import create_pass_request_in_db, get_user_requests_from_db, get_request_by_number_from_db

BOT_TOKEN = os.environ.get('BOT_TOKEN', '8046096739:AAHsZWdjkN73AS-b8EslJUfLwyW3TDxpadE')

# Глобальная структура для хранения данных пользователей
user_data = {}

# Глобальный список заявок (заглушка для хранения данных, созданных через бот)
mock_requests = []

# Настройка логирования
logging.basicConfig(level=logging.DEBUG)

# ID пользователей с правами
ALLOWED_USER_IDS = {825281826, 695728483, 403054226}

eu_handler = EUHandler()  # экземпляр для реальных заявок

def has_access(user_id: int) -> bool:
    return user_id in ALLOWED_USER_IDS

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id

    if user_id not in ALLOWED_USER_IDS:
        await update.message.reply_text(f"У вас нет прав, ваш Telegram ID: {user_id}")
        return

    keyboard = [
        [InlineKeyboardButton("Создать заявку", callback_data="start_request")],
        [InlineKeyboardButton("Посмотреть мои заявки", callback_data="view_requests")],
        [InlineKeyboardButton("Найти заявку по номеру", callback_data="find_request_by_number")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    if update.message:
        await update.message.reply_text(
            "Добро пожаловать! Выберите действие:",
            reply_markup=reply_markup
        )
    elif update.callback_query:
        query = update.callback_query
        await query.edit_message_text(
            "Добро пожаловать! Выберите действие:",
            reply_markup=reply_markup
        )

async def create_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user_id = query.from_user.id
    data = user_data[user_id]

    # Готовим данные
    visit_date = data['visit_date']  # уже в виде строки
    corp = data['corp']
    visitors = data['visitors']  # это список словарей
    # создатель заявки — это user_id, можно записать в таблицу, чтобы знать, кто автор

    request_number = create_pass_request_in_db(visit_date, corp, visitors, user_id)
    user_data.pop(user_id, None)

    await query.edit_message_text(
        text=f"Заявка успешно создана!\n\nНомер заявки: {request_number}\nСтатус: Создана",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="go_back")]
        ])
    )

async def start_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    today = datetime.date.today()
    dates = [
        (today + datetime.timedelta(days=i)).strftime("%d.%m.%Y")
        for i in range(7)
        if (today + datetime.timedelta(days=i)).weekday() != 6
    ]

    keyboard = [[InlineKeyboardButton(date, callback_data=f"select_date:{date}")] for date in dates]
    keyboard.append([InlineKeyboardButton("Назад", callback_data="go_back")])

    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text("Выберите дату посещения:", reply_markup=reply_markup)

async def select_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    selected_date = query.data.split(":")[1]

    if user_id not in user_data:
        user_data[user_id] = {}

    user_data[user_id]['visit_date'] = selected_date

    keyboard = [
        [InlineKeyboardButton("ГУК", callback_data="select_corp:ГУК")],
        [InlineKeyboardButton("УЛК", callback_data="select_corp:УЛК")],
        [InlineKeyboardButton("Роботоцентр", callback_data="select_corp:Роботоцентр")],
        [InlineKeyboardButton("НОМТЦ", callback_data="select_corp:НОМТЦ")],
        [InlineKeyboardButton("СМ+Э", callback_data="select_corp:СМ+Э")],
        [InlineKeyboardButton("МНКП", callback_data="select_corp:МНКП")],
        [InlineKeyboardButton("СК", callback_data="select_corp:СК")],
        [InlineKeyboardButton("Назад", callback_data="start_request")],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text("Выберите корпус:", reply_markup=reply_markup)

async def select_corp(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    selected_corp = query.data.split(":")[1]

    user_data[user_id]['corp'] = selected_corp

    await query.edit_message_text(
        "Введите фамилию, имя и отчество посетителя через пробел:",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="select_date")]
        ])
    )

async def handle_visitor_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_chat.id
    text = update.message.text

    # Если здесь какая-то логика для другого функционала,
    # можно добавить проверки, но сейчас нам это не нужно,
    # так как мы отказались от ручного ввода номера заявки.

    try:
        if user_id not in user_data:
            await update.message.reply_text("Произошла ошибка. Попробуйте снова начать процесс с команды /start.")
            return

        if 'visitors' not in user_data[user_id]:
            user_data[user_id]['visitors'] = []

        parts = text.split()
        if len(parts) != 3:
            raise ValueError("Введите корректное ФИО через пробел (Фамилия Имя Отчество).")

        visitor = {
            "last_name": parts[0],
            "first_name": parts[1],
            "middle_name": parts[2],
        }
        user_data[user_id]['visitors'].append(visitor)

        if len(user_data[user_id]['visitors']) < 10:
            await update.message.reply_text(
                "Добавить еще одного посетителя?",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("Да", callback_data="add_visitor")],
                    [InlineKeyboardButton("Нет", callback_data="confirm_data")]
                ])
            )
        else:
            await update.message.reply_text(
                "Достигнуто максимальное количество посетителей. Подтвердите данные:",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("Подтвердить", callback_data="create_request")],
                    [InlineKeyboardButton("Изменить", callback_data="edit_visitors")]
                ])
            )
    except ValueError as e:
        await update.message.reply_text(str(e))
    except Exception as e:
        logging.error(f"Ошибка обработки ФИО: {e}")
        await update.message.reply_text("Произошла ошибка. Попробуйте снова.")

async def confirm_data(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    data = user_data.get(user_id, {})

    visitors_info = "\n".join(
        f"{v['last_name']} {v['first_name']} {v['middle_name']}"
        for v in data.get('visitors', [])
    )

    summary = (
        f"Дата посещения: {data.get('visit_date')}\n"
        f"Корпус: {data.get('corp')}\n"
        f"Посетители:\n{visitors_info}"
    )

    await query.edit_message_text(
        f"Подтвердите корректность данных:\n\n{summary}",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Подтвердить", callback_data="create_request")],
            [InlineKeyboardButton("Изменить", callback_data="edit_visitors")],
            [InlineKeyboardButton("Назад", callback_data="select_corp_back")],
        ])
    )

async def create_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    user_id = query.from_user.id
    data = user_data[user_id]

    request_number = random.randint(1000, 9999)

    mock_requests.append({
        'number': request_number,
        'date': data['visit_date'],
        'corp': data['corp'],
        'visitors': data['visitors'],
        'status': 'Создана'
    })

    user_data.pop(user_id, None)

    await query.edit_message_text(
        text=f"Заявка успешно создана!\n\nНомер заявки: {request_number}\nСтатус: Создана",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="go_back")]
        ])
    )

async def edit_visitors(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    if user_id not in user_data:
        await query.edit_message_text("Произошла ошибка. Попробуйте снова начать процесс с команды /start.")
        return

    user_data[user_id]['visitors'] = []

    await query.edit_message_text("Введите фамилию, имя и отчество первого посетителя через пробел:")

async def go_back(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    await start(update, context)

async def add_visitor(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    if user_id not in user_data:
        await query.edit_message_text("Произошла ошибка. Попробуйте снова начать процесс с команды /start.")
        return

    await query.edit_message_text("Введите фамилию, имя и отчество следующего посетителя через пробел:")

async def view_requests(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    user_requests = get_user_requests_from_db(user_id)

    if not user_requests:
        await query.edit_message_text(
            "Нет созданных заявок.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="go_back")]
            ])
        )
        return

    keyboard = [
        [InlineKeyboardButton(f"Заявка №{req['number']} ({req['status']})", callback_data=f"view_request:{req['number']}")]
        for req in user_requests
    ]
    keyboard.append([InlineKeyboardButton("Назад", callback_data="go_back")])

    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text("Ваши заявки:", reply_markup=reply_markup)

async def view_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    request_number = query.data.split(":")[1]
    request = get_request_by_number_from_db(int(request_number), user_id)

    if not request:
        await query.edit_message_text(
            "Заявка не найдена.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="view_requests")]
            ])
        )
        return

    visitors_info = "\n".join(
        f"{v['last_name']} {v['first_name']} {v['middle_name']}"
        for v in request['visitors']
    )

    text = (
        f"Номер заявки: {request['number']}\n"
        f"Дата: {request['date']}\n"
        f"Корпус: {request['corp']}\n"
        f"Посетители:\n{visitors_info}\n"
        f"Статус: {request['status']}"
    )

    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="view_requests")],
        ])
    )

    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="view_requests")],
        ])
    )

async def find_request_by_number(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    requests_list = eu_handler.get_requests_list()
    if not requests_list:
        await query.edit_message_text(
            "Нет заявок для выбора.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="go_back")]
            ])
        )
        return

    keyboard = [
        [InlineKeyboardButton(f"Заявка №{req.number} ({req.status})", callback_data=f"search_request:{req.number}")]
        for req in requests_list
    ]
    keyboard.append([InlineKeyboardButton("Назад", callback_data="go_back")])

    await query.edit_message_text("Выберите заявку:", reply_markup=InlineKeyboardMarkup(keyboard))

# Обработчик для выбранной из списка заявки
async def search_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    request_number = query.data.split(":")[1]
    result = eu_handler.find_request_by_number(request_number)

    if result is None:
        await query.edit_message_text(
            "Заявка с таким номером не найдена.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="go_back")]
            ])
        )
    else:
        persons_info = "\n".join(
            f"{p.last_name} {p.first_name} {p.mid_name}" for p in result.persons
        ) if result.persons else "Нет информации о посетителях"

        text = (
            f"Номер заявки: {result.number}\n"
            f"Статус: {result.status}\n"
            f"Дата посещения: {result.visit_date}\n"
            f"Дата создания: {result.creation_date}\n"
            f"Корпуса: {result.facility}\n"
            f"Посетители:\n{persons_info}\n"
            f"Автор: {result.creator}\n"
            f"Цель визита: {result.purpose}\n"
            f"Отправлена на согласование: {result.sent_for_approval}\n"
            f"Обработал: {result.processed_by}\n"
            f"Примечание: {result.note}\n"
        )
        await query.edit_message_text(
            text,
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="go_back")]
            ])
        )

def main() -> None:
    application = ApplicationBuilder().token(BOT_TOKEN).build()

    # Регистрация обработчиков
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(start_request, pattern="^start_request$"))
    application.add_handler(CallbackQueryHandler(select_date, pattern="^select_date:"))
    application.add_handler(CallbackQueryHandler(select_corp, pattern="^select_corp:"))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_visitor_input))
    application.add_handler(CallbackQueryHandler(add_visitor, pattern="^add_visitor$"))
    application.add_handler(CallbackQueryHandler(confirm_data, pattern="^confirm_data$"))
    application.add_handler(CallbackQueryHandler(create_request, pattern="^create_request$"))
    application.add_handler(CallbackQueryHandler(edit_visitors, pattern="^edit_visitors$"))
    application.add_handler(CallbackQueryHandler(view_requests, pattern="^view_requests$"))
    application.add_handler(CallbackQueryHandler(view_request, pattern="^view_request:"))
    application.add_handler(CallbackQueryHandler(find_request_by_number, pattern="^find_request_by_number$"))
    application.add_handler(CallbackQueryHandler(search_request, pattern="^search_request:"))
    application.add_handler(CallbackQueryHandler(go_back, pattern="^go_back$"))

    application.run_polling()

if __name__ == "__main__":
    main()