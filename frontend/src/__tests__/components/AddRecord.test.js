import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

jest.mock('../../services/api', () => ({
  categoriesAPI: {
    getCategories: jest.fn()
  },
  transactionsAPI: {
    addIncome:  jest.fn(),
    addExpense: jest.fn()
  }
}));

import AddRecord from '../../components/AddRecord/AddRecord';
import { categoriesAPI, transactionsAPI } from '../../services/api';

const mockCategories = [
  { id: 1, name: 'Зарплата',    category_type: 'Dohod'  },
  { id: 2, name: 'Еда',         category_type: 'Rashod' },
  { id: 3, name: 'Инвестиции',  category_type: 'Dohod'  },
];

describe('AddRecord компонент', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    categoriesAPI.getCategories.mockResolvedValue(mockCategories);
    window.alert = jest.fn();
  });

  test('3.1. рендерится без ошибок', async () => {
    render(<AddRecord />);
    expect(screen.getByText('Добавить запись')).toBeInTheDocument();
    await waitFor(() => expect(categoriesAPI.getCategories).toHaveBeenCalled());
  });

  test('3.2. показывает категории расхода по умолчанию', async () => {
    render(<AddRecord />);
    await waitFor(() => {
      expect(screen.getByText('Еда')).toBeInTheDocument();
    });
    expect(screen.queryByText('Зарплата')).not.toBeInTheDocument();
  });

  test('3.2. переключение на доход показывает категории дохода', async () => {
    render(<AddRecord />);
    await waitFor(() => screen.getByDisplayValue('Расход'));

    const typeSelect = screen.getByDisplayValue('Расход');
    await userEvent.selectOptions(typeSelect, 'Доход');

    await waitFor(() => {
      expect(screen.getByText('Зарплата')).toBeInTheDocument();
    });
    expect(screen.queryByText('Еда')).not.toBeInTheDocument();
  });

  test('3.2. валидация — нельзя отправить пустую форму', async () => {
    render(<AddRecord />);
    await waitFor(() => screen.getByText('Добавить'));
    await userEvent.click(screen.getByText('Добавить'));
    expect(transactionsAPI.addExpense).not.toHaveBeenCalled();
    expect(transactionsAPI.addIncome).not.toHaveBeenCalled();
  });

  test('3.2. успешная отправка расхода', async () => {
    transactionsAPI.addExpense.mockResolvedValue({ id: 1, quantity: 500 });
    render(<AddRecord />);
    await waitFor(() => screen.getByText('Еда'));

    await userEvent.type(screen.getByPlaceholderText('0.00'), '500');
    await userEvent.selectOptions(screen.getByDisplayValue('Выберите категорию'), '2');
    await userEvent.click(screen.getByText('Добавить'));

    await waitFor(() => {
      expect(transactionsAPI.addExpense).toHaveBeenCalledWith({
        quantity: 500, category_id: 2
      });
    });
  });

  test('3.4. обработка ошибки API при добавлении', async () => {
    transactionsAPI.addExpense.mockRejectedValue(new Error('Network error'));
    render(<AddRecord />);
    await waitFor(() => screen.getByText('Еда'));

    await userEvent.type(screen.getByPlaceholderText('0.00'), '100');
    await userEvent.selectOptions(screen.getByDisplayValue('Выберите категорию'), '2');
    await userEvent.click(screen.getByText('Добавить'));

    await waitFor(() => {
      expect(screen.getByText(/Ошибка/)).toBeInTheDocument();
    });
  });
});