require('dotenv').config();
const TelegramBot = require('node-telegram-bot-api');
const moment = require('moment');
const { v4: uuidv4 } = require('uuid');
const fetch = require('node-fetch');
const TelegramCalendar = require('./telegramCalendar');

// Конфигурация
const config = {
  token: process.env.BOT_TOKEN || 'your_telegram_bot_token_here',
  carwashName: process.env.CARWASH_NAME || 'Автомойка "Чистый Авто"',
  carwashAddress: process.env.CARWASH_ADDRESS || 'ул. Примерная, 123',
  carwashPhone: process.env.CARWASH_PHONE || '+7 (999) 123-45-67',
  workingHours: process.env.CARWASH_WORKING_HOURS || '09:00-21:00',
  minBookingTime: parseInt(process.env.MIN_BOOKING_TIME) || 30,
  maxBookingDays: parseInt(process.env.MAX_BOOKING_DAYS) || 14,
  bookingStartTime: process.env.BOOKING_START_TIME || '09:00',
  bookingEndTime: process.env.BOOKING_END_TIME || '20:30'
};

// Создаем бота
const bot = new TelegramBot(config.token, { polling: false });

// Сбрасываем webhook при запуске
bot.deleteWebHook().then(() => {
  console.log('✅ Webhook сброшен');
  
  // Запускаем polling после сброса webhook
  bot.startPolling({ polling: true });
  console.log('✅ Polling запущен');
}).catch((error) => {
  console.log('⚠️ Ошибка сброса webhook:', error.message);
  // Если не удалось сбросить webhook, все равно запускаем polling
  bot.startPolling({ polling: true });
  console.log('✅ Polling запущен (без сброса webhook)');
});

// Создаем экземпляр календаря
const calendar = new TelegramCalendar('booking_cal');

// Состояния пользователей
const userStates = new Map();

// Услуги автомойки
const services = [
  {
    id: 'basic',
    name: 'Базовая мойка',
    description: 'Внешняя мойка кузова, колес и стекол',
    duration: 30,
    price: 500,
    emoji: '🚗'
  },
  {
    id: 'standard',
    name: 'Стандартная мойка',
    description: 'Базовая мойка + салон, багажник',
    duration: 45,
    price: 800,
    emoji: '🚙'
  },
  {
    id: 'premium',
    name: 'Премиум мойка',
    description: 'Полная мойка + полировка, кондиционер',
    duration: 90,
    price: 1500,
    emoji: '🏎️'
  },
  {
    id: 'interior',
    name: 'Химчистка салона',
    description: 'Глубокая очистка салона и обивки',
    duration: 120,
    price: 2000,
    emoji: '🧽'
  }
];

// Записи (в реальном проекте здесь будет база данных)
const bookings = new Map();

// API конфигурация
const API_BASE_URL = process.env.API_BASE_URL || 'http://localhost:3001/api';

// Команды бота
bot.onText(/\/start/, (msg) => {
  const chatId = msg.chat.id;
  const userName = msg.from.first_name;
  
  const welcomeMessage = `
🚗 *Добро пожаловать в ${config.carwashName}!*

Привет, ${userName}! 👋

Я помогу вам записаться на мойку автомобиля. Выберите действие:

📍 *Наш адрес:* ${config.carwashAddress}
📞 *Телефон:* ${config.carwashPhone}
🕐 *Режим работы:* ${config.workingHours}
  `;

  const keyboard = {
    reply_markup: {
      keyboard: [
        ['📋 Записаться на мойку'],
        ['💰 Узнать цены'],
        ['📞 Контакты'],
        ['ℹ️ О нас']
      ],
      resize_keyboard: true
    }
  };

  bot.sendMessage(chatId, welcomeMessage, { 
    parse_mode: 'Markdown',
    ...keyboard
  });
});

// Обработка кнопок
bot.on('message', (msg) => {
  const chatId = msg.chat.id;
  const text = msg.text;

  if (text === '📋 Записаться на мойку') {
    startBooking(chatId);
  } else if (text === '💰 Узнать цены') {
    showPrices(chatId);
  } else if (text === '📞 Контакты') {
    showContacts(chatId);
  } else if (text === 'ℹ️ О нас') {
    showAbout(chatId);
  } else if (text === '🔙 Назад') {
    resetUserState(chatId);
    bot.sendMessage(chatId, 'Выберите действие:', {
      reply_markup: {
        keyboard: [
          ['📋 Записаться на мойку'],
          ['💰 Узнать цены'],
          ['📞 Контакты'],
          ['ℹ️ О нас']
        ],
        resize_keyboard: true
      }
    });
  } else {
    handleUserInput(chatId, text);
  }
});

// Начало процесса записи
function startBooking(chatId) {
  userStates.set(chatId, { step: 'name', data: {} });
  
  const message = `
📋 *Запись на мойку*

Для начала мне нужно узнать ваше имя.

Пожалуйста, введите ваше имя:
  `;

  const keyboard = {
    reply_markup: {
      keyboard: [['🔙 Назад']],
      resize_keyboard: true
    }
  };

  bot.sendMessage(chatId, message, { 
    parse_mode: 'Markdown',
    ...keyboard
  });
}

// Показать цены
function showPrices(chatId) {
  let message = `💰 *Наши услуги и цены:*\n\n`;
  
  services.forEach(service => {
    message += `${service.emoji} *${service.name}*\n`;
    message += `└ ${service.description}\n`;
    message += `└ ⏱ ${service.duration} мин | 💰 ${service.price} ₽\n\n`;
  });

  message += `💡 *Скидки:*
• При записи через бота: -10%
• Постоянным клиентам: -15%
• В будние дни до 12:00: -20%`;

  const keyboard = {
    reply_markup: {
      keyboard: [['🔙 Назад']],
      resize_keyboard: true
    }
  };

  bot.sendMessage(chatId, message, { 
    parse_mode: 'Markdown',
    ...keyboard
  });
}

// Показать контакты
function showContacts(chatId) {
  const message = `
📞 *Контакты ${config.carwashName}*

📍 *Адрес:* ${config.carwashAddress}
📱 *Телефон:* ${config.carwashPhone}
🕐 *Режим работы:* ${config.workingHours}

🚗 *Как добраться:*
• На машине: парковка бесплатная
• На метро: станция "Примерная" (5 мин пешком)
• На автобусе: маршруты 123, 456

💬 *Поддержка:*
• WhatsApp: ${config.carwashPhone}
• Email: info@carwash.ru
  `;

  const keyboard = {
    reply_markup: {
      keyboard: [['🔙 Назад']],
      resize_keyboard: true
    }
  };

  bot.sendMessage(chatId, message, { 
    parse_mode: 'Markdown',
    ...keyboard
  });
}

// Показать информацию о компании
function showAbout(chatId) {
  const message = `
ℹ️ *О ${config.carwashName}*

Мы - современная автомойка с 5-летним опытом работы. Наша миссия - сделать ваш автомобиль чистым и ухоженным.

✨ *Наши преимущества:*
• 🧽 Профессиональное оборудование
• 👨‍🔧 Опытные мастера
• 🌱 Экологичные моющие средства
• ⚡ Быстрое обслуживание
• 💰 Доступные цены

🏆 *Достижения:*
• 1000+ довольных клиентов
• 4.8/5 средний рейтинг
• 24/7 поддержка клиентов

🎯 *Наши ценности:*
• Качество превыше всего
• Честность и прозрачность
• Забота об окружающей среде
• Уважение к клиентам
  `;

  const keyboard = {
    reply_markup: {
      keyboard: [['🔙 Назад']],
      resize_keyboard: true
    }
  };

  bot.sendMessage(chatId, message, { 
    parse_mode: 'Markdown',
    ...keyboard
  });
}

// Обработка пользовательского ввода
function handleUserInput(chatId, text) {
  const state = userStates.get(chatId);
  if (!state) return;

  switch (state.step) {
    case 'name':
      state.data.name = text;
      state.step = 'phone';
      bot.sendMessage(chatId, `📱 Введите ваш номер телефона:`);
      break;

    case 'phone':
      state.data.phone = text;
      state.step = 'car';
      bot.sendMessage(chatId, `🚗 Введите марку и модель вашего автомобиля:`);
      break;

    case 'car':
      state.data.car = text;
      state.step = 'service';
      showServiceSelection(chatId);
      break;

    case 'service':
      const service = services.find(s => s.id === text);
      if (service) {
        state.data.service = service;
        state.step = 'date';
        showDateSelection(chatId);
      } else {
        bot.sendMessage(chatId, '❌ Пожалуйста, выберите услугу из списка.');
      }
      break;

    case 'date':
      // Обработка даты будет происходить через callback_query
      break;

    case 'time':
      const timeMatch = text.match(/(\d{1,2}):(\d{2})/);
      if (timeMatch) {
        state.data.time = text;
        state.step = 'confirm';
        showBookingConfirmation(chatId, state.data);
      } else {
        bot.sendMessage(chatId, '❌ Пожалуйста, выберите время из списка.');
      }
      break;

    case 'confirm':
      if (text === '✅ Подтвердить запись') {
        confirmBooking(chatId, state.data);
      } else if (text === '❌ Отменить') {
        resetUserState(chatId);
        bot.sendMessage(chatId, '❌ Запись отменена. Выберите действие:', {
          reply_markup: {
            keyboard: [
              ['📋 Записаться на мойку'],
              ['💰 Узнать цены'],
              ['📞 Контакты'],
              ['ℹ️ О нас']
            ],
            resize_keyboard: true
          }
        });
      }
      break;
  }
}

// Показать выбор услуги
function showServiceSelection(chatId) {
  let message = `🛠 *Выберите услугу:*\n\n`;
  
  services.forEach(service => {
    message += `${service.emoji} *${service.name}*\n`;
    message += `└ ${service.description}\n`;
    message += `└ ⏱ ${service.duration} мин | 💰 ${service.price} ₽\n\n`;
  });

  const keyboard = {
    reply_markup: {
      inline_keyboard: services.map(service => [{
        text: `${service.emoji} ${service.name} - ${service.price}₽`,
        callback_data: service.id
      }])
    }
  };

  bot.sendMessage(chatId, message, { 
    parse_mode: 'Markdown',
    ...keyboard
  });
}

// Показать выбор даты
function showDateSelection(chatId) {
  const message = `📅 *Выберите дату для записи:*\n\n`;
  message += `💡 Запись доступна на ${config.maxBookingDays} дней вперед\n`;
  message += `📅 Выберите удобную дату из календаря ниже:`;

  const calendarKeyboard = calendar.createCalendar();
  
  bot.sendMessage(chatId, message, { 
    parse_mode: 'Markdown',
    reply_markup: calendarKeyboard
  });
  
  // Отправляем отдельное сообщение с кнопкой "Назад"
  bot.sendMessage(chatId, 'Используйте кнопку ниже для возврата:', {
    reply_markup: {
      keyboard: [['🔙 Назад']],
      resize_keyboard: true
    }
  });
}

// Показать выбор времени
function showTimeSelection(chatId, date) {
  const startHour = parseInt(config.bookingStartTime.split(':')[0]);
  const endHour = parseInt(config.bookingEndTime.split(':')[0]);
  
  let message = `⏰ *Выберите время:*\n\n`;
  message += `Доступное время: ${config.bookingStartTime} - ${config.bookingEndTime}\n\n`;

  const timeSlots = [];
  for (let hour = startHour; hour < endHour; hour++) {
    timeSlots.push(`${hour.toString().padStart(2, '0')}:00`);
    timeSlots.push(`${hour.toString().padStart(2, '0')}:30`);
  }

  const keyboard = {
    reply_markup: {
      keyboard: [
        timeSlots.slice(0, 4),
        timeSlots.slice(4, 8),
        timeSlots.slice(8, 12),
        ['🔙 Назад']
      ],
      resize_keyboard: true
    }
  };

  bot.sendMessage(chatId, message, { 
    parse_mode: 'Markdown',
    ...keyboard
  });
}

// Показать подтверждение записи
function showBookingConfirmation(chatId, bookingData) {
  const message = `
📋 *Подтверждение записи*

👤 *Клиент:* ${bookingData.name}
📱 *Телефон:* ${bookingData.phone}
🚗 *Автомобиль:* ${bookingData.car}

🛠 *Услуга:* ${bookingData.service.emoji} ${bookingData.service.name}
💰 *Стоимость:* ${bookingData.service.price} ₽
⏱ *Длительность:* ${bookingData.service.duration} мин

📅 *Дата:* ${moment(bookingData.date).format('DD.MM.YYYY')} (${moment(bookingData.date).format('dddd')})
⏰ *Время:* ${bookingData.time}

📍 *Адрес:* ${config.carwashAddress}

💡 *Скидка при записи через бота:* -10%
🎯 *Итоговая стоимость:* ${Math.round(bookingData.service.price * 0.9)} ₽

Всё верно?
  `;

  const keyboard = {
    reply_markup: {
      keyboard: [
        ['✅ Подтвердить запись'],
        ['❌ Отменить']
      ],
      resize_keyboard: true
    }
  };

  bot.sendMessage(chatId, message, { 
    parse_mode: 'Markdown',
    ...keyboard
  });
}

// Подтверждение записи
function confirmBooking(chatId, bookingData) {
  const bookingId = uuidv4();
  const finalPrice = Math.round(bookingData.service.price * 0.9);
  
  // Сохраняем запись (в реальном проекте - в базу данных)
  bookings.set(bookingId, {
    ...bookingData,
    id: bookingId,
    chatId: chatId,
    finalPrice: finalPrice,
    status: 'confirmed',
    createdAt: new Date()
  });

  const message = `
🎉 *Запись подтверждена!*

📋 *Номер записи:* #${bookingId.slice(0, 8).toUpperCase()}

👤 *Клиент:* ${bookingData.name}
📱 *Телефон:* ${bookingData.phone}
🚗 *Автомобиль:* ${bookingData.car}

🛠 *Услуга:* ${bookingData.service.emoji} ${bookingData.service.name}
💰 *Стоимость:* ${finalPrice} ₽ (с учетом скидки 10%)
⏱ *Длительность:* ${bookingData.service.duration} мин

📅 *Дата:* ${moment(bookingData.date).format('DD.MM.YYYY')} (${moment(bookingData.date).format('dddd')})
⏰ *Время:* ${bookingData.time}

📍 *Адрес:* ${config.carwashAddress}

📞 *Контакты:* ${config.carwashPhone}

💡 *Важно:*
• Приходите за 5 минут до записи
• Имейте при себе документы на автомобиль
• Оплата производится после выполнения работ

🔔 За 1 час до записи мы отправим вам напоминание!

Спасибо за выбор ${config.carwashName}! 🚗✨
  `;

  const keyboard = {
    reply_markup: {
      keyboard: [
        ['📋 Записаться на мойку'],
        ['💰 Узнать цены'],
        ['📞 Контакты'],
        ['ℹ️ О нас']
      ],
      resize_keyboard: true
    }
  };

  bot.sendMessage(chatId, message, { 
    parse_mode: 'Markdown',
    ...keyboard
  });

  // Сбрасываем состояние пользователя
  resetUserState(chatId);

  // Отправляем уведомление администратору (если настроен)
  // sendAdminNotification(bookingData, bookingId);
  
  // Отправляем заявку в API
  sendBookingToAPI(bookingData, bookingId);
}

// Обработка inline кнопок
bot.on('callback_query', (query) => {
  const chatId = query.message.chat.id;
  const data = query.data;
  
  const state = userStates.get(chatId);
  
  // Обработка выбора услуги
  if (state && state.step === 'service') {
    const service = services.find(s => s.id === data);
    if (service) {
      state.data.service = service;
      state.step = 'date';
      
      // Обновляем сообщение с выбранной услугой
      const updatedMessage = `✅ *Выбрана услуга:* ${service.emoji} ${service.name}\n💰 *Стоимость:* ${service.price} ₽\n⏱ *Длительность:* ${service.duration} мин\n\n📅 Теперь выберите дату:`;
      
      bot.editMessageText(updatedMessage, {
        chat_id: chatId,
        message_id: query.message.message_id,
        parse_mode: 'Markdown',
        reply_markup: calendar.createCalendar()
      });
      
      // Отправляем отдельное сообщение с кнопкой "Назад"
      bot.sendMessage(chatId, 'Используйте кнопку ниже для возврата:', {
        reply_markup: {
          keyboard: [['🔙 Назад']],
          resize_keyboard: true
        }
      });
      
      bot.answerCallbackQuery(query.id, { text: `✅ Выбрана услуга: ${service.name}` });
      return;
    }
  }
  
  // Обработка календаря
  const calendarResult = calendar.handleCallback(data);
  if (calendarResult && state && state.step === 'date') {
    switch (calendarResult.type) {
      case 'day':
        // Проверяем, что выбранная дата не в прошлом и не превышает максимальное количество дней
        const selectedDate = moment(calendarResult.date);
        const today = moment().startOf('day');
        const maxDate = moment().add(config.maxBookingDays, 'days');
        
        if (selectedDate.isBefore(today)) {
          bot.answerCallbackQuery(query.id, { text: '❌ Нельзя выбрать дату в прошлом!' });
          return;
        }
        
        if (selectedDate.isAfter(maxDate)) {
          bot.answerCallbackQuery(query.id, { text: `❌ Запись доступна только на ${config.maxBookingDays} дней вперед!` });
          return;
        }
        
        state.data.date = calendarResult.date;
        state.step = 'time';
        
        // Обновляем сообщение с выбранной датой
        const currentMessage = query.message.text;
        const updatedMessage = currentMessage.replace(
          /📅 Теперь выберите дату:/,
          `📅 *Выбрана дата:* ${selectedDate.format('DD.MM.YYYY')} (${selectedDate.format('dddd')})\n\n⏰ Теперь выберите время:`
        );
        
        bot.editMessageText(updatedMessage, {
          chat_id: chatId,
          message_id: query.message.message_id,
          parse_mode: 'Markdown'
        });
        
        showTimeSelection(chatId, selectedDate);
        bot.answerCallbackQuery(query.id, { text: `✅ Выбрана дата: ${selectedDate.format('DD.MM.YYYY')}` });
        break;
        
      case 'prev_month':
      case 'next_month':
        // Обновляем календарь с новым месяцем
        const newCalendar = calendar.createCalendar(calendarResult.year, calendarResult.month);
        bot.editMessageReplyMarkup(newCalendar, {
          chat_id: chatId,
          message_id: query.message.message_id
        });
        bot.answerCallbackQuery(query.id);
        break;
        
      case 'ignore':
        bot.answerCallbackQuery(query.id);
        break;
    }
    return;
  }
  
  bot.answerCallbackQuery(query.id);
});

// Сброс состояния пользователя
function resetUserState(chatId) {
  userStates.delete(chatId);
}

// Отправка уведомления администратору
function sendAdminNotification(bookingData, bookingId) {
  // В реальном проекте здесь будет отправка уведомления администратору
  console.log('Новая запись:', { bookingData, bookingId });
}

// Функция для отправки заявки в API
async function sendBookingToAPI(bookingData, bookingId) {
  try {
    console.log('🚀 Начинаем отправку заявки в API...');
    console.log('📊 Данные заявки:', bookingData);
    console.log('🔗 API URL:', `${API_BASE_URL}/bookings`);
    
    const apiData = {
      id: bookingId,
      name: bookingData.name,
      phone: bookingData.phone,
      email: '', // В боте нет email
      carModel: bookingData.car, // Исправляем поле car на carModel
      carNumber: '', // В боте нет номера авто
      service: bookingData.service.id,
      date: bookingData.date,
      time: bookingData.time,
      status: 'confirmed',
      notes: '',
      finalPrice: bookingData.service.price * 0.9,
      chatId: bookingData.chatId
    };

    console.log('📤 Отправляем данные в API:', JSON.stringify(apiData, null, 2));

    const response = await fetch(`${API_BASE_URL}/bookings`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(apiData)
    });

    console.log('📥 Получен ответ от API:', response.status, response.statusText);

    if (response.ok) {
      const responseData = await response.json();
      console.log('✅ Заявка #${bookingId.slice(0, 8).toUpperCase()} успешно отправлена в API');
      console.log('📋 Ответ API:', responseData);
    } else {
      const errorText = await response.text();
      console.error(`❌ Ошибка отправки заявки в API: ${response.status}`);
      console.error('📄 Текст ошибки:', errorText);
    }
  } catch (error) {
    console.error('❌ Ошибка при отправке заявки в API:', error);
    console.error('🔍 Детали ошибки:', error.message);
  }
}

// Обработка ошибок
bot.on('polling_error', (error) => {
  console.error('Polling error:', error);
});

bot.on('error', (error) => {
  console.error('Bot error:', error);
});

// Тест подключения к API
async function testAPIConnection() {
  try {
    console.log('🧪 Тестируем подключение к API...');
    console.log('🔗 API URL:', `${API_BASE_URL}/health`);
    
    const response = await fetch(`${API_BASE_URL}/health`);
    const data = await response.json();
    
    console.log('✅ API подключение успешно:', data);
  } catch (error) {
    console.error('❌ Ошибка подключения к API:', error.message);
  }
}

// Запуск бота
console.log('🤖 Telegram бот запущен...');
console.log(`📱 Бот: ${config.carwashName}`);
console.log(`📍 Адрес: ${config.carwashAddress}`);
console.log(`📞 Телефон: ${config.carwashPhone}`);

// Тестируем подключение к API
testAPIConnection();

module.exports = { bot, bookings, services }; 