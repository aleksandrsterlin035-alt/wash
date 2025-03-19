"""
Scud.py

Класс EUHandler для работы с системой заявок EU BMSTU.
Реализованы методы авторизации, создания заявки, добавления и удаления посетителей,
удаления заявки, а также парсинга HTML-страницы с данными заявки.

Все запросы осуществляются через библиотеку requests.
"""

import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
import logging
from DTO import PersonDTO, ApplicationFromTableDTO, ApplicationInfoDTO
from typing import List, Optional
from adaptix import Retort
import urllib3
import datetime
import os
import re

# Отключаем предупреждения об SSL-сертификатах
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
logging.basicConfig(level=logging.DEBUG)

# Ключи для парсинга таблицы заявок
KEYS = ('number', 'status', 'visit_date', 'people_num', 'people', 'unit', 'purpose', 'creation_date')


class EUHandler:
    """
    Класс для работы с системой EU BMSTU.
    Реализует авторизацию, создание заявок, поиск, изменение и удаление данных заявки.
    """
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
        """
        Инициализирует сессию и выполняет авторизацию.
        """
        self.USER_AGENT = UserAgent().random
        self.headers = self.HEADERS.copy()
        self.headers["User-Agent"] = self.USER_AGENT
        self.session = requests.Session()
        self.session.verify = False
        self.session.headers = self.headers
        self.is_authorized = self.authorize()

    @staticmethod
    def __loader(result: dict) -> ApplicationFromTableDTO:
        """
        Преобразует словарь в объект DTO (для списка заявок).

        :param result: Словарь с данными заявки.
        :return: Объект ApplicationFromTableDTO.
        """
        retort = Retort()
        return retort.load(result, ApplicationFromTableDTO)

    def authorize(self) -> bool:
        """
        Выполняет авторизацию в системе EU BMSTU.

        :return: True, если авторизация успешна, иначе False.
        """
        payload = self.PAYLOAD_TEMPLATE.copy()
        auth_success = False
        try:
            response = self.session.get('https://eu.bmstu.ru/')
            if response.ok:
                soup = BeautifulSoup(response.text, 'html.parser')
                execution_input = soup.find('input', {'name': 'execution'})
                if execution_input:
                    payload["execution"] = execution_input["value"]
                    response = self.session.post('https://proxy.bmstu.ru:8443/cas/login', data=payload)
                    auth_success = response.ok
                else:
                    logging.warning('Ошибка авторизации: не найден элемент execution.')
            else:
                logging.warning('Ошибка при запросе авторизации: %s', response)
        except requests.RequestException as e:
            logging.warning('Ошибка запроса авторизации: %s', e)
        return auth_success

    def get_requests_list(self) -> List[ApplicationFromTableDTO]:
        """
        Возвращает список заявок (страница /skud/requests/user/ok).

        :return: Список объектов ApplicationFromTableDTO.
        """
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
                        if columns:
                            request_data = {
                                key: columns[i].text.strip() if i < len(columns) else None
                                for i, key in enumerate(KEYS)
                            }
                            logging.debug(request_data)
                            requests_list.append(self.__loader(request_data))
            else:
                logging.warning("Ошибка получения списка заявок: %s", response)
        except requests.RequestException as e:
            logging.warning('Ошибка получения списка заявок: %s', e)
        return requests_list

    def find_request_by_number(self, request_number: str) -> Optional[ApplicationInfoDTO]:
        """
        Ищет заявку по её номеру на странице /skud/requests/user/ok.

        :param request_number: Номер заявки для поиска.
        :return: Объект ApplicationInfoDTO, если заявка найдена, иначе None.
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
                    for row in rows[1:]:
                        columns = row.find_all('td')
                        if columns:
                            number = columns[0].text.strip()
                            if number == request_number:
                                link = row.find('td', onclick=True)
                                if link:
                                    onclick_value = link['onclick']
                                    request_link = onclick_value.split("'")[1]
                    if request_link:
                        details_response = self.session.get(f'https://eu.bmstu.ru{request_link}')
                        if details_response.ok:
                            details_soup = BeautifulSoup(details_response.text, 'html.parser')
                            details_table = details_soup.find('table', class_='table table-striped')
                            details_rows = details_table.find_all('tr')
                            request_data = {}
                            for detail_row in details_rows:
                                detail_columns = detail_row.find_all('td')
                                if len(detail_columns) == 2:
                                    key = detail_columns[0].get_text(strip=True)
                                    value = detail_columns[1].get_text(strip=True)
                                    request_data[key] = value
                            persons = []  # Дополнительно можно парсить посетителей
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
            logging.warning('Ошибка при поиске заявки по номеру: %s', e)
        return result_dto

    def create_real_pass_request(self, visit_date: datetime.date, corps: List[str]) -> tuple[bool, Optional[str]]:
        """
        Создает заявку (имитирует нажатие "+заявку" и "Добавить пропуск").

        :param visit_date: Дата посещения.
        :param corps: Список корпусов.
        :return: Кортеж (успех, html_ответ).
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
        if corps_values:
            payload["corps[]"] = corps_values
        try:
            response = self.session.post("https://eu.bmstu.ru/skud/requests/addOnly", data=payload)
            if response.ok:
                return True, response.text
            else:
                logging.warning("Ошибка создания заявки: %s %s", response.status_code, response.text)
        except requests.RequestException as e:
            logging.warning("Ошибка при создании заявки: %s", e)
        return False, None

    def open_request_page(self, request_uuid: str) -> bool:
        """
        Открывает страницу заявки для загрузки cookies/данных.

        :param request_uuid: Уникальный идентификатор заявки.
        :return: True, если страница успешно открыта, иначе False.
        """
        url = f"https://eu.bmstu.ru/skud/requests/uuid/{request_uuid}/ok"
        try:
            r = self.session.get(url)
            logging.debug("Открываем страницу заявки %s, статус=%s", url, r.status_code)
            return r.ok
        except requests.RequestException as e:
            logging.warning("Ошибка при открытии страницы заявки: %s", e)
            return False

    def search_visitors_by_api(self, partial_name: str) -> list[dict]:
        """
        Возвращает список посетителей по автокомплиту.

        :param partial_name: Часть имени посетителя.
        :return: Список словарей с данными посетителей.
        """
        url = f"https://eu.bmstu.ru/skud/api/visitors?term={partial_name}"
        results = []
        try:
            resp = self.session.get(url)
            if resp.ok:
                data = resp.json()
                for item in data:
                    results.append(item)
            else:
                logging.warning("search_visitors_by_api: %s, %s", resp.status_code, resp.text)
        except requests.RequestException as e:
            logging.warning("Ошибка при автокомплите ФИО: %s", e)
        return results

    def add_visitor_by_id(self, request_uuid: str, visitor_id: str) -> bool:
        """
        Добавляет посетителя в заявку по POST-запросу.

        :param request_uuid: Уникальный идентификатор заявки.
        :param visitor_id: Идентификатор посетителя.
        :return: True, если посетитель успешно добавлен, иначе False.
        """
        payload = {
            "uuid": request_uuid,
            "person_id": visitor_id
        }
        try:
            r = self.session.post("https://eu.bmstu.ru/skud/api/requests/addToVis", data=payload, timeout=10)
            logging.debug("Ответ addToVis: %s", r.text)
            if r.ok:
                return True
            else:
                logging.warning("Ошибка добавления посетителя: %s %s", r.status_code, r.text)
                return False
        except requests.RequestException as e:
            logging.warning("Ошибка при добавлении посетителя: %s", e)
            return False

    def delete_visitor(self, request_uuid: str, person_id: str) -> bool:
        """
        Удаляет посетителя из заявки.
        Формирует URL по шаблону /skud/requests/{request_uuid}/deleteVisitor и отправляет
        POST-запрос с параметром person_id_to_del.

        :param request_uuid: Уникальный идентификатор заявки.
        :param person_id: Идентификатор посетителя, которого необходимо удалить.
        :return: True, если запрос выполнен успешно, иначе False.
        """
        url = f"https://eu.bmstu.ru/skud/requests/{request_uuid}/deleteVisitor"
        payload = {"person_id_to_del": person_id}
        try:
            r = self.session.post(url, data=payload, timeout=10)
            logging.debug("Ответ deleteVisitor: %s", r.text)
            return r.ok
        except requests.RequestException as e:
            logging.warning("Ошибка при удалении посетителя: %s", e)
            return False

    def create_visitor(self, lastname: str, firstname: str, middlename: str) -> bool:
        """
        Создает нового посетителя, используя фиксированный номер телефона.
        Email и организация остаются пустыми.

        :param lastname: Фамилия.
        :param firstname: Имя.
        :param middlename: Отчество (опционально).
        :return: True, если посетитель создан, иначе False.
        """
        payload = {
            "phone": "+7 (499) 263-69-55",
            "lastname": lastname,
            "firstname": firstname,
            "middlename": middlename,
            "email": "",
            "organization": "",
            "sub": "Добавить посетителя"
        }
        try:
            r = self.session.post("https://eu.bmstu.ru/skud/visitors/addOnly", data=payload, timeout=10)
            logging.debug("Ответ create_visitor: %s", r.text)
            return r.ok
        except requests.RequestException as e:
            logging.warning("Ошибка при создании посетителя: %s", e)
            return False

    def submit_request(self, request_uuid: str) -> bool:
        """
        Отправляет заявку на согласование.

        :param request_uuid: Уникальный идентификатор заявки.
        :return: True, если запрос выполнен успешно, иначе False.
        """
        url = f"https://eu.bmstu.ru/skud/requests/{request_uuid}/send-sb"
        payload = {"uuid": request_uuid}
        try:
            r = self.session.post(url, data=payload, timeout=10)
            logging.debug("Ответ submit_request: %s", r.text)
            return r.ok
        except requests.RequestException as e:
            logging.warning("Ошибка при отправке заявки на согласование: %s", e)
            return False

    def delete_request(self, request_uuid: str) -> bool:
        """
        Удаляет заявку.
        Формирует URL по шаблону /skud/requests/{request_uuid}/delete и отправляет POST-запрос
        с параметрами: action=delete, uuid=request_uuid.

        :param request_uuid: Уникальный идентификатор заявки.
        :return: True, если заявка удалена успешно, иначе False.
        """
        url = f"https://eu.bmstu.ru/skud/requests/{request_uuid}/delete"
        payload = {"action": "delete", "uuid": request_uuid}
        try:
            r = self.session.post(url, data=payload, timeout=10)
            logging.debug("Ответ delete_request: %s", r.text)
            return r.ok
        except requests.RequestException as e:
            logging.warning("Ошибка при удалении заявки: %s", e)
            return False

    def parse_request_details(self, html: str) -> dict:
        """
        Извлекает номер заявки, статус, ФИО (Пользователь), дату посещения,
        а также посетителей из HTML.

        Для посетителей: если в tbody с id="visitors_r" есть не менее 4 ячеек,
        ФИО формируется из 2-й, 3-й и 4-й ячеек (например: "Кузнецов Андрей Викторович").

        :param html: HTML-страница с деталями заявки.
        :return: Словарь с данными заявки.
        """
        details = {}
        soup = BeautifulSoup(html, "html.parser")
        table = soup.find("table", class_="table table-striped")
        if table:
            rows = table.find_all("tr")
            for row in rows:
                cells = row.find_all("td")
                if len(cells) >= 2:
                    header = cells[0].get_text(strip=True)
                    value = cells[1].get_text(strip=True)
                    if header == "№":
                        details["number"] = value
                    elif header == "Статус заявки":
                        details["status"] = value
                    elif header == "Пользователь":
                        details["user"] = value
                    elif header == "День посещения":
                        details["visit_date"] = value
        visitors = []
        visitors_tbody = soup.find("tbody", id="visitors_r")
        if visitors_tbody:
            for tr in visitors_tbody.find_all("tr"):
                tds = tr.find_all("td")
                if len(tds) >= 4:
                    surname = tds[1].get_text(strip=True)
                    firstname = tds[2].get_text(strip=True)
                    patronymic = tds[3].get_text(strip=True)
                    fio = " ".join([surname, firstname, patronymic]).strip()
                    if fio:
                        visitors.append(fio)
                else:
                    visitor_text = " ".join(td.get_text(strip=True) for td in tds if td.get_text(strip=True))
                    if visitor_text:
                        visitors.append(visitor_text)
        details["visitors"] = visitors
        return details


if __name__ == '__main__':
    # Тестовый запуск для проверки работы методов
    eu_handler = EUHandler()
    if eu_handler.is_authorized:
        logging.debug("Авторизация успешна.")
        success, html_answer = eu_handler.create_real_pass_request(datetime.date.today(), ["ГУК"])
        if success and html_answer:
            match = re.search(r'/skud/requests/uuid/([0-9a-f-]+)/ok', html_answer)
            if not match:
                match = re.search(r'([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})', html_answer)
            if match:
                uuid_ = match.group(1)
                logging.debug(f"Заявка создана, uuid={uuid_}")
                eu_handler.open_request_page(uuid_)
                details = eu_handler.parse_request_details(html_answer)
                logging.debug(f"Детали заявки: {details}")
            else:
                logging.warning("Не удалось найти uuid заявки в ответе. HTML:")
                logging.debug(html_answer)
        else:
            logging.warning("Не удалось создать заявку.")
    else:
        logging.warning("Не авторизовались. Проверьте логин/пароль.")