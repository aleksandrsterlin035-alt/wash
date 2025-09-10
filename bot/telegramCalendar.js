const moment = require('moment');

class TelegramCalendar {
  constructor(callbackPrefix = "cal") {
    this.callbackPrefix = callbackPrefix;
  }

  createCalendar(year = null, month = null, selectedDates = []) {
    const now = moment();
    const currentYear = year || now.year();
    const currentMonth = month || now.month() + 1; // moment months are 0-indexed

    const dataIgnore = `${this.callbackPrefix};IGNORE;${currentYear};${currentMonth};0`;
    const keyboard = [];
    
    // Первая строка - Название месяца и год
    const monthNames = [
      'Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь',
      'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь'
    ];
    keyboard.push([{
      text: `${monthNames[currentMonth - 1]} ${currentYear}`,
      callback_data: dataIgnore
    }]);
    
    // Вторая строка - Дни недели
    const weekDays = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];
    const weekRow = weekDays.map(day => ({
      text: day,
      callback_data: dataIgnore
    }));
    keyboard.push(weekRow);

    // Получаем календарь на месяц
    const firstDay = moment([currentYear, currentMonth - 1, 1]);
    const lastDay = moment([currentYear, currentMonth - 1, 1]).endOf('month');
    const daysInMonth = lastDay.date();
    const firstDayOfWeek = firstDay.day() || 7; // Понедельник = 1, Воскресенье = 7

    let currentWeek = [];
    
    // Добавляем пустые ячейки в начале месяца
    for (let i = 1; i < firstDayOfWeek; i++) {
      currentWeek.push({
        text: " ",
        callback_data: dataIgnore
      });
    }

    // Добавляем дни месяца
    for (let day = 1; day <= daysInMonth; day++) {
      const currentDate = moment([currentYear, currentMonth - 1, day]);
      const currentDateStr = currentDate.format('YYYY-MM-DD');
      
      let label = day.toString();
      
      // Если дата выбрана, добавляем галочку
      if (selectedDates.includes(currentDateStr)) {
        label = `✓ ${label}`;
      }
      
      // Проверяем, что дата не в прошлом
      const isPast = currentDate.isBefore(moment(), 'day');
      const isToday = currentDate.isSame(moment(), 'day');
      
      if (isPast && !isToday) {
        // Показываем дату, но делаем её неактивной
        currentWeek.push({
          text: `~~${label}~~`,
          callback_data: dataIgnore
        });
      } else {
        currentWeek.push({
          text: label,
          callback_data: `${this.callbackPrefix};DAY;${currentYear};${currentMonth};${day}`
        });
      }

      // Если неделя заполнена, добавляем её в клавиатуру
      if (currentWeek.length === 7) {
        keyboard.push(currentWeek);
        currentWeek = [];
      }
    }
    
    // Добавляем оставшиеся дни в последнюю неделю
    if (currentWeek.length > 0) {
      // Дополняем неделю пустыми ячейками если нужно
      while (currentWeek.length < 7) {
        currentWeek.push({
          text: " ",
          callback_data: dataIgnore
        });
      }
      keyboard.push(currentWeek);
    }
        
    // Последняя строка - Навигация
    const prevMonth = currentMonth === 1 ? 12 : currentMonth - 1;
    const prevYear = currentMonth === 1 ? currentYear - 1 : currentYear;
    const nextMonth = currentMonth === 12 ? 1 : currentMonth + 1;
    const nextYear = currentMonth === 12 ? currentYear + 1 : currentYear;

    const navRow = [
      {
        text: "<",
        callback_data: `${this.callbackPrefix};PREV-MONTH;${prevYear};${prevMonth};0`
      },
      {
        text: " ",
        callback_data: dataIgnore
      },
      {
        text: ">",
        callback_data: `${this.callbackPrefix};NEXT-MONTH;${nextYear};${nextMonth};0`
      }
    ];
    keyboard.push(navRow);

    return {
      inline_keyboard: keyboard
    };
  }

  // Обработка callback данных от календаря
  handleCallback(callbackData) {
    const parts = callbackData.split(';');
    if (parts.length < 5) return null;

    const [prefix, action, year, month, day] = parts;
    
    if (prefix !== this.callbackPrefix) return null;

    switch (action) {
      case 'DAY':
        return {
          type: 'day',
          year: parseInt(year),
          month: parseInt(month),
          day: parseInt(day),
          date: moment([parseInt(year), parseInt(month) - 1, parseInt(day)]).format('YYYY-MM-DD')
        };
      case 'PREV-MONTH':
        return {
          type: 'prev_month',
          year: parseInt(year),
          month: parseInt(month)
        };
      case 'NEXT-MONTH':
        return {
          type: 'next_month',
          year: parseInt(year),
          month: parseInt(month)
        };
      case 'IGNORE':
        return { type: 'ignore' };
      default:
        return null;
    }
  }
}

module.exports = TelegramCalendar; 