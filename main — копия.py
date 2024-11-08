import requests
from bs4 import BeautifulSoup

class Authorize_eu:
    def __init__(self, username, password):
        self.username = username
        self.password = password
        self.authorize()

    def authorize(self):
        session = requests.Session()
        session.verify = False
        session.headers = {'user_agent_val': 'Mozilla/5.0',
                           'Content-Type': 'application/x-www-form-urlencoded; charset=utf-8',
                           'accept-language': 'ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7'}

        payload = {
            'username': self.username,
            'password': self.password,
            '_eventId': 'submit',
            'geolocation': ''
        }

        try:
            response = session.get('https://eu.bmstu.ru/', data=payload)
            if response.ok:
                soup = BeautifulSoup(response.text, 'html.parser')
                execution_input = soup.find('input', {'name': 'execution'})
                if execution_input:
                    payload["execution"] = execution_input["value"]
                    response = session.post('https://proxy.bmstu.ru:8443/cas/login', data=payload)
                    response = session.get('https://eu.bmstu.ru/modules/progress3')
                    print(response.content.decode('utf8'))
                    print("Авторизация успешна!")
                else:
                    print('Ошибка авторизации! Возможно, был открыт не тот сайт...')
            else:
                print('Ошибка!' + response)
        except Exception as e:
            print('Error:',e)

pers = Authorize_eu('eremina', 'Wb2hz60T')