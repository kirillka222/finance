import React, { useState, useEffect } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { categoriesAPI, apiRequest } from "../../services/api";
import "./SearchPage.css";

export default function SearchPage() {
  const location = useLocation();
  const navigate = useNavigate();
  // 2.4 
  const getInitialFilters = () => {
    const params = new URLSearchParams(location.search);
    return {
      type: params.get('type') || '',
      category_id: params.get('category_id') ? parseInt(params.get('category_id')) : '',
      page: parseInt(params.get('page')) || 1,
      per_page: parseInt(params.get('per_page')) || 20,
      sort_by: params.get('sort_by') || 'created_at',
      sort_order: params.get('sort_order') || 'desc'
    };
  };

  const [filters, setFilters] = useState(getInitialFilters);
  const [categories, setCategories] = useState([]);
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [totalPages, setTotalPages] = useState(1);
  const [totalItems, setTotalItems] = useState(0);
  const [error, setError] = useState('');

  useEffect(() => {
    loadCategories();
  }, []);

  useEffect(() => {
    const params = new URLSearchParams();
    
    Object.entries(filters).forEach(([key, value]) => {
      if (value !== '' && value !== null && value !== undefined) {
        params.set(key, value.toString());
      }
    });
    
    navigate({ search: params.toString() }, { replace: true });
    searchTransactions();
  }, [filters]);

  const loadCategories = async () => {
    try {
      const cats = await categoriesAPI.getCategories();
      setCategories(cats);
    } catch (error) {
      console.error('Ошибка загрузки категорий:', error);
      setError('Не удалось загрузить категории');
    }
  };

  const searchTransactions = async () => {
    setLoading(true);
    setError('');
    
    try {
      let endpoint = '';
      const params = {};
      
      if (filters.type === 'expense') {
        endpoint = '/spend/search';
      } else {
        endpoint = '/record/search';
      }
      
      if (filters.category_id) {
        params.category_id = filters.category_id;
      }
      
      params.page = filters.page;
      params.per_page = filters.per_page;
      params.sort_by = filters.sort_by;
      params.sort_order = filters.sort_order;
      
      console.log('🔍 Searching with params:', params);
      console.log('📡 Endpoint:', endpoint);
      
      const response = await apiRequest(endpoint, {
        method: 'GET',
        params: params
      });
      
      console.log('✅ Search results:', response);
      
      // Добавляем тип к каждому результату
      const itemsWithType = (response.items || []).map(item => ({
        ...item,
        type: filters.type || (endpoint === '/record/search' ? 'income' : 'expense')
      }));
      
      setResults(itemsWithType);
      setTotalPages(response.total_pages || 1);
      setTotalItems(response.total || 0);
      
    } catch (error) {
      console.error('❌ Ошибка поиска:', error);
      setError(error.message || 'Ошибка при поиске');
      setResults([]);
      setTotalPages(1);
      setTotalItems(0);
    } finally {
      setLoading(false);
    }
  };

  const handleFilterChange = (e) => {
    const { name, value } = e.target;
    setFilters(prev => ({
      ...prev,
      [name]: value,
      page: 1
    }));
  };

  const handlePageChange = (newPage) => {
    setFilters(prev => ({ ...prev, page: newPage }));
  };

  const handleSortChange = (field) => {
    setFilters(prev => ({
      ...prev,
      sort_by: field,
      sort_order: prev.sort_by === field && prev.sort_order === 'asc' ? 'desc' : 'asc',
      page: 1
    }));
  };

  const handleReset = () => {
    setFilters({
      type: '',
      category_id: '',
      page: 1,
      per_page: 20,
      sort_by: 'created_at',
      sort_order: 'desc'
    });
  };

  const formatDate = (dateString) => {
    if (!dateString) return '';
    try {
      const date = new Date(dateString);
      return date.toLocaleDateString('ru-RU', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric'
      });
    } catch (e) {
      return dateString;
    }
  };

  const formatAmount = (amount, type) => {
    const formatted = parseFloat(amount).toFixed(2);
    return type === 'income' ? `+${formatted} ₽` : `-${formatted} ₽`;
  };

  return (
    <div className="search-page">
      <h1 className="page-title">Поиск транзакций</h1>
      
      <div className="filters-card">
        <h2 className="filters-title">Фильтры</h2>
        
        {error && (
          <div className="error-message" style={{
            color: 'red',
            backgroundColor: '#ffe6e6',
            padding: '10px',
            borderRadius: '8px',
            marginBottom: '15px',
            textAlign: 'center'
          }}>
            {error}
          </div>
        )}
        
        <div className="filters-grid" style={{ gridTemplateColumns: '1fr 1fr' }}>
          {/* Тип транзакции */}
          <div className="filter-group">
            <label className="filter-label">Тип</label>
            <select
              name="type"
              value={filters.type}
              onChange={handleFilterChange}
              className="filter-select"
            >
              <option value="">Все типы</option>
              <option value="income">Доход</option>
              <option value="expense">Расход</option>
            </select>
          </div>
          
          {/* Категория */}
          <div className="filter-group">
            <label className="filter-label">Категория</label>
            <select
              name="category_id"
              value={filters.category_id}
              onChange={handleFilterChange}
              className="filter-select"
            >
              <option value="">Все категории</option>
              {categories
                .filter(cat => !filters.type || 
                  (filters.type === 'income' && cat.category_type === 'Dohod') ||
                  (filters.type === 'expense' && cat.category_type === 'Rashod'))
                .map(cat => (
                  <option key={cat.id} value={cat.id}>
                    {cat.name}
                  </option>
                ))}
            </select>
          </div>
        </div>
        
        <button onClick={handleReset} className="reset-button">
          Сбросить фильтры
        </button>
      </div>
      
      <div className="results-card">
        <div className="results-header">
          <h2 className="results-title">
            Результаты поиска {totalItems > 0 && `(${totalItems})`}
          </h2>
          
          <div className="sort-controls">
            <span className="sort-label">Сортировать по:</span>
            <button
              className={`sort-button ${filters.sort_by === 'created_at' ? 'active' : ''}`}
              onClick={() => handleSortChange('created_at')}
            >
              Дате {filters.sort_by === 'created_at' && (filters.sort_order === 'asc' ? '↑' : '↓')}
            </button>
            <button
              className={`sort-button ${filters.sort_by === 'quantity' ? 'active' : ''}`}
              onClick={() => handleSortChange('quantity')}
            >
              Сумме {filters.sort_by === 'quantity' && (filters.sort_order === 'asc' ? '↑' : '↓')}
            </button>
          </div>
        </div>
        
        {loading ? (
          <div className="loading-state">
            <div className="spinner"></div>
            <p>Загрузка...</p>
          </div>
        ) : results.length === 0 ? (
          <div className="empty-state">
            <p>Записей не найдено</p>
            <p className="empty-hint">Попробуйте изменить параметры поиска</p>
          </div>
        ) : (
          <>
            <div className="results-list">
              {results.map(item => (
                <div key={`${item.type}-${item.id}`} className="result-item">
                  <div className={`result-type ${item.type}`}>
                    {item.type === 'income' ? 'Доход' : 'Расход'}
                  </div>
                  <div className="result-info">
                    <span className="result-category">{item.category_name}</span>
                    <span className="result-date">{formatDate(item.created_at)}</span>
                  </div>
                  <div className={`result-amount ${item.type}`}>
                    {formatAmount(item.quantity, item.type)}
                  </div>
                </div>
              ))}
            </div>
            
            {totalPages > 1 && (
              <div className="pagination">
                <button
                  className="pagination-button"
                  onClick={() => handlePageChange(filters.page - 1)}
                  disabled={filters.page === 1}
                >
                  ←
                </button>
                
                {[...Array(totalPages)].map((_, i) => {
                  const pageNum = i + 1;
                  if (
                    pageNum === 1 ||
                    pageNum === totalPages ||
                    (pageNum >= filters.page - 2 && pageNum <= filters.page + 2)
                  ) {
                    return (
                      <button
                        key={pageNum}
                        className={`pagination-button ${filters.page === pageNum ? 'active' : ''}`}
                        onClick={() => handlePageChange(pageNum)}
                      >
                        {pageNum}
                      </button>
                    );
                  }
                  if (pageNum === filters.page - 3 || pageNum === filters.page + 3) {
                    return <span key={pageNum} className="pagination-ellipsis">...</span>;
                  }
                  return null;
                })}
                
                <button
                  className="pagination-button"
                  onClick={() => handlePageChange(filters.page + 1)}
                  disabled={filters.page === totalPages}
                >
                  →
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}