import os
import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
import logging
from DTO import PersonDTO, RequestDTO, ResultDTO  # Импортируем DTO
from typing import List, Optional
from adaptix import Retort, name_mapping


# Настройка логирования
logging.basicConfig(level=logging.INFO)

KEYS = ('№', 'Статус', 'День посещения', 'Количество посетителей',
        'Посетители', 'Подразделение', 'Цель визита', 'Дата создания')

def loader(result: dict) -> ResultDTO:
    """Загружает данные из словаря и создает объект ResultDTO.

    Args:
        result (dict): Словарь с данными для создания ResultDTO.

    Returns:
        ResultDTO: Объект ResultDTO с данными из словаря.
    """
    vals = []
    retort = Retort()
    request_dict: dict[str, str] = {"number": result["№"],
                                    "status": result["Статус"],
                                    "visit_date": result["День посещения"],
                                    "people_num": result["Количество посетителей"],
                                    "people": result["Посетители"],
                                    "unit": result["Подразделение"],
                                    "purpose": result["День посещения"],
                                    "creation_date": result["Дата создания"]
                                    }
    dto1 = retort.load(request_dict, RequestDTO)
    return dto1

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

    def get_requests_list(self) -> List[ResultDTO]:
        """Получает список заявок и возвращает их в виде списка ResultDTO."""
        if not self.is_authorized:
            logging.warning("Пользователь не авторизован.")
            return []

        requests_list: List[ResultDTO] = []  # Указываем, что это список объектов ResultDTO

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
                            logging.info(request_data)
                            # Создаем ResultDTO и добавляем его в список
                            requests_list.append(loader(request_data))

        except requests.RequestException as e:
            logging.warning('Ошибка запроса: %s', e)

        return requests_list  # Возвращаем список заявок

    def parse_person_row(self, person_row) -> Optional[PersonDTO]:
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
                                else:
                                    logging.warning('Ссылка на заявку не найдена.')  # Логируем предупреждение
                                    return None  # Возвращаем None, если ссылка не найдена

                    if request_link:
                        request_details_url = f'https://eu.bmstu.ru{request_link}'
                        details_response = self.session.get(request_details_url)
                        if details_response.ok:
                            details_soup = BeautifulSoup(details_response.text, 'html.parser')
                            details_table = details_soup.find('table', class_='table table-striped') #таблица с деталями заявки
                            details_rows = details_table.find_all('tr') #детали заявки в таблице

                            request_data = {}
                            for detail_row in details_rows:
                                detail_columns = detail_row.find_all('td')
                                if len(detail_columns) == 2:  # Убедимся, что есть пара ключ-значение
                                    key = detail_columns[0].text.strip()
                                    value = detail_columns[1].text.strip()
                                    request_data[key] = value

                            # Извлекаем данные о лицах
                            person_table = details_soup.find('tbody', id='visitors_r')
                            persons = []
                            if person_table:
                                person_rows = person_table.find_all('tr')
                                for person_row in person_rows:
                                    person_dto = self.parse_person_row(person_row)
                                    if person_dto:
                                        persons.append(person_dto)

                            # Создаем ResultDTO с использованием загруженных данных
                            request_dto = ResultDTO(
                                number=request_data.get("№", ""),
                                status=request_data.get("Статус заявки", ""),
                                visit_date=request_data.get("День посещения", ""),
                                facility=request_data.get("Корпуса", ""),
                                creation_date=request_data.get("Дата создания", ""),
                                creator=request_data.get("Пользователь", ""),
                                persons=persons,  # Добавляем список людей
                                purpose = request_data.get("Цель визита", ""),
                                sent_for_approval = request_data.get("Время отправки на согласование", ""),
                                processed_by = request_data.get("Заявку обработал", ""),
                                note = request_data.get("Примечание", "")
                            )

        except requests.RequestException as e:
            logging.warning('Ошибка запроса: %s', e)

        return request_dto  # Возвращаем найденную заявку или None

if __name__ == '__main__':
    eu_handler = EUHandler()  # Создаем экземпляр класса EUHandler

    if eu_handler.is_authorized:
        logging.info('Пользователь авторизован.')

        # Получаем список всех заявок
        requests_list = eu_handler.get_requests_list()
        logging.info(f"Найдено заявок: {len(requests_list)}")

        # Выводим информацию о каждой заявке
        for request in requests_list:
            logging.info(f"Заявка: Номер: {request.number}, День посещения: {request.visit_date}, Количество посетителей: {request.people_num},\
            Посетители: {request.people}, Подразделение: {request.unit}, Цель визита: {request.purpose}, Дата создания заявки: {request.creation_date}")

        # Запрашиваем номер заявки для поиска
        request_number = input("Введите номер заявки для поиска: ")
        request_dto = eu_handler.find_request_by_number(request_number)

        if request_dto:
            logging.info("Заявка успешно найдена:")
            logging.info(f"Номер: {request_dto.number}")
            logging.info(f"Статус: {request_dto.status}")
            logging.info(f"Дата создания заявки: {request_dto.creation_date}")
            logging.info(f"День посещения: {request_dto.visit_date}")
            logging.info(f"Корпуса: {request_dto.facility}")
            logging.info(f"Создатель заявки: {request_dto.creator}")
            logging.info(f"Цель визита: {request_dto.purpose}")
            logging.info(f"Время отправки на согласование: {request_dto.sent_for_approval}")
            logging.info(f"Заявку обработал: {request_dto.processed_by}")
            logging.info(f"Примечание: {request_dto.note}")

            # Выводим информацию о посетителях
            if request_dto.persons:
                logging.info("Посетители:")
                for person in request_dto.persons:
                    logging.info(f"- {person.last_name} {person.first_name} {person.mid_name}, Телефон: {person.phone}")
        else:
            logging.warning("Заявка не найдена.")
    else:
        logging.warning("Не удалось авторизоваться. Проверьте логин и пароль.")
