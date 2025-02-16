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
        """Возвращает список заявок (с /skud/requests/user/ok)."""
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
        """Ищет заявку по номеру (из /skud/requests/user/ok)."""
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
                        details_response = self.session.get(f'https://eu.bmstu.ru{request_link}')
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

                            persons = []  # Если нужно, можно распарсить посетителей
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
            logging.warning('Ошибка при поиске заявки: %s', e)

        return result_dto

    def create_real_pass_request(self, visit_date: datetime.date, corps: List[str]) -> tuple[bool, Optional[str]]:
        """
        Создаёт реальную заявку (+заявку -> "Добавить пропуск"),
        возвращает (True, html-ответ) или (False, None).
        Из html-ответа парсим window.uuid_request=...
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
            r = self.session.post("https://eu.bmstu.ru/skud/requests/addOnly", data=payload)
            if r.ok:
                return True, r.text
            else:
                logging.warning("Ошибка создания заявки: %s %s", r.status_code, r.text)
        except requests.RequestException as e:
            logging.warning("Ошибка при создании заявки: %s", e)
        return False, None

    def open_request_page(self, request_uuid: str) -> bool:
        """Открываем страницу заявки: /skud/requests/uuid/{uuid}/ok."""
        url = f"https://eu.bmstu.ru/skud/requests/uuid/{request_uuid}/ok"
        try:
            resp = self.session.get(url)
            logging.debug("open_request_page %s -> %s", url, resp.status_code)
            return resp.ok
        except requests.RequestException as e:
            logging.warning("Ошибка открытия страницы заявки: %s", e)
            return False

    # -- Автокомплит /skud/api/visitors?term=... --
    def search_visitors_by_api(self, partial_name: str) -> list[dict]:
        """
        GET https://eu.bmstu.ru/skud/api/visitors?term={partial_name}
        Возвращает JSON, например:
        [
          {
            "person_id":"cd116670-91c7-11ef-bebe-8753117d52b2",
            "fullname":"Буркэ Артем Игоревич",
            "phone":"+74992636955",
            "label":"Буркэ Артем Игоревич, +7(499) 263-69-55",
            "value":"Буркэ Артем Игоревич, +7(499) 263-69-55"
          },
          ...
        ]
        """
        url = f"https://eu.bmstu.ru/skud/api/visitors?term={partial_name}"
        results = []
        try:
            r = self.session.get(url)
            if r.ok:
                data = r.json()
                if isinstance(data, list):
                    results = data
                else:
                    logging.warning("Ответ не является списком. %s", data)
            else:
                logging.warning("Ошибка автокомплита: %s %s", r.status_code, r.text)
        except requests.RequestException as e:
            logging.warning("Ошибка при поиске посетителей: %s", e)
        return results

    def add_visitor_by_id(self, request_uuid: str, person_id: str) -> bool:
        """
        POST /skud/visitors/addToReq  c параметрами:
          req = <uuid заявки>
          person_id = <person_id из JSON автокомплита>
          sub = "Добавить"
        """
        payload = {
            "req": request_uuid,
            "person_id": person_id,
            "sub": "Добавить"
        }
        try:
            r = self.session.post("https://eu.bmstu.ru/skud/visitors/addToReq", data=payload)
            if r.ok:
                logging.debug("Добавили person_id=%s в заявку=%s", person_id, request_uuid)
                return True
            else:
                logging.warning("Ошибка add_visitor_by_id: %s %s", r.status_code, r.text)
                return False
        except requests.RequestException as e:
            logging.warning("Ошибка запроса add_visitor_by_id: %s", e)
            return False


if __name__ == '__main__':
    eu_handler = EUHandler()
    if eu_handler.is_authorized:
        logging.debug("Авторизация успешна.")

        # Пример создания заявки
        ok, html_answer = eu_handler.create_real_pass_request(datetime.date.today(), ["ГУК"])
        if ok and html_answer:
            # Ищем uuid_request
            match = re.search(r'window\.uuid_request\s*=\s*"([^"]+)"', html_answer)
            if match:
                uuid_ = match.group(1)
                logging.debug("Заявка создана, uuid=%s", uuid_)

                # Открываем страницу заявки
                eu_handler.open_request_page(uuid_)

                # Пример: ищем "Бурк"
                s_list = eu_handler.search_visitors_by_api("Бурк")
                if s_list:
                    person_id = s_list[0].get('person_id')
                    if person_id:
                        added = eu_handler.add_visitor_by_id(uuid_, person_id)
                        logging.debug(f"Посетитель добавлен? {added}")
                    else:
                        logging.warning("Нет person_id у первого результата.")
                else:
                    logging.warning("Пустой список подсказок.")
            else:
                logging.warning("Не нашли window.uuid_request в ответе.")
        else:
            logging.warning("Не удалось создать заявку.")
    else:
        logging.warning("Не авторизовались. Проверьте логин/пароль.")