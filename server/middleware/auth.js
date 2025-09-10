const jwt = require('jsonwebtoken');

const JWT_SECRET = process.env.JWT_SECRET || 'your-secret-key-change-in-production';

// Middleware для проверки JWT токена
const authenticateToken = (req, res, next) => {
  const authHeader = req.headers['authorization'];
  const token = authHeader && authHeader.split(' ')[1]; // Bearer TOKEN

  if (!token) {
    return res.status(401).json({ error: 'Токен доступа не предоставлен' });
  }

  jwt.verify(token, JWT_SECRET, (err, user) => {
    if (err) {
      return res.status(403).json({ error: 'Недействительный токен' });
    }
    req.user = user;
    next();
  });
};

// Middleware для проверки роли админа
const requireAdmin = (req, res, next) => {
  if (!req.user || req.user.role !== 'admin') {
    return res.status(403).json({ error: 'Доступ запрещен. Требуются права администратора.' });
  }
  next();
};

// Middleware для проверки роли пользователя (админ или обычный пользователь)
const requireUser = (req, res, next) => {
  if (!req.user || (req.user.role !== 'admin' && req.user.role !== 'user')) {
    return res.status(403).json({ error: 'Доступ запрещен. Требуется авторизация.' });
  }
  next();
};

module.exports = {
  authenticateToken,
  requireAdmin,
  requireUser,
  JWT_SECRET
}; 