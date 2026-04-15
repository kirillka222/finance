import React from 'react';
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Routes, Route, Navigate } from 'react-router-dom';

// 3.3. Проверка защиты маршрутов

const isAuthenticated = () => !!localStorage.getItem('token');

const ProtectedRoute = ({ children }) => {
  if (!isAuthenticated()) return <Navigate to="/login" />;
  return children;
};

const PrivatePage  = () => <div>Личная страница</div>;
const LoginPage    = () => <div>Страница входа</div>;

const renderWithRouter = (initialPath, token = null) => {
  if (token) localStorage.setItem('token', token);
  else localStorage.removeItem('token');

  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/private" element={
          <ProtectedRoute><PrivatePage /></ProtectedRoute>
        } />
      </Routes>
    </MemoryRouter>
  );
};

describe('ProtectedRoute', () => {
  afterEach(() => localStorage.clear());

  test('3.3. без токена перенаправляет на /login', () => {
    renderWithRouter('/private', null);
    expect(screen.getByText('Страница входа')).toBeInTheDocument();
    expect(screen.queryByText('Личная страница')).not.toBeInTheDocument();
  });

  test('3.3. с токеном показывает защищённую страницу', () => {
    renderWithRouter('/private', 'valid-token');
    expect(screen.getByText('Личная страница')).toBeInTheDocument();
    expect(screen.queryByText('Страница входа')).not.toBeInTheDocument();
  });
});``