import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import CurrencyPage from '../../pages/CurrencyPage/CurrencyPage';

// Мокаем глобальный fetch
const mockFetch = jest.fn();

beforeAll(() => {
  global.fetch = mockFetch;
});

afterAll(() => {
  delete global.fetch;
});

const mockRates = {
  rates: [
    { code: 'USD', name: 'Доллар США', rate: 90.00 },
    { code: 'EUR', name: 'Евро', rate: 98.00 }
  ],
  status: 'live',
  date: '2024-01-01'
};

describe('CurrencyPage', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    // Мокаем localStorage для токена
    jest.spyOn(window.localStorage.__proto__, 'getItem');
    window.localStorage.getItem.mockReturnValue('fake-token');
  });

  afterEach(() => {
    window.localStorage.getItem.mockRestore();
  });

  test('6.2. показывает загрузку', () => {
    mockFetch.mockImplementation(() => new Promise(() => {}));
    render(<CurrencyPage />);
    expect(screen.getByText(/загрузка/i)).toBeInTheDocument();
  });

  test('6.1. отображает курсы валют', async () => {
    mockFetch.mockResolvedValue({
      ok: true,
      json: async () => mockRates
    });

    render(<CurrencyPage />);
    
    await waitFor(() => {
      expect(screen.getByText('Доллар США')).toBeInTheDocument();
      expect(screen.getByText('Евро')).toBeInTheDocument();
      expect(screen.queryByText(/не удалось загрузить/i)).not.toBeInTheDocument();
    });
  });

  test('6.2. отображает ошибку при недоступности API', async () => {
    mockFetch.mockRejectedValue(new Error('Network error'));

    render(<CurrencyPage />);
    
    await waitFor(() => {
      expect(screen.getByText(/не удалось загрузить курсы валют/i)).toBeInTheDocument();
    });
  });

  test('6.3. graceful degradation — кнопка повтора', async () => {
    mockFetch.mockRejectedValue(new Error('Network error'));

    render(<CurrencyPage />);
    
    await waitFor(() => {
      const retryButton = screen.getByRole('button', { name: /попробовать снова/i });
      expect(retryButton).toBeInTheDocument();
    });
    
    mockFetch.mockResolvedValue({
      ok: true,
      json: async () => mockRates
    });
    
    const retryButton = screen.getByRole('button', { name: /попробовать снова/i });
    await userEvent.click(retryButton);
    
    await waitFor(() => {
      expect(screen.getByText('Доллар США')).toBeInTheDocument();
      expect(screen.queryByText(/не удалось загрузить/i)).not.toBeInTheDocument();
    });
  });

  test('6.2. поиск по валюте фильтрует результаты', async () => {
    mockFetch.mockResolvedValue({
      ok: true,
      json: async () => mockRates
    });

    render(<CurrencyPage />);
    
    await waitFor(() => {
      expect(screen.getByText('Доллар США')).toBeInTheDocument();
      expect(screen.getByText('Евро')).toBeInTheDocument();
    });
    
    const searchInput = screen.getByPlaceholderText(/поиск валюты/i);
    await userEvent.type(searchInput, 'USD');
    
    await waitFor(() => {
      expect(screen.getByText('Доллар США')).toBeInTheDocument();
      expect(screen.queryByText('Евро')).not.toBeInTheDocument();
    });
  });

  test('6.2. пустой результат поиска', async () => {
    mockFetch.mockResolvedValue({
      ok: true,
      json: async () => mockRates
    });

    render(<CurrencyPage />);
    
    await waitFor(() => {
      expect(screen.getByText('Доллар США')).toBeInTheDocument();
    });
    
    const searchInput = screen.getByPlaceholderText(/поиск валюты/i);
    await userEvent.type(searchInput, 'XYZ');
    
    // Исправлено: ищем точный текст сообщения из компонента
    await waitFor(() => {
      expect(screen.getByText(/Валюта «XYZ» не найдена/i)).toBeInTheDocument();
    });
  });
});