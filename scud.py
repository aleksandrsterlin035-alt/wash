import datetime
import os
import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
import logging
from DTO import PersonDTO, ApplicationFromTableDTO, ApplicationInfoDTO  # Импортируем DTO
from typing import List, Optional
from adaptix import Retort
import urllib3
import random

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Настройка логирования
logging.basicConfig(level=logging.DEBUG)

KEYS = ('number', 'status', 'visit_date', 'people_num',
        'people', 'unit', 'purpose', 'creation_date')  # Cписок ключей для парсинга списка заявок


class EUHandler:
    """Класс для работы с системой EU (например, для авторизации и поиска заявок)."""

    HEADERS: dict = {
        'Content-Type': 'application/x-www-form-urlencoded; charset=utf-8',
        'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7'
    }

    USERNAME: str = os.environ.get('EU_USERNAME', 'leonov_om')  # Имя пользователя
    PASSWORD: str = os.environ.get('EU_PASSWORD', 'Kq1hED')  # Пароль
    PAYLOAD_TEMPLATE: dict = {
        'username': USERNAME,
        'password': PASSWORD,
        '_eventId': 'submit',
        'geolocation': ''
    }

    def __init__(self):
        """Инициализирует экземпляр EUHandler и пытается авторизовать пользователя."""
        self.USER_AGENT: str = UserAgent().random
        self.headers: dict = self.HEADERS.copy()
        self.headers["User-Agent"] = self.USER_AGENT
        self.session: requests.Session = requests.Session()
        self.session.verify = False
        self.session.headers = self.headers
        self.is_authorized: bool = self.authorize()

    @staticmethod
    def __loader(result: dict) -> ApplicationFromTableDTO:
        """Загружает данные из словаря и создает объект ApplicationFromTableDTO.

        Args:
            result (dict): Словарь с данными для создания ApplicationFromTableDTO.

        Returns:
            ApplicationFromTableDTO: Объект ApplicationFromTableDTO с данными из словаря.
        """
        retort = Retort()
        return retort.load(result, ApplicationFromTableDTO)

    def authorize(self) -> bool:
        """Авторизует пользователя и возвращает статус авторизации.

        Returns:
            bool: True, если авторизация успешна, иначе False.
        """
        payload: dict = self.PAYLOAD_TEMPLATE.copy()
        auth_success = False  # Переменная для отслеживания успеха авторизации

        try:
            response: requests.Response = self.session.get('https://eu.bmstu.ru/')
            if response.ok:
                soup: BeautifulSoup = BeautifulSoup(response.text,
                                                    'html.parser')  # обеспечивает правильное заполнение данных для авторизации
                execution_input = soup.find('input', {'name': 'execution'})
                if execution_input:
                    payload["execution"] = execution_input["value"]
                    response = self.session.post('https://proxy.bmstu.ru:8443/cas/login', data=payload)
                    if response.ok:
                        auth_success = True  # Успешная авторизация
                    else:
                        logging.warning('Ошибка при авторизации: %s', response.text)
                else:
                    logging.warning('Ошибка авторизации! Возможно, был открыт не тот сайт...')
            else:
                logging.warning('Ошибка при запросе: %s', str(response))

        except requests.RequestException as e:
            logging.warning('Ошибка запроса: %s', e)

        return auth_success  # Возвращаем результат

    def get_requests_list(self) -> List[ApplicationFromTableDTO]:
        """Получает список заявок и возвращает их в виде списка ApplicationFromTableDTO."""
        if not self.is_authorized:
            logging.warning("Пользователь не авторизован.")
            return []

        requests_list: List[ApplicationFromTableDTO] = []  # Указываем, что это список объектов ApplicationFromTableDTO

        try:
            response = self.session.get('https://eu.bmstu.ru/skud/requests/user/ok')
            if response.ok:
                soup = BeautifulSoup(response.text, 'html.parser')
                # Ищем таблицу с заявками, которая имеет класс 'table table-striped'
                requests_table = soup.find('table', class_='table table-striped')

                if requests_table:
                    # Получаем все строки таблицы
                    rows = requests_table.find_all('tr')
                    for row in rows[1:]:  # Пропускаем заголовок
                        columns = row.find_all('td')  # Получаем все ячейки в строке
                        if len(columns) > 0:
                            request_data = {key: columns[i].text.strip() if i < len(columns) else None for i, key in
                                            enumerate(KEYS)}
                            logging.debug(request_data)
                            # Создаем ApplicationInfoDTO и добавляем его в список
                            requests_list.append(self.__loader(request_data))

        except requests.RequestException as e:
            logging.warning('Ошибка запроса: %s', e)

        return requests_list  # Возвращаем список заявок

    @staticmethod
    def __parse_person_row(person_row) -> Optional[PersonDTO]:
        """Парсит строку таблицы с посетителями и возвращает объект PersonDTO.

        Args:
            person_row: Строка таблицы с данными о посетителе.

        Returns:
            Optional[PersonDTO]: Объект PersonDTO с данными о посетителе, если данные корректны, иначе None.
        """
        person_columns = person_row.find_all('td')

        # Проверяем, что в строке достаточно колонок
        if len(person_columns) >= 6:
            phone = person_columns[0].text.strip()
            last_name = person_columns[1].text.strip()
            first_name = person_columns[2].text.strip()
            patronymic = person_columns[3].text.strip()

            return PersonDTO(
                first_name=first_name,
                mid_name=patronymic,
                last_name=last_name,
                phone=phone
            )

        logging.warning("Недостаточно данных в строке с посетителем.")
        return None  # Если данных недостаточно, возвращаем None

    def find_request_by_number(self, request_number: str) -> Optional[ApplicationInfoDTO]:
        """Ищет заявку по номеру и возвращает результат.

        Args:
            request_number (str): Номер заявки для поиска.

        Returns:
            Optional[ApplicationInfoDTO]: Объект ApplicationInfoDTO с данными о заявке, если она найдена, иначе None.
        """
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

                    for row in rows[1:]:  # Пропускаем заголовок
                        columns = row.find_all('td')
                        if len(columns) > 0:
                            number = columns[0].text.strip()  # Номер заявки
                            if number == request_number:
                                link = row.find('td', onclick=True)
                                if link:
                                    onclick_value = link['onclick']
                                    request_link = onclick_value.split("'")[1]  # Получаем UUID из строки
                                else:
                                    logging.warning('Ссылка на заявку не найдена.')  # Логируем предупреждение
                                    return None  # Возвращаем None, если ссылка не найдена

                    if request_link:
                        request_details_url = f'https://eu.bmstu.ru{request_link}'
                        details_response = self.session.get(request_details_url)
                        if details_response.ok:
                            details_soup = BeautifulSoup(details_response.text, 'html.parser')
                            details_table = details_soup.find('table',
                                                              class_='table table-striped')  # Таблица с деталями заявки
                            details_rows = details_table.find_all(
                                'tr')  # Детали заявки в таблице (список из строк таблицы)

                            request_data = {}
                            for detail_row in details_rows:  # Рассматриваем каждую строчку таблицы по очереди
                                detail_columns = detail_row.find_all('td')  # Смотрим данные в строке таблицы
                                if len(detail_columns) == 2:  # Убедимся, что есть пара ключ-значение (Пример: {"Статус заявки": "Одобрена"})
                                    key = detail_columns[0].text.strip()  # Статус заявки
                                    value = detail_columns[1].text.strip()  # Одобрена
                                    request_data[key] = value

                            # Извлекаем данные о лицах
                            person_table = details_soup.find('tbody', id='visitors_r')
                            persons = []
                            if person_table:
                                person_rows = person_table.find_all('tr')
                                for person_row in person_rows:
                                    person_dto = self.__parse_person_row(person_row)

                                    if person_dto:
                                        persons.append(person_dto)

                            # Создаем ApplicationInfoDTO с использованием загруженных данных
                            result_dto = ApplicationInfoDTO(
                                number=request_data.get("№", ""),
                                status=request_data.get("Статус заявки", ""),
                                visit_date=request_data.get("День посещения", ""),
                                facility=request_data.get("Корпуса", ""),
                                creation_date=request_data.get("Дата создания", ""),
                                creator=request_data.get("Пользователь", ""),
                                persons=persons,  # Добавляем список людей
                                purpose=request_data.get("Цель визита", ""),
                                sent_for_approval=request_data.get("Время отправки на согласование", ""),
                                processed_by=request_data.get("Заявку обработал", ""),
                                note=request_data.get("Примечание", "")
                            )

        except requests.RequestException as e:
            logging.warning('Ошибка запроса: %s', e)

        return result_dto  # Возвращаем найденную заявку или None

    def create_pass_request(self, peoples: list[PersonDTO], date: datetime.date, purpose: str, units: tuple[str]):
        """
        Args:
            peoples list[PersonDTO]: Список людей, на которых необходимо сделать заявку
            date datetime.date: Дата, на которую необходимо сделать заявку
            purpose str: Цель визита

        Returns:
            tuple[bool, str|None, str|None]: Статус успеха создания, номер заявки, ссылка на заявку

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
