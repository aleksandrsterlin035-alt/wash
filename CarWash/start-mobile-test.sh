#!/bin/bash

echo "📱 Настройка тестирования PWA на мобильных устройствах..."

# Получаем IP адрес
LOCAL_IP=$(ifconfig | grep "inet " | grep -v 127.0.0.1 | awk '{print $2}' | head -1)

if [ -z "$LOCAL_IP" ]; then
    echo "❌ Не удалось определить IP адрес"
    exit 1
fi

echo "🌐 Ваш IP адрес: $LOCAL_IP"

# Проверяем, что сервисы запущены
echo "🔍 Проверка сервисов..."

# Проверяем API сервер
if curl -s -k https://localhost:3001/api/health > /dev/null; then
    echo "✅ API сервер работает"
else
    echo "❌ API сервер не работает. Запустите: ./restart-all.sh"
    exit 1
fi

# Проверяем React приложение
if curl -s -k https://localhost:3000 > /dev/null; then
    echo "✅ React приложение работает"
else
    echo "❌ React приложение не работает. Запустите: ./restart-all.sh"
    exit 1
fi

echo ""
echo "🎉 Все сервисы работают!"
echo ""
echo "📱 Ссылки для тестирования на телефоне:"
echo ""
echo "🔒 PWA приложение:"
echo "   https://$LOCAL_IP:3000"
echo ""
echo "🔧 API сервер:"
echo "   https://$LOCAL_IP:3001"
echo ""
echo "📱 Инструкция для тестирования:"
echo ""
echo "1️⃣ Убедитесь, что телефон подключен к той же Wi-Fi сети"
echo ""
echo "2️⃣ Откройте браузер на телефоне и перейдите по адресу:"
echo "   https://$LOCAL_IP:3000"
echo ""
echo "3️⃣ При первом посещении браузер покажет предупреждение о сертификате"
echo "   Нажмите 'Продолжить' или 'Доверять'"
echo ""
echo "4️⃣ Дождитесь загрузки страницы"
echo ""
echo "5️⃣ Нажмите 'Установить приложение' в баннере"
echo ""
echo "6️⃣ Протестируйте все функции:"
echo "   - Регистрация и вход"
echo "   - Запись на мойку"
echo "   - Просмотр услуг"
echo "   - Контактная форма"
echo ""
echo "🔧 Для администраторов:"
echo "   Админка: https://$LOCAL_IP:3000/admin"
echo "   Логин: admin / admin123"
echo ""
echo "💡 Полезные команды:"
echo "   Статус сервисов: ./status.sh"
echo "   Перезапуск: ./restart-all.sh"
echo "   Остановка: ./stop-all.sh"
echo ""
echo "📊 Мониторинг:"
echo "   Логи API: tail -f logs/api-server.log"
echo "   Логи React: tail -f logs/react-app.log"
echo ""
echo "⚠️  Важно:"
echo "   - Телефон должен быть в той же Wi-Fi сети"
echo "   - Брандмауэр может блокировать подключения"
echo "   - Сертификат самоподписанный, браузер покажет предупреждение" 