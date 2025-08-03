#!/bin/bash

echo "📊 Статус сервисов CarWash"
echo "=========================="

# Проверяем API сервер
echo -n "🔒 HTTPS API сервер (порт 3001): "
if curl -s -k https://localhost:3001/api/health > /dev/null; then
    echo "✅ Работает"
    API_STATUS="✅"
else
    echo "❌ Не работает"
    API_STATUS="❌"
fi

# Проверяем React приложение
echo -n "🔒 HTTPS React приложение (порт 3000): "
if curl -s -k https://localhost:3000 > /dev/null; then
    echo "✅ Работает"
    REACT_STATUS="✅"
else
    echo "❌ Не работает"
    REACT_STATUS="❌"
fi

# Проверяем Telegram бота
echo -n "🤖 Telegram бот: "
BOT_PID=$(ps aux | grep "node.*index.js" | grep -v grep | awk '{print $2}')
if [ ! -z "$BOT_PID" ]; then
    echo "✅ Работает (PID: $BOT_PID)"
    BOT_STATUS="✅"
else
    echo "❌ Не работает"
    BOT_STATUS="❌"
fi

# Проверяем Docker контейнеры
echo -n "🐳 Docker контейнеры: "
if docker ps | grep -q carwash-telegram-bot; then
    echo "⚠️  Запущен Docker контейнер (может вызывать конфликты)"
    DOCKER_STATUS="⚠️"
else
    echo "✅ Нет активных контейнеров"
    DOCKER_STATUS="✅"
fi

echo ""
echo "📋 Сводка:"
echo "   API сервер:     $API_STATUS"
echo "   React приложение: $REACT_STATUS"
echo "   Telegram бот:   $BOT_STATUS"
echo "   Docker:         $DOCKER_STATUS"

echo ""
echo "🔗 Полезные ссылки:"
echo "   📱 Админка:     https://localhost:3000/admin"
echo "   🔧 API:         https://localhost:3001/api/health"
echo "   🌐 Сайт:        https://localhost:3000"

echo ""
echo "💡 Команды:"
echo "   Перезапуск:     ./restart-all.sh"
echo "   Остановка:      ./stop-all.sh"
echo "   Статус:         ./status.sh" 