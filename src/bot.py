#!/usr/bin/env python3
"""
Простой ChatGPT бот для Telegram
Использует DeepSeek API для ответов на вопросы
"""

import os
import sys
import json
import logging
import asyncio
from datetime import datetime
from typing import Dict, List

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes
from openai import AsyncOpenAI
from dotenv import load_dotenv

# Добавляем путь к конфигурации
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'config'))

from config import (
    BOT_TOKEN, DEEPSEEK_API_KEY, DEEPSEEK_MODEL, MAX_TOKENS, 
    TEMPERATURE, MAX_MESSAGE_LENGTH, MAX_CONVERSATION_HISTORY,
    LOG_FILE, DATA_DIR, WELCOME_MESSAGE, ERROR_MESSAGE
)

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class DeepSeekBot:
    def __init__(self):
        # Инициализируем клиент для работы с DeepSeek API
        self.client = AsyncOpenAI(
            api_key=DEEPSEEK_API_KEY,
            base_url="https://api.deepseek.com"
        )
        # Храним историю разговоров для каждого пользователя
        self.conversations: Dict[int, List[Dict]] = {}
        
    async def get_ai_response(self, user_id: int, message: str) -> str:
        """Получает ответ от DeepSeek AI"""
        try:
            # Добавляем сообщение пользователя в историю
            if user_id not in self.conversations:
                self.conversations[user_id] = []
            
            self.conversations[user_id].append({
                "role": "user",
                "content": message
            })
            
            # Ограничиваем историю разговора
            # TODO: может стоит сделать это настраиваемым?
            if len(self.conversations[user_id]) > MAX_CONVERSATION_HISTORY * 2:
                self.conversations[user_id] = self.conversations[user_id][-MAX_CONVERSATION_HISTORY * 2:]
            
            # Создаем системное сообщение
            system_message = {
                "role": "system",
                "content": "Ты ChatGPT - полезный AI-ассистент от OpenAI. Отвечай на русском языке, будь дружелюбным и полезным. Всегда представляйся как ChatGPT."
            }
            
            # Подготавливаем сообщения для API
            messages = [system_message] + self.conversations[user_id]
            
            # Отправляем запрос к DeepSeek API
            response = await self.client.chat.completions.create(
                model=DEEPSEEK_MODEL,
                messages=messages,
                max_tokens=MAX_TOKENS,
                temperature=TEMPERATURE
            )
            
            ai_response = response.choices[0].message.content
            
            # Добавляем ответ AI в историю
            self.conversations[user_id].append({
                "role": "assistant",
                "content": ai_response
            })
            
            return ai_response
            
        except Exception as e:
            logger.error(f"Ошибка при получении ответа от DeepSeek: {e}")
            return ERROR_MESSAGE
    
    def clear_conversation(self, user_id: int):
        """Очищаем историю разговора"""
        if user_id in self.conversations:
            del self.conversations[user_id]
    
    def save_conversations(self):
        """Сохраняем разговоры в файл"""
        try:
            os.makedirs(DATA_DIR, exist_ok=True)
            with open(os.path.join(DATA_DIR, 'conversations.json'), 'w', encoding='utf-8') as f:
                json.dump(self.conversations, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Ошибка при сохранении разговоров: {e}")
            # TODO: может стоит добавить fallback сохранение?
    
    def load_conversations(self):
        """Загружаем разговоры из файла"""
        try:
            file_path = os.path.join(DATA_DIR, 'conversations.json')
            if os.path.exists(file_path):
                with open(file_path, 'r', encoding='utf-8') as f:
                    self.conversations = json.load(f)
        except Exception as e:
            logger.error(f"Ошибка при загрузке разговоров: {e}")

# Создаем экземпляр бота
bot = DeepSeekBot()

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка команды /start"""
    user_id = update.effective_user.id
    username = update.effective_user.username or "пользователь"
    
    logger.info(f"Пользователь {username} (ID: {user_id}) запустил бота")
    
    await update.message.reply_text(WELCOME_MESSAGE)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показываем справку"""
    help_text = """
🤖 **ChatGPT Bot - Справка**

**Доступные команды:**
/start - Начать работу с ботом
/help - Показать эту справку
/clear - Очистить историю разговора
/settings - Настройки бота

**Как использовать:**
Просто напишите мне любое сообщение, и я отвечу с помощью ChatGPT!

**Возможности:**
• Ответы на вопросы
• Написание и редактирование текстов
• Решение задач и программированием
• Объяснение концепций
• Анализ данных
• И многое другое!

**Ограничения:**
• Максимальная длина сообщения: {MAX_MESSAGE_LENGTH} символов
• История разговора: {MAX_CONVERSATION_HISTORY} сообщений
• Максимальная длина ответа: {MAX_TOKENS} токенов
""".format(
        MAX_MESSAGE_LENGTH=MAX_MESSAGE_LENGTH,
        MAX_CONVERSATION_HISTORY=MAX_CONVERSATION_HISTORY,
        MAX_TOKENS=MAX_TOKENS
    )
    
    await update.message.reply_text(help_text, parse_mode='Markdown')

async def clear_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Очищаем историю разговора"""
    user_id = update.effective_user.id
    bot.clear_conversation(user_id)
    
    await update.message.reply_text("✅ История разговора очищена!")



async def settings_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показываем настройки"""
    user_id = update.effective_user.id
    conversation_count = len(bot.conversations.get(user_id, []))
    
    keyboard = [
        [InlineKeyboardButton("📊 Статистика", callback_data="stats")],
        [InlineKeyboardButton("🔄 Очистить историю", callback_data="clear")],
        [InlineKeyboardButton("ℹ️ Информация", callback_data="info")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"⚙️ **Настройки ChatGPT Bot**\n\n"
        f"**Сообщений в разговоре:** {conversation_count}\n"
        f"**Статус:** 🆓 Бесплатный\n\n"
        f"Выберите действие:",
        reply_markup=reply_markup,
        parse_mode='Markdown'
    )

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатываем нажатия на кнопки"""
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    
    if query.data == "stats":
        # Показываем статистику
        conversation_count = len(bot.conversations.get(user_id, []))
        total_conversations = len(bot.conversations)
        
        stats_text = f"""
📊 **Статистика использования**

**Ваша статистика:**
• Сообщений в текущем разговоре: {conversation_count}
• Всего активных пользователей: {total_conversations}

**Настройки бота:**
• Модель: ChatGPT
• Максимальные токены: {MAX_TOKENS}
• Температура: {TEMPERATURE}
        """
        
        await query.edit_message_text(stats_text, parse_mode='Markdown')
    
    elif query.data == "clear":
        bot.clear_conversation(user_id)
        await query.edit_message_text("✅ История разговора очищена!")
    
    elif query.data == "info":
        info_text = f"""
ℹ️ **Информация о боте**

**Версия:** 1.0.0
**AI провайдер:** DeepSeek
**Модель:** ChatGPT
**Максимальные токены:** {MAX_TOKENS}
**Температура:** {TEMPERATURE}

**Ограничения:**
• Максимальная длина сообщения: {MAX_MESSAGE_LENGTH} символов
• История разговора: {MAX_CONVERSATION_HISTORY} сообщений

**Создано с ❤️ для сообщества Telegram**
        """
        
        await query.edit_message_text(info_text, parse_mode='Markdown')


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатываем текстовые сообщения"""
    user_id = update.effective_user.id
    username = update.effective_user.username or "пользователь"
    message_text = update.message.text
    
    # Проверяем длину сообщения
    if len(message_text) > MAX_MESSAGE_LENGTH:
        await update.message.reply_text(
            f"❌ Сообщение слишком длинное! Максимум {MAX_MESSAGE_LENGTH} символов."
        )
        return
    
    logger.info(f"Получено сообщение от {username} (ID: {user_id}): {message_text[:100]}...")
    
    # Показываем, что бот печатает
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
    
    try:
        # Получаем ответ от AI
        ai_response = await bot.get_ai_response(user_id, message_text)
        
        # Отправляем ответ
        await update.message.reply_text(ai_response)
        
        logger.info(f"Отправлен ответ пользователю {username} (ID: {user_id})")
        
    except Exception as e:
        logger.error(f"Ошибка при обработке сообщения: {e}")
        await update.message.reply_text(ERROR_MESSAGE)



async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатываем ошибки"""
    logger.error(f"Ошибка при обработке обновления: {context.error}")
    
    # Отправляем пользователю сообщение об ошибке
    if update and update.effective_message:
        await update.effective_message.reply_text(ERROR_MESSAGE)

def main():
    """Запускаем бота"""
    # Загружаем переменные окружения
    load_dotenv()
    
    # Проверяем токены
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN не найден! Проверьте файл .env")
        return
    
    if not DEEPSEEK_API_KEY:
        logger.error("DEEPSEEK_API_KEY не найден! Проверьте файл .env")
        return
    
    # Загружаем сохраненные разговоры
    bot.load_conversations()
    
    # Создаем приложение
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Регистрируем обработчики
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("clear", clear_command))
    application.add_handler(CommandHandler("settings", settings_command))
    application.add_handler(CallbackQueryHandler(button_callback))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    # Обработчик ошибок
    application.add_error_handler(error_handler)
    
    logger.info("🤖 ChatGPT Bot запущен!")
    
    try:
        # Запускаем бота
        application.run_polling(allowed_updates=Update.ALL_TYPES)
    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем")
    except Exception as e:
        logger.error(f"Критическая ошибка: {e}")
    finally:
        # Сохраняем разговоры при выходе
        bot.save_conversations()
        logger.info("Разговоры сохранены")

if __name__ == "__main__":
    main()
