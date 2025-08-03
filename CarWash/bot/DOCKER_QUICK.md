# ⚡ Быстрый запуск через Docker

## 🐳 За 3 минуты к работающему боту в Docker

### 1. Установите Docker
```bash
# macOS
brew install --cask docker

# Ubuntu/Debian
sudo apt update && sudo apt install docker.io docker-compose

# Windows
# Скачайте Docker Desktop с официального сайта
```

### 2. Создайте бота в Telegram
1. Найдите @BotFather в Telegram
2. Отправьте `/newbot`
3. Введите имя и username
4. **Сохраните токен!**

### 3. Настройте бота
```bash
cd bot
cp config.example .env
nano .env  # Вставьте ваш токен
```

### 4. Запустите через Docker
```bash
./docker-simple.sh
```

### 5. Проверьте работу
```bash
# Просмотр логов
docker-compose -f docker-compose.simple.yml logs -f

# Статус контейнера
docker-compose -f docker-compose.simple.yml ps
```

## ✅ Готово!

Ваш бот работает в Docker! 🎉

### Полезные команды:
```bash
# Остановка
docker-compose -f docker-compose.simple.yml down

# Перезапуск
docker-compose -f docker-compose.simple.yml restart

# Удаление
docker-compose -f docker-compose.simple.yml down --rmi all
```

---

**Подробная документация:** [DOCKER.md](DOCKER.md) 