import os
import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
import logging
from DTO import PersonDTO, ApplicationFromTableDTO, ApplicationInfoDTO
from typing import List, Optional
from adaptix import Retort
import urllib3
import random
import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, CallbackQueryHandler, MessageHandler, filters

# Глобальная структура для хранения данных пользователей
user_data = {}

# Глобальный список заявок (заглушка для хранения данных)
mock_requests = []

# Отключаем предупреждения об SSL-сертификатах
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Настройка логирования
logging.basicConfig(level=logging.DEBUG)

# Константы
KEYS = ('number', 'status', 'visit_date', 'people_num', 'people', 'unit', 'purpose', 'creation_date')
ALLOWED_USER_IDS = {825281826, 695728483, 403054226}  # ID пользователей с правами

class EUHandler:
    """Класс для работы с системой EU BMSTU."""

    HEADERS = {
        'Content-Type': 'application/x-www-form-urlencoded; charset=utf-8',
        'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7'
    }

    USERNAME = os.environ.get('EU_USERNAME', 'leonov_om')
    PASSWORD = os.environ.get('EU_PASSWORD', 'Kq1hED')
    PAYLOAD_TEMPLATE = {
        'username': USERNAME,
        'password': PASSWORD,
        '_eventId': 'submit',
        'geolocation': ''
    }

    def __init__(self):
        """Инициализация EUHandler, настройка сессии и авторизация."""
        self.USER_AGENT = UserAgent().random
        self.headers = self.HEADERS.copy()
        self.headers["User-Agent"] = self.USER_AGENT
        self.session = requests.Session()
        self.session.verify = False
        self.session.headers = self.headers
        self.is_authorized = self.authorize()

    @staticmethod
    def __loader(result: dict) -> ApplicationFromTableDTO:
        """Преобразует словарь в объект DTO."""
        retort = Retort()
        return retort.load(result, ApplicationFromTableDTO)

    def authorize(self) -> bool:
        """Выполняет авторизацию в системе."""
        payload = self.PAYLOAD_TEMPLATE.copy()
        auth_success = False

        try:
            response = self.session.get('https://eu.bmstu.ru/')
            if response.ok:
                soup = BeautifulSoup(response.text, 'html.parser')
                execution_input = soup.find('input', {'name': 'execution'})

                if execution_input:
                    payload["execution"] = execution_input["value"]
                    response = self.session.post(
                        'https://proxy.bmstu.ru:8443/cas/login',
                        data=payload
                    )
                    auth_success = response.ok
                else:
                    logging.warning('Ошибка авторизации: не найден элемент execution.')
            else:
                logging.warning('Ошибка при запросе авторизации: %s', str(response))
        except requests.RequestException as e:
            logging.warning('Ошибка запроса авторизации: %s', e)

        return auth_success

    def get_requests_list(self) -> List[ApplicationFromTableDTO]:
        """Возвращает список заявок."""
        if not self.is_authorized:
            logging.warning("Пользователь не авторизован.")
            return []

        requests_list = []
        try:
            response = self.session.get('https://eu.bmstu.ru/skud/requests/user/ok')
            if response.ok:
                soup = BeautifulSoup(response.text, 'html.parser')
                requests_table = soup.find('table', class_='table table-striped')

                if requests_table:
                    rows = requests_table.find_all('tr')
                    for row in rows[1:]:
                        columns = row.find_all('td')
                        if len(columns) > 0:
                            request_data = {
                                key: columns[i].text.strip() if i < len(columns) else None
                                for i, key in enumerate(KEYS)
                            }
                            logging.debug(request_data)
                            requests_list.append(self.__loader(request_data))
        except requests.RequestException as e:
            logging.warning('Ошибка получения списка заявок: %s', e)

        return requests_list

    def find_request_by_number(self, request_number: str) -> Optional[ApplicationInfoDTO]:
        """Ищет заявку по номеру."""
        if not self.is_authorized:
            logging.warning("Пользователь не авторизован.")
            return None

        result_dto = None
        try:
            response = self.session.get('https://eu.bmstu.ru/skud/requests/user/ok')
            if response.ok:
                soup = BeautifulSoup(response.text, 'html.parser')
                requests_table = soup.find('table', class_='table table-striped')

                if requests_table:
                    rows = requests_table.find_all('tr')
                    request_link = None

                    for row in rows[1:]:
                        columns = row.find_all('td')
                        if len(columns) > 0:
                            number = columns[0].text.strip()
                            if number == request_number:
                                link = row.find('td', onclick=True)
                                if link:
                                    onclick_value = link['onclick']
                                    request_link = onclick_value.split("'")[1]

                    if request_link:
                        request_details_url = f'https://eu.bmstu.ru{request_link}'
                        details_response = self.session.get(request_details_url)
                        if details_response.ok:
                            details_soup = BeautifulSoup(details_response.text, 'html.parser')
                            details_table = details_soup.find('table', class_='table table-striped')
                            details_rows = details_table.find_all('tr')

                            request_data = {}
                            for detail_row in details_rows:
                                detail_columns = detail_row.find_all('td')
                                if len(detail_columns) == 2:
                                    key = detail_columns[0].text.strip()
                                    value = detail_columns[1].text.strip()
                                    request_data[key] = value

                            persons = []  # Здесь можно добавить обработку посетителей
                            result_dto = ApplicationInfoDTO(
                                number=request_data.get("№", ""),
                                status=request_data.get("Статус заявки", ""),
                                visit_date=request_data.get("День посещения", ""),
                                facility=request_data.get("Корпуса", ""),
                                creation_date=request_data.get("Дата создания", ""),
                                creator=request_data.get("Пользователь", ""),
                                persons=persons,
                                purpose=request_data.get("Цель визита", ""),
                                sent_for_approval=request_data.get("Время отправки на согласование", ""),
                                processed_by=request_data.get("Заявку обработал", ""),
                                note=request_data.get("Примечание", "")
                            )
        except requests.RequestException as e:
            logging.warning('Ошибка запроса заявки: %s', e)

        return result_dto

    def create_pass_request(self, peoples: List[PersonDTO], date: datetime.date, purpose: str, units: tuple[str]):
        """
        Создает новую заявку.

        Args:
            peoples (List[PersonDTO]): Список людей для заявки.
            date (datetime.date): Дата заявки.
            purpose (str): Цель визита.
            units (tuple[str]): Список подразделений.

        Returns:
            tuple[bool, str, str]: Успех, номер заявки, ссылка на заявку.
        """
        return True, random.randint(1000, 9999), "http://test.loc/42"

def has_access(user_id: int) -> bool:
    """
    Проверяет, есть ли у пользователя права на доступ.

    Args:
        user_id (int): Telegram ID пользователя.

    Returns:
        bool: True, если доступ разрешен, иначе False.
    """
    return user_id in ALLOWED_USER_IDS

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Команда /start. Отображает начальное меню с выбором действий.
    """
    user_id = update.effective_user.id

    if user_id not in ALLOWED_USER_IDS:
        await update.message.reply_text(f"У вас нет прав, ваш Telegram ID: {user_id}")
        return

    keyboard = [
        [InlineKeyboardButton("Создать заявку", callback_data="start_request")],
        [InlineKeyboardButton("Посмотреть заявки", callback_data="view_requests")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    if update.message:
        # Если вызвано через команду /start
        await update.message.reply_text(
            "Добро пожаловать! Выберите действие:",
            reply_markup=reply_markup
        )
    elif update.callback_query:
        # Если вызвано через кнопку "Назад"
        query = update.callback_query
        await query.edit_message_text(
            "Добро пожаловать! Выберите действие:",
            reply_markup=reply_markup
        )

async def start_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Начинает процесс создания заявки, предлагая выбрать дату."""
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
    """Обрабатывает выбор даты."""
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
    """Обрабатывает выбор корпуса."""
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
    """Обрабатывает ввод информации о посетителе."""
    user_id = update.effective_chat.id
    text = update.message.text

    try:
        if user_id not in user_data:
            await update.message.reply_text("Произошла ошибка. Попробуйте снова начать процесс с команды /start.")
            return

        if 'visitors' not in user_data[user_id]:
            user_data[user_id]['visitors'] = []

        # Разделяем текст на ФИО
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
    """Подтверждение данных заявки."""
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
    """
    Создание заявки (заглушка) с кнопкой "Назад" для возврата к стартовому меню.
    """
    query = update.callback_query
    user_id = query.from_user.id
    data = user_data[user_id]

    # Генерация случайного номера заявки
    request_number = random.randint(1000, 9999)

    # Добавляем заявку в список заявок
    mock_requests.append({
        'number': request_number,
        'date': data['visit_date'],
        'corp': data['corp'],
        'visitors': data['visitors'],
        'status': 'Создана'
    })

    # Очистка данных пользователя
    user_data.pop(user_id, None)

    # Текст сообщения о создании заявки
    await query.edit_message_text(
        text=f"Заявка успешно создана!\n\nНомер заявки: {request_number}\nСтатус: Создана",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="go_back")]
        ])
    )

async def edit_visitors(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Обрабатывает запрос на изменение списка посетителей."""
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    if user_id not in user_data:
        await query.edit_message_text("Произошла ошибка. Попробуйте снова начать процесс с команды /start.")
        return

    # Удаляем текущий список посетителей
    user_data[user_id]['visitors'] = []

    # Предлагаем ввести посетителей заново
    await query.edit_message_text("Введите фамилию, имя и отчество первого посетителя через пробел:")

async def go_back(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Возврат в стартовое меню.
    """
    query = update.callback_query
    await query.answer()
    await start(update, context)

async def add_visitor(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Обрабатывает добавление следующего посетителя.
    """
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    if user_id not in user_data:
        await query.edit_message_text("Произошла ошибка. Попробуйте снова начать процесс с команды /start.")
        return

    # Предложить ввести данные следующего посетителя
    await query.edit_message_text("Введите фамилию, имя и отчество следующего посетителя через пробел:")

async def view_requests(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Отображает список заявок, созданных пользователем."""
    query = update.callback_query
    await query.answer()

    if not mock_requests:
        await query.edit_message_text(
            "Нет созданных заявок.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="go_back")]
            ])
        )
        return

    # Генерация кнопок для заявок
    keyboard = [
        [InlineKeyboardButton(f"Заявка №{request['number']} ({request['status']})", callback_data=f"view_request:{request['number']}")]
        for request in mock_requests
    ]
    keyboard.append([InlineKeyboardButton("Назад", callback_data="go_back")])

    reply_markup = InlineKeyboardMarkup(keyboard)
    await query.edit_message_text("Ваши заявки:", reply_markup=reply_markup)

async def view_request(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Отображает подробную информацию о выбранной заявке."""
    query = update.callback_query
    await query.answer()

    request_number = query.data.split(":")[1]
    request = next((req for req in mock_requests if str(req['number']) == request_number), None)

    if not request:
        await query.edit_message_text(
            "Заявка не найдена.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Назад", callback_data="view_requests")]
            ])
        )
        return

    visitors_info = "\n".join(
        f"{visitor['last_name']} {visitor['first_name']} {visitor['middle_name']}"
        for visitor in request['visitors']
    )

    text = (
        f"Номер заявки: {request['number']}\n"
        f"Дата: {request['date']}\n"
        f"Корпус: {request['corp']}\n"
        f"Посетители:\n{visitors_info}\n"
        f"Статус: {request['status']}"
    )

    # Отображение информации с кнопкой назад
    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("Назад", callback_data="view_requests")],
        ])
    )

def main() -> None:
    """
    Главная функция для запуска бота.
    """
    application = ApplicationBuilder().token('8046096739:AAHsZWdjkN73AS-b8EslJUfLwyW3TDxpadE').build()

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
    application.add_handler(CallbackQueryHandler(go_back, pattern="^go_back$"))

    application.run_polling()

if __name__ == "__main__":
    main()