import React, { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Menu, X, Car, LogIn, LogOut, Settings } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import './Header.css';

const Header: React.FC = () => {
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const { currentUser, openAuthModal, handleLogout } = useAuth();
  const location = useLocation();

  const navItems = [
    { path: '/', label: 'Главная' },
    { path: '/services', label: 'Услуги' },
    { path: '/booking', label: 'Записаться' },
    { path: '/prices', label: 'Цены' },
    { path: '/contact', label: 'Контакты' },
  ];

  const toggleMenu = () => {
    setIsMenuOpen(!isMenuOpen);
  };

  return (
    <header className="header">
      <div className="container">
        <div className="header-content">
          <Link to="/" className="logo">
            <Car size={32} className="logo-icon" />
            <span className="logo-text">Автомойка</span>
          </Link>

          <nav 
            className={`nav ${isMenuOpen ? 'nav-open' : ''}`}
            onClick={(e) => {
              // Закрываем меню при клике на nav (но не на его содержимое)
              if (e.target === e.currentTarget) {
                setIsMenuOpen(false);
              }
            }}
          >
            {navItems.map((item) => (
              <Link
                key={item.path}
                to={item.path}
                className={`nav-link ${location.pathname === item.path ? 'active' : ''}`}
                onClick={() => setIsMenuOpen(false)}
              >
                {item.label}
              </Link>
            ))}
            
            {/* Auth buttons */}
            {currentUser ? (
              <div className="auth-nav">
                {currentUser.role === 'admin' && (
                  <Link 
                    to="/admin" 
                    className="nav-link admin-link"
                    onClick={() => setIsMenuOpen(false)}
                  >
                    <Settings size={16} />
                    Админка
                  </Link>
                )}
                <span className="user-greeting">
                  Привет, {currentUser.name || currentUser.username}!
                </span>
                <button 
                  onClick={() => {
                    handleLogout();
                    setIsMenuOpen(false); // Закрываем мобильное меню
                  }} 
                  className="nav-link logout-btn"
                >
                  <LogOut size={16} />
                  Выйти
                </button>
              </div>
            ) : (
              <button 
                onClick={() => {
                  openAuthModal();
                  setIsMenuOpen(false); // Закрываем мобильное меню
                }} 
                className="nav-link login-link"
              >
                <LogIn size={16} />
                Войти
              </button>
            )}
          </nav>

          <button className="mobile-menu-btn" onClick={toggleMenu}>
            {isMenuOpen ? <X size={24} /> : <Menu size={24} />}
          </button>
        </div>
      </div>
    </header>
  );
};

export default Header; 