import React, { useState } from 'react';
import { toast } from 'react-hot-toast';
import { X, User, Lock, Eye, EyeOff, Mail, Phone, Car } from 'lucide-react';
import './AuthModal.css';

interface AuthModalProps {
  isOpen: boolean;
  onClose: () => void;
  onLogin: (userData: any) => void;
}

interface LoginForm {
  username: string;
  password: string;
}

interface RegisterForm {
  username: string;
  password: string;
  email: string;
  name: string;
  phone: string;
  carModel: string;
  carNumber: string;
}

const AuthModal: React.FC<AuthModalProps> = ({ isOpen, onClose, onLogin }) => {
  const [isLoginMode, setIsLoginMode] = useState(true);
  const [formData, setFormData] = useState<LoginForm | RegisterForm>({
    username: '',
    password: ''
  });
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
  };

  const switchMode = () => {
    setIsLoginMode(!isLoginMode);
    setFormData({
      username: '',
      password: '',
      ...(isLoginMode ? { 
        email: '', 
        name: '', 
        phone: '', 
        carModel: '', 
        carNumber: ''
      } : {})
    });
    setShowPassword(false);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);

    try {
      const endpoint = isLoginMode ? '/api/auth/login' : '/api/auth/register';
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(formData)
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.error || `Ошибка ${isLoginMode ? 'входа' : 'регистрации'}`);
      }

      const data = await response.json();
      
      if (isLoginMode) {
        // Вход - сохраняем токен
        localStorage.setItem('adminToken', data.token);
        localStorage.setItem('adminUser', JSON.stringify(data.user));
        toast.success('Вход выполнен успешно!');
        onLogin(data.user);
        onClose();
      } else {
        // Регистрация - показываем сообщение и переключаемся на вход
        toast.success('Регистрация успешна! Теперь войдите в систему.');
        setIsLoginMode(true);
        setFormData({ username: '', password: '' });
        setIsSubmitting(false);
        return;
      }
      
      // Очищаем форму
      setFormData({ username: '', password: '' });
    } catch (error) {
      console.error(`Ошибка ${isLoginMode ? 'входа' : 'регистрации'}:`, error);
      toast.error(error instanceof Error ? error.message : `Ошибка ${isLoginMode ? 'входа' : 'регистрации'}. Проверьте данные.`);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleClose = () => {
    setFormData({ 
      username: '', 
      password: '',
      ...(isLoginMode ? {} : { 
        email: '', 
        name: '', 
        phone: '', 
        carModel: '', 
        carNumber: '' 
      })
    });
    setShowPassword(false);
    setIsLoginMode(true);
    onClose();
  };

  if (!isOpen) return null;

  return (
    <div className="auth-modal-overlay" onClick={handleClose}>
      <div className="auth-modal" onClick={(e) => e.stopPropagation()}>
        <div className="auth-modal-header">
          <h2>{isLoginMode ? 'Вход в систему' : 'Регистрация'}</h2>
          <button className="auth-modal-close" onClick={handleClose}>
            <X size={24} />
          </button>
        </div>

          <form onSubmit={handleSubmit} className="auth-modal-form">
            {!isLoginMode && (
              <>
                <div className="form-group">
                  <label htmlFor="name">
                    <User size={16} />
                    Полное имя
                  </label>
                  <input
                    type="text"
                    id="name"
                    name="name"
                    value={(formData as RegisterForm).name || ''}
                    onChange={handleInputChange}
                    required
                    placeholder="Введите ваше полное имя"
                    disabled={isSubmitting}
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="email">
                    <Mail size={16} />
                    Email
                  </label>
                  <input
                    type="email"
                    id="email"
                    name="email"
                    value={(formData as RegisterForm).email || ''}
                    onChange={handleInputChange}
                    required
                    placeholder="Введите ваш email"
                    disabled={isSubmitting}
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="phone">
                    <Phone size={16} />
                    Телефон
                  </label>
                  <input
                    type="tel"
                    id="phone"
                    name="phone"
                    value={(formData as RegisterForm).phone || ''}
                    onChange={handleInputChange}
                    required
                    placeholder="+7 (999) 123-45-67"
                    disabled={isSubmitting}
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="carModel">
                    <Car size={16} />
                    Модель автомобиля
                  </label>
                  <input
                    type="text"
                    id="carModel"
                    name="carModel"
                    value={(formData as RegisterForm).carModel || ''}
                    onChange={handleInputChange}
                    required
                    placeholder="Например: Toyota Camry"
                    disabled={isSubmitting}
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="carNumber">
                    <Car size={16} />
                    Номер автомобиля
                  </label>
                  <input
                    type="text"
                    id="carNumber"
                    name="carNumber"
                    value={(formData as RegisterForm).carNumber || ''}
                    onChange={handleInputChange}
                    required
                    placeholder="А123БВ77"
                    disabled={isSubmitting}
                  />
                </div>
              </>
            )}

            <div className="form-group">
              <label htmlFor="username">
                <User size={16} />
                Имя пользователя
              </label>
              <input
                type="text"
                id="username"
                name="username"
                value={formData.username}
                onChange={handleInputChange}
                required
                placeholder="Введите имя пользователя"
                disabled={isSubmitting}
              />
            </div>

            <div className="form-group">
              <label htmlFor="password">
                <Lock size={16} />
                Пароль
              </label>
              <div className="password-input">
                <input
                  type={showPassword ? 'text' : 'password'}
                  id="password"
                  name="password"
                  value={formData.password}
                  onChange={handleInputChange}
                  required
                  placeholder={isLoginMode ? "Введите пароль" : "Минимум 6 символов"}
                  disabled={isSubmitting}
                />
                <button
                  type="button"
                  className="password-toggle"
                  onClick={() => setShowPassword(!showPassword)}
                  disabled={isSubmitting}
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              className="auth-modal-btn"
              disabled={isSubmitting}
            >
              {isSubmitting ? (isLoginMode ? 'Вход...' : 'Регистрация...') : (isLoginMode ? 'Войти' : 'Зарегистрироваться')}
            </button>
          </form>

          <div className="auth-modal-footer">
            <div className="mode-switch">
              <button 
                type="button" 
                className="mode-switch-btn"
                onClick={switchMode}
              >
                {isLoginMode ? 'Создать аккаунт' : 'Уже есть аккаунт?'}
              </button>
            </div>
            
            {isLoginMode && (
              <p className="demo-credentials">
                <strong>Демо данные:</strong><br />
                Админ: <code>admin</code> / <code>admin123</code><br />
                Пользователь: <code>user</code> / <code>user123</code>
              </p>
            )}
          </div>
      </div>
    </div>
  );
};

export default AuthModal; 