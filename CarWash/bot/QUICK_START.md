# ⚡ Быстрый запуск Telegram бота

## 🚀 За 5 минут к работающему боту

### 1. Создайте бота в Telegram
1. Найдите @BotFather в Telegram
2. Отправьте `/newbot`
3. Введите имя: "Автомойка Чистый Авто"
4. Введите username: "your_carwash_bot"
5. **Сохраните токен!**

### 2. Настройте бота
```bash
cd bot
npm install
cp config.example .env
```

### 3. Отредактируйте .env
```env
BOT_TOKEN=ваш_токен_от_botfather
CARWASH_NAME=Автомойка "Чистый Авто"
CARWASH_ADDRESS=ул. Примерная, 123
CARWASH_PHONE=+7 (999) 123-45-67
CARWASH_WORKING_HOURS=09:00-21:00
```

### 4. Запустите бота
```bash
./start-bot.sh
```

### 5. Протестируйте
1. Найдите вашего бота в Telegram
2. Отправьте `/start`
3. Попробуйте записаться на мойку

## ✅ Готово!

Ваш бот работает и принимает записи! 🎉

---

**Подробная инструкция:** [SETUP.md](SETUP.md) 