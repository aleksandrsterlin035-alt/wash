import os
import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent


class EUHandler:
    USER_AGENT = UserAgent().random
    HEADERS = {
        'User -Agent': USER_AGENT,
        'Content-Type': 'application/x-www-form-urlencoded; charset=utf-8',
        'Accept-Language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7'
    }

    PAYLOAD_TEMPLATE = {
        'username': None,
        'password': None,
        '_eventId': 'submit',
        'geolocation': ''
    }

    def __init__(self):
        self.username = os.getenv('USERNAME')
        self.password = os.getenv('PASSWORD')
        self.session = requests.Session()
        self.session.verify = False
        self.is_authorized = self.authorize()

    def authorize(self):
        payload = self.PAYLOAD_TEMPLATE.copy()
        payload['username'] = self.username
        payload['password'] = self.password

        try:
            self.response = self.session.get('https://eu.bmstu.ru/', data=payload)
            if self.response.ok:
                soup = BeautifulSoup(self.response.text, 'html.parser')
                execution_input = soup.find('input', {'name': 'execution'})
                if execution_input:
                    payload["execution"] = execution_input["value"]
                    self.session.post('https://proxy.bmstu.ru:8443/cas/login', data=payload)
                    self.response = self.session.get('https://eu.bmstu.ru/modules/progress3')
                    print(self.response.content.decode('utf8'))
                    return True, self.response
                else:
                    print('Ошибка авторизации! Возможно, был открыт не тот сайт...')
                    return False
            else:
                print('Ошибка!' + str(self.response))
                return False
        except Exception as e:
            print('Error:', e)
            return False


if __name__ == '__main__':
    os.environ['USERNAME'] = 'eremina'
    os.environ['PASSWORD'] = 'Wb2hz60T'

    pers = EUHandler()
    if pers.is_authorized:
        print(pers.response.content.decode('utf8'))
        print('Пользователь авторизован.')
    else:
        print('Авторизация не удалась.')
