import React, { useState, useEffect } from 'react';
import { 
  Calendar, 
  Clock, 
  User, 
  Phone, 
  Car, 
  CheckCircle, 
  X, 
  Search,
  Filter,
  Eye,
  Trash2,
  LogOut,
  MessageSquare,
  BarChart3,
  Settings
} from 'lucide-react';
import './Admin.css';

interface Booking {
  id: string;
  name: string;
  phone: string;
  email: string;
  carModel: string;
  carNumber: string;
  service: string;
  date: string;
  time: string;
  status: 'pending' | 'confirmed' | 'completed' | 'cancelled';
  notes: string;
  createdAt: string;
  finalPrice?: number;
  chatId?: string;
}

interface ContactMessage {
  id: string;
  name: string;
  email: string;
  phone: string;
  subject: string;
  message: string;
  status: string;
  createdAt: string;
}

const Admin: React.FC = () => {
  const [bookings, setBookings] = useState<Booking[]>([]);
  const [contactMessages, setContactMessages] = useState<ContactMessage[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // API конфигурация - используем прокси
  const API_BASE_URL = '/api';

  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [selectedBooking, setSelectedBooking] = useState<Booking | null>(null);
  const [activeTab, setActiveTab] = useState<string>('bookings');

  const serviceNames: { [key: string]: string } = {
    'basic-wash': 'Базовая мойка',
    'premium-wash': 'Премиум мойка',
    'interior-cleaning': 'Химчистка салона',
    'polishing': 'Полировка кузова',
    'detailing': 'Детейлинг',
    'express-wash': 'Экспресс мойка'
  };

  const statusLabels: { [key: string]: string } = {
    pending: 'Ожидает подтверждения',
    confirmed: 'Подтверждено',
    completed: 'Завершено',
    cancelled: 'Отменено'
  };

  const statusColors: { [key: string]: string } = {
    pending: '#f59e0b',
    confirmed: '#3b82f6',
    completed: '#10b981',
    cancelled: '#ef4444'
  };

  // Загрузка данных с API
  useEffect(() => {
    fetchBookings();
    fetchContactMessages();
  }, []);

  const fetchContactMessages = async () => {
    try {
      const token = localStorage.getItem('adminToken');
      if (!token) {
        throw new Error('Токен не найден');
      }
      
      const response = await fetch(`${API_BASE_URL}/contact`, {
        headers: {
          'Authorization': `Bearer ${token}`
        }
      });
      
      if (!response.ok) {
        if (response.status === 401 || response.status === 403) {
          localStorage.removeItem('adminToken');
          localStorage.removeItem('adminUser');
          window.location.href = '/login';
          return;
        }
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      
      const data = await response.json();
      setContactMessages(data);
    } catch (err) {
      console.error('Ошибка при загрузке контактных сообщений:', err);
    }
  };

  const fetchBookings = async () => {
    try {
      setLoading(true);
      setError(null);
      
      const token = localStorage.getItem('adminToken');
      if (!token) {
        throw new Error('Токен не найден');
      }
      
      console.log('Запрос к API:', `${API_BASE_URL}/bookings`);
      const response = await fetch(`${API_BASE_URL}/bookings`, {
        headers: {
          'Authorization': `Bearer ${token}`
        }
      });
      
      if (!response.ok) {
        if (response.status === 401 || response.status === 403) {
          localStorage.removeItem('adminToken');
          localStorage.removeItem('adminUser');
          window.location.href = '/login';
          return;
        }
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      
      const data = await response.json();
      setBookings(data);
    } catch (err) {
      console.error('Ошибка при загрузке заявок:', err);
      setError('Не удалось загрузить заявки. Проверьте подключение к серверу.');
    } finally {
      setLoading(false);
    }
  };

  const updateBookingStatus = async (id: string, status: Booking['status']) => {
    try {
      const token = localStorage.getItem('adminToken');
      if (!token) {
        throw new Error('Токен не найден');
      }

      const response = await fetch(`${API_BASE_URL}/bookings/${id}/status`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({ status })
      });

      if (!response.ok) {
        if (response.status === 401 || response.status === 403) {
          localStorage.removeItem('adminToken');
          localStorage.removeItem('adminUser');
          window.location.href = '/login';
          return;
        }
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      // Обновляем локальное состояние
      setBookings(prev => prev.map(booking => 
        booking.id === id ? { ...booking, status } : booking
      ));
    } catch (err) {
      console.error('Ошибка при обновлении статуса:', err);
      alert('Не удалось обновить статус заявки');
    }
  };

  const deleteBooking = async (id: string) => {
    if (!window.confirm('Вы уверены, что хотите удалить эту заявку?')) {
      return;
    }

    try {
      const token = localStorage.getItem('adminToken');
      if (!token) {
        throw new Error('Токен не найден');
      }

      const response = await fetch(`${API_BASE_URL}/bookings/${id}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${token}`
        }
      });

      if (!response.ok) {
        if (response.status === 401 || response.status === 403) {
          localStorage.removeItem('adminToken');
          localStorage.removeItem('adminUser');
          window.location.href = '/login';
          return;
        }
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      // Удаляем из локального состояния
      setBookings(prev => prev.filter(booking => booking.id !== id));
    } catch (err) {
      console.error('Ошибка при удалении заявки:', err);
      alert('Не удалось удалить заявку');
    }
  };

  const filteredBookings = bookings.filter(booking => {
    const matchesSearch = 
      booking.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      booking.phone.includes(searchTerm) ||
      booking.carModel.toLowerCase().includes(searchTerm.toLowerCase()) ||
      booking.carNumber.toLowerCase().includes(searchTerm.toLowerCase());
    
    const matchesStatus = statusFilter === 'all' || booking.status === statusFilter;
    
    return matchesSearch && matchesStatus;
  });

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString('ru-RU', {
      year: 'numeric',
      month: 'long',
      day: 'numeric'
    });
  };

  const formatTime = (timeString: string) => {
    return timeString;
  };

  const handleLogout = () => {
    localStorage.removeItem('adminToken');
    localStorage.removeItem('adminUser');
    window.location.href = '/login';
  };

  return (
    <div className="admin">
      {/* Header */}
      <section className="admin-hero">
        <div className="container">
          <div className="admin-hero-content">
            <div className="admin-header">
              <div>
                <h1 className="admin-hero-title">
                  Админ <span className="text-gradient">панель</span>
                </h1>
                <p className="admin-hero-subtitle">
                  Управление записями и заказами
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Admin Content */}
      <section className="section">
        <div className="container">
          {/* Tabs Navigation */}
          <div className="admin-tabs">
            <button 
              className={`tab-btn ${activeTab === 'bookings' ? 'active' : ''}`}
              onClick={() => setActiveTab('bookings')}
            >
              <Calendar size={20} />
              Заявки ({bookings.length})
            </button>
            <button 
              className={`tab-btn ${activeTab === 'contacts' ? 'active' : ''}`}
              onClick={() => setActiveTab('contacts')}
            >
              <MessageSquare size={20} />
              Сообщения ({contactMessages.length})
            </button>
            <button 
              className={`tab-btn ${activeTab === 'stats' ? 'active' : ''}`}
              onClick={() => setActiveTab('stats')}
            >
              <BarChart3 size={20} />
              Статистика
            </button>
            <button 
              className={`tab-btn ${activeTab === 'auth' ? 'active' : ''}`}
              onClick={() => setActiveTab('auth')}
            >
              <Settings size={20} />
              Авторизация
            </button>
          </div>

          {/* Tab Content */}
          {activeTab === 'bookings' && (
            <div>
              {/* Loading and Error States */}
              {loading && (
                <div className="loading-state">
                  <div className="loading-spinner"></div>
                  <p>Загрузка заявок...</p>
                </div>
              )}

              {error && (
                <div className="error-state">
                  <p>{error}</p>
                  <button onClick={fetchBookings} className="btn btn-primary">
                    Попробовать снова
                  </button>
                </div>
              )}

              {!loading && !error && (
                <div>
              {/* Stats */}
              <div className="stats-grid">
            <div className="stat-card">
              <h3>Всего записей</h3>
              <p className="stat-number">{bookings.length}</p>
            </div>
            <div className="stat-card">
              <h3>Ожидают подтверждения</h3>
              <p className="stat-number">{bookings.filter(b => b.status === 'pending').length}</p>
            </div>
            <div className="stat-card">
              <h3>Подтверждено</h3>
              <p className="stat-number">{bookings.filter(b => b.status === 'confirmed').length}</p>
            </div>
            <div className="stat-card">
              <h3>Завершено</h3>
              <p className="stat-number">{bookings.filter(b => b.status === 'completed').length}</p>
            </div>
          </div>

          {/* Filters */}
          <div className="filters">
            <div className="search-box">
              <Search size={20} />
              <input
                type="text"
                placeholder="Поиск по имени, телефону или автомобилю..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
              />
            </div>
            
            <div className="filter-box">
              <Filter size={20} />
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
              >
                <option value="all">Все статусы</option>
                <option value="pending">Ожидает подтверждения</option>
                <option value="confirmed">Подтверждено</option>
                <option value="completed">Завершено</option>
                <option value="cancelled">Отменено</option>
              </select>
            </div>
          </div>

          {/* Bookings Table */}
          <div className="bookings-table-container">
            <table className="bookings-table">
              <thead>
                <tr>
                  <th>Клиент</th>
                  <th>Автомобиль</th>
                  <th>Услуга</th>
                  <th>Дата и время</th>
                  <th>Статус</th>
                  <th>Действия</th>
                </tr>
              </thead>
              <tbody>
                {filteredBookings.map((booking) => (
                  <tr key={booking.id}>
                    <td>
                      <div className="client-info">
                        <div className="client-name">{booking.name}</div>
                        <div className="client-contact">
                          <Phone size={14} />
                          {booking.phone}
                        </div>
                      </div>
                    </td>
                    <td>
                      <div className="car-info">
                        <div className="car-model">{booking.carModel}</div>
                        <div className="car-number">{booking.carNumber}</div>
                      </div>
                    </td>
                    <td>{serviceNames[booking.service]}</td>
                    <td>
                      <div className="datetime-info">
                        <div className="date">
                          <Calendar size={14} />
                          {formatDate(booking.date)}
                        </div>
                        <div className="time">
                          <Clock size={14} />
                          {formatTime(booking.time)}
                        </div>
                      </div>
                    </td>
                    <td>
                      <span 
                        className="status-badge"
                        style={{ backgroundColor: statusColors[booking.status] }}
                      >
                        {statusLabels[booking.status]}
                      </span>
                    </td>
                    <td>
                      <div className="actions">
                        <button
                          className="action-btn view-btn"
                          onClick={() => setSelectedBooking(booking)}
                          title="Просмотр"
                        >
                          <Eye size={16} />
                        </button>
                        <button
                          className="action-btn delete-btn"
                          onClick={() => deleteBooking(booking.id)}
                          title="Удалить"
                        >
                          <Trash2 size={16} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {filteredBookings.length === 0 && (
            <div className="no-bookings">
              <p>Записи не найдены</p>
            </div>
          )}
                </div>
              )}
            </div>
          )}

          {/* Contacts Tab */}
          {activeTab === 'contacts' && (
            <div className="contacts-section">
              <h2>Контактные сообщения</h2>
              {contactMessages.length === 0 ? (
                <div className="no-messages">
                  <p>Сообщения не найдены</p>
                </div>
              ) : (
                <div className="messages-table-container">
                  <table className="messages-table">
                    <thead>
                      <tr>
                        <th>Отправитель</th>
                        <th>Тема</th>
                        <th>Email</th>
                        <th>Дата</th>
                        <th>Статус</th>
                        <th>Действия</th>
                      </tr>
                    </thead>
                    <tbody>
                      {contactMessages.map((message) => (
                        <tr key={message.id}>
                          <td>
                            <div className="sender-info">
                              <div className="sender-name">{message.name}</div>
                              {message.phone && (
                                <div className="sender-phone">{message.phone}</div>
                              )}
                            </div>
                          </td>
                          <td>{message.subject}</td>
                          <td>{message.email}</td>
                          <td>{formatDate(message.createdAt)}</td>
                          <td>
                            <span className={`status-badge ${message.status}`}>
                              {message.status === 'new' ? 'Новое' : message.status}
                            </span>
                          </td>
                          <td>
                            <button
                              className="action-btn view-btn"
                              onClick={() => alert(`Сообщение: ${message.message}`)}
                              title="Просмотреть"
                            >
                              <Eye size={16} />
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {/* Stats Tab */}
          {activeTab === 'stats' && (
            <div className="stats-section">
              <h2>Статистика</h2>
              <div className="stats-grid">
                <div className="stat-card">
                  <h3>Всего записей</h3>
                  <p className="stat-number">{bookings.length}</p>
                </div>
                <div className="stat-card">
                  <h3>Ожидают подтверждения</h3>
                  <p className="stat-number">{bookings.filter(b => b.status === 'pending').length}</p>
                </div>
                <div className="stat-card">
                  <h3>Подтверждено</h3>
                  <p className="stat-number">{bookings.filter(b => b.status === 'confirmed').length}</p>
                </div>
                <div className="stat-card">
                  <h3>Завершено</h3>
                  <p className="stat-number">{bookings.filter(b => b.status === 'completed').length}</p>
                </div>
                <div className="stat-card">
                  <h3>Отменено</h3>
                  <p className="stat-number">{bookings.filter(b => b.status === 'cancelled').length}</p>
                </div>
                <div className="stat-card">
                  <h3>Сообщений</h3>
                  <p className="stat-number">{contactMessages.length}</p>
                </div>
              </div>
            </div>
          )}

          {/* Auth Tab */}
          {activeTab === 'auth' && (
            <div className="auth-section">
              <h2>Управление авторизацией</h2>
              <div className="auth-info">
                <div className="auth-card">
                  <h3>Текущая сессия</h3>
                  <div className="session-info">
                    <p><strong>Пользователь:</strong> {JSON.parse(localStorage.getItem('adminUser') || '{}').username || 'Неизвестно'}</p>
                    <p><strong>Роль:</strong> {JSON.parse(localStorage.getItem('adminUser') || '{}').role || 'Неизвестно'}</p>
                    <p><strong>Токен активен:</strong> {localStorage.getItem('adminToken') ? 'Да' : 'Нет'}</p>
                  </div>
                  <button onClick={handleLogout} className="btn btn-danger">
                    <LogOut size={16} />
                    Выйти из системы
                  </button>
                </div>
                
                <div className="auth-card">
                  <h3>Информация о безопасности</h3>
                  <ul className="security-info">
                    <li>JWT токены истекают через 24 часа</li>
                    <li>Все запросы к API защищены аутентификацией</li>
                    <li>Пароли хешируются с помощью bcrypt</li>
                    <li>Автоматический выход при истечении токена</li>
                  </ul>
                </div>
              </div>
            </div>
          )}
        </div>
      </section>

      {/* Booking Details Modal */}
      {selectedBooking && (
        <div className="modal-overlay" onClick={() => setSelectedBooking(null)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h2>Детали записи</h2>
              <button 
                className="close-btn"
                onClick={() => setSelectedBooking(null)}
              >
                <X size={24} />
              </button>
            </div>
            
            <div className="modal-body">
              <div className="detail-group">
                <h3>Информация о клиенте</h3>
                <div className="detail-item">
                  <span className="label">Имя:</span>
                  <span className="value">{selectedBooking.name}</span>
                </div>
                <div className="detail-item">
                  <span className="label">Телефон:</span>
                  <span className="value">{selectedBooking.phone}</span>
                </div>
                <div className="detail-item">
                  <span className="label">Email:</span>
                  <span className="value">{selectedBooking.email}</span>
                </div>
              </div>

              <div className="detail-group">
                <h3>Информация об автомобиле</h3>
                <div className="detail-item">
                  <span className="label">Модель:</span>
                  <span className="value">{selectedBooking.carModel}</span>
                </div>
                <div className="detail-item">
                  <span className="label">Номер:</span>
                  <span className="value">{selectedBooking.carNumber}</span>
                </div>
              </div>

              <div className="detail-group">
                <h3>Детали заказа</h3>
                <div className="detail-item">
                  <span className="label">Услуга:</span>
                  <span className="value">{serviceNames[selectedBooking.service]}</span>
                </div>
                <div className="detail-item">
                  <span className="label">Дата:</span>
                  <span className="value">{formatDate(selectedBooking.date)}</span>
                </div>
                <div className="detail-item">
                  <span className="label">Время:</span>
                  <span className="value">{formatTime(selectedBooking.time)}</span>
                </div>
                <div className="detail-item">
                  <span className="label">Статус:</span>
                  <span 
                    className="value status-badge"
                    style={{ backgroundColor: statusColors[selectedBooking.status] }}
                  >
                    {statusLabels[selectedBooking.status]}
                  </span>
                </div>
                {selectedBooking.notes && (
                  <div className="detail-item">
                    <span className="label">Примечания:</span>
                    <span className="value">{selectedBooking.notes}</span>
                  </div>
                )}
              </div>

              <div className="detail-group">
                <h3>Управление статусом</h3>
                <div className="status-actions">
                  <button
                    className={`status-btn ${selectedBooking.status === 'pending' ? 'active' : ''}`}
                    onClick={() => updateBookingStatus(selectedBooking.id, 'pending')}
                  >
                    Ожидает
                  </button>
                  <button
                    className={`status-btn ${selectedBooking.status === 'confirmed' ? 'active' : ''}`}
                    onClick={() => updateBookingStatus(selectedBooking.id, 'confirmed')}
                  >
                    Подтвердить
                  </button>
                  <button
                    className={`status-btn ${selectedBooking.status === 'completed' ? 'active' : ''}`}
                    onClick={() => updateBookingStatus(selectedBooking.id, 'completed')}
                  >
                    Завершить
                  </button>
                  <button
                    className={`status-btn ${selectedBooking.status === 'cancelled' ? 'active' : ''}`}
                    onClick={() => updateBookingStatus(selectedBooking.id, 'cancelled')}
                  >
                    Отменить
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default Admin; 