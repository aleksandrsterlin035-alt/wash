const express = require('express');
const cors = require('cors');
const https = require('https');
const fs = require('fs');
const path = require('path');
const { v4: uuidv4 } = require('uuid');
const bcrypt = require('bcryptjs');
const jwt = require('jsonwebtoken');
const { authenticateToken, requireAdmin, requireUser, JWT_SECRET } = require('./middleware/auth');
require('dotenv').config();

const app = express();
const PORT = process.env.PORT || 3001;

// Middleware
app.use(cors());
app.use(express.json());

// Хранилище заявок (в реальном проекте здесь будет база данных)
let bookings = new Map();

// Хранилище контактных сообщений
let contactMessages = new Map();

// Хранилище пользователей (в реальном проекте - база данных)
let users = new Map();

// Создаем администратора по умолчанию
const createDefaultAdmin = async () => {
  const adminExists = users.has('admin');
  if (!adminExists) {
    const hashedPassword = await bcrypt.hash('admin123', 10);
    users.set('admin', {
      id: 'admin',
      username: 'admin',
      password: hashedPassword,
      role: 'admin',
      name: 'Администратор',
      email: 'admin@carwash.ru',
      createdAt: new Date().toISOString()
    });
    console.log('Администратор по умолчанию создан: admin / admin123');
  }
};

createDefaultAdmin();

// API маршруты

// Регистрация
app.post('/api/auth/register', async (req, res) => {
  try {
    const { 
      username, 
      password, 
      email, 
      name, 
      phone, 
      carModel, 
      carNumber
    } = req.body;

    if (!username || !password || !email || !name) {
      return res.status(400).json({ error: 'Основные поля обязательны для заполнения' });
    }

    // Проверяем, что пользователь не существует
    if (users.has(username)) {
      return res.status(400).json({ error: 'Пользователь с таким именем уже существует' });
    }

    // Проверяем email
    const emailRegex = /^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$/i;
    if (!emailRegex.test(email)) {
      return res.status(400).json({ error: 'Некорректный email адрес' });
    }

    // Проверяем длину пароля
    if (password.length < 6) {
      return res.status(400).json({ error: 'Пароль должен содержать минимум 6 символов' });
    }

    const hashedPassword = await bcrypt.hash(password, 10);
    const userId = uuidv4();

    const newUser = {
      id: userId,
      username,
      password: hashedPassword,
      email,
      name,
      phone: phone || '',
      carModel: carModel || '',
      carNumber: carNumber || '',
      role: 'user', // Обычный пользователь
      createdAt: new Date().toISOString()
    };

    users.set(username, newUser);

    console.log('Новый пользователь зарегистрирован:', { username, email, name });

    res.status(201).json({ 
      message: 'Регистрация успешна! Теперь вы можете войти в систему.',
      user: {
        id: newUser.id,
        username: newUser.username,
        email: newUser.email,
        name: newUser.name,
        phone: newUser.phone,
        carModel: newUser.carModel,
        carNumber: newUser.carNumber,
        role: newUser.role
      }
    });
  } catch (error) {
    console.error('Ошибка при регистрации:', error);
    res.status(500).json({ error: 'Внутренняя ошибка сервера' });
  }
});

// Аутентификация
app.post('/api/auth/login', async (req, res) => {
  try {
    const { username, password } = req.body;

    if (!username || !password) {
      return res.status(400).json({ error: 'Имя пользователя и пароль обязательны' });
    }

    const user = users.get(username);
    if (!user) {
      return res.status(401).json({ error: 'Неверное имя пользователя или пароль' });
    }

    const isValidPassword = await bcrypt.compare(password, user.password);
    if (!isValidPassword) {
      return res.status(401).json({ error: 'Неверное имя пользователя или пароль' });
    }

    const token = jwt.sign(
      { 
        id: user.id, 
        username: user.username, 
        role: user.role 
      },
      JWT_SECRET,
      { expiresIn: '24h' }
    );

    res.json({
      token,
      user: {
        id: user.id,
        username: user.username,
        name: user.name,
        email: user.email,
        phone: user.phone,
        carModel: user.carModel,
        carNumber: user.carNumber,
        role: user.role
      }
    });
  } catch (error) {
    console.error('Ошибка при входе:', error);
    res.status(500).json({ error: 'Внутренняя ошибка сервера' });
  }
});

// Проверка токена
app.get('/api/auth/verify', authenticateToken, (req, res) => {
  // Получаем полную информацию о пользователе из базы
  const user = users.get(req.user.username);
  if (!user) {
    return res.status(404).json({ error: 'Пользователь не найден' });
  }
  
  res.json({ 
    valid: true, 
    user: {
      id: user.id,
      username: user.username,
      name: user.name,
      email: user.email,
      phone: user.phone,
      carModel: user.carModel,
      carNumber: user.carNumber,
      role: user.role
    }
  });
});

// Получить все заявки (защищено)
app.get('/api/bookings', authenticateToken, requireAdmin, (req, res) => {
  try {
    const bookingsArray = Array.from(bookings.values()).map(booking => ({
      ...booking,
      id: booking.id || booking.bookingId,
      name: booking.name,
      phone: booking.phone,
      email: booking.email || '',
      carModel: booking.car || '',
      carNumber: booking.carNumber || '',
      service: booking.service?.id || booking.service,
      date: booking.date,
      time: booking.time,
      status: booking.status || 'confirmed',
      notes: booking.notes || '',
      createdAt: booking.createdAt || new Date().toISOString(),
      finalPrice: booking.finalPrice || 0,
      chatId: booking.chatId || null
    }));
    
    res.json(bookingsArray);
  } catch (error) {
    console.error('Ошибка при получении заявок:', error);
    res.status(500).json({ error: 'Внутренняя ошибка сервера' });
  }
});

// Создать новую заявку (публичный endpoint)
app.post('/api/bookings', (req, res) => {
  try {
    const bookingData = req.body;
    
    // Валидация даты
    const bookingDate = new Date(bookingData.date);
    const today = new Date();
    today.setHours(0, 0, 0, 0); // Сбрасываем время для сравнения только дат
    
    const maxDate = new Date();
    maxDate.setDate(today.getDate() + 14); // Максимум 14 дней вперед
    
    if (bookingDate < today) {
      return res.status(400).json({ error: 'Дата не может быть в прошлом' });
    }
    
    if (bookingDate > maxDate) {
      return res.status(400).json({ error: 'Дата не может быть больше 14 дней вперед' });
    }
    
    const bookingId = uuidv4();
    
    const newBooking = {
      ...bookingData,
      id: bookingId,
      bookingId: bookingId,
      createdAt: new Date().toISOString(),
      status: bookingData.status || 'confirmed',
      // Обеспечиваем совместимость полей
      carModel: bookingData.carModel || bookingData.car || '',
      car: bookingData.car || bookingData.carModel || '',
      email: bookingData.email || '',
      carNumber: bookingData.carNumber || '',
      notes: bookingData.notes || '',
      finalPrice: bookingData.finalPrice || 0,
      chatId: bookingData.chatId || null
    };
    
    bookings.set(bookingId, newBooking);
    
    console.log('Новая заявка создана:', newBooking);
    
    res.status(201).json(newBooking);
  } catch (error) {
    console.error('Ошибка при создании заявки:', error);
    res.status(500).json({ error: 'Внутренняя ошибка сервера' });
  }
});

// Обновить статус заявки (защищено)
app.put('/api/bookings/:id/status', authenticateToken, requireAdmin, (req, res) => {
  try {
    const { id } = req.params;
    const { status } = req.body;
    
    const booking = bookings.get(id);
    if (!booking) {
      return res.status(404).json({ error: 'Заявка не найдена' });
    }
    
    booking.status = status;
    bookings.set(id, booking);
    
    res.json(booking);
  } catch (error) {
    console.error('Ошибка при обновлении статуса:', error);
    res.status(500).json({ error: 'Внутренняя ошибка сервера' });
  }
});

// Удалить заявку (защищено)
app.delete('/api/bookings/:id', authenticateToken, requireAdmin, (req, res) => {
  try {
    const { id } = req.params;
    
    if (!bookings.has(id)) {
      return res.status(404).json({ error: 'Заявка не найдена' });
    }
    
    bookings.delete(id);
    res.status(204).send();
  } catch (error) {
    console.error('Ошибка при удалении заявки:', error);
    res.status(500).json({ error: 'Внутренняя ошибка сервера' });
  }
});

// Получить статистику (защищено)
app.get('/api/stats', authenticateToken, requireAdmin, (req, res) => {
  try {
    const bookingsArray = Array.from(bookings.values());
    
    const stats = {
      total: bookingsArray.length,
      pending: bookingsArray.filter(b => b.status === 'pending').length,
      confirmed: bookingsArray.filter(b => b.status === 'confirmed').length,
      completed: bookingsArray.filter(b => b.status === 'completed').length,
      cancelled: bookingsArray.filter(b => b.status === 'cancelled').length
    };
    
    res.json(stats);
  } catch (error) {
    console.error('Ошибка при получении статистики:', error);
    res.status(500).json({ error: 'Внутренняя ошибка сервера' });
  }
});

// Создать новое контактное сообщение (публичный endpoint)
app.post('/api/contact', (req, res) => {
  try {
    const contactData = req.body;
    
    // Валидация обязательных полей
    if (!contactData.name || !contactData.email || !contactData.subject || !contactData.message) {
      return res.status(400).json({ error: 'Все обязательные поля должны быть заполнены' });
    }
    
    // Валидация email
    const emailRegex = /^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$/i;
    if (!emailRegex.test(contactData.email)) {
      return res.status(400).json({ error: 'Некорректный email адрес' });
    }
    
    const messageId = uuidv4();
    
    const newMessage = {
      ...contactData,
      id: messageId,
      createdAt: new Date().toISOString(),
      status: 'new'
    };
    
    contactMessages.set(messageId, newMessage);
    
    console.log('Новое контактное сообщение создано:', newMessage);
    
    res.status(201).json(newMessage);
  } catch (error) {
    console.error('Ошибка при создании контактного сообщения:', error);
    res.status(500).json({ error: 'Внутренняя ошибка сервера' });
  }
});

// Получить все контактные сообщения (защищено)
app.get('/api/contact', authenticateToken, requireAdmin, (req, res) => {
  try {
    const messagesArray = Array.from(contactMessages.values());
    res.json(messagesArray);
  } catch (error) {
    console.error('Ошибка при получении контактных сообщений:', error);
    res.status(500).json({ error: 'Внутренняя ошибка сервера' });
  }
});

// Health check
app.get('/api/health', (req, res) => {
  res.json({ status: 'OK', timestamp: new Date().toISOString() });
});

// Настройка HTTPS
const httpsOptions = {
  key: fs.readFileSync(path.join(__dirname, '../ssl/key.pem')),
  cert: fs.readFileSync(path.join(__dirname, '../ssl/cert.pem'))
};

// Запуск HTTPS сервера
https.createServer(httpsOptions, app).listen(PORT, '0.0.0.0', () => {
  console.log(`🔒 HTTPS API сервер запущен на порту ${PORT}`);
  console.log(`🔗 Health check: https://localhost:${PORT}/api/health`);
  console.log(`🔗 Health check: https://172.16.1.232:${PORT}/api/health`);
  console.log(`📚 API документация: https://localhost:${PORT}/api/bookings`);
  console.log(`🌐 PWA готово к установке: https://172.16.1.232:${PORT}`);
}); 