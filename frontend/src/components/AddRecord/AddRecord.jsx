import React, { useState, useEffect } from "react";
import "./AddRecord.css";
import { transactionsAPI, categoriesAPI } from "../../services/api";

export default function AddRecord({ onAddRecord }) {
  const [formData, setFormData] = useState({
    amount: "",
    date: new Date().toISOString().split('T')[0],
    type: "Расход",
    category_id: "",
  });

  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    loadCategories();
  }, []);

  const loadCategories = async () => {
    try {
      console.log("🏷 Loading categories for AddRecord...");
      const cats = await categoriesAPI.getCategories();
      console.log(`✅ Loaded ${cats.length} categories`);
      setCategories(cats);
    } catch (error) {
      console.error('❌ Ошибка загрузки категорий:', error);
      setError("Не удалось загрузить категории");
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");

    if (!formData.amount || !formData.category_id) {
      setError('Пожалуйста, заполните все поля');
      return;
    }

    if (parseFloat(formData.amount) <= 0) {
      setError('Сумма должна быть больше 0');
      return;
    }

    setLoading(true);

    try {
      console.log("➕ Submitting transaction:", formData);

      const transactionData = {
        quantity: parseFloat(formData.amount),
        category_id: parseInt(formData.category_id),
      };

      if (formData.type === "Доход") {
        await transactionsAPI.addIncome(transactionData);
        console.log("✅ Income added successfully");
      } else {
        await transactionsAPI.addExpense(transactionData);
        console.log("✅ Expense added successfully");
      }

      alert('Запись успешно добавлена!');

      // Сброс формы
      setFormData({
        amount: "",
        date: new Date().toISOString().split('T')[0],
        type: "Расход",
        category_id: "",
      });

      // Обновляем родительский компонент
      if (onAddRecord) {
        onAddRecord();
      }

    } catch (error) {
      console.error('❌ Error adding transaction:', error);
      setError(`Ошибка: ${error.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
  };

  // Фильтруем категории по типу
  const filteredCategories = categories.filter(category => {
    if (formData.type === "Доход") {
      return category.category_type === "Dohod";
    } else {
      return category.category_type === "Rashod";
    }
  });

  return (
    <div className="card add-record">
      <h2 className="section-title">Добавить запись</h2>

      {error && (
        <div style={{
          color: 'red',
          backgroundColor: '#ffe6e6',
          padding: '10px',
          borderRadius: '5px',
          marginBottom: '15px',
          textAlign: 'center'
        }}>
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit}>
        <div className="form-row">
          <div className="form-group">
            <label className="form-label">Сумма</label>
            <div className="input-container">
              <input
                type="number"
                placeholder="0.00"
                className="form-input"
                name="amount"
                value={formData.amount}
                onChange={handleChange}
                step="0.01"
                min="0.01"
                required
                disabled={loading}
              />
            </div>
          </div>

          <div className="form-group">
            <label className="form-label">Дата</label>
            <div className="input-container">
              <input
                type="date"
                className="form-input"
                name="date"
                value={formData.date}
                onChange={handleChange}
                required
                disabled={loading}
              />
            </div>
          </div>
        </div>

        <div className="form-group">
          <label className="form-label">Тип</label>
          <div className="select-container">
            <select
              className="form-select"
              name="type"
              value={formData.type}
              onChange={handleChange}
              disabled={loading}
            >
              <option value="Расход">Расход</option>
              <option value="Доход">Доход</option>
            </select>
            <span className="select-arrow">▼</span>
          </div>
        </div>

        <div className="form-group">
          <label className="form-label">Категория</label>
          <div className="select-container">
            <select
              className="form-select"
              name="category_id"
              value={formData.category_id}
              onChange={handleChange}
              required
              disabled={loading || filteredCategories.length === 0}
            >
              <option value="">Выберите категорию</option>
              {filteredCategories.map(category => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
            </select>
            <span className="select-arrow">▼</span>
            {filteredCategories.length === 0 && (
              <div style={{
                fontSize: '12px',
                color: '#666',
                marginTop: '5px'
              }}>
                {formData.type === "Доход"
                  ? "Нет доступных категорий дохода"
                  : "Нет доступных категорий расхода"}
              </div>
            )}
          </div>
        </div>

        <button
          type="submit"
          className="add-button"
          disabled={loading || filteredCategories.length === 0}
        >
          <span className="button-text">
            {loading ? 'Добавление...' : 'Добавить'}
          </span>
        </button>
      </form>
    </div>
  );
}