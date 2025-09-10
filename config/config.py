import os
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()

# Конфигурация бота
BOT_TOKEN = os.getenv('BOT_TOKEN')
DEEPSEEK_API_KEY = os.getenv('DEEPSEEK_API_KEY')

# Настройки AI
DEEPSEEK_MODEL = "deepseek-chat"  # Модель DeepSeek
MAX_TOKENS = 2000  # Максимум токенов в ответе
TEMPERATURE = 0.7  # Креативность (0.0 - 1.0)

# Настройки бота
MAX_MESSAGE_LENGTH = 4000  # Максимальная длина сообщения
MAX_CONVERSATION_HISTORY = 10  # Размер истории разговора

# Пути к файлам
LOG_FILE = "logs/bot.log"  # Файл логов
DATA_DIR = "data/"  # Папка с данными

# Сообщения
WELCOME_MESSAGE = """
🤖 Привет! Я ChatGPT для Telegram!

Я могу помочь вам с:
• Ответами на вопросы
• Написанием и редактированием текстов
• Решением задач и программированием
• Объяснением концепций
• Анализом данных
• И многим другим!

Команды:
/start - Начать работу
/help - Помощь
/clear - Очистить историю разговора
/settings - Настройки бота
"""

ERROR_MESSAGE = "❌ Произошла ошибка при обработке вашего запроса. Попробуйте еще раз."