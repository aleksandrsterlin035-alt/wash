import os
import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
import logging
from DTO import PersonDTO, RequestDTO, ResultDTO  # Импортируем DTO
from typing import List, Optional
from adaptix import Retort

# Настройка логирования
logging.basicConfig(level=logging.INFO)

KEYS = ('№', 'Статус заявки', 'Телефон', 'Фамилия',
        'Имя', 'Отчество', 'Email', 'Организация', 'Номер в parsec')
RETORT = Retort()

def loader(result: dict) -> ResultDTO:
    """Загружает данные из словаря и создает объект ResultDTO.

    Args:
        result (dict): Словарь с данными для создания ResultDTO.

    Returns:
        ResultDTO: Объект ResultDTO с данными из словаря.
    """
    vals = []
    for key in KEYS:
        vals.append(result.get(key, None))
    return ResultDTO(*vals)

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

    def authorize(self) -> bool:
        """Авторизует пользователя и возвращает статус авторизации.

        Returns:
            bool: True, если авторизация успешна, иначе False.
        """
        payload: dict = self.PAYLOAD_TEMPLATE.copy()
        success = False  # Переменная для отслеживания успеха

        try:
            self.response: requests.Response = self.session.get('https://eu.bmstu.ru/')
            if self.response.ok:
                soup: BeautifulSoup = BeautifulSoup(self.response.text, 'html.parser')
                execution_input = soup.find('input', {'name': 'execution'})
                if execution_input:
                    payload["execution"] = execution_input["value"]
                    self.response = self.session.post('https://proxy.bmstu.ru:8443/cas/login', data=payload)
                    if self.response.ok:
                        success = True  # Успешная авторизация
                    else:
                        logging.warning('Ошибка при авторизации: %s', self.response.text)
                else:
                    logging.warning('Ошибка авторизации! Возможно, был открыт не тот сайт...')
            else:
                logging.warning('Ошибка при запросе: %s', str(self.response))

        except requests.RequestException as e:
            logging.warning('Ошибка запроса: %s', e)

        return success  # Возвращаем результат

    def find_request_by_number(self, request_number: str) -> Optional[ResultDTO]:
        """Ищет заявку по номеру и возвращает результат.

        Args:
            request_number (str): Номер заявки для поиска.

        Returns:
            Optional[ResultDTO]: Объект ResultDTO с данными о заявке, если она найдена, иначе None.
        """
        if not self.is_authorized:
            logging.warning("Пользователь не авторизован.")
            return None

        request_dto = None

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
                                break  # Выходим из цикла, если заявка найдена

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
                                if len(detail_columns) == 2:  # Убедимся, что есть пара ключ-значение
                                    key = detail_columns[0].text.strip()
                                    value = detail_columns[1].text.strip()
                                    request_data[key] = value

                            # Извлекаем данные о лицах
                            person_table = details_soup.find('tbody', id='visitors_r')
                            if person_table:
                                person_rows = person_table.find_all('tr')
                                persons = []
                                for person_row in person_rows:
                                    person_columns = person_row.find_all('td')
                                    if len(person_columns) > 0:
                                        phone = person_columns[0].text.strip()
                                        last_name = person_columns[1].text.strip()
                                        first_name = person_columns[2].text.strip()
                                        patronymic = person_columns[3].text.strip()
                                        email = person_columns[4].text.strip()
                                        organisation = person_columns[5].text.strip()
                                        parsec_num = person_columns[6].text.strip()

                                        person_dto = PersonDTO(
                                            first_name=first_name,
                                            mid_name=patronymic,
                                            last_name=last_name,
                                            phone=phone
                                        )
                                        persons.append(person_dto)

                            # Создаем ResultDTO
                            request_dto = ResultDTO(
                                number=request_data.get("№", ""),
                                status=request_data.get("Статус заявки", ""),
                                phone=phone,
                                surname=last_name,
                                name=first_name,
                                patronymic=patronymic,
                                email=email,
                                organisation=organisation,
                                parsec_number=parsec_num
                            )

        except requests.RequestException as e:
            logging.warning('Ошибка запроса: %s', e)

        return request_dto  # Возвращаем найденную заявку или None

if __name__ == '__main__':
    eu_handler = EUHandler()
    if eu_handler.is_authorized:
        logging.info('Пользователь авторизован.')
        request_number = input("Введите номер заявки для поиска: ")
        request_dto = eu_handler.find_request_by_number(request_number)
        if request_dto:
            logging.info("Заявка успешно найдена:")
            logging.info(f"Номер: {request_dto.number}")
            logging.info(f"Статус: {request_dto.status}")
            logging.info(f"Телефон: {request_dto.phone}")
            logging.info(f"Фамилия: {request_dto.surname}")
            logging.info(f"Имя: {request_dto.name}")
            logging.info(f"Отчество: {request_dto.patronymic}")
            logging.info(f"Email: {request_dto.email}")
            logging.info(f"Организация: {request_dto.organisation}")
            logging.info(f"Номер в parsec: {request_dto.parsec_number}")
        else:
            logging.warning("Заявка не найдена.")
    else:
        logging.warning("Не удалось авторизоваться. Проверьте логин и пароль.")