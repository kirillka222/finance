import React, { useState, useEffect } from "react";
import "./Transactions.css";
import trashIcon from "../../assets/trash.png";
import { transactionsAPI } from "../../services/api";

export default function Transactions() {
  const [transactions, setTransactions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    loadTransactions();
  }, []);

  const loadTransactions = async () => {
    try {
      setLoading(true);
      setError('');
      const data = await transactionsAPI.getTransactions();
      setTransactions(data);
    } catch (error) {
      console.error('Ошибка загрузки транзакций:', error);
      setError('Не удалось загрузить транзакции');
      setTransactions([]);
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (id, type) => {
    if (!window.confirm('Вы уверены, что хотите удалить эту запись?')) {
      return;
    }

    try {
      await transactionsAPI.deleteTransaction(id, type);
      await loadTransactions();
    } catch (error) {
      alert(`Ошибка удаления: ${error.message}`);
    }
  };

  const formatDate = (dateString) => {
    try {
      if (!dateString) return 'Сегодня';
      const date = new Date(dateString);
      if (isNaN(date.getTime())) return 'Сегодня';
      
      const now = new Date();
      const diffDays = Math.floor((now - date) / (1000 * 60 * 60 * 24));

      if (diffDays === 0) return 'Сегодня';
      if (diffDays === 1) return 'Вчера';
      if (diffDays < 7) return `${diffDays} дня назад`;

      return date.toLocaleDateString('ru-RU', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric'
      });
    } catch {
      return 'Сегодня';
    }
  };

  const formatAmount = (amount) => {
    return parseFloat(amount).toFixed(2);
  };

  return (
    <div className="card transactions">
      <h2 className="section-title">Последние операции</h2>

      <div className="transactions-list">
        {loading ? (
          <div className="loading-state">Загрузка транзакций...</div>
        ) : error ? (
          <div className="error-state">{error}</div>
        ) : transactions.length === 0 ? (
          <div className="empty-state">Нет транзакций. Добавьте первую запись!</div>
        ) : (
          transactions.map(transaction => (
            <div className="transaction-item" key={`${transaction.type}-${transaction.id}`}>
              <div className={`transaction-type ${transaction.type}`}>
                {transaction.icon}
              </div>
              <div className="transaction-details">
                <div className="transaction-info">
                  <span className="transaction-category">
                    {transaction.category_name || `Категория ${transaction.category_id}`}
                  </span>
                  <div className={`transaction-amount ${transaction.type}`}>
                    {transaction.quantity} ₽
                  </div>
                </div>
                <div className="transaction-right">
                  <span className="transaction-date">
                    {formatDate(transaction.created_at)}
                  </span>
                  <button
                    className="delete-btn"
                    onClick={() => handleDelete(transaction.id, transaction.type)}
                    title="Удалить"
                  >
                    <img src={trashIcon} alt="Delete" className="trash-icon" />
                  </button>
                </div>
              </div>
            </div>
          ))
        )}
      </div>

      <div className="refresh-section">
        <button
          onClick={loadTransactions}
          disabled={loading}
          className="refresh-button"
        >
          {loading ? 'Обновление...' : 'Обновить список'}
        </button>
      </div>
    </div>
  );
}