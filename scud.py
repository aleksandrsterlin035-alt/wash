import os
import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
import logging
from DTO import PersonDTO, ApplicationFromTableDTO, ApplicationInfoDTO
from typing import List, Optional
from adaptix import Retort
import urllib3
import datetime
import random
import os
import psycopg2
import json

DATABASE_URL = os.environ.get("DATABASE_URL")

# Отключаем предупреждения об SSL-сертификатах
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Настройка логирования
logging.basicConfig(level=logging.DEBUG)

KEYS = ('number', 'status', 'visit_date', 'people_num', 'people', 'unit', 'purpose', 'creation_date')

# Пример подключения к базе
def get_db_connection():
    return psycopg2.connect(DATABASE_URL)


def create_pass_request_in_db(visit_date: str, corp: str, visitors: list, created_by: int) -> int:
    """Создать заявку в БД и вернуть её номер."""
    conn = get_db_connection()
    cur = conn.cursor()
    # Генерируем номер заявки (можно сделать более продвинуто)
    import random
    request_number = random.randint(1000, 9999)

    cur.execute(
        "INSERT INTO passes (request_number, visit_date, corp, visitors, status, created_by) VALUES (%s, %s, %s, %s, %s, %s) RETURNING id;",
        (request_number, visit_date, corp, json.dumps(visitors), 'Создана', created_by)
    )
    new_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()
    return request_number


def get_user_requests_from_db(user_id: int):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT request_number, visit_date, corp, visitors, status, created_at FROM passes WHERE created_by = %s ORDER BY created_at DESC;",
        (user_id,))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    # rows будет списком кортежей
    # Преобразуем их в словари для удобства
    requests = []
    for r in rows:
        requests.append({
            'number': r[0],
            'date': r[1].strftime('%d.%m.%Y'),
            'corp': r[2],
            'visitors': r[3],
            'status': r[4]
        })
    return requests


def get_request_by_number_from_db(request_number: int, user_id: int):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        "SELECT request_number, visit_date, corp, visitors, status, created_by, created_at FROM passes WHERE request_number = %s AND created_by = %s;",
        (request_number, user_id))
    row = cur.fetchone()
    cur.close()
    conn.close()
    if row:
        return {
            'number': row[0],
            'date': row[1].strftime('%d.%m.%Y'),
            'corp': row[2],
            'visitors': row[3],
            'status': row[4]
        }
    return None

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

                            persons = []  # Если нужно, можно добавить парсинг посетителей.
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
        Создает новую заявку (заглушка).
        """
        return True, random.randint(1000, 9999), "http://test.loc/42"

if __name__ == '__main__':
    eu_handler = EUHandler()  # Создаем экземпляр класса EUHandler

    if eu_handler.is_authorized:
        logging.debug('Пользователь авторизован.')

        # Получаем список всех заявок
        requests_list = eu_handler.get_requests_list()
        logging.debug(f"Найдено заявок: {len(requests_list)}")

        # Выводим информацию о каждой заявке
        for request in requests_list:
            logging.debug(
                f"Заявка: Номер: {request.number}, День посещения: {request.visit_date}, Количество посетителей: {request.people_num},\
            Посетители: {request.people}, Подразделение: {request.unit}, Цель визита: {request.purpose}, Дата создания заявки: {request.creation_date}")

        # Запрашиваем номер заявки для поиска
        request_number = input("Введите номер заявки для поиска: ")
        result_dto = eu_handler.find_request_by_number(request_number)

        if result_dto:
            # Выводим подробную информацию о заявке
            logging.debug("Заявка успешно найдена:")
            logging.debug(f"Номер: {result_dto.number}")
            logging.debug(f"Статус: {result_dto.status}")
            logging.debug(f"Дата создания заявки: {result_dto.creation_date}")
            logging.debug(f"День посещения: {result_dto.visit_date}")
            logging.debug(f"Корпуса: {result_dto.facility}")
            logging.debug(f"Создатель заявки: {result_dto.creator}")
            logging.debug(f"Цель визита: {result_dto.purpose}")
            logging.debug(f"Время отправки на согласование: {result_dto.sent_for_approval}")
            logging.debug(f"Заявку обработал: {result_dto.processed_by}")
            logging.debug(f"Примечание: {result_dto.note}")

            # Выводим информацию о посетителях
            if result_dto.persons:
                logging.debug("Посетители:")
                for person in result_dto.persons:
                    logging.debug(
                        f"- {person.last_name} {person.first_name} {person.mid_name}, Телефон: {person.phone}")
        else:
            logging.warning("Заявка не найдена.")
    else:
        logging.warning("Не удалось авторизоваться. Проверьте логин и пароль.")