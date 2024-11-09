import os
import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent


os.environ.__setitem__('USERNAME', 'eremina')
os.environ.__setitem__('PASSWORD', 'Wb2hz60T')

class EUHandler:
    USER_AGENT: str = UserAgent().random
    HEADERS: dict = {
        'User-Agent': USER_AGENT,
        'Content-Type': 'application/x-www-form-urlencoded; charset=utf-8',
        'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7'
    }

    # Имя пользователя и пароль теперь статичны для всех экземпляров
    USERNAME: str = os.environ.get('USERNAME')
    PASSWORD: str = os.environ.get('PASSWORD')
    PAYLOAD_TEMPLATE: dict = {
        'username': USERNAME,
        'password': PASSWORD,
        '_eventId': 'submit',
        'geolocation': ''
    }

    def __init__(self):
        """
        Инициализация класса EUHandler. Создает сессию и выполняет авторизацию.
        """
        self.session: requests.Session = requests.Session()
        self.session.verify = False
        self.is_authorized: bool = self.authorize()  # Авторизация

    def authorize(self) -> bool:
        """
        Выполняет авторизацию на сайте.

        Returns:
            bool: Статус авторизации.
        """
        payload: dict = self.PAYLOAD_TEMPLATE.copy()

        try:
            self.response: requests.Response = self.session.get('https://eu.bmstu.ru/', data=payload, headers=self.HEADERS)
            if self.response.ok:
                soup: BeautifulSoup = BeautifulSoup(self.response.text, 'html.parser')
                execution_input = soup.find('input', {'name': 'execution'})
                if execution_input:
                    payload["execution"] = execution_input["value"]
                    self.session.post('https://proxy.bmstu.ru:8443/cas/login', data=payload, headers=self.HEADERS)
                    self.response = self.session.get('https://eu.bmstu.ru/modules/progress3')
                    print(self.response.content.decode('utf8')) # как и предыдущая строчка, существует только для проверки отработки метода зost
                    return True
                else:
                    print('Ошибка авторизации! Возможно, был открыт не тот сайт...')
                    return False
            else:
                print('Ошибка!' + str(self.response))
                return False
        except requests.RequestException as e:  # Уточненный тип исключения
            print('Ошибка запроса:', e)
            return False


if __name__ == '__main__':
    pers = EUHandler()
    if pers.is_authorized:
        print('Пользователь авторизован.')
    else:
        print('Авторизация не удалась.')
