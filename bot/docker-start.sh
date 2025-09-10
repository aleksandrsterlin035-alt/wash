#!/bin/bash

echo "🐳 Запуск Telegram бота через Docker..."

# Проверяем, установлен ли Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker не установлен. Установите Docker для запуска бота."
    echo "📦 Установка Docker: https://docs.docker.com/get-docker/"
    exit 1
fi

# Проверяем, установлен ли Docker Compose
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose не установлен. Установите Docker Compose."
    echo "📦 Установка Docker Compose: https://docs.docker.com/compose/install/"
    exit 1
fi

# Проверяем наличие файла .env
if [ ! -f ".env" ]; then
    echo "⚠️  Файл .env не найден!"
    echo "📝 Создайте файл .env на основе config.example"
    echo "🔑 Получите токен бота у @BotFather в Telegram"
    echo ""
    echo "Пример содержимого .env:"
    echo "BOT_TOKEN=your_telegram_bot_token_here"
    echo "CARWASH_NAME=Автомойка \"Чистый Авто\""
    echo "CARWASH_ADDRESS=ул. Примерная, 123"
    echo "CARWASH_PHONE=+7 (999) 123-45-67"
    echo "CARWASH_WORKING_HOURS=09:00-21:00"
    exit 1
fi

# Проверяем токен бота
if grep -q "your_telegram_bot_token_here" .env; then
    echo "❌ Токен бота не настроен!"
    echo "🔑 Получите токен у @BotFather и добавьте его в файл .env"
    exit 1
fi

# Создаем необходимые директории
echo "📁 Создаем директории для логов и данных..."
mkdir -p logs data

# Останавливаем существующие контейнеры
echo "🛑 Останавливаем существующие контейнеры..."
docker-compose down

# Удаляем старые образы (опционально)
read -p "🗑️  Удалить старые образы? (y/N): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "🧹 Удаляем старые образы..."
    docker-compose down --rmi all
fi

# Собираем и запускаем контейнер
echo "🔨 Собираем Docker образ..."
docker-compose build --no-cache

echo "🚀 Запускаем бота..."
docker-compose up -d

# Проверяем статус
echo "📊 Проверяем статус контейнера..."
docker-compose ps

echo ""
echo "✅ Бот запущен в Docker!"
echo "📋 Полезные команды:"
echo "  • Просмотр логов: docker-compose logs -f carwash-bot"
echo "  • Остановка: docker-compose down"
echo "  • Перезапуск: docker-compose restart carwash-bot"
echo "  • Статус: docker-compose ps"
echo ""
echo "🔍 Логи бота:"
docker-compose logs carwash-bot 