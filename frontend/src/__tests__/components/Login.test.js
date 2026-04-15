import React from 'react';
import { render, screen, waitFor, act } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';

const mockLogin = jest.fn();
const mockNavigate = jest.fn();

jest.mock('react-router-dom', () => ({
  ...jest.requireActual('react-router-dom'),
  useNavigate: () => mockNavigate,
  Link: ({ children, to }) => <a href={to}>{children}</a>
}));

jest.mock('../../contexts/AuthContext', () => ({
  useAuth: () => ({ login: mockLogin })
}));

import Login from '../../components/Auth/Login';

const renderLogin = () =>
  render(
    <MemoryRouter>
      <Login />
    </MemoryRouter>
  );

describe('Login компонент', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  test('рендерится корректно', () => {
    renderLogin();
    expect(screen.getByText('Вход в систему')).toBeInTheDocument();
  });

  test('успешный вход перенаправляет на главную', async () => {
    const user = userEvent.setup();

    mockLogin.mockResolvedValue({ username: 'admin' });

    renderLogin();

    await act(async () => {
      await user.type(screen.getByPlaceholderText('Введите ваш логин'), 'admin');
      await user.type(screen.getByPlaceholderText('Введите ваш пароль'), 'admin123');
      await user.click(screen.getByRole('button', { name: 'Войти' }));
    });

    await waitFor(() => {
      expect(mockLogin).toHaveBeenCalledWith('admin', 'admin123');
    });

    await waitFor(() => {
      expect(mockNavigate).toHaveBeenCalledWith('/');
    });
  });

  test('неверные данные показывают ошибку', async () => {
    const user = userEvent.setup();

    mockLogin.mockRejectedValue(new Error('Unauthorized'));

    renderLogin();

    await act(async () => {
      await user.type(screen.getByPlaceholderText('Введите ваш логин'), 'wrong');
      await user.type(screen.getByPlaceholderText('Введите ваш пароль'), 'wrong');
      await user.click(screen.getByRole('button', { name: 'Войти' }));
    });

    expect(await screen.findByText('Неверный логин или пароль'))
      .toBeInTheDocument();
  });

  test('кнопка заблокирована во время загрузки', async () => {
    const user = userEvent.setup();

    let resolvePromise;
    const promise = new Promise((res) => {
      resolvePromise = res;
    });

    mockLogin.mockReturnValue(promise);

    renderLogin();

    await act(async () => {
      await user.type(screen.getByPlaceholderText('Введите ваш логин'), 'admin');
      await user.type(screen.getByPlaceholderText('Введите ваш пароль'), 'pass');
      await user.click(screen.getByRole('button', { name: 'Войти' }));
    });

    expect(await screen.findByText('Вход...')).toBeDisabled();

    await act(async () => {
      resolvePromise();
    });
  });

  test('есть ссылка на регистрацию', () => {
    renderLogin();
    expect(screen.getByText('Зарегистрируйтесь')).toBeInTheDocument();
  });
});