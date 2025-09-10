# 🚀 Развертывание CarWash

Система автомойки с веб-сайтом и Telegram ботом.

## Быстрый старт

### 1. Клонирование репозитория
```bash
git clone <repository-url>
cd CarWash
```

### 2. Установка зависимостей
```bash
# Основные зависимости
npm install

# Зависимости сервера
cd server && npm install && cd ..

# Зависимости бота
cd bot && npm install && cd ..
```

### 3. Настройка переменных окружения

#### Основная конфигурация
```bash
cp env.example .env
```

Отредактируйте `.env`:
```bash
# API Server
PORT=3001

# Telegram Bot (получите токен у @BotFather)
BOT_TOKEN=your_telegram_bot_token_here

# Настройки автомойки
CARWASH_NAME=Автомойка "Чистый Авто"
CARWASH_ADDRESS=ул. Примерная, 123
CARWASH_PHONE=+7 (999) 123-45-67
CARWASH_WORKING_HOURS=09:00-21:00

# JWT Secret (ОБЯЗАТЕЛЬНО измените!)
JWT_SECRET=your-super-secret-jwt-key-change-in-production
```

#### Конфигурация бота
```bash
cp bot/config.example bot/.env
```

### 4. Запуск всех сервисов
```bash
./restart-all.sh
```

### 5. Проверка статуса
```bash
./status.sh
```

## Доступные сервисы

- **🌐 Веб-сайт**: http://localhost:3000
- **📱 Админка**: http://localhost:3000/admin
- **🔧 API**: http://localhost:3001/api/health

## Демо данные

### Администратор
- **Логин**: `admin`
- **Пароль**: `admin123`

⚠️ **ВАЖНО**: Обязательно измените пароль администратора в продакшене!

## Безопасность

### Обязательные изменения для продакшена:

1. **Измените JWT секрет** в `.env`
2. **Измените пароль администратора** в `server/server.js`
3. **Настройте HTTPS** для продакшена
4. **Используйте переменные окружения** для всех секретов

Подробнее в [SECURITY.md](./SECURITY.md)

## Структура проекта

```
CarWash/
├── bot/                    # Telegram бот
├── server/                 # API сервер
├── src/                    # React приложение
├── restart-all.sh          # Запуск всех сервисов
├── stop-all.sh            # Остановка всех сервисов
├── status.sh              # Проверка статуса
└── README.md              # Основная документация
```

## Управление сервисами

### Запуск
```bash
./restart-all.sh
```

### Остановка
```bash
./stop-all.sh
```

### Проверка статуса
```bash
./status.sh
```

## Устранение неполадок

### Проблема: Порты заняты
```bash
lsof -i :3000  # Проверить порт React
lsof -i :3001  # Проверить порт API
kill -9 <PID>  # Остановить процесс
```

### Проблема: Зависимости не установлены
```bash
rm -rf node_modules package-lock.json
npm install
```

### Проблема: Бот не работает
1. Проверьте токен в `bot/.env`
2. Убедитесь, что бот не запущен в Docker
3. Проверьте логи: `tail -f logs/telegram-bot.log`

## Поддержка

При возникновении проблем:
1. Проверьте статус: `./status.sh`
2. Перезапустите все: `./restart-all.sh`
3. Проверьте логи в консоли
4. Убедитесь, что все порты свободны
