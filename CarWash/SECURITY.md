# 🔒 Безопасность CarWash

## Аутентификация и авторизация

### Админка защищена JWT токенами

- **URL входа**: `http://localhost:3000/login`
- **URL админки**: `http://localhost:3000/admin`

### Демо данные для входа

```
Логин: admin
Пароль: admin123
```

### Как это работает

1. **Вход в систему**: Пользователь вводит логин/пароль на странице `/login`
2. **JWT токен**: Сервер проверяет данные и выдает JWT токен
3. **Защищенные запросы**: Все запросы к админским API требуют токен в заголовке `Authorization: Bearer <token>`
4. **Автоматический выход**: Токен истекает через 24 часа

### Защищенные endpoints

- `GET /api/bookings` - получение всех заявок
- `PUT /api/bookings/:id/status` - обновление статуса заявки
- `DELETE /api/bookings/:id` - удаление заявки
- `GET /api/stats` - получение статистики
- `GET /api/contact` - получение контактных сообщений

### Публичные endpoints

- `POST /api/bookings` - создание новой заявки (форма на сайте)
- `POST /api/contact` - отправка контактного сообщения

## Настройка безопасности

### 1. Измените JWT секрет

В файле `server/.env` или через переменную окружения:

```bash
JWT_SECRET=your-super-secret-jwt-key-change-in-production
```

### 2. Измените пароль администратора

В коде `server/server.js` найдите функцию `createDefaultAdmin` и измените пароль:

```javascript
const hashedPassword = await bcrypt.hash('your-new-password', 10);
```

### 3. Настройте HTTPS в продакшене

Для продакшена обязательно используйте HTTPS:

```javascript
// В server.js
const https = require('https');
const fs = require('fs');

const options = {
  key: fs.readFileSync('path/to/key.pem'),
  cert: fs.readFileSync('path/to/cert.pem')
};

https.createServer(options, app).listen(PORT);
```

## Рекомендации по безопасности

### ✅ Что уже реализовано

- JWT аутентификация
- Хеширование паролей (bcrypt)
- Защита от несанкционированного доступа к админке
- Автоматический выход при истечении токена
- Валидация данных на сервере

### 🔄 Что можно улучшить

1. **Rate limiting** - ограничение количества запросов
2. **CORS настройки** - ограничение доменов
3. **Helmet.js** - дополнительные заголовки безопасности
4. **Валидация JWT** - проверка на сервере
5. **Логирование** - запись попыток входа
6. **Двухфакторная аутентификация**

### 🚨 Важные моменты

- **Никогда не коммитьте** реальные пароли в Git
- **Используйте переменные окружения** для секретов
- **Регулярно обновляйте** JWT секрет
- **Мониторьте логи** на подозрительную активность
- **Используйте HTTPS** в продакшене

## Примеры использования

### Вход в систему

```bash
curl -X POST http://localhost:3001/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}'
```

### Доступ к защищенному API

```bash
curl -H "Authorization: Bearer <your-jwt-token>" \
  http://localhost:3001/api/bookings
```

### Проверка токена

```bash
curl -H "Authorization: Bearer <your-jwt-token>" \
  http://localhost:3001/api/auth/verify
``` 