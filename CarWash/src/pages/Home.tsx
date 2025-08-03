import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Star, Shield, Clock, Users, LogIn, LogOut, Settings } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import './Home.css';

const Home: React.FC = () => {
  const { currentUser, openAuthModal, handleLogout } = useAuth();

  const features = [
    {
      icon: <Shield size={48} />,
      title: 'Качественные материалы',
      description: 'Используем только профессиональные средства для мойки автомобилей'
    },
    {
      icon: <Clock size={48} />,
      title: 'Быстро и качественно',
      description: 'Мойка автомобиля занимает от 15 до 45 минут в зависимости от выбранной услуги'
    },
    {
      icon: <Users size={48} />,
      title: 'Опытные мастера',
      description: 'Наши специалисты имеют многолетний опыт в сфере автомобильного сервиса'
    }
  ];

  const reviews = [
    {
      name: 'Александр Петров',
      rating: 5,
      text: 'Отличный сервис! Машина блестит как новая. Рекомендую всем!'
    },
    {
      name: 'Мария Сидорова',
      rating: 5,
      text: 'Быстро, качественно, недорого. Очень довольна результатом.'
    },
    {
      name: 'Дмитрий Козлов',
      rating: 5,
      text: 'Профессиональный подход к делу. Буду обращаться еще!'
    }
  ];

  return (
    <div className="home">
      {/* Hero Section */}
      <section className="hero">
        <div className="container">
          <div className="hero-content">
            <div className="hero-text">
              <h1 className="hero-title">
                Профессиональная <span className="text-gradient">мойка автомобилей</span>
              </h1>
              <p className="hero-subtitle">
                Современные технологии, качественные материалы и опытные мастера для безупречного результата
              </p>
              <div className="hero-buttons">
                <Link to="/booking" className="btn btn-primary">
                  Записаться на мойку
                  <ArrowRight size={20} />
                </Link>
                <Link to="/services" className="btn btn-secondary">
                  Наши услуги
                </Link>
                {currentUser ? (
                  <div className="auth-buttons">
                    {currentUser.role === 'admin' && (
                      <Link to="/admin" className="btn btn-admin">
                        <Settings size={16} />
                        Админка
                      </Link>
                    )}
                    <div className="user-info">
                      <span className="user-name">Привет, {currentUser.name || currentUser.username}!</span>
                    </div>
                    <button onClick={handleLogout} className="btn btn-logout">
                      <LogOut size={16} />
                      Выйти
                    </button>
                  </div>
                ) : (
                  <button 
                    onClick={openAuthModal} 
                    className="btn btn-login"
                  >
                    <LogIn size={16} />
                    Войти
                  </button>
                )}
              </div>
            </div>
            <div className="hero-image">
              <div className="hero-car">
                <div className="car-body"></div>
                <div className="car-window"></div>
                <div className="car-wheels">
                  <div className="wheel"></div>
                  <div className="wheel"></div>
                </div>
                <div className="water-drops">
                  {[...Array(10)].map((_, i) => (
                    <div key={i} className="water-drop" style={{ animationDelay: `${i * 0.1}s` }}></div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section className="section">
        <div className="container">
          <h2 className="section-title">Почему выбирают нас</h2>
          <p className="section-subtitle">
            Мы предлагаем лучшие условия для ухода за вашим автомобилем
          </p>
          <div className="grid grid-3">
            {features.map((feature, index) => (
              <div key={index} className="card feature-card fade-in">
                <div className="feature-icon">{feature.icon}</div>
                <h3 className="feature-title">{feature.title}</h3>
                <p className="feature-description">{feature.description}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Services Preview */}
      <section className="section gradient-bg">
        <div className="container">
          <h2 className="section-title" style={{ color: 'white' }}>
            Наши услуги
          </h2>
          <p className="section-subtitle" style={{ color: 'rgba(255,255,255,0.8)' }}>
            Полный спектр услуг по уходу за автомобилем
          </p>
          <div className="grid grid-2">
            <div className="service-preview-card">
              <h3>Мойка кузова</h3>
              <p>Тщательная мойка кузова с использованием профессиональных средств</p>
              <Link to="/services" className="btn btn-secondary">Подробнее</Link>
            </div>
            <div className="service-preview-card">
              <h3>Химчистка салона</h3>
              <p>Глубокая очистка салона от загрязнений и неприятных запахов</p>
              <Link to="/services" className="btn btn-secondary">Подробнее</Link>
            </div>
          </div>
        </div>
      </section>

      {/* Reviews Section */}
      <section className="section">
        <div className="container">
          <h2 className="section-title">Отзывы клиентов</h2>
          <p className="section-subtitle">
            Что говорят о нас наши довольные клиенты
          </p>
          <div className="grid grid-3">
            {reviews.map((review, index) => (
              <div key={index} className="card review-card fade-in">
                <div className="review-rating">
                  {[...Array(review.rating)].map((_, i) => (
                    <Star key={i} size={20} fill="#fbbf24" color="#fbbf24" />
                  ))}
                </div>
                <p className="review-text">{review.text}</p>
                <p className="review-author">{review.name}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="section gradient-bg-light">
        <div className="container">
          <div className="cta-content">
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

export default Home; 