import React, { useState, useEffect } from "react";
import "./Balance.css";
import { balanceAPI } from "../../services/api";
import { useAuth } from "../../contexts/AuthContext"; // 👈 Добавлен импорт

export default function Balance() {
  const { user } = useAuth(); // 👈 Получаем пользователя из контекста
  const [balance, setBalance] = useState({
    total: "0.00 ₽",
    income: "0.00 ₽",
    expense: "0.00 ₽"
  });
  const [loading, setLoading] = useState(true);

  // Загружаем баланс при монтировании и при смене пользователя
  useEffect(() => {
    if (user) { // 👈 Загружаем только если есть пользователь
      loadBalance();
    }
  }, [user]); // 👈 Зависимость от user

  const loadBalance = async () => {
    try {
      setLoading(true);
      const data = await balanceAPI.getBalance(); // API уже использует токен из контекста
      
      setBalance({
        total: `${data.summary.balance.toFixed(2)} ₽`,
        income: `${data.summary.total_income.toFixed(2)} ₽`,
        expense: `${data.summary.total_expenses.toFixed(2)} ₽`
      });
    } catch (error) {
      console.error('Ошибка загрузки баланса:', error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="card balance">
      <h2 className="section-title">Баланс</h2>

      <div className="balance-info">
        <div className="balance-item">
          <span className="balance-label">Общий баланс</span>
          <span className="balance-total">
            {loading ? 'Загрузка...' : balance.total}
          </span>
        </div>

        <div className="balance-item">
          <span className="balance-label">Всего доходов:</span>
          <span className="balance-income">
            {loading ? 'Загрузка...' : `+${balance.income}`}
          </span>
        </div>

        <div className="balance-item">
          <span className="balance-label">Всего расходов:</span>
          <span className="balance-expense">
            {loading ? 'Загрузка...' : `-${balance.expense}`}
          </span>
        </div>
      </div>

      <button
        className="balance-button"
        onClick={loadBalance}
        disabled={loading}
      >
        <span className="button-text">
          {loading ? 'Обновление...' : 'Обновить баланс'}
        </span>
      </button>
    </div>
  );
}