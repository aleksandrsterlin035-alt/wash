import os
import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
import logging


class EUHandler:
    HEADERS: dict = {
        'Content-Type': 'application/x-www-form-urlencoded; charset=utf-8',
        'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7'
    }

    USERNAME: str = os.environ.get('EU_USERNAME', 'leonov_om')
    PASSWORD: str = os.environ.get('EU_PASSWORD', 'Kq1hED')
    if USERNAME and PASSWORD:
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
    # Функция авторизации пользователя на eu.bmstu.ru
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
                        logging.warning('Ошибка при авторизации:', self.response.text)
                    return self.response.ok
                else:
                    logging.warning('Ошибка авторизации! Возможно, был открыт не тот сайт...')
                    return False
            else:
                logging.warning('Ошибка!' + str(self.response))
                return False
        except requests.RequestException as e:
            logging.warning('Ошибка запроса:', e)
            return False
    # Функция просмотра заявки на проход по её номеру
    def find_request_by_number(self, request_number: str) -> bool:
        if not self.is_authorized:
            logging.warning("Пользователь не авторизован.")
            return False

        try:
            # Получаем страницу со списком заявок
            response = self.session.get('https://eu.bmstu.ru/skud/requests/user/ok')
            if response.ok:
                logging.basicConfig(level=logging.INFO, filename="resp.log", filemode="w")
                soup = BeautifulSoup(response.text, 'html.parser')
                requests_table = soup.find('table', class_='table table-striped')
                rows = requests_table.find_all('tr')

                found = False
                request_link = None

                # Перебираем строки таблицы
                for row in rows[1:]:  # Пропускаем заголовок таблицы
                    columns = row.find_all('td')
                    if len(columns) > 0:
                        number = columns[0].text.strip()  # Номер заявки
                        if number == request_number:
                            found = True
                            # Получаем ссылку на заявку
                            link = row.find('td', onclick=True)
                            if link:
                                # Извлекаем URL из onclick
                                onclick_value = link['onclick']
                                request_link = onclick_value.split("'")[1]  # Получаем UUID из строки
                            break  # Выходим из цикла, если заявка найдена

                if found and request_link:
                    # Переходим на страницу с данными по заявке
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

                        # Выводим данные о заявке
                        logging.info("Информация о заявке:")
                        for key, value in request_data.items():
                            logging.info(f"{key}: {value}")

                        # Извлекаем информацию о посетителях
                        visitors_table = details_soup.find('tbody', id='visitors_r')
                        if visitors_table:
                            logging.info("\nИнформация о посетителях:")
                            visitor_rows = visitors_table.find_all('tr')
                            for visitor_row in visitor_rows:
                                visitor_columns = visitor_row.find_all('td')
                                if len(visitor_columns) > 0:
                                    phone = visitor_columns[0].text.strip()
                                    last_name = visitor_columns[1].text.strip()
                                    first_name = visitor_columns[2].text.strip()
                                    patronymic = visitor_columns[3].text.strip()

                                    # Выводим информацию о каждом посетителе
                                    logging.info(
                                        f"Телефон: {phone}, Фамилия: {last_name}, Имя: {first_name}, Отчество: {patronymic}")
                            return True
                        else:
                            logging.warning("Информация о посетителях не найдена.")
                            return False
                    else:
                        logging.warning('Ошибка при получении данных по заявке: ' + str(details_response))
                        return False
                else:
                    logging.warning("Заявка не найдена.")
                    return False
            else:
                logging.warning('Ошибка при получении заявок: ' + str(response))
                return False
        except Exception as e:
            logging.warning('Ошибка:', e)
            return False

if __name__ == '__main__':
    pers = EUHandler()
    if pers.is_authorized:
        logging.info('Пользователь авторизован.')
        request_number = input("Введите номер заявки для поиска: ")
        pers.find_request_by_number(request_number)
