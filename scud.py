import os
from types import NoneType

import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
import re

# Установка переменных окружения
os.environ.__setitem__('USERNAME', 'leonov_om')
os.environ.__setitem__('PASSWORD', 'Kq1hED')

class EUHandler:
    USER_AGENT: str = UserAgent().random
    HEADERS: dict = {
        'User-Agent': USER_AGENT,
        'Content-Type': 'application/x-www-form-urlencoded; charset=utf-8',
        'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7'
    }

    USERNAME: str = os.environ.get('USERNAME')
    PASSWORD: str = os.environ.get('PASSWORD')
    PAYLOAD_TEMPLATE: dict = {
        'username': USERNAME,
        'password': PASSWORD,
        '_eventId': 'submit',
        'geolocation': ''
    }

    def __init__(self):
        self.session: requests.Session = requests.Session()
        self.session.verify = False
        self.is_authorized: bool = self.authorize()

    def authorize(self) -> bool:
        payload: dict = self.PAYLOAD_TEMPLATE.copy()

        try:
            self.response: requests.Response = self.session.get('https://eu.bmstu.ru/', headers=self.HEADERS)
            if self.response.ok:
                soup: BeautifulSoup = BeautifulSoup(self.response.text, 'html.parser')
                execution_input = soup.find('input', {'name': 'execution'})
                if execution_input:
                    payload["execution"] = execution_input["value"]
                    self.response = self.session.post('https://proxy.bmstu.ru:8443/cas/login', data=payload, headers=self.HEADERS)
                    if not self.response.ok:
                        print('Ошибка при авторизации:', self.response.text)
                    return self.response.ok
                else:
                    print('Ошибка авторизации! Возможно, был открыт не тот сайт...')
                    return False
            else:
                print('Ошибка!' + str(self.response))
                return False
        except requests.RequestException as e:
            print('Ошибка запроса:', e)
            return False

    def find_request_by_number(self):
        if not self.is_authorized:
            print("Пользователь не авторизован.")
            return

        try:
            # Получаем страницу со списком заявок
            response = self.session.get('https://eu.bmstu.ru/skud/requests/user/ok', headers=self.HEADERS)
            if response.ok:
                soup = BeautifulSoup(response.text, 'html.parser')
                requests_table = soup.find('table', class_='table table-striped')
                rows = requests_table.find_all('tr')

                found = False
                request_link = None
                # Перебираем строки таблицы, создаём список заявок
                numbers = {}
                for row in rows[1:]:  # Пропускаем заголовок таблицы
                    self.columns = row.find_all('td')
                    if len(self.columns) > 0:
                        number = self.columns[0].text  # Номер заявки
                        visit = self.columns[4].contents
                        if len(visit) % 2 != 0 and len(visit) > 1:
                            visitors = (list(visit[i] for i in range(0, len(visit), 2))) # Создаём список ФИО посетителей, если посетителей несколько
                        else:
                            visitors = self.columns[4].text # ФИО единственного посетителя
                        numbers[number] = visitors
                print("Заявки:", numbers)
                request_number = input("Введите номер заявки для поиска: ")
                # Перебираем строки таблицы
                if request_number in numbers.keys():
                    found = True
                    for row in rows[::-1]:  # Пропускаем заголовок таблицы
                        self.columns = row.find_all('td')
                        if len(self.columns) > 0:
                            number = self.columns[0].text.strip()
                            print(number)
                            # Номер заявки
                            if number == request_number:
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
                    details_response = self.session.get(request_details_url, headers=self.HEADERS)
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
                        print("Информация о заявке:")
                        for key, value in request_data.items():
                            print(f"{key}: {value}")

                        # Извлекаем информацию о посетителях
                        visitors_table = details_soup.find('tbody', id='visitors_r')
                        if visitors_table:
                            print("\nИнформация о посетителях:")
                            visitor_rows = visitors_table.find_all('tr')
                            for visitor_row in visitor_rows:
                                visitor_columns = visitor_row.find_all('td')
                                if len(visitor_columns) > 0:
                                    phone = visitor_columns[0].text.strip()
                                    last_name = visitor_columns[1].text.strip()
                                    first_name = visitor_columns[2].text.strip()
                                    patronymic = visitor_columns[3].text.strip()
                                    # Выводим информацию о каждом посетителе
                                    print(
                                        f"Телефон: {phone}, Фамилия: {last_name}, Имя: {first_name}, Отчество: {patronymic}")
                        else:
                            print("Информация о посетителях не найдена.")
                    else:
                        print('Ошибка при получении данных по заявке: ' + str(details_response))
                else:
                    print("Заявка не найдена.")
            else:
                print('Ошибка при получении заявок: ' + str(response))
        except Exception as e:
            print('Ошибка:', e)

if __name__ == '__main__':
    pers = EUHandler()
    if pers.is_authorized:
        print('Пользователь авторизован.')
        pers.find_request_by_number()