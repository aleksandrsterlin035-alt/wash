import React from 'react';
import { Link } from 'react-router-dom';
import { Car, Phone, Mail, MapPin, Clock } from 'lucide-react';
import './Footer.css';

const Footer: React.FC = () => {
  return (
    <footer className="footer">
      <div className="container">
        <div className="footer-content">
          <div className="footer-section">
            <div className="footer-logo">
              <Car size={32} className="footer-logo-icon" />
              <span className="footer-logo-text">Автомойка</span>
            </div>
            <p className="footer-description">
              Профессиональная мойка автомобилей с использованием современных технологий и экологически чистых средств.
            </p>
          </div>

          <div className="footer-section">
            <h3 className="footer-title">Услуги</h3>
            <ul className="footer-links">
              <li><Link to="/services">Мойка кузова</Link></li>
              <li><Link to="/services">Химчистка салона</Link></li>
              <li><Link to="/services">Полировка</Link></li>
              <li><Link to="/services">Детейлинг</Link></li>
            </ul>
          </div>

          <div className="footer-section">
            <h3 className="footer-title">Контакты</h3>
            <div className="footer-contact">
              <div className="contact-item">
                <Phone size={20} />
                <span>+7 (999) 123-45-67</span>
              </div>
              <div className="contact-item">
                <Mail size={20} />
                <span>info@carwash.ru</span>
              </div>
              <div className="contact-item">
                <MapPin size={20} />
                <span>ул. Автомойкина, 123</span>
              </div>
            </div>
          </div>

          <div className="footer-section">
            <h3 className="footer-title">Режим работы</h3>
            <div className="footer-hours">
              <div className="hours-item">
                <Clock size={20} />
                <div>
                  <div>Пн-Пт: 8:00 - 22:00</div>
                  <div>Сб-Вс: 9:00 - 21:00</div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="footer-bottom">
          <p>&copy; 2024 Автомойка. Все права защищены.</p>
          <div className="footer-bottom-links">
            <Link to="/contact">Политика конфиденциальности</Link>
            <Link to="/contact">Условия использования</Link>
          </div>
        </div>
      </div>
    </footer>
  );
};

export default Footer; 