#!/usr/bin/env python3
"""
Scud.py.
Класс EUHandler для работы с системой заявок EU BMSTU.

Реализованы методы:
- Авторизации
- Создания заявки
- Редактирования заявки
- Добавления и удаления посетителей
- Удаления заявки
- Парсинга HTML-страницы с данными заявки

Все запросы выполняются с помощью библиотеки requests.
"""

import datetime
import logging
import os
import re
from typing import List, Optional

import requests
import urllib3
from adaptix import Retort
from bs4 import BeautifulSoup
from fake_useragent import UserAgent

from DTO import ApplicationFromTableDTO, ApplicationInfoDTO, PersonDTO

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
logging.basicConfig(level=logging.DEBUG)

KEYS = ("number", "status", "visit_date", "people_num", "people", "unit", "purpose", "creation_date")


class EUHandler:
    """
    Класс для работы с системой заявок EU BMSTU.
    Выполняет авторизацию, создание, редактирование заявок, поиск, изменение и удаление данных заявки.
    """

    HEADERS = {
        "Content-Type": "application/x-www-form-urlencoded; charset=utf-8",
        "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7"
    }
    USERNAME = os.environ.get("EU_USERNAME", "leonov_om")
    PASSWORD = os.environ.get("EU_PASSWORD", "Lombay24")
    PAYLOAD_TEMPLATE = {
        "username": USERNAME,
        "password": PASSWORD,
        "_eventId": "submit",
        "geolocation": ""
    }

    def __init__(self):
        """Инициализирует сессию и выполняет авторизацию."""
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
        """Выполняет авторизацию в системе EU BMSTU."""
        payload = self.PAYLOAD_TEMPLATE.copy()
        auth_success = False
        try:
            response = self.session.get("https://eu.bmstu.ru/")
            if response.ok:
                soup = BeautifulSoup(response.text, "html.parser")
                execution_input = soup.find("input", {"name": "execution"})
                if execution_input:
                    payload["execution"] = execution_input["value"]
                    response = self.session.post("https://proxy.bmstu.ru:8443/cas/login", data=payload)
                    auth_success = response.ok
                else:
                    logging.warning("Ошибка авторизации: не найден элемент execution.")
            else:
                logging.warning("Ошибка при запросе авторизации: %s", response)
        except requests.RequestException as e:
            logging.warning("Ошибка запроса авторизации: %s", e)
        return auth_success

    def get_requests_list(self) -> List[ApplicationFromTableDTO]:
        """Извлекает список заявок пользователя."""
        if not self.is_authorized:
            logging.warning("Пользователь не авторизован.")
            return []
        requests_list = []
        try:
            response = self.session.get("https://eu.bmstu.ru/skud/requests/user/ok")
            if response.ok:
                soup = BeautifulSoup(response.text, "html.parser")
                requests_table = soup.find("table", class_="table table-striped")
                if requests_table:
                    rows = requests_table.find_all("tr")
                    for row in rows[1:]:
                        columns = row.find_all("td")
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
            logging.warning("Ошибка получения списка заявок: %s", e)
        return requests_list

    def find_request_by_number(self, request_number: str) -> Optional[ApplicationInfoDTO]:
        """Ищет заявку по номеру и возвращает DTO с данными заявки."""
        if not self.is_authorized:
            logging.warning("Пользователь не авторизован.")
            return None
        result_dto = None
        try:
            response = self.session.get("https://eu.bmstu.ru/skud/requests/user/ok")
            if response.ok:
                soup = BeautifulSoup(response.text, "html.parser")
                requests_table = soup.find("table", class_="table table-striped")
                if requests_table:
                    rows = requests_table.find_all("tr")
                    request_link = None
                    for row in rows[1:]:
                        columns = row.find_all("td")
                        if columns:
                            number = columns[0].text.strip()
                            if number == request_number:
                                link = row.find("td", onclick=True)
                                if link:
                                    onclick_value = link["onclick"]
                                    request_link = onclick_value.split("'")[1]
                    if request_link:
                        details_response = self.session.get(f"https://eu.bmstu.ru{request_link}")
                        if details_response.ok:
                            details_soup = BeautifulSoup(details_response.text, "html.parser")
                            details_table = details_soup.find("table", class_="table table-striped")
                            details_rows = details_table.find_all("tr")
                            request_data = {}
                            for detail_row in details_rows:
                                detail_columns = detail_row.find_all("td")
                                if len(detail_columns) == 2:
                                    key = detail_columns[0].get_text(strip=True)
                                    value = detail_columns[1].get_text(strip=True)
                                    request_data[key] = value
                            visitors = []
                            visitors_tbody = details_soup.find("tbody", id="visitors_r")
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
                                        visitor_text = " ".join(
                                            td.get_text(strip=True) for td in tds if td.get_text(strip=True))
                                        if visitor_text:
                                            visitors.append(visitor_text)
                            result_dto = ApplicationInfoDTO(
                                number=request_data.get("№", ""),
                                status=request_data.get("Статус заявки", ""),
                                visit_date=request_data.get("День посещения", ""),
                                facility=request_data.get("Корпуса", ""),
                                creation_date=request_data.get("Дата создания", ""),
                                creator=request_data.get("Пользователь", ""),
                                persons=visitors,
                                purpose=request_data.get("Цель визита", ""),
                                sent_for_approval=request_data.get("Время отправки на согласование", ""),
                                processed_by=request_data.get("Заявку обработал", ""),
                                note=request_data.get("Примечание", "")
                            )
        except requests.RequestException as e:
            logging.warning("Ошибка при поиске заявки по номеру: %s", e)
        return result_dto

    def create_real_pass_request(self, admit_start: datetime.date, corps: List[str]) -> tuple[bool, Optional[str]]:
        """
        Создает заявку, отправляя POST-запрос с данными формы.

        :param admit_start: Дата посещения.
        :param corps: Список UUID выбранных корпусов.
        :return: Кортеж (успех, html-ответ).
        """
        payload = {
            "filial_uuid": "8c1b7bb8-e690-11db-89c3-000cf1a7cbf0",
            "admit_start": admit_start.strftime("%Y-%m-%d"),
            "admit_end": admit_start.strftime("%Y-%m-%d"),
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
        if corps:
            payload["corps[]"] = corps

        self.session.headers["Referer"] = "https://eu.bmstu.ru/skud/requests/user/ok"
        try:
            response = self.session.post("https://eu.bmstu.ru/skud/requests/addOnly", data=payload)
            if response.ok:
                return True, response.text
            else:
                logging.warning("Ошибка создания заявки: %s %s", response.status_code, response.text)
        except requests.RequestException as e:
            logging.warning("Ошибка при создании заявки: %s", e)
        return False, None

    def edit_request(self, request_uuid: str, admit_start: str, purpose: str, org_name: str, person_info: str,
                     corps: List[str]) -> bool:
        """
        Редактирует заявку, отправляя POST-запрос с новыми данными.

        :param request_uuid: UUID заявки.
        :param admit_start: Новая дата посещения (в формате YYYY-MM-DD).
        :param purpose: Новая цель визита.
        :param org_name: Новое подразделение для посещения.
        :param person_info: Дополнительная информация (если нужна).
        :param corps: Список UUID выбранных корпусов.
        :return: True если запрос успешен, иначе False.
        """
        payload = {
            "filial_uuid": "8c1b7bb8-e690-11db-89c3-000cf1a7cbf0",
            "admit_start": admit_start,
            "purpose": purpose,
            "org_name": org_name,
            "person_info": person_info,
            "ones": "true",
            "org_id": "",
            "org_path": "",
            "sub": "Сохранить заявку"
        }
        if corps:
            payload["corps[]"] = corps
        url = f"https://eu.bmstu.ru/skud/requests/{request_uuid}/edit"
        try:
            r = self.session.post(url, data=payload, timeout=10)
            logging.debug("Ответ edit_request: %s", r.text)
            return r.ok
        except requests.RequestException as e:
            logging.warning("Ошибка при редактировании заявки: %s", e)
            return False

    def open_request_page(self, request_uuid: str) -> bool:
        """Открывает страницу заявки для корректной работы cookies."""
        url = f"https://eu.bmstu.ru/skud/requests/uuid/{request_uuid}/ok"
        try:
            r = self.session.get(url)
            logging.debug("Открываем страницу заявки %s, статус=%s", url, r.status_code)
            return r.ok
        except requests.RequestException as e:
            logging.warning("Ошибка при открытии страницы заявки: %s", e)
            return False

    def search_visitors_by_api(self, partial_name: str) -> List[dict]:
        """
        Выполняет поиск посетителей по автокомплиту.

        :param partial_name: Часть ФИО.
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
        """Добавляет посетителя в заявку."""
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
        """Удаляет посетителя из заявки."""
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
        """Создает нового посетителя."""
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
        """Отправляет заявку на согласование."""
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
        """Удаляет заявку."""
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
        Извлекает данные заявки из HTML-страницы.
        Возвращает словарь с полями: number, status, visit_date, creation_date, facility, purpose,
        sent_for_approval, processed_by, note, visitors.
        Для посетителей формируется список ФИО.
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
                    elif header == "День посещения":
                        details["visit_date"] = value
                    elif header == "Дата создания":
                        details["creation_date"] = value
                    elif header == "Корпуса":
                        details["facility"] = value
                    elif header == "Цель визита":
                        details["purpose"] = value
                    elif header == "Время отправки на согласование":
                        details["sent_for_approval"] = value
                    elif header == "Заявку обработал":
                        details["processed_by"] = value
                    elif header == "Примечание":
                        details["note"] = value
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

    def get_request_ok_status(self, request_uuid: str) -> str:
        url = f"https://eu.bmstu.ru/skud/requests/uuid/{request_uuid}/ok"
        response = self.session.get(url)
        response.raise_for_status()
        return response.text


if __name__ == "__main__":
    eu_handler = EUHandler()
    if eu_handler.is_authorized:
        logging.debug("Авторизация успешна.")
        success, html_answer = eu_handler.create_real_pass_request(datetime.date.today(),
                                                                   ["226af5b4-e38a-441c-8c09-81b2ecf190d8"])
        if success and html_answer:
            match = re.search(r"/skud/requests/uuid/([0-9a-f-]+)/ok", html_answer)
            if not match:
                match = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", html_answer)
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
        