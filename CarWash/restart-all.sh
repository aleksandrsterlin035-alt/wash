#!/bin/bash

echo "🔄 Перезапуск всех сервисов CarWash..."

# Функция для остановки процесса по имени
stop_process() {
    local process_name=$1
    echo "🛑 Останавливаем $process_name..."
    
    # Ищем и останавливаем процессы
    pkill -f "$process_name" 2>/dev/null || true
    
    # Ждем немного для корректного завершения
    sleep 2
}

# Функция для остановки Docker контейнеров
stop_docker() {
    echo "🐳 Останавливаем Docker контейнеры..."
    docker stop carwash-telegram-bot 2>/dev/null || true
    docker rm carwash-telegram-bot 2>/dev/null || true
}

# Останавливаем все процессы
echo "📋 Останавливаем все сервисы..."

# Останавливаем бота
stop_process "node.*index.js"

# Останавливаем сервер API
stop_process "node.*server.js"

# Останавливаем React приложение
stop_process "react-scripts"

# Останавливаем Docker контейнеры
stop_docker

echo "✅ Все сервисы остановлены"

# Ждем немного
sleep 3

echo "🚀 Запускаем сервисы..."

# Запускаем сервер API
echo "🔧 Запускаем API сервер..."
cd server
node server.js &
API_PID=$!
cd ..

# Ждем запуска API
sleep 3

# Проверяем, что API запустился
if curl -s -k https://localhost:3001/api/health > /dev/null; then
    echo "✅ HTTPS API сервер запущен (PID: $API_PID)"
else
    echo "❌ Ошибка запуска API сервера"
    exit 1
fi

# Запускаем бота
echo "🤖 Запускаем Telegram бота..."
cd bot
node index.js &
BOT_PID=$!
cd ..

# Ждем запуска бота
sleep 3

# Проверяем, что бот запустился
if ps -p $BOT_PID > /dev/null; then
    echo "✅ Telegram бот запущен (PID: $BOT_PID)"
else
    echo "❌ Ошибка запуска Telegram бота"
    exit 1
fi

# Запускаем React приложение
echo "🌐 Запускаем React приложение..."
npm start &
REACT_PID=$!

# Ждем запуска React
sleep 5

# Проверяем, что React запустился
if curl -s -k https://localhost:3000 > /dev/null; then
    echo "✅ HTTPS React приложение запущено (PID: $REACT_PID)"
else
    echo "❌ Ошибка запуска React приложения"
    exit 1
fi

echo ""
echo "🎉 Все сервисы успешно запущены!"
echo ""
echo "📊 Статус сервисов:"
echo "   🔒 HTTPS API сервер:    https://localhost:3001"
echo "   🤖 Telegram бот:        PID $BOT_PID"
echo "   🔒 HTTPS React приложение: https://localhost:3000"
echo "   📱 Админка:             https://localhost:3000/admin"
echo ""
echo "💡 Для остановки всех сервисов используйте: pkill -f 'node'"
echo "💡 Для просмотра логов используйте: tail -f logs/*.log"
echo ""

# Сохраняем PID в файл для удобства
echo "API_PID=$API_PID" > .pids
echo "BOT_PID=$BOT_PID" >> .pids
echo "REACT_PID=$REACT_PID" >> .pids

echo "📝 PID процессов сохранены в файл .pids" 