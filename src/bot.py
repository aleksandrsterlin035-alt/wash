import os
import logging
import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, ContextTypes,
    CallbackQueryHandler, MessageHandler, filters
)
from scud import EUHandler
from db_handler import (
    create_pass_request_in_db,
    get_user_requests_from_db,
    get_request_by_number_from_db
)

BOT_TOKEN = os.environ.get('BOT_TOKEN', '8046096739:AAHsZWdjkN73AS-b8EslJUfLwyW3TDxpadE')

user_data = {}
mock_requests = []

logging.basicConfig(level=logging.DEBUG)

ALLOWED_USER_IDS = {825281826, 695728483, 403054226}

eu_handler = EUHandler()

def has_access(user_id: int) -> bool:
    return user_id in ALLOWED_USER_IDS
#Показать главное меню
async def show_main_menu(query):
    """ Редактирует сообщение и показывает главное меню."""
    keyboard = [
        [InlineKeyboardButton("Создать заявку", callback_data="start_request")],
        [InlineKeyboardButton("Посмотреть мои заявки", callback_data="view_requests")],
        [InlineKeyboardButton("Найти заявку по номеру", callback_data="find_request_by_number")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text(
        "Добро пожаловать! Выберите действие:",
        reply_markup=reply_markup
    )
#Обработчик команды /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id

    if user_id not in ALLOWED_USER_IDS:
        await update.message.reply_text(f"У вас нет прав, ваш Telegram ID: {user_id}")
        return

    user_data.pop(user_id, None)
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
#Начало создания заявки: выбор даты
async def start_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Выбор даты посещения."""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    user_data[user_id] = {}

    today = datetime.date.today()
    dates = [
        (today + datetime.timedelta(days=i)).strftime("%d.%m.%Y")
        for i in range(7)
        if (today + datetime.timedelta(days=i)).weekday() != 6
    ]

    keyboard = [[InlineKeyboardButton(date, callback_data=f"select_date:{date}")] for date in dates]
    keyboard.append([InlineKeyboardButton("Назад в главное меню", callback_data="go_back")])

    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text("Выберите дату посещения:", reply_markup=reply_markup)

async def select_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Пользователь выбрал дату, переходим к множественному выбору корпусов."""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    selected_date = query.data.split(":")[1]

    user_data[user_id]['visit_date'] = selected_date
    user_data[user_id]['corps'] = []

    user_data[user_id]['editing_corps_mode'] = False

    await show_corps_menu(query, user_id)
#Меню для множественного выбора корпусов
async def show_corps_menu(query, user_id):
    """Отображает кнопки со всеми корпусами + текущий выбор."""
    all_corps = ["ГУК", "УЛК", "Роботоцентр", "НОМТЦ", "СМ+Э", "МНКП", "СК"]
    chosen = set(user_data[user_id]['corps'])

    editing_mode = user_data[user_id].get('editing_corps_mode', False)
    buttons = []
    for corp in all_corps:
        label = f"✓ {corp}" if corp in chosen else corp
        buttons.append([InlineKeyboardButton(label, callback_data=f"toggle_corp:{corp}")])

    if editing_mode:
        buttons.append([InlineKeyboardButton("Готово (вернуться к заявке)", callback_data="finish_editing_corps")])
    else:
        buttons.append([InlineKeyboardButton("Готово", callback_data="finish_corps")])
    buttons.append([InlineKeyboardButton("Назад в главное меню", callback_data="go_back")])

    reply_markup = InlineKeyboardMarkup(buttons)
    selected_list = ", ".join(chosen) if chosen else "пока ничего"
    await query.edit_message_text(
        f"Выберите корпуса (можно несколько). Сейчас выбрано: {selected_list}",
        reply_markup=reply_markup
    )

async def toggle_corp(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Добавляет/удаляет выбранный корпус из списка."""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    corp = query.data.split(":")[1]

    if 'corps' not in user_data[user_id]:
        user_data[user_id]['corps'] = []

    if corp in user_data[user_id]['corps']:
        user_data[user_id]['corps'].remove(corp)
    else:
        user_data[user_id]['corps'].append(corp)

    await show_corps_menu(query, user_id)

async def finish_corps(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    # Убедимся, что у нас есть список visitors
    if 'visitors' not in user_data[user_id]:
        user_data[user_id]['visitors'] = []

    await show_visitors_menu_first_creation(query, context)

async def back_to_corps(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Вернуться к выбору корпусов."""
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    await show_corps_menu(query, user_id)

async def finish_editing_corps(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    await confirm_data(update, context)

async def show_visitors_menu_first_creation(query, context):
    user_id = query.from_user.id
    visitors = user_data[user_id].get('visitors', [])

    if not visitors:
        text = "Пока ни одного посетителя не добавлено."
    else:
        text_lines = []
        for i, v in enumerate(visitors):
            fio = f"{v['last_name']} {v['first_name']} {v['middle_name']}"
            text_lines.append(f"{i + 1}. {fio}")
        text = "Текущие посетители:\n" + "\n".join(text_lines)

    keyboard = []
    # Кнопки "Редактировать" / "Удалить" для каждого посетителя
    for i, v in enumerate(visitors):
        row_buttons = [
            InlineKeyboardButton(f"Редактировать {i + 1}", callback_data=f"edit_visitor:{i}"),
            InlineKeyboardButton(f"Удалить {i + 1}", callback_data=f"remove_visitor:{i}")
        ]
        keyboard.append(row_buttons)
    keyboard.append([InlineKeyboardButton("Добавить посетителя", callback_data="add_visitor_from_edit")])
    if visitors:
        keyboard.append([
            InlineKeyboardButton("К проверке данных", callback_data="confirm_data"),
            InlineKeyboardButton("Назад в главное меню", callback_data="go_back")
        ])
    else:
        # Если посетителей нет, нет смысла идти к confirm_data
        keyboard.append([
            InlineKeyboardButton("Назад в главное меню", callback_data="go_back")
        ])

    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
# Обработчик текстовых сообщений (handle_visitor_input)
async def handle_visitor_input(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_chat.id
    text = update.message.text

    if user_id not in user_data:
        await update.message.reply_text("Произошла ошибка. Начните заново /start.")
        return

    state = user_data[user_id].get('state')

    if state == 'adding_visitor_in_edit_mode':
        visitors = user_data[user_id].setdefault('visitors', [])
        try:
            parts = text.split()
            if len(parts) != 3:
                raise ValueError("Введите корректное ФИО (Фамилия Имя Отчество).")

            visitor = {
                "last_name": parts[0],
                "first_name": parts[1],
                "middle_name": parts[2],
            }
            visitors.append(visitor)
        except ValueError as e:
            await update.message.reply_text(str(e))
            return

        user_data[user_id]['state'] = None
        await edit_visitors_menu_from_message(update, context)

    elif state == 'editing_specific_visitor':
        visitors = user_data[user_id].get('visitors', [])
        index = user_data[user_id].get('edit_visitor_index', -1)
        if 0 <= index < len(visitors):
            try:
                parts = text.split()
                if len(parts) != 3:
                    raise ValueError("Введите корректное ФИО (Фамилия Имя Отчество).")

                visitors[index] = {
                    "last_name": parts[0],
                    "first_name": parts[1],
                    "middle_name": parts[2],
                }
            except ValueError as e:
                await update.message.reply_text(str(e))
                return

        user_data[user_id]['state'] = None
        user_data[user_id].pop('edit_visitor_index', None)

        await edit_visitors_menu_from_message(update, context)

    else:
        await update.message.reply_text(
            "Неизвестное действие. Используйте меню для добавления или редактирования посетителей."
        )
# Универсальное меню «Редактировать посетителей»
async def edit_visitors(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Вызывается при нажатии "Изменить посетителей" в меню "Что изменить?"
    Показывает то же меню, что и при первом добавлении,
    но уже с существующими посетителями.
    """
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    if user_id not in user_data:
        await query.edit_message_text("Произошла ошибка. Попробуйте /start заново.")
        return

    await edit_visitors_menu(query, context)

async def edit_visitors_menu(query, context):
    """
    Меню для вывода списка посетителей + кнопок редактирования:
    - Редактировать i-го
    - Удалить i-го
    - Добавить нового
    - "К проверке данных" + "Назад в главное меню" (если есть посетители)
    """
    user_id = query.from_user.id
    visitors = user_data[user_id].get('visitors', [])

    if not visitors:
        text = "Пока ни одного посетителя не добавлено."
    else:
        text_lines = []
        for i, v in enumerate(visitors):
            fio = f"{v['last_name']} {v['first_name']} {v['middle_name']}"
            text_lines.append(f"{i + 1}. {fio}")
        text = "Текущие посетители:\n" + "\n".join(text_lines)

    keyboard = []
    # Кнопки "Редактировать" / "Удалить"
    for i, v in enumerate(visitors):
        row_buttons = [
            InlineKeyboardButton(f"Редактировать {i + 1}", callback_data=f"edit_visitor:{i}"),
            InlineKeyboardButton(f"Удалить {i + 1}", callback_data=f"remove_visitor:{i}")
        ]
        keyboard.append(row_buttons)

    # Кнопка "Добавить" нового посетителя
    keyboard.append([InlineKeyboardButton("Добавить посетителя", callback_data="add_visitor_from_edit")])

    if visitors:
        # Если есть хоть один посетитель, показываем кнопку "К проверке данных"
        keyboard.append([
            InlineKeyboardButton("К проверке данных", callback_data="confirm_data"),
            InlineKeyboardButton("Назад в главное меню", callback_data="go_back")
        ])
    else:
        # Иначе только "Назад в главное меню"
        keyboard.append([
            InlineKeyboardButton("Назад в главное меню", callback_data="go_back")
        ])

    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def edit_visitors_menu_from_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_chat.id
    visitors = user_data[user_id].get('visitors', [])

    if not visitors:
        text = "Пока ни одного посетителя не добавлено."
    else:
        text_lines = []
        for i, v in enumerate(visitors):
            fio = f"{v['last_name']} {v['first_name']} {v['middle_name']}"
            text_lines.append(f"{i + 1}. {fio}")
        text = "Текущие посетители:\n" + "\n".join(text_lines)

    keyboard = []
    for i, v in enumerate(visitors):
        row_buttons = [
            InlineKeyboardButton(f"Редактировать {i + 1}", callback_data=f"edit_visitor:{i}"),
            InlineKeyboardButton(f"Удалить {i + 1}", callback_data=f"remove_visitor:{i}")
        ]
        keyboard.append(row_buttons)

    keyboard.append([InlineKeyboardButton("Добавить посетителя", callback_data="add_visitor_from_edit")])

    if visitors:
        keyboard.append([
            InlineKeyboardButton("К проверке данных", callback_data="confirm_data"),
            InlineKeyboardButton("Назад в главное меню", callback_data="go_back")
        ])
    else:
        keyboard.append([
            InlineKeyboardButton("Назад в главное меню", callback_data="go_back")
        ])

    await update.message.reply_text(
        text,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
# Колбэки "Добавить посетителя", "Редактировать", "Удалить"
async def add_visitor_from_edit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Ставим state='adding_visitor_in_edit_mode', ждём FIO в handle_visitor_input.
    """
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    user_data[user_id]['state'] = 'adding_visitor_in_edit_mode'

    await query.edit_message_text(
        "Введите ФИО нового посетителя (Фамилия Имя Отчество):",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Отмена", callback_data="edit_visitors")]
        ])
    )

async def edit_visitor(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    При нажатии "Редактировать i" для конкретного посетителя.
    Ставим state='editing_specific_visitor', запрашиваем новое ФИО.
    """
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    _, index_str = query.data.split(":")
    index = int(index_str)

    user_data[user_id]['state'] = 'editing_specific_visitor'
    user_data[user_id]['edit_visitor_index'] = index

    current_visitor = user_data[user_id]['visitors'][index]
    old_fio = f"{current_visitor['last_name']} {current_visitor['first_name']} {current_visitor['middle_name']}"

    await query.edit_message_text(
        text=(
            f"Сейчас у посетителя ФИО: {old_fio}\n\n"
            "Введите новые ФИО (Фамилия Имя Отчество):"
        ),
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Отмена", callback_data="edit_visitors")]
        ])
    )

async def remove_visitor(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Удаляем посетителя из списка по индексу.
    """
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    _, index_str = query.data.split(":")
    index = int(index_str)

    visitors = user_data[user_id].get('visitors', [])
    if 0 <= index < len(visitors):
        visitors.pop(index)

    await edit_visitors_menu(query, context)
# Подтверждение данных и создание заявки
async def confirm_data(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
     Показываем сводку: Дата, список корпусов, список посетителей, кнопки:
     [Создать], [Изменить], [Назад в главное меню].
     Если посетителей нет, не даём перейти к сводке,
     а просим сперва добавить хотя бы одного.
    """
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    data = user_data.get(user_id, {})

    visit_date = data.get('visit_date')
    corps_list = data.get('corps', [])
    visitors = data.get('visitors', [])

    # Если нет посетителей, запрещаем переход к проверке
    if not visitors:
        await query.edit_message_text("Нужно добавить хотя бы одного посетителя, прежде чем перейти к проверке данных!")
        
        await edit_visitors_menu(query, context)
        return

    corps_text = ", ".join(corps_list) if corps_list else "–"
    visitors_info = "\n".join(
        f"{v['last_name']} {v['first_name']} {v['middle_name']}"
        for v in visitors
    ) or "–"

    summary = (
        f"Дата посещения: {visit_date}\n"
        f"Корпуса: {corps_text}\n"
        f"Посетители:\n{visitors_info}"
    )

    keyboard = [
        [InlineKeyboardButton("Создать заявку", callback_data="create_request")],
        [InlineKeyboardButton("Изменить", callback_data="edit_request")],
        [InlineKeyboardButton("Назад в главное меню", callback_data="go_back")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text(
        f"Проверьте правильность данных:\n\n{summary}",
        reply_markup=reply_markup
    )
#Меню "Что изменить?"
async def edit_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Показывает кнопки:
     - Изменить дату
     - Изменить корпуса
     - Изменить посетителей
     - К проверке данных
    """
    query = update.callback_query
    await query.answer()

    keyboard = [
        [InlineKeyboardButton("Изменить дату", callback_data="edit_date")],
        [InlineKeyboardButton("Изменить корпуса", callback_data="edit_corps_menu")],
        [InlineKeyboardButton("Изменить посетителей", callback_data="edit_visitors")],
        [InlineKeyboardButton("К проверке данных", callback_data="confirm_data")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await query.edit_message_text("Что вы хотите изменить?", reply_markup=reply_markup)

async def edit_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Повторяем логику выбора даты и после установки даты снова показываем confirm_data.
    """
    query = update.callback_query
    await query.answer()

    today = datetime.date.today()
    dates = [
        (today + datetime.timedelta(days=i)).strftime("%d.%m.%Y")
        for i in range(7)
        if (today + datetime.timedelta(days=i)).weekday() != 6
    ]

    keyboard = [[InlineKeyboardButton(date, callback_data=f"edit_date_picked:{date}")] for date in dates]
    keyboard.append([InlineKeyboardButton("Назад", callback_data="confirm_data")])

    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text("Выберите новую дату:", reply_markup=reply_markup)

async def edit_date_picked(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Сохраняем новую дату и возвращаемся к confirm_data.
    """
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    new_date = query.data.split(":")[1]

    user_data[user_id]['visit_date'] = new_date
    await confirm_data(update, context)

async def edit_corps_menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    user_data[user_id]['editing_corps_mode'] = True

    await show_corps_menu(query, user_id)
# Создание заявки (запись в БД) и финальное сообщение
async def create_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Запись в БД и финальное сообщение.
    """
    query = update.callback_query
    user_id = query.from_user.id
    data = user_data[user_id]

    visit_date = data.get('visit_date')
    corps_list = data.get('corps', [])
    visitors = data.get('visitors', [])

    corp_str = ", ".join(corps_list) if corps_list else "–"

    request_number = create_pass_request_in_db(visit_date, corp_str, visitors, user_id)
    user_data.pop(user_id, None)

    await query.edit_message_text(
        text=(
            f"Заявка успешно создана!\n\n"
            f"Номер заявки: {request_number}\nСтатус: Создана"
        ),
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад в главное меню", callback_data="go_back")]
        ])
    )

async def go_back(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    await show_main_menu(query)

async def view_requests(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    user_requests = get_user_requests_from_db(user_id)
    if not user_requests:
        await query.edit_message_text(
            "Нет созданных заявок.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад в главное меню", callback_data="go_back")]
            ])
        )
        return

    keyboard = [
        [InlineKeyboardButton(f"Заявка №{req['number']} ({req['status']})",
                              callback_data=f"view_request:{req['number']}")]
        for req in user_requests
    ]
    keyboard.append([InlineKeyboardButton("Назад в главное меню", callback_data="go_back")])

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
        f"Корпус(а): {request['corp']}\n"
        f"Посетители:\n{visitors_info}\n"
        f"Статус: {request['status']}"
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
                [InlineKeyboardButton("Назад в главное меню", callback_data="go_back")]
            ])
        )
        return

    keyboard = [
        [InlineKeyboardButton(f"Заявка №{req.number} ({req.status})", callback_data=f"search_request:{req.number}")]
        for req in requests_list
    ]
    keyboard.append([InlineKeyboardButton("Назад", callback_data="go_back")])

    await query.edit_message_text("Выберите заявку:", reply_markup=InlineKeyboardMarkup(keyboard))

async def search_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    request_number = query.data.split(":")[1]
    result = eu_handler.find_request_by_number(request_number)
    if result is None:
        await query.edit_message_text(
            "Заявка с таким номером не найдена.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад в главное меню", callback_data="go_back")]
            ])
        )
    else:
        persons_info = "\n".join(
            f"{p.last_name} {p.first_name} {p.mid_name}"
            for p in result.persons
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
                [InlineKeyboardButton("Назад в главное меню", callback_data="go_back")]
            ])
        )


def main() -> None:
    application = ApplicationBuilder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))

    application.add_handler(CallbackQueryHandler(start_request, pattern="^start_request$"))
    application.add_handler(CallbackQueryHandler(select_date, pattern="^select_date:"))
    application.add_handler(CallbackQueryHandler(toggle_corp, pattern="^toggle_corp:"))
    application.add_handler(CallbackQueryHandler(finish_corps, pattern="^finish_corps$"))
    application.add_handler(CallbackQueryHandler(back_to_corps, pattern="^back_to_corps$"))

    application.add_handler(CallbackQueryHandler(finish_editing_corps, pattern="^finish_editing_corps$"))

    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_visitor_input))

    application.add_handler(CallbackQueryHandler(confirm_data, pattern="^confirm_data$"))

    application.add_handler(CallbackQueryHandler(create_request, pattern="^create_request$"))

    application.add_handler(CallbackQueryHandler(edit_request, pattern="^edit_request$"))
    application.add_handler(CallbackQueryHandler(edit_date, pattern="^edit_date$"))
    application.add_handler(CallbackQueryHandler(edit_date_picked, pattern="^edit_date_picked:"))
    application.add_handler(CallbackQueryHandler(edit_corps_menu, pattern="^edit_corps_menu$"))

    application.add_handler(CallbackQueryHandler(edit_visitors, pattern="^edit_visitors$"))
    application.add_handler(CallbackQueryHandler(add_visitor_from_edit, pattern="^add_visitor_from_edit$"))
    application.add_handler(CallbackQueryHandler(edit_visitor, pattern="^edit_visitor:[0-9]+$"))
    application.add_handler(CallbackQueryHandler(remove_visitor, pattern="^remove_visitor:[0-9]+$"))

    application.add_handler(CallbackQueryHandler(view_requests, pattern="^view_requests$"))
    application.add_handler(CallbackQueryHandler(view_request, pattern="^view_request:"))
    application.add_handler(CallbackQueryHandler(find_request_by_number, pattern="^find_request_by_number$"))
    application.add_handler(CallbackQueryHandler(search_request, pattern="^search_request:"))

    application.add_handler(CallbackQueryHandler(go_back, pattern="^go_back$"))

    application.run_polling()


if __name__ == "__main__":
    main()