#!/usr/bin/env python3
"""
Тестовый скрипт для проверки конфигурации бота
"""

import os
import sys
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()

def test_configuration():
    """Проверяет конфигурацию бота"""
    print("🔍 Проверка конфигурации DeepSeek Bot...")
    
    # Проверяем BOT_TOKEN
    bot_token = os.getenv('BOT_TOKEN')
    if not bot_token:
        print("❌ BOT_TOKEN не найден в .env файле")
        return False
    else:
        print("✅ BOT_TOKEN найден")
    
    # Проверяем DeepSeek API ключ
    deepseek_key = os.getenv('DEEPSEEK_API_KEY')
    if not deepseek_key:
        print("❌ DEEPSEEK_API_KEY не найден в .env файле")
        return False
    else:
        print("✅ DEEPSEEK_API_KEY найден")
    
    # Проверяем структуру папок
    required_dirs = ['logs', 'data']
    for dir_name in required_dirs:
        if not os.path.exists(dir_name):
            os.makedirs(dir_name)
            print(f"✅ Создана папка: {dir_name}")
        else:
            print(f"✅ Папка существует: {dir_name}")
    
    print("\n🎉 Конфигурация корректна! Бот готов к запуску.")
    return True

if __name__ == "__main__":
    if test_configuration():
        print("\n🚀 Для запуска бота выполните:")
        print("python src/bot.py")
        print("или")
        print("python run.py")
    else:
        print("\n❌ Исправьте ошибки конфигурации перед запуском бота.")

