import React, { useState, useEffect } from "react";
import { Link, useNavigate, useLocation } from 'react-router-dom';
import logo    from '../../assets/logo.png';
import profile from '../../assets/profile.png';
import "./Header.css";

export default function Header() {
  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [userRole, setUserRole]     = useState(null);
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    const checkAuth = () => {
      const token = localStorage.getItem('token');
      console.log('👤 Header: проверка токена в localStorage', token ? 'есть' : 'нет');
      setIsLoggedIn(!!token);
      try {
        const userStr = localStorage.getItem('user');
        if (userStr) {
          const user = JSON.parse(userStr);
          setUserRole(user.role);
        }
      } catch (e) {
        console.error('Ошибка парсинга user data');
      }
    };

    checkAuth();
    window.addEventListener('storage', checkAuth);
    return () => window.removeEventListener('storage', checkAuth);
  }, [location]);

  const handleLogout = async () => {
    console.log('👋 Выход из системы (Header)');
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    setIsLoggedIn(false);
    setUserRole(null);
    navigate('/login');
  };

  const isActive = (path) =>
    path === '/'
      ? location.pathname === '/'
      : location.pathname.startsWith(path);

  return (
    <header className="header">
      <div className="header-container">
        <div className="header-left">
          <Link to="/" className="logo">
            <img src={logo} alt="FinTrack логотип" className="logo-image" />
            <h2>FinTrack</h2>
          </Link>
        </div>

        <nav className="nav" aria-label="Основная навигация">
          <Link to="/" className={`nav-link ${isActive('/') ? 'nav-link-active' : ''}`}>
            Главная
          </Link>

          {isLoggedIn && (
            <Link to="/search" className={`nav-link ${isActive('/search') ? 'nav-link-active' : ''}`}>
              Поиск
            </Link>
          )}

          {isLoggedIn && (
            <Link to="/files" className={`nav-link ${isActive('/files') ? 'nav-link-active' : ''}`}>
              Файлы
            </Link>
          )}

          {/* Новая ссылка — Курсы валют */}
          {isLoggedIn && (
            <Link to="/currency" className={`nav-link ${isActive('/currency') ? 'nav-link-active' : ''}`}>
              Валюты
            </Link>
          )}

          {/* Админ панель — только для ADMIN (из старого Header) */}
          {isLoggedIn && userRole === 'ADMIN' && (
            <Link to="/admin" className={`nav-link ${isActive('/admin') ? 'nav-link-active' : ''}`}>
              Админ панель
            </Link>
          )}

          {!isLoggedIn ? (
            <>
              <Link to="/login"  className={`nav-link ${isActive('/login')  ? 'nav-link-active' : ''}`}>Войти</Link>
              <Link to="/signup" className={`nav-link ${isActive('/signup') ? 'nav-link-active' : ''}`}>Регистрация</Link>
            </>
          ) : (
            <button
              onClick={handleLogout}
              className="nav-link nav-logout-btn"
            >
              Выйти
            </button>
          )}
        </nav>

        {isLoggedIn && (
          <div className="header-right">
            <div className="user-avatar">
              <img src={profile} alt="Профиль пользователя" className="avatar-image" />
            </div>
          </div>
        )}
      </div>
    </header>
  );
}