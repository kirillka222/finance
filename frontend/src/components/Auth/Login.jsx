import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../../contexts/AuthContext';
import SEO from '../SEO/SEO';
import './Login.css';




function Login() {
  const [formData, setFormData] = useState({
    username: '',
    password: ''
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const navigate = useNavigate();
  const { login } = useAuth();

  const handleChange = (e) => {
    setFormData({
      ...formData,
      [e.target.name]: e.target.value
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError('');

    try {
      console.log('🔄 Отправка запроса на авторизацию...');
      await login(formData.username, formData.password);
      console.log('✅ Авторизация успешна!');
      navigate('/');
    } catch (error) {
      console.error('❌ Ошибка входа:', error);
      setError('Неверный логин или пароль');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-container">
      {/* Единственное добавление — SEO мета-теги */}
      <SEO
        title="Вход в систему"
        description="Войдите в FinTrack для управления личными финансами"
        canonical="/login"
      />

      <div className="auth-form">
        <h1>Вход в систему</h1>

        {error && (
          <div style={{
            color: 'red',
            marginBottom: '15px',
            textAlign: 'center',
            padding: '10px',
            backgroundColor: '#ffe6e6',
            borderRadius: '5px'
          }}>
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label>Логин</label>
            <input
              type="text"
              name="username"
              value={formData.username}
              onChange={handleChange}
              placeholder="Введите ваш логин"
              required
              disabled={loading}
            />
          </div>

          <div className="form-group">
            <label>Пароль</label>
            <input
              type="password"
              name="password"
              value={formData.password}
              onChange={handleChange}
              placeholder="Введите ваш пароль"
              required
              disabled={loading}
            />
          </div>

          <button type="submit" className="auth-button" disabled={loading}>
            {loading ? 'Вход...' : 'Войти'}
          </button>
        </form>

        <p className="auth-link">
          Нет аккаунта? <Link to="/signup">Зарегистрируйтесь</Link>
        </p>
      </div>
    </div>
  );
}

export default Login;