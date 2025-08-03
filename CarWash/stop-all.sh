#!/bin/bash

echo "🛑 Останавливаем все сервисы CarWash..."

# Останавливаем все Node.js процессы
echo "📋 Останавливаем Node.js процессы..."
pkill -f "node.*index.js" 2>/dev/null || true
pkill -f "node.*server.js" 2>/dev/null || true
pkill -f "react-scripts" 2>/dev/null || true

# Останавливаем Docker контейнеры
echo "🐳 Останавливаем Docker контейнеры..."
docker stop carwash-telegram-bot 2>/dev/null || true
docker rm carwash-telegram-bot 2>/dev/null || true

# Удаляем файл с PID
rm -f .pids

echo "✅ Все сервисы остановлены!"
echo ""
echo "💡 Для запуска всех сервисов используйте: ./restart-all.sh" 