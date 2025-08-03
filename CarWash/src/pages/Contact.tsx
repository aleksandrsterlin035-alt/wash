import React, { useState } from 'react';
import { useForm } from 'react-hook-form';
import { toast } from 'react-hot-toast';
import { 
  Phone, 
  Mail, 
  MapPin, 
  Clock, 
  Send, 
  User, 
  MessageSquare,
  Navigation
} from 'lucide-react';
import './Contact.css';

interface ContactForm {
  name: string;
  email: string;
  phone: string;
  subject: string;
  message: string;
}

const Contact: React.FC = () => {
  const [isSubmitting, setIsSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors },
    reset
  } = useForm<ContactForm>();

  const contactInfo = [
    {
      icon: <Phone size={24} />,
      title: 'Телефон',
      value: '+7 (999) 123-45-67',
      link: 'tel:+79991234567'
    },
    {
      icon: <Mail size={24} />,
      title: 'Email',
      value: 'info@carwash.ru',
      link: 'mailto:info@carwash.ru'
    },
    {
      icon: <MapPin size={24} />,
      title: 'Адрес',
      value: 'ул. Автомойкина, 123, Москва',
      link: 'https://maps.google.com'
    },
    {
      icon: <Clock size={24} />,
      title: 'Режим работы',
      value: 'Пн-Пт: 8:00-22:00, Сб-Вс: 9:00-21:00',
      link: null
    }
  ];

  const onSubmit = async (data: ContactForm) => {
    setIsSubmitting(true);
    
    try {
      // Отправляем данные на сервер
      const response = await fetch('/api/contact', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(data)
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.error || 'Ошибка при отправке сообщения');
      }

      const result = await response.json();
      console.log('Contact message sent successfully:', result);
      
      toast.success('Сообщение отправлено! Мы свяжемся с вами в ближайшее время.');
      reset();
    } catch (error) {
      console.error('Error submitting contact form:', error);
      toast.error(error instanceof Error ? error.message : 'Ошибка при отправке сообщения. Попробуйте еще раз.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="contact">
      {/* Hero Section */}
      <section className="contact-hero">
        <div className="container">
          <div className="contact-hero-content">
            <h1 className="contact-hero-title">
              Свяжитесь с <span className="text-gradient">нами</span>
            </h1>
            <p className="contact-hero-subtitle">
              У вас есть вопросы? Мы всегда готовы помочь!
            </p>
          </div>
        </div>
      </section>

      {/* Contact Content */}
      <section className="section">
        <div className="container">
          <div className="contact-content">
            {/* Contact Form */}
            <div className="contact-form-container">
              <form onSubmit={handleSubmit(onSubmit)} className="contact-form">
                <h2 className="form-title">Напишите нам</h2>
                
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
                    <label htmlFor="email">Email *</label>
                    <input
                      type="email"
                      id="email"
                      {...register('email', { 
                        required: 'Email обязателен',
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

                  <div className="form-group">
                    <label htmlFor="phone">Телефон</label>
                    <input
                      type="tel"
                      id="phone"
                      {...register('phone')}
                      placeholder="+7 (999) 123-45-67"
                    />
                  </div>

                  <div className="form-group">
                    <label htmlFor="subject">Тема *</label>
                    <input
                      type="text"
                      id="subject"
                      {...register('subject', { required: 'Тема обязательна' })}
                      className={errors.subject ? 'error' : ''}
                      placeholder="Тема сообщения"
                    />
                    {errors.subject && <span className="error-message">{errors.subject.message}</span>}
                  </div>
                </div>

                <div className="form-group">
                  <label htmlFor="message">Сообщение *</label>
                  <textarea
                    id="message"
                    {...register('message', { required: 'Сообщение обязательно' })}
                    className={errors.message ? 'error' : ''}
                    rows={6}
                    placeholder="Опишите ваш вопрос или пожелание..."
                  />
                  {errors.message && <span className="error-message">{errors.message.message}</span>}
                </div>

                <button
                  type="submit"
                  className="btn btn-primary submit-btn"
                  disabled={isSubmitting}
                >
                  <Send size={16} />
                  {isSubmitting ? 'Отправка...' : 'Отправить сообщение'}
                </button>
              </form>
            </div>

            {/* Contact Info */}
            <div className="contact-info">
              <div className="info-section">
                <h3 className="info-title">Контактная информация</h3>
                <div className="contact-items">
                  {contactInfo.map((item, index) => (
                    <div key={index} className="contact-item">
                      <div className="contact-icon">{item.icon}</div>
                      <div className="contact-details">
                        <h4>{item.title}</h4>
                        {item.link ? (
                          <a href={item.link} target="_blank" rel="noopener noreferrer">
                            {item.value}
                          </a>
                        ) : (
                          <span>{item.value}</span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="info-section">
                <h3 className="info-title">Как добраться</h3>
                <div className="map-container">
                  <div className="map-placeholder">
                    <Navigation size={48} />
                    <p>Интерактивная карта</p>
                    <p>ул. Автомойкина, 123, Москва</p>
                  </div>
                </div>
              </div>

              <div className="info-section">
                <h3 className="info-title">Дополнительная информация</h3>
                <div className="additional-info">
                  <div className="info-item">
                    <h4>Парковка</h4>
                    <p>Бесплатная парковка для клиентов</p>
                  </div>
                  <div className="info-item">
                    <h4>Wi-Fi</h4>
                    <p>Бесплатный Wi-Fi в зоне ожидания</p>
                  </div>
                  <div className="info-item">
                    <h4>Кофе</h4>
                    <p>Бесплатный кофе для ожидающих клиентов</p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* FAQ Section */}
      <section className="section gradient-bg">
        <div className="container">
          <h2 className="section-title" style={{ color: 'white' }}>
            Часто задаваемые вопросы
          </h2>
          
          <div className="faq-list">
            <div className="faq-item">
              <h3>Как записаться на мойку?</h3>
              <p>Вы можете записаться через наш сайт, позвонив по телефону или приехав к нам лично.</p>
            </div>
            
            <div className="faq-item">
              <h3>Сколько времени занимает мойка?</h3>
              <p>Время мойки зависит от выбранной услуги: от 15 минут для экспресс-мойки до 4 часов для детейлинга.</p>
            </div>
            
            <div className="faq-item">
              <h3>Можно ли приехать без записи?</h3>
              <p>Да, но мы рекомендуем записываться заранее, чтобы избежать ожидания в очереди.</p>
            </div>
            
            <div className="faq-item">
              <h3>Какие способы оплаты принимаете?</h3>
              <p>Мы принимаем наличные, банковские карты и мобильные платежи.</p>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
};

export default Contact; 