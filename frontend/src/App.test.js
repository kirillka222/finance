import { render, screen } from '@testing-library/react';
import { AuthProvider } from './contexts/AuthContext';
import App from './App';

describe('App', () => {
  test('renders login page for unauthenticated user', () => {
    render(
      <AuthProvider>
        <App />
      </AuthProvider>
    );
    
    // Проверяем наличие кнопки "Войти" или поля ввода
    expect(screen.getByRole('button', { name: /войти/i })).toBeInTheDocument();
  });
});