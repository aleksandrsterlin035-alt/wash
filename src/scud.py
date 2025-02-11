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

# Отключаем предупреждения об SSL-сертификатах
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Настройка логирования
logging.basicConfig(level=logging.DEBUG)

KEYS = ('number', 'status', 'visit_date', 'people_num', 'people', 'unit', 'purpose', 'creation_date')


class EUHandler:
    """Класс для работы с системой EU BMSTU."""
    HEADERS = {
        'Content-Type': 'application/x-www-form-urlencoded; charset=utf-8',
        'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7'
    }

    USERNAME = os.environ.get('EU_USERNAME', 'leonov_om')
    PASSWORD = os.environ.get('EU_PASSWORD', 'Lombay24')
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

    # Заглушка для создания заявки
    '''def create_pass_request(self, peoples: List[PersonDTO], date: datetime.date, purpose: str, units: tuple[str]):
        """Создает новую заявку (заглушка)."""
        return True, random.randint(1000, 9999), "http://test.loc/42"
    '''

    # Lля создания реальной заявки
    def create_real_pass_request(self, visit_date: datetime.date, corps: List[str]) -> tuple[bool, Optional[str]]:
        """
        Создает реальную заявку, заполняя форму с фиксированными значениями:
          - purpose: "участие в совещании"
          - org_name: 'Региональный учебно-научный центр "Безопасность"'
          - person_info: ""
        """
        corp_map = {
            "ГУК": "226af5b4-e38a-441c-8c09-81b2ecf190d8",
            "УЛК": "47b3a853-6f06-43f3-ac85-6086fc936d9d",
            "Роботоцентр": "671f1d62-008d-4ea3-89df-174fe6931c93",
            "НОМТЦ": "6b18f348-2e36-4f37-bc72-b009e18715bc",
            "СМ+Э": "82ba26d8-d9d5-47f1-bafe-3586227b7fa0",
            "МТКП": "d905f4b6-9386-4858-8dd3-e6d9c480b45e",
            "СК": "eddf3256-f65c-4242-9110-93e2d4e8fd00"
        }
        corps_values = [corp_map[c] for c in corps if c in corp_map]
        payload = {
            "admit_start": visit_date.strftime("%Y-%m-%d"),
            "purpose": "участие в совещании",
            "org_name": 'Региональный учебно-научный центр "Безопасность"',
            "person_info": "",
            "ones": "true",
            "action": "add",
            "person_id": "",
            "org_id": "",
            "org_path": "",
            "sub": "Добавить пропуск"
        }
        # Добавляем выбранные корпуса в виде списка
        if corps_values:
            payload["corps[]"] = corps_values

        try:
            response = self.session.post("https://eu.bmstu.ru/skud/requests/addOnly", data=payload)
            if response.ok:
                return True, response.text
            else:
                logging.warning("Ошибка создания заявки: %s %s", response.status_code, response.text)
        except requests.RequestException as e:
            logging.warning("Ошибка запроса при создании заявки: %s", e)
        return False, None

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
                f"Заявка: Номер: {request.number}, День посещения: {request.visit_date}, Количество посетителей: {request.people_num}, "
                f"Посетители: {request.people}, Подразделение: {request.unit}, Цель визита: {request.purpose}, Дата создания заявки: {request.creation_date}"
            )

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
            logging.debug(f"Отправлена на согласование: {result_dto.sent_for_approval}")
            logging.debug(f"Заявку обработал: {result_dto.processed_by}")
            logging.debug(f"Примечание: {result_dto.note}")

            # Выводим информацию о посетителях
            if result_dto.persons:
                logging.debug("Посетители:")
                for person in result_dto.persons:
                    logging.debug(
                        f"- {person.last_name} {person.first_name} {person.mid_name}, Телефон: {person.phone}"
                    )
        else:
            logging.warning("Заявка не найдена.")
    else:
        logging.warning("Не удалось авторизоваться. Проверьте логин и пароль.")