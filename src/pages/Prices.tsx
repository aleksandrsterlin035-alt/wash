import React from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle, Star, ArrowRight } from 'lucide-react';
import './Prices.css';

const Prices: React.FC = () => {
  const pricingPlans = [
    {
      id: 'basic',
      name: 'Базовая мойка',
      price: '500 ₽',
      duration: '15-20 мин',
      popular: false,
      features: [
        'Мойка кузова под высоким давлением',
        'Нанесение активной пены',
        'Ополаскивание',
        'Сушка полотенцами',
        'Обработка колес'
      ]
    },
    {
      id: 'premium',
      name: 'Премиум мойка',
      price: '800 ₽',
      duration: '25-35 мин',
      popular: true,
      features: [
        'Все услуги базовой мойки',
        'Химчистка колес',
        'Обработка пластика',
        'Полировка стекол',
        'Ароматизация салона',
        'Кондиционер для резины'
      ]
    },
    {
      id: 'interior',
      name: 'Химчистка салона',
      price: '1200 ₽',
      duration: '45-60 мин',
      popular: false,
      features: [
        'Очистка всех поверхностей салона',
        'Удаление пятен и загрязнений',
        'Обработка кожаных поверхностей',
        'Очистка вентиляционных решеток',
        'Ароматизация салона',
        'Защитное покрытие'
      ]
    }
  ];

  const additionalServices = [
    {
      name: 'Полировка кузова',
      price: 'от 2000 ₽',
      description: 'Восстановление блеска ЛКП'
    },
    {
      name: 'Детейлинг',
      price: 'от 5000 ₽',
      description: 'Полный комплекс услуг'
    },
    {
      name: 'Экспресс мойка',
      price: 'от 300 ₽',
      description: 'Быстрая мойка за 10-15 минут'
    },
    {
      name: 'Мойка двигателя',
      price: 'от 800 ₽',
      description: 'Очистка подкапотного пространства'
    },
    {
      name: 'Полировка фар',
      price: 'от 500 ₽',
      description: 'Восстановление прозрачности фар'
    },
    {
      name: 'Защитное покрытие',
      price: 'от 1500 ₽',
      description: 'Нанесение керамического покрытия'
    }
  ];

  const discounts = [
    {
      title: 'Скидка 10%',
      description: 'При записи через сайт'
    },
    {
      title: 'Скидка 15%',
      description: 'Для постоянных клиентов'
    },
    {
      title: 'Скидка 20%',
      description: 'При покупке абонемента'
    }
  ];

  return (
    <div className="prices">
      {/* Hero Section */}
      <section className="prices-hero">
        <div className="container">
          <div className="prices-hero-content">
            <h1 className="prices-hero-title">
              Наши <span className="text-gradient">цены</span>
            </h1>
            <p className="prices-hero-subtitle">
              Прозрачные цены на все услуги. Никаких скрытых доплат!
            </p>
          </div>
        </div>
      </section>

      {/* Pricing Plans */}
      <section className="section">
        <div className="container">
          <h2 className="section-title">Тарифные планы</h2>
          <p className="section-subtitle">
            Выберите подходящий вариант мойки для вашего автомобиля
          </p>
          
          <div className="pricing-grid">
            {pricingPlans.map((plan, index) => (
              <div 
                key={plan.id} 
                className={`pricing-card ${plan.popular ? 'popular' : ''} fade-in`}
                style={{ animationDelay: `${index * 0.1}s` }}
              >
                {plan.popular && (
                  <div className="popular-badge">
                    <Star size={16} />
                    Популярно
                  </div>
                )}
                
                <div className="pricing-header">
                  <h3 className="plan-name">{plan.name}</h3>
                  <div className="plan-price">
                    <span className="price">{plan.price}</span>
                    <span className="duration">{plan.duration}</span>
                  </div>
                </div>

                <ul className="plan-features">
                  {plan.features.map((feature, featureIndex) => (
                    <li key={featureIndex}>
                      <CheckCircle size={16} />
                      <span>{feature}</span>
                    </li>
                  ))}
                </ul>

                <Link to="/booking" className="btn btn-primary plan-btn">
                  Записаться
                  <ArrowRight size={16} />
                </Link>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Additional Services */}
      <section className="section gradient-bg">
        <div className="container">
          <h2 className="section-title" style={{ color: 'white' }}>
            Дополнительные услуги
          </h2>
          <p className="section-subtitle" style={{ color: 'rgba(255,255,255,0.8)' }}>
            Расширенный спектр услуг для полного ухода за автомобилем
          </p>
          
          <div className="additional-services-grid">
            {additionalServices.map((service, index) => (
              <div key={index} className="additional-service-card">
                <div className="service-info">
                  <h3 className="service-name">{service.name}</h3>
                  <p className="service-description">{service.description}</p>
                </div>
                <div className="service-price">{service.price}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Discounts */}
      <section className="section">
        <div className="container">
          <h2 className="section-title">Скидки и акции</h2>
          <p className="section-subtitle">
            Специальные предложения для наших клиентов
          </p>
          
          <div className="discounts-grid">
            {discounts.map((discount, index) => (
              <div key={index} className="discount-card">
                <div className="discount-icon">
                  <Star size={32} />
                </div>
                <h3 className="discount-title">{discount.title}</h3>
                <p className="discount-description">{discount.description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* FAQ Section */}
      <section className="section">
        <div className="container">
          <h2 className="section-title">Часто задаваемые вопросы</h2>
          
          <div className="faq-grid">
            <div className="faq-item">
              <h3>Можно ли оплатить картой?</h3>
              <p>Да, мы принимаем оплату наличными, банковскими картами и через мобильные приложения.</p>
            </div>
            
            <div className="faq-item">
              <h3>Есть ли скидки для постоянных клиентов?</h3>
              <p>Да, у нас действует система лояльности со скидками до 15% для постоянных клиентов.</p>
            </div>
            
            <div className="faq-item">
              <h3>Можно ли отменить запись?</h3>
              <p>Да, запись можно отменить за 2 часа до назначенного времени без штрафных санкций.</p>
            </div>
            
            <div className="faq-item">
              <h3>Работаете ли вы в выходные?</h3>
              <p>Да, мы работаем 7 дней в неделю. В выходные с 9:00 до 21:00.</p>
            </div>
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="section gradient-bg-light">
        <div className="container">
          <div className="prices-cta">
            <h2 className="cta-title">Готовы записаться?</h2>
            <p className="cta-subtitle">
              Выберите удобное время и забронируйте мойку прямо сейчас
            </p>
            <Link to="/booking" className="btn btn-primary">
              Записаться сейчас
              <ArrowRight size={20} />
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
};

export default Prices; 