import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

// Мокаем API
jest.mock('../../services/api', () => ({
  balanceAPI: {
    getBalance: jest.fn()
  }
}));

// Мокаем AuthContext - ВАЖНО: возвращаем объект с user
jest.mock('../../contexts/AuthContext', () => ({
  useAuth: jest.fn()
}));

import Balance from '../../components/Balance/Balance';
import { balanceAPI } from '../../services/api';
import { useAuth } from '../../contexts/AuthContext';

describe('Balance компонент', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    
    // По умолчанию мокаем авторизацию - возвращаем существующего пользователя
    useAuth.mockReturnValue({
      user: { id: 1, username: 'testuser', role: 'USER' }
    });
  });

  test('3.2. показывает состояние загрузки', () => {
    // Создаем отложенный промис, который никогда не резолвится
    balanceAPI.getBalance.mockImplementation(() => new Promise(() => {}));
    render(<Balance />);
    
    // Проверяем, что есть хотя бы один элемент с текстом "Загрузка..."
    const loadingElements = screen.getAllByText(/Загрузка\.\.\./);
    expect(loadingElements.length).toBeGreaterThan(0);
  });

  test('3.2. отображает баланс после загрузки', async () => {
    balanceAPI.getBalance.mockResolvedValue({
      summary: { balance: 7000, total_income: 10000, total_expenses: 3000 }
    });
    
    render(<Balance />);
    
    // Ждем, когда загрузка закончится и появится баланс
    await waitFor(() => {
      expect(screen.getByText(/7000\.00 ₽/)).toBeInTheDocument();
    });
  });

  test('3.2. отображает доходы и расходы', async () => {
    balanceAPI.getBalance.mockResolvedValue({
      summary: { balance: 5000, total_income: 8000, total_expenses: 3000 }
    });
    
    render(<Balance />);
    
    await waitFor(() => {
      // Доходы отображаются с плюсом
      expect(screen.getByText(/\+8000\.00 ₽/)).toBeInTheDocument();
      // Расходы отображаются с минусом
      expect(screen.getByText(/-3000\.00 ₽/)).toBeInTheDocument();
    });
  });

  test('3.4. обработка ошибки сервера', async () => {
    // Мокаем ошибку API
    balanceAPI.getBalance.mockRejectedValue(new Error('Server error'));
    
    render(<Balance />);
    
    // Ждем, когда загрузка закончится (loading станет false)
    // и кнопка изменит текст на "Обновить баланс"
    await waitFor(() => {
      const button = screen.getByRole('button');
      expect(button).toHaveTextContent('Обновить баланс');
      expect(button).not.toBeDisabled();
    });
  });

  test('3.2. кнопка обновления вызывает перезагрузку', async () => {
    // Первый вызов API (при монтировании)
    balanceAPI.getBalance.mockResolvedValue({
      summary: { balance: 0, total_income: 0, total_expenses: 0 }
    });
    
    render(<Balance />);
    
    // Ждем, когда кнопка станет активной
    await waitFor(() => {
      const button = screen.getByRole('button');
      expect(button).toHaveTextContent('Обновить баланс');
      expect(button).not.toBeDisabled();
    });
    
    // Кликаем по кнопке
    const button = screen.getByRole('button');
    await userEvent.click(button);
    
    // Проверяем, что API был вызван дважды (один раз при загрузке, второй при клике)
    expect(balanceAPI.getBalance).toHaveBeenCalledTimes(2);
  });
});