import React, { useState } from "react";
import "./Savings.css";
import { depositAPI } from "../../services/api";

export default function Savings() {
  const [formData, setFormData] = useState({
    amount: "",
    percent: "",
    months: "12"
  });
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();

    if (!formData.amount || !formData.percent) {
      alert('Пожалуйста, заполните все поля');
      return;
    }

    setLoading(true);

    try {
      const data = await depositAPI.calculate({
        amount: parseFloat(formData.amount),
        percent: parseFloat(formData.percent),
        months: parseInt(formData.months)
      });

      setResult(data);
    } catch (error) {
      alert(`Ошибка: ${error.message}`);
      console.error('Ошибка расчета депозита:', error);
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

  return (
    <div className="card savings">
      <h2 className="section-title">Накопления под процент</h2>

      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <label className="form-label">Начальная сумма</label>
          <div className="input-container">
            <input
              type="number"
              placeholder="Введите сумму"
              className="form-input"
              name="amount"
              value={formData.amount}
              onChange={handleChange}
              step="0.01"
              min="0"
              required
            />
          </div>
        </div>

        <div className="form-group">
          <label className="form-label">Годовая процентная ставка (%)</label>
          <div className="input-container">
            <input
              type="number"
              placeholder="Введите процент"
              className="form-input"
              name="percent"
              value={formData.percent}
              onChange={handleChange}
              step="0.1"
              min="0"
              max="100"
              required
            />
          </div>
        </div>

        <div className="form-group">
          <label className="form-label">Срок (месяцев)</label>
          <div className="input-container">
            <select
              className="form-input"
              name="months"
              value={formData.months}
              onChange={handleChange}
            >
              <option value="3">3 месяца</option>
              <option value="6">6 месяцев</option>
              <option value="12">1 год</option>
              <option value="24">2 года</option>
              <option value="36">3 года</option>
              <option value="60">5 лет</option>
            </select>
          </div>
        </div>

        <button
          type="submit"
          className="savings-button"
          disabled={loading}
        >
          <span className="button-text">
            {loading ? 'Расчет...' : 'Рассчитать'}
          </span>
        </button>
      </form>

      {result && (
        <div style={{
          marginTop: '20px',
          padding: '15px',
          background: '#f8f9fa',
          borderRadius: '8px',
          border: '1px solid #dee2e6'
        }}>
          <h3 style={{ marginBottom: '10px', color: '#1a1a1a' }}>Результаты расчета</h3>
          <div style={{ display: 'grid', gap: '8px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span>Начальная сумма:</span>
              <strong>{result.initial_amount.toFixed(2)} ₽</strong>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span>Ставка:</span>
              <strong>{result.annual_percent}% годовых</strong>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span>Срок:</span>
              <strong>{result.months} месяцев</strong>
            </div>
            <div style={{
              display: 'flex',
              justifyContent: 'space-between',
              paddingTop: '10px',
              borderTop: '1px solid #dee2e6',
              marginTop: '5px'
            }}>
              <span>Итоговая сумма:</span>
              <strong style={{ color: '#00A36E', fontSize: '18px' }}>
                {result.final_amount.toFixed(2)} ₽
              </strong>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span>Прибыль:</span>
              <strong style={{ color: '#00A36E' }}>
                +{result.total_profit.toFixed(2)} ₽
              </strong>
            </div>
          </div>

          {result.monthly_data && result.monthly_data.length > 0 && (
            <details style={{ marginTop: '15px' }}>
              <summary style={{ cursor: 'pointer', color: '#0060DE' }}>
                Показать помесячный расчет
              </summary>
              <div style={{ marginTop: '10px', maxHeight: '200px', overflowY: 'auto' }}>
                <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '12px' }}>
                  <thead>
                    <tr style={{ background: '#e9ecef' }}>
                      <th style={{ padding: '5px', textAlign: 'left' }}>Месяц</th>
                      <th style={{ padding: '5px', textAlign: 'right' }}>Сумма</th>
                      <th style={{ padding: '5px', textAlign: 'right' }}>Прибыль за месяц</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.monthly_data.map((month) => (
                      <tr key={month.month} style={{ borderBottom: '1px solid #dee2e6' }}>
                        <td style={{ padding: '5px' }}>{month.month}</td>
                        <td style={{ padding: '5px', textAlign: 'right' }}>{month.amount.toFixed(2)} ₽</td>
                        <td style={{ padding: '5px', textAlign: 'right', color: '#00A36E' }}>
                          +{month.profit.toFixed(2)} ₽
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          )}
        </div>
      )}
    </div>
  );
}