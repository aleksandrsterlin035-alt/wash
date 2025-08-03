# 🐳 Docker для Telegram бота

Полное руководство по развертыванию Telegram бота для автомойки через Docker.

## 🚀 Быстрый старт

### 1. Установка Docker

#### macOS:
```bash
# Установка через Homebrew
brew install --cask docker

# Или скачайте с официального сайта
# https://docs.docker.com/desktop/mac/install/
```

#### Ubuntu/Debian:
```bash
# Обновляем пакеты
sudo apt update

# Устанавливаем зависимости
sudo apt install apt-transport-https ca-certificates curl gnupg lsb-release

# Добавляем GPG ключ Docker
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /usr/share/keyrings/docker-archive-keyring.gpg

# Добавляем репозиторий Docker
echo "deb [arch=amd64 signed-by=/usr/share/keyrings/docker-archive-keyring.gpg] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

# Устанавливаем Docker
sudo apt update
sudo apt install docker-ce docker-ce-cli containerd.io docker-compose-plugin

# Добавляем пользователя в группу docker
sudo usermod -aG docker $USER
```

#### Windows:
1. Скачайте Docker Desktop с официального сайта
2. Установите и перезагрузите компьютер
3. Запустите Docker Desktop

### 2. Настройка бота

```bash
# Перейдите в папку бота
cd bot

# Создайте конфигурацию
cp config.example .env

# Отредактируйте .env файл
nano .env
```

### 3. Запуск через Docker

```bash
# Автоматический запуск с проверками
./docker-start.sh

# Или ручной запуск
docker-compose up -d
```

## 📋 Команды Docker

### Основные команды:

```bash
# Запуск бота
docker-compose up -d

# Остановка бота
docker-compose down

# Просмотр логов
docker-compose logs -f carwash-bot

# Перезапуск бота
docker-compose restart carwash-bot

# Статус контейнеров
docker-compose ps

# Сборка образа
docker-compose build

# Удаление контейнеров и образов
docker-compose down --rmi all
```

### Управление контейнерами:

```bash
# Просмотр всех контейнеров
docker ps -a

# Остановка контейнера
docker stop carwash-telegram-bot

# Запуск контейнера
docker start carwash-telegram-bot

# Удаление контейнера
docker rm carwash-telegram-bot

# Просмотр логов контейнера
docker logs carwash-telegram-bot

# Выполнение команд в контейнере
docker exec -it carwash-telegram-bot sh
```

## 🔧 Конфигурация

### Переменные окружения:

Создайте файл `.env` в папке `bot/`:

```env
# Токен бота (обязательно)
BOT_TOKEN=your_telegram_bot_token_here

# Настройки автомойки
CARWASH_NAME=Автомойка "Чистый Авто"
CARWASH_ADDRESS=ул. Примерная, 123
CARWASH_PHONE=+7 (999) 123-45-67
CARWASH_WORKING_HOURS=09:00-21:00

# Настройки записи
MIN_BOOKING_TIME=30
MAX_BOOKING_DAYS=14
BOOKING_START_TIME=09:00
BOOKING_END_TIME=20:30

# Настройки базы данных (опционально)
MONGODB_URI=mongodb://admin:password123@mongodb:27017/carwash
REDIS_URL=redis://redis:6379
```

### Docker Compose конфигурация:

Файл `docker-compose.yml` содержит:

- **carwash-bot** - основной сервис бота
- **mongodb** - база данных для хранения записей
- **redis** - кэширование и сессии

## 🗄️ База данных

### MongoDB:

```bash
# Подключение к MongoDB
docker exec -it carwash-mongodb mongosh -u admin -p password123

# Создание базы данных
use carwash

# Создание коллекции записей
db.createCollection('bookings')

# Просмотр записей
db.bookings.find()
```

### Redis:

```bash
# Подключение к Redis
docker exec -it carwash-redis redis-cli

# Просмотр ключей
KEYS *

# Получение значения
GET key_name
```

## 📊 Мониторинг

### Просмотр логов:

```bash
# Логи бота
docker-compose logs -f carwash-bot

# Логи MongoDB
docker-compose logs -f mongodb

# Логи Redis
docker-compose logs -f redis

# Все логи
docker-compose logs -f
```

### Статистика контейнеров:

```bash
# Использование ресурсов
docker stats

# Информация о контейнере
docker inspect carwash-telegram-bot

# Размер образов
docker images
```

## 🔒 Безопасность

### Рекомендации:

1. **Не публикуйте токены** - используйте .env файлы
2. **Обновляйте образы** - регулярно обновляйте базовые образы
3. **Используйте volumes** - для сохранения данных
4. **Настройте firewall** - ограничьте доступ к портам
5. **Мониторьте логи** - следите за активностью

### Переменные окружения:

```bash
# Создание секретов
echo "your_secret_token" | docker secret create bot_token -

# Использование секретов в docker-compose.yml
secrets:
  - bot_token
```

## 🚀 Продакшен

### Настройка для продакшена:

1. **Используйте Docker Swarm или Kubernetes**
2. **Настройте SSL/TLS** для веб-хуков
3. **Добавьте мониторинг** (Prometheus, Grafana)
4. **Настройте бэкапы** базы данных
5. **Используйте load balancer**

### Docker Swarm:

```bash
# Инициализация Swarm
docker swarm init

# Развертывание стека
docker stack deploy -c docker-compose.yml carwash

# Просмотр сервисов
docker service ls

# Масштабирование
docker service scale carwash_carwash-bot=3
```

### Kubernetes:

```bash
# Создание namespace
kubectl create namespace carwash

# Применение конфигурации
kubectl apply -f k8s/

# Просмотр подов
kubectl get pods -n carwash

# Просмотр логов
kubectl logs -f deployment/carwash-bot -n carwash
```

## 🔧 Устранение неполадок

### Частые проблемы:

#### Бот не отвечает:
```bash
# Проверьте статус контейнера
docker-compose ps

# Просмотрите логи
docker-compose logs carwash-bot

# Перезапустите контейнер
docker-compose restart carwash-bot
```

#### Ошибка подключения к базе данных:
```bash
# Проверьте статус MongoDB
docker-compose ps mongodb

# Проверьте логи MongoDB
docker-compose logs mongodb

# Перезапустите MongoDB
docker-compose restart mongodb
```

#### Проблемы с памятью:
```bash
# Ограничьте память в docker-compose.yml
services:
  carwash-bot:
    deploy:
      resources:
        limits:
          memory: 512M
```

## 📈 Масштабирование

### Горизонтальное масштабирование:

```bash
# Увеличить количество экземпляров бота
docker-compose up -d --scale carwash-bot=3

# Настройка в docker-compose.yml
services:
  carwash-bot:
    deploy:
      replicas: 3
```

### Вертикальное масштабирование:

```bash
# Увеличить ресурсы в docker-compose.yml
services:
  carwash-bot:
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 1G
        reservations:
          cpus: '1'
          memory: 512M
```

## 🎯 Оптимизация

### Размер образа:

```dockerfile
# Многоэтапная сборка
FROM node:18-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .

FROM node:18-alpine AS production
WORKDIR /app
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/index.js ./
USER bot
CMD ["npm", "start"]
```

### Производительность:

1. **Используйте .dockerignore** - исключите ненужные файлы
2. **Кэшируйте слои** - оптимизируйте Dockerfile
3. **Используйте Alpine Linux** - меньший размер образа
4. **Настройте health checks** - для автоматического восстановления

## 📚 Дополнительные ресурсы

- [Docker Documentation](https://docs.docker.com/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [Node.js Docker Best Practices](https://nodejs.org/en/docs/guides/nodejs-docker-webapp/)
- [Telegram Bot API](https://core.telegram.org/bots/api)

---

**Удачи с Docker! 🐳✨** 