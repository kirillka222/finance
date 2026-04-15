// 5.2. Централизованное хранение состояния аутентификации
// AuthContext.jsx - это "общая коробка", где хранятся данные о пользователе

import React, { createContext, useState, useContext, useEffect, useCallback } from 'react';
import { authAPI } from '../services/api';

const AuthContext = createContext();

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  // 👇 Функция принудительного выхода
  const forceLogout = useCallback((reason) => {
    console.log(`🚨 Принудительный выход: ${reason}`);
    localStorage.removeItem('token');
    setUser(null);
    
    // Принудительный редирект
    if (window.location.pathname !== '/login') {
      console.log('🔄 Редирект на /login');
      
      // Пробуем разные способы
      try {
        window.location.href = '/login';
      } catch (e) {
        window.location.replace('/login');
      }
    }
  }, []);

  // 👇 Проверка токена на валидность символов
  const validateTokenChars = useCallback(() => {
    const token = localStorage.getItem('token');
    if (!token) return true;
    
    for (let i = 0; i < token.length; i++) {
      const code = token.charCodeAt(i);
      if (code > 255) {
        console.log(`❌ Токен содержит недопустимый символ: ${token[i]} (code: ${code})`);
        forceLogout('Токен поврежден');
        return false;
      }
    }
    return true;
  }, [forceLogout]);

  // 👇 Проверка валидности токена
  const checkTokenValidity = useCallback(() => {
    const token = localStorage.getItem('token');
    if (!token) {
      if (user) forceLogout('Токен отсутствует');
      return false;
    }
    
    // Проверка формата JWT (три части, разделенные точками)
    const parts = token.split('.');
    if (parts.length !== 3) {
      console.log('❌ Невалидный формат JWT токена');
      forceLogout('Невалидный формат токена');
      return false;
    }
    
    // Проверка символов
    return validateTokenChars();
  }, [user, forceLogout, validateTokenChars]);

  // 5.5. При запуске приложения проверяем
  useEffect(() => {
    checkAuth();
  }, []);

  // 👇 Периодическая проверка токена (каждые 30 секунд)
  useEffect(() => {
    if (!user) return;
    
    const interval = setInterval(() => {
      console.log('🔄 Периодическая проверка токена...');
      checkTokenValidity();
    }, 30000); // 30 секунд
    
    return () => clearInterval(interval);
  }, [user, checkTokenValidity]);

  // 👇 Проверка при фокусе окна
  useEffect(() => {
    const handleFocus = () => {
      console.log('👀 Фокус на окне - проверка токена');
      checkTokenValidity();
      
      // Дополнительно проверяем на сервере если есть токен
      const token = localStorage.getItem('token');
      if (token && user) {
        authAPI.getMe().catch(() => {
          forceLogout('Ошибка проверки сессии');
        });
      }
    };

    window.addEventListener('focus', handleFocus);
    return () => window.removeEventListener('focus', handleFocus);
  }, [user, forceLogout, checkTokenValidity]);

  // 👇 Слежение за изменениями в localStorage
  useEffect(() => {
    const handleStorageChange = (e) => {
      if (e.key === 'token') {
        console.log('🔄 Изменение токена в localStorage:', e.newValue ? 'установлен' : 'удален');
        
        if (!e.newValue && user) {
          // Токен удален
          forceLogout('Токен удален в другой вкладке');
        } else if (e.newValue && !user) {
          // Токен появился - проверяем
          checkAuth();
        } else if (e.newValue && user) {
          // Токен изменился - проверяем валидность
          checkTokenValidity();
        }
      }
    };

    window.addEventListener('storage', handleStorageChange);
    return () => window.removeEventListener('storage', handleStorageChange);
  }, [user, forceLogout, checkTokenValidity]);

  // Проверка авторизации
  const checkAuth = async () => {
    const token = localStorage.getItem('token');
    
    if (!token) {
      setLoading(false);
      return;
    }

    // Проверка формата токена
    if (!checkTokenValidity()) {
      setLoading(false);
      return;
    }

    try {
      console.log('🔍 Проверка сессии...');
      const userData = await authAPI.getMe();
      setUser(userData);
      console.log('✅ Сессия активна:', userData.username);
    } catch (error) {
      console.error('❌ Сессия недействительна:', error);
      forceLogout('Ошибка проверки сессии');
    } finally {
      setLoading(false);
    }
  };

  // 5.1. Функция для входа
  const login = async (username, password) => {
    try {
      const response = await authAPI.login(username, password);
      localStorage.setItem('token', response.access_token);
      
      const userData = await authAPI.getMe();
      setUser(userData);
      
      console.log('✅ Успешный вход:', userData.username);
      return userData;
    } catch (error) {
      console.error('❌ Ошибка входа:', error);
      throw error;
    }
  };

  // 5.1. Функция выхода
  const logout = async () => {
    try {
      if (localStorage.getItem('token')) {
        await authAPI.logout().catch(() => {});
      }
    } finally {
      forceLogout('Пользователь вышел');
    }
  };

  // 5.3. Обновление токена
  const refreshToken = async () => {
    try {
      const userData = await authAPI.getMe();
      setUser(userData);
      return true;
    } catch (error) {
      console.error('❌ Не удалось обновить токен');
      forceLogout('Ошибка обновления токена');
      return false;
    }
  };

  // 5.4. Проверка ролей
  const hasRole = (roles) => {
    if (!user) return false;
    return roles.includes(user.role);
  };

  const value = {
    user,
    loading,
    isAuthenticated: !!user,
    login,
    logout,
    hasRole,
    refreshToken,
    forceLogout // Экспортируем для использования в компонентах
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};