import os
import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
import logging
from dataclasses import dataclass
import datetime
from typing import List, Optional
from dataclasses import dataclass
from adaptix import Retort

# Настройка логирования
logging.basicConfig(level=logging.INFO)

@dataclass
class PersonDTO:
    first_name: str
    mid_name: str
    last_name: str
    phone: str

@dataclass
class RequestDTO:
    date: datetime.datetime
    places: List[str]  # ГУК, УЛК,...
    persons: List[PersonDTO]
    owner: PersonDTO

class EUHandler:
    HEADERS: dict = {
        'Content-Type': 'application/x-www-form-urlencoded; charset=utf-8',
        'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7'
    }

    USERNAME: str = os.environ.get('EU_USERNAME', 'leonov_om')
    PASSWORD: str = os.environ.get('EU_PASSWORD', 'Kq1hED')
    PAYLOAD_TEMPLATE: dict = {
        'username': USERNAME,
        'password': PASSWORD,
        '_eventId': 'submit',
        'geolocation': ''
    }

    def __init__(self):
        self.USER_AGENT: str = UserAgent().random
        self.headers: dict = self.HEADERS.copy()
        self.headers["User-Agent"] = self.USER_AGENT
        self.session: requests.Session = requests.Session()
        self.session.verify = False
        self.session.headers = self.headers
        self.is_authorized: bool = self.authorize()

    def authorize(self) -> bool:
        payload: dict = self.PAYLOAD_TEMPLATE.copy()

        try:
            self.response: requests.Response = self.session.get('https://eu.bmstu.ru/')
            if self.response.ok:
                soup: BeautifulSoup = BeautifulSoup(self.response.text, 'html.parser')
                execution_input = soup.find('input', {'name': 'execution'})
                if execution_input:
                    payload["execution"] = execution_input["value"]
                    self.response = self.session.post('https://proxy.bmstu.ru:8443/cas/login', data=payload)
                    if not self.response.ok:
                        logging.warning('Ошибка при авторизации: %s', self.response.text)
                    return self.response.ok
                else:
                    logging.warning('Ошибка авторизации! Возможно, был открыт не тот сайт...')
                    return False
            else:
                logging.warning('Ошибка при запросе: %s', str(self.response))
                return False
        except requests.RequestException as e:
            logging.warning('Ошибка запроса: %s', e)
            return False

    def find_request_by_number(self, request_number: str) -> Optional[RequestDTO]:
        if not self.is_authorized:
            logging.warning("Пользователь не авторизован.")
            return None

        try:
            response = self.session.get('https://eu.bmstu.ru/skud/requests/user/ok')
            if response.ok:
                soup = BeautifulSoup(response.text, 'html.parser')
                requests_table = soup.find('table', class_='table table-striped')

                if not requests_table:
                    logging.warning("Таблица с заявками не найдена.")
                    return None

                rows = requests_table.find_all('tr')
                request_link = None

                for row in rows[1:]:  # Пропускаем заголовок таблицы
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

                                # Создаем словарь для хранения данных
                                request_data = {}

                                # Извлекаем данные из таблицы с деталями заявки
                                for detail_row in details_rows:
                                    detail_columns = detail_row.find_all('td')
                                    if len(detail_columns) == 2:  # Убедимся, что есть пара ключ-значение
                                        key = detail_columns[0].text.strip()
                                        value = detail_columns[1].text.strip()
                                        request_data[key] = value

                                # Извлекаем информацию о посетителях
                                visitors_table = details_soup.find('tbody', id='visitors_r')
                                persons = []
                                if visitors_table:
                                    visitor_rows = visitors_table.find_all('tr')
                                    for visitor_row in visitor_rows:
                                        visitor_columns = visitor_row.find_all('td')
                                        if len(visitor_columns) > 0:
                                            phone = visitor_columns[0].text.strip()
                                            last_name = visitor_columns[1].text.strip()
                                            first_name = visitor_columns[2].text.strip()
                                            patronymic = visitor_columns[3].text.strip()
                                            email = visitor_columns[4].text.strip()
                                            organisation = visitor_columns[5].text.strip()
                                            parsec_num = visitor_columns[6].text.strip()
                                request_dto = {"№":"", "Статус заявки":"", "Телефон":phone, "Фамилия":last_name, "Имя":first_name, "Отчество":patronymic, "Email":email, "Организация":organisation, "Номер в parsec":parsec_num}
                                logging.info("Информация о заявке:")
                                logging.info(request_dto)

                                return request_dto
                        else:
                            logging.warning('Ошибка при получении данных по заявке: %s', str(details_response))
                            return None
                    else:
                        logging.warning("Заявка не найдена.")
                        return None
                else:
                    logging.warning('Ошибка при получении заявок: %s', str(response))
                    return None
        except Exception as e:
            logging.warning('Ошибка: %s', e)
            return None


KEYS = ('№', 'Статус заявки', 'Телефон', 'Фамилия',
        'Имя', 'Отчество', 'Email', 'Организация', 'Номер в parsec')
RETORT = Retort()


@dataclass
class ResultDTO:
    number: str | None = "№"
    status: str | None = "Статус заявки"
    phone: str | None = "Телефон"
    surname: str | None = "Фамилия"
    name: str | None = "Имя"
    patronymic: str | None = "Отчество"
    email: str | None = "Email"
    organisation: str | None = "Организация"
    parsec_number: str | None = "Номер в parsec"


def loader(result: dict)-> ResultDTO:
    vals = []
    for key in KEYS:
        vals.append(result.get(key, None))
    return ResultDTO(*vals)


if __name__ == '__main__':
    pers = EUHandler()
    if pers.is_authorized:
        logging.info('Пользователь авторизован.')
        request_number = input("Введите номер заявки для поиска: ")
        request_dto = pers.find_request_by_number(request_number)
        if request_dto:
            logging.info("Заявка успешно найдена и обработана.")
        else:
            logging.warning("Не удалось найти заявку.")
    else:
        logging.warning('Не удалось авторизоваться.')