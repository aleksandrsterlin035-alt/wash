import React, { useState, useEffect } from 'react';
import { useForm } from 'react-hook-form';
import { toast } from 'react-hot-toast';
import { Calendar, Clock, Car, User, Phone, Mail, CheckCircle } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import './Booking.css';

interface BookingForm {
  name: string;
  phone: string;
  email: string;
  carModel: string;
  carNumber: string;
  service: string;
  date: string;
  time: string;
  notes: string;
}

const Booking: React.FC = () => {
  const [selectedDate, setSelectedDate] = useState('');
  const [selectedTime, setSelectedTime] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const { currentUser } = useAuth();

  const {
    register,
    handleSubmit,
    formState: { errors },
    reset,
    setValue
  } = useForm<BookingForm>();

  // Заполняем форму данными пользователя, если он авторизован
  useEffect(() => {
    if (currentUser) {
      setValue('name', currentUser.name || '');
      setValue('phone', currentUser.phone || '');
      setValue('email', currentUser.email || '');
      setValue('carModel', currentUser.carModel || '');
      setValue('carNumber', currentUser.carNumber || '');
    }
  }, [currentUser, setValue]);

  const services = [
    { id: 'basic-wash', name: 'Базовая мойка', price: 'от 500 ₽' },
    { id: 'premium-wash', name: 'Премиум мойка', price: 'от 800 ₽' },
    { id: 'interior-cleaning', name: 'Химчистка салона', price: 'от 1200 ₽' },
    { id: 'polishing', name: 'Полировка кузова', price: 'от 2000 ₽' },
    { id: 'detailing', name: 'Детейлинг', price: 'от 5000 ₽' },
    { id: 'express-wash', name: 'Экспресс мойка', price: 'от 300 ₽' }
  ];

  const timeSlots = [
    '08:00', '09:00', '10:00', '11:00', '12:00', '13:00', '14:00', '15:00',
    '16:00', '17:00', '18:00', '19:00', '20:00', '21:00'
  ];

  const getAvailableDates = () => {
    const dates = [];
    const today = new Date();
    for (let i = 0; i < 14; i++) {
      const date = new Date(today);
      date.setDate(today.getDate() + i);
      dates.push(date.toISOString().split('T')[0]);
    }
    return dates;
  };

  const onSubmit = async (data: BookingForm) => {
    setIsSubmitting(true);
    
    try {
      // Отправляем данные на сервер
      const response = await fetch('/api/bookings', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          ...data,
          status: 'confirmed',
          finalPrice: 0 // Будет рассчитано на сервере
        })
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.error || 'Ошибка при отправке заявки');
      }

      const result = await response.json();
      console.log('Booking data sent successfully:', result);
      
      toast.success('Заявка успешно отправлена! Мы свяжемся с вами в ближайшее время.');
      reset();
      setSelectedDate('');
      setSelectedTime('');
    } catch (error) {
      console.error('Error submitting booking:', error);
      toast.error(error instanceof Error ? error.message : 'Ошибка при отправке заявки. Попробуйте еще раз.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="booking">
      {/* Hero Section */}
      <section className="booking-hero">
        <div className="container">
          <div className="booking-hero-content">
            <h1 className="booking-hero-title">
              Записаться на <span className="text-gradient">мойку</span>
            </h1>
            <p className="booking-hero-subtitle">
              Выберите удобное время и забронируйте мойку вашего автомобиля
            </p>
          </div>
        </div>
      </section>

      {/* Booking Form */}
      <section className="section">
        <div className="container">
          <div className="booking-content">
            <div className="booking-form-container">
              <form onSubmit={handleSubmit(onSubmit)} className="booking-form">
                <h2 className="form-title">Форма записи</h2>
                
                {/* Personal Information */}
                <div className="form-section">
                  <h3 className="section-title">
                    <User size={20} />
                    Личная информация
                  </h3>
                  <div className="form-grid">
                    <div className="form-group">
                      <label htmlFor="name">Имя *</label>
                      <input
                        type="text"
                        id="name"
                        {...register('name', { required: 'Имя обязательно' })}
                        className={errors.name ? 'error' : ''}
                        placeholder="Ваше имя"
                      />
                      {errors.name && <span className="error-message">{errors.name.message}</span>}
                    </div>

                    <div className="form-group">
                      <label htmlFor="phone">Телефон *</label>
                      <input
                        type="tel"
                        id="phone"
                        {...register('phone', { 
                          required: 'Телефон обязателен',
                          pattern: {
                            value: /^[\+]?[1-9][\d]{0,15}$/,
                            message: 'Введите корректный номер телефона'
                          }
                        })}
                        className={errors.phone ? 'error' : ''}
                        placeholder="+7 (999) 123-45-67"
                      />
                      {errors.phone && <span className="error-message">{errors.phone.message}</span>}
                    </div>

                    <div className="form-group">
                      <label htmlFor="email">Email</label>
                      <input
                        type="email"
                        id="email"
                        {...register('email', {
                          pattern: {
                            value: /^[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}$/i,
                            message: 'Введите корректный email'
                          }
                        })}
                        className={errors.email ? 'error' : ''}
                        placeholder="your@email.com"
                      />
                      {errors.email && <span className="error-message">{errors.email.message}</span>}
                    </div>
                  </div>
                </div>

                {/* Car Information */}
                <div className="form-section">
                  <h3 className="section-title">
                    <Car size={20} />
                    Информация об автомобиле
                  </h3>
                  <div className="form-grid">
                    <div className="form-group">
                      <label htmlFor="carModel">Модель автомобиля *</label>
                      <input
                        type="text"
                        id="carModel"
                        {...register('carModel', { required: 'Модель автомобиля обязательна' })}
                        className={errors.carModel ? 'error' : ''}
                        placeholder="Toyota Camry"
                      />
                      {errors.carModel && <span className="error-message">{errors.carModel.message}</span>}
                    </div>

                    <div className="form-group">
                      <label htmlFor="carNumber">Номер автомобиля</label>
                      <input
                        type="text"
                        id="carNumber"
                        {...register('carNumber')}
                        placeholder="А123БВ77"
                      />
                    </div>
                  </div>
                </div>

                {/* Service Selection */}
                <div className="form-section">
                  <h3 className="section-title">
                    <CheckCircle size={20} />
                    Выбор услуги
                  </h3>
                  <div className="services-grid">
                    {services.map((service) => (
                      <label key={service.id} className="service-option">
                        <input
                          type="radio"
                          value={service.id}
                          {...register('service', { required: 'Выберите услугу' })}
                        />
                        <div className="service-option-content">
                          <h4>{service.name}</h4>
                          <p>{service.price}</p>
                        </div>
                      </label>
                    ))}
                  </div>
                  {errors.service && <span className="error-message">{errors.service.message}</span>}
                </div>

                {/* Date and Time */}
                <div className="form-section">
                  <h3 className="section-title">
                    <Calendar size={20} />
                    Дата и время
                  </h3>
                  <div className="form-grid">
                    <div className="form-group">
                      <label htmlFor="date">Дата *</label>
                      <select
                        id="date"
                        {...register('date', { required: 'Выберите дату' })}
                        className={errors.date ? 'error' : ''}
                        value={selectedDate}
                        onChange={(e) => setSelectedDate(e.target.value)}
                      >
                        <option value="">Выберите дату</option>
                        {getAvailableDates().map((date) => (
                          <option key={date} value={date}>
                            {new Date(date).toLocaleDateString('ru-RU', {
                              weekday: 'long',
                              year: 'numeric',
                              month: 'long',
                              day: 'numeric'
                            })}
                          </option>
                        ))}
                      </select>
                      {errors.date && <span className="error-message">{errors.date.message}</span>}
                    </div>

                    <div className="form-group">
                      <label htmlFor="time">Время *</label>
                      <select
                        id="time"
                        {...register('time', { required: 'Выберите время' })}
                        className={errors.time ? 'error' : ''}
                        value={selectedTime}
                        onChange={(e) => setSelectedTime(e.target.value)}
                      >
                        <option value="">Выберите время</option>
                        {timeSlots.map((time) => (
                          <option key={time} value={time}>
                            {time}
                          </option>
                        ))}
                      </select>
                      {errors.time && <span className="error-message">{errors.time.message}</span>}
                    </div>
                  </div>
                </div>

                {/* Additional Notes */}
                <div className="form-section">
                  <div className="form-group">
                    <label htmlFor="notes">Дополнительные пожелания</label>
                    <textarea
                      id="notes"
                      {...register('notes')}
                      rows={4}
                      placeholder="Укажите дополнительные пожелания или особенности вашего автомобиля..."
                    />
                  </div>
                </div>

                {/* Submit Button */}
                <button
                  type="submit"
                  className="btn btn-primary submit-btn"
                  disabled={isSubmitting}
                >
                  {isSubmitting ? 'Отправка...' : 'Записаться на мойку'}
                </button>
              </form>
            </div>

            {/* Booking Info */}
            <div className="booking-info">
              <div className="info-card">
                <h3>Информация о записи</h3>
                <ul>
                  <li>Запись производится за 1-2 дня</li>
                  <li>При отмене записи предупредите за 2 часа</li>
                  <li>Приходите за 10 минут до назначенного времени</li>
                  <li>Иметь при себе документы на автомобиль</li>
                </ul>
              </div>

              <div className="info-card">
                <h3>Режим работы</h3>
                <div className="working-hours">
                  <div>
                    <strong>Понедельник - Пятница:</strong>
                    <span>8:00 - 22:00</span>
                  </div>
                  <div>
                    <strong>Суббота - Воскресенье:</strong>
                    <span>9:00 - 21:00</span>
                  </div>
                </div>
              </div>

              <div className="info-card">
                <h3>Контакты</h3>
                <div className="contact-info">
                  <p><Phone size={16} /> +7 (999) 123-45-67</p>
                  <p><Mail size={16} /> info@carwash.ru</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
};

export default Booking; 