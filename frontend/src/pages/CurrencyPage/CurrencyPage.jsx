import React, { useState, useEffect, useCallback } from 'react';
import SEO from '../../components/SEO/SEO';
import './CurrencyPage.css';

const API_URL = '/api';

export default function CurrencyPage() {
  const [rates, setRates]           = useState([]);
  const [allRates, setAllRates]     = useState([]);
  const [status, setStatus]         = useState('loading');
  const [date, setDate]             = useState('');
  const [cachedAt, setCachedAt]     = useState(null);
  const [error, setError]           = useState('');
  const [showAll, setShowAll]       = useState(false);
  const [search, setSearch]         = useState('');
  const [amount, setAmount]         = useState('1000');
  const [fromCurrency, setFrom]     = useState('USD');
  const [toCurrency, setTo]         = useState('RUB');
  const [convertResult, setResult]  = useState(null);
  const [converting, setConverting] = useState(false);

  const loadRates = useCallback(async () => {
    setStatus('loading');
    setError('');
    try {
      const token = localStorage.getItem('token');
      const response = await fetch(`${API_URL}/currency/rates`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();

      if (data.status === 'unavailable') {
        setStatus('unavailable');
        setError(data.message || 'Курсы валют временно недоступны');
        return;
      }

      setRates(data.rates || []);
      setAllRates(data.all_rates || []);
      setDate(data.date || '');
      setCachedAt(data.cached_at || null);
      setStatus(data.status || 'live');
    } catch (err) {
      console.error('Currency load error:', err);
      setStatus('error');
      setError('Не удалось загрузить курсы валют. Проверьте подключение.');
    }
  }, []);

  useEffect(() => { loadRates(); }, [loadRates]);

  const handleConvert = async () => {
    if (!amount || isNaN(amount)) return;
    setConverting(true);
    setResult(null);
    try {
      const token = localStorage.getItem('token');
      const params = new URLSearchParams({ amount, from_currency: fromCurrency, to_currency: toCurrency });
      const response = await fetch(`${API_URL}/currency/convert?${params}`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      setResult(await response.json());
    } catch (err) {
      alert('Ошибка конвертации: ' + err.message);
    } finally {
      setConverting(false);
    }
  };

  const displayRates = showAll ? allRates : rates;
  const filteredRates = search
    ? displayRates.filter(r =>
        r.code.toLowerCase().includes(search.toLowerCase()) ||
        r.name.toLowerCase().includes(search.toLowerCase())
      )
    : displayRates;

  const getCurrencyCodes = () => ['RUB', ...allRates.map(r => r.code)];

  return (
    <div className="currency-page">
      <SEO
        title="Курсы валют ЦБ РФ"
        description="Актуальные курсы валют Центрального Банка России. Конвертер валют онлайн."
        canonical="/currency"
        noindex={true}
      />

      <h1 className="page-title">Курсы валют ЦБ РФ</h1>

      {status !== 'loading' && status !== 'error' && status !== 'unavailable' && (
        <div className={`status-badge status-${status}`}>
          {status === 'live' ? '🟢 Актуальные данные' : '🟡 Кэшированные данные'}
          {date && <span> · {date}</span>}
          {cachedAt && status === 'cached' && <span> · обновлено в {cachedAt}</span>}
          <button className="refresh-btn" onClick={loadRates} title="Обновить">🔄</button>
        </div>
      )}

      {status === 'loading' && (
        <div className="currency-loading">
          <div className="spinner"></div>
          <p>Загрузка курсов валют...</p>
        </div>
      )}

      {(status === 'error' || status === 'unavailable') && (
        <div className="currency-error">
          <div className="error-icon">⚠️</div>
          <h2>Курсы временно недоступны</h2>
          <p>{error}</p>
          <p className="error-hint">Сервис ЦБ РФ может быть временно недоступен. Попробуйте позже.</p>
          <button className="retry-btn" onClick={loadRates}>Попробовать снова</button>
        </div>
      )}

      {(status === 'live' || status === 'cached') && (
        <>
          <section className="converter-section">
            <h2>Конвертер валют</h2>
            <div className="converter-form">
              <div className="converter-row">
                <input
                  type="number" value={amount} onChange={e => setAmount(e.target.value)}
                  className="converter-input" placeholder="Сумма" min="0"
                />
                <select value={fromCurrency} onChange={e => setFrom(e.target.value)} className="converter-select">
                  {getCurrencyCodes().map(code => <option key={code} value={code}>{code}</option>)}
                </select>
                <span className="converter-arrow">→</span>
                <select value={toCurrency} onChange={e => setTo(e.target.value)} className="converter-select">
                  {getCurrencyCodes().map(code => <option key={code} value={code}>{code}</option>)}
                </select>
                <button onClick={handleConvert} disabled={converting} className="converter-btn">
                  {converting ? 'Считаю...' : 'Конвертировать'}
                </button>
              </div>
              {convertResult && (
                <div className="convert-result">
                  <span className="result-amount">{convertResult.amount} {convertResult.from_currency}</span>
                  <span className="result-equals"> = </span>
                  <span className="result-value">{convertResult.result.toLocaleString('ru-RU')} {convertResult.to_currency}</span>
                </div>
              )}
            </div>
          </section>

          <section className="rates-section">
            <div className="rates-header">
              <h2>
                {showAll ? 'Все валюты' : 'Популярные валюты'}
                <span className="rates-count">({filteredRates.length})</span>
              </h2>
              <div className="rates-controls">
                <input
                  type="search" value={search} onChange={e => setSearch(e.target.value)}
                  placeholder="Поиск валюты..." className="rates-search"
                />
                <button className="toggle-btn" onClick={() => { setShowAll(!showAll); setSearch(''); }}>
                  {showAll ? 'Популярные' : 'Все валюты'}
                </button>
              </div>
            </div>

            {filteredRates.length === 0 && search && (
              <div className="rates-empty">Валюта «{search}» не найдена</div>
            )}

            <div className="rates-grid">
              {filteredRates.map(rate => (
                <div key={rate.code} className="rate-card">
                  <div className="rate-code">{rate.code}</div>
                  <div className="rate-name">{rate.name}</div>
                  <div className="rate-value">
                    {rate.rate.toLocaleString('ru-RU', { minimumFractionDigits: 2, maximumFractionDigits: 4 })} ₽
                  </div>
                  {rate.nominal > 1 && <div className="rate-nominal">за {rate.nominal} {rate.code}</div>}
                </div>
              ))}
            </div>
          </section>
        </>
      )}
    </div>
  );
}