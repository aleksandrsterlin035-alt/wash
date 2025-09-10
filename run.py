#!/usr/bin/env python3
"""
Скрипт для запуска ChatGPT Telegram Bot
Простой бот на DeepSeek API
"""

import os
import sys

# Добавляем путь к src
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

if __name__ == "__main__":
    from src.bot import main
    main()

