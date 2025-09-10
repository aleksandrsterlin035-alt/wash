# ChatGPT Telegram Bot


1. Создайте виртуальное окружение:
```bash
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# или
venv\Scripts\activate  # Windows
```

2. Установите зависимости:
```bash
pip install -r requirements.txt
```

3. Создайте файл `.env` на основе `env.example`:
```bash
cp env.example .env
```

5. Заполните переменные окружения в `.env`:
```
BOT_TOKEN=your_telegram_bot_token
DEEPSEEK_API_KEY=your_deepseek_api_key
```

## Запуск

```bash
python run.py
```

## Команды

- `/start` - Начать работу с ботом
- `/help` - Показать справку
- `/clear` - Очистить историю разговора
- `/settings` - Настройки бота

## Настройка

Все настройки находятся в файле `config/config.py`:

- `MAX_MESSAGE_LENGTH` - Максимальная длина сообщения
- `MAX_CONVERSATION_HISTORY` - Размер истории разговоров
- `MAX_TOKENS` - Максимальное количество токенов в ответе
- `TEMPERATURE` - Температура для AI модели

## Структура проекта

```
chatgpt_bot/
├── src/
│   └── bot.py              # Основной код бота
├── config/
│   └── config.py           # Конфигурация
├── data/                   # Данные (история разговоров)
├── logs/                   # Логи
├── requirements.txt        # Зависимости
├── run.py                  # Точка входа
└── env.example            # Пример переменных окружения
```

## Требования

- Python 3.8+
- Telegram Bot Token
- DeepSeek API Key
