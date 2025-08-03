import React from 'react';
import { Link } from 'react-router-dom';
import { 
  Droplets, 
  Sparkles, 
  Shield, 
  Clock, 
  Star, 
  CheckCircle,
  ArrowRight,
  Car,
  Wrench,
  Zap
} from 'lucide-react';
import './Services.css';

const Services: React.FC = () => {
  const services = [
    {
      id: 'basic-wash',
      icon: <Droplets size={48} />,
      title: 'Базовая мойка',
      description: 'Тщательная мойка кузова автомобиля с использованием профессиональных средств',
      duration: '15-20 мин',
      price: 'от 500 ₽',
      features: [
        'Мойка кузова под высоким давлением',
        'Нанесение активной пены',
        'Ополаскивание',
        'Сушка полотенцами',
        'Обработка колес'
      ],
      popular: false
    },
    {
      id: 'premium-wash',
      icon: <Sparkles size={48} />,
      title: 'Премиум мойка',
      description: 'Комплексная мойка с дополнительными услугами для безупречного результата',
      duration: '25-35 мин',
      price: 'от 800 ₽',
      features: [
        'Все услуги базовой мойки',
        'Химчистка колес',
        'Обработка пластика',
        'Полировка стекол',
        'Ароматизация салона',
        'Кондиционер для резины'
      ],
      popular: true
    },
    {
      id: 'interior-cleaning',
      icon: <Shield size={48} />,
      title: 'Химчистка салона',
      description: 'Глубокая очистка салона от загрязнений и неприятных запахов',
      duration: '45-60 мин',
      price: 'от 1200 ₽',
      features: [
        'Очистка всех поверхностей салона',
        'Удаление пятен и загрязнений',
        'Обработка кожаных поверхностей',
        'Очистка вентиляционных решеток',
        'Ароматизация салона',
        'Защитное покрытие'
      ],
      popular: false
    },
    {
      id: 'polishing',
      icon: <Star size={48} />,
      title: 'Полировка кузова',
      description: 'Восстановление блеска лакокрасочного покрытия и удаление мелких царапин',
      duration: '60-90 мин',
      price: 'от 2000 ₽',
      features: [
        'Оценка состояния ЛКП',
        'Удаление окисления',
        'Устранение мелких царапин',
        'Полировка кузова',
        'Нанесение защитного покрытия',
        'Финальная обработка'
      ],
      popular: false
    },
    {
      id: 'detailing',
      icon: <Wrench size={48} />,
      title: 'Детейлинг',
      description: 'Полный комплекс услуг по уходу за автомобилем до состояния "как новый"',
      duration: '3-4 часа',
      price: 'от 5000 ₽',
      features: [
        'Полная мойка кузова и салона',
        'Полировка кузова и фар',
        'Химчистка всех поверхностей',
        'Обработка двигателя',
        'Защитное покрытие',
        'Финальная инспекция'
      ],
      popular: false
    },
    {
      id: 'express-wash',
      icon: <Zap size={48} />,
      title: 'Экспресс мойка',
      description: 'Быстрая мойка для тех, кто ценит время',
      duration: '10-15 мин',
      price: 'от 300 ₽',
      features: [
        'Быстрая мойка кузова',
        'Ополаскивание',
        'Сушка',
        'Обработка стекол'
      ],
      popular: false
    }
  ];

  const benefits = [
    {
      icon: <Car size={32} />,
      title: 'Современное оборудование',
      description: 'Используем только профессиональное оборудование последнего поколения'
    },
    {
      icon: <Shield size={32} />,
      title: 'Безопасные материалы',
      description: 'Все средства сертифицированы и безопасны для ЛКП автомобиля'
    },
    {
      icon: <Clock size={32} />,
      title: 'Быстрое выполнение',
      description: 'Оптимизированные процессы позволяют выполнять работу в кратчайшие сроки'
    }
  ];

  return (
    <div className="services">
      {/* Hero Section */}
      <section className="services-hero">
        <div className="container">
          <div className="services-hero-content">
            <h1 className="services-hero-title">
              Наши <span className="text-gradient">услуги</span>
            </h1>
            <p className="services-hero-subtitle">
              Полный спектр профессиональных услуг по уходу за вашим автомобилем
            </p>
          </div>
        </div>
      </section>

      {/* Services Grid */}
      <section className="section">
        <div className="container">
          <div className="services-grid">
            {services.map((service, index) => (
              <div 
                key={service.id} 
                className={`service-card ${service.popular ? 'popular' : ''} fade-in`}
                style={{ animationDelay: `${index * 0.1}s` }}
              >
                {service.popular && (
                  <div className="popular-badge">Популярно</div>
                )}
                <div className="service-icon">{service.icon}</div>
                <h3 className="service-title">{service.title}</h3>
                <p className="service-description">{service.description}</p>
                
                <div className="service-meta">
                  <div className="service-duration">
                    <Clock size={16} />
                    <span>{service.duration}</span>
                  </div>
                  <div className="service-price">{service.price}</div>
                </div>

                <ul className="service-features">
                  {service.features.map((feature, featureIndex) => (
                    <li key={featureIndex}>
                      <CheckCircle size={16} />
                      <span>{feature}</span>
                    </li>
                  ))}
                </ul>

                <Link to="/booking" className="btn btn-primary service-btn">
                  Записаться
                  <ArrowRight size={16} />
                </Link>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Benefits Section */}
      <section className="section gradient-bg">
        <div className="container">
          <h2 className="section-title" style={{ color: 'white' }}>
            Почему выбирают наши услуги
          </h2>
          <div className="grid grid-3">
            {benefits.map((benefit, index) => (
              <div key={index} className="benefit-card">
                <div className="benefit-icon">{benefit.icon}</div>
                <h3 className="benefit-title">{benefit.title}</h3>
                <p className="benefit-description">{benefit.description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="section">
        <div className="container">
          <div className="services-cta">
            <h2 className="cta-title">Не нашли подходящую услугу?</h2>
            <p className="cta-subtitle">
              Свяжитесь с нами, и мы подберем индивидуальное решение для вашего автомобиля
            </p>
            <div className="cta-buttons">
              <Link to="/contact" className="btn btn-primary">
                Связаться с нами
              </Link>
              <Link to="/prices" className="btn btn-secondary">
                Посмотреть цены
              </Link>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
};

export default Services; 