import React, { useState, useEffect } from "react";
import "./ManagerPanel.css";
import { managerAPI } from "../../services/api";
import { useAuth } from "../../contexts/AuthContext";

export default function ManagerPanel() {
  const { user } = useAuth();
  const [searchLogin, setSearchLogin] = useState("");
  const [searchedUser, setSearchedUser] = useState(null);
  const [userBalance, setUserBalance] = useState(null);
  const [users, setUsers] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // Загружаем данные при монтировании
  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    setLoading(true);
    setError("");
    
    try {
      await Promise.all([
        loadAllUsers(),
        loadSystemStats()
      ]);
    } catch (error) {
      setError("Ошибка загрузки данных");
      console.error("Ошибка загрузки:", error);
    } finally {
      setLoading(false);
    }
  };

  const loadAllUsers = async () => {
    try {
      const data = await managerAPI.getAllUsers();
      setUsers(data);
    } catch (error) {
      console.error("Ошибка загрузки пользователей:", error);
      throw error;
    }
  };

  const loadSystemStats = async () => {
    try {
      const data = await managerAPI.getSystemStats();
      setStats(data);
    } catch (error) {
      console.error("Ошибка загрузки статистики:", error);
      // Не выбрасываем ошибку, чтобы страница не падала
      setStats({
        total_users: users.length,
        total_admins: users.filter(u => u.role === 'ADMIN').length,
        total_managers: users.filter(u => u.role === 'MANAGER').length,
        total_regular_users: users.filter(u => u.role === 'USER').length,
        total_income: 0,
        total_expenses: 0,
        total_balance: 0,
        transactions_count: 0,
        categories_count: 0
      });
    }
  };

  const handleSearchUser = async () => {
    if (!searchLogin.trim()) {
      setError("Введите логин пользователя");
      return;
    }

    setLoading(true);
    setError("");
    setSearchedUser(null);
    setUserBalance(null);

    try {
      const foundUser = users.find(u => u.username.toLowerCase() === searchLogin.toLowerCase());
      
      if (!foundUser) {
        setError("Пользователь не найден");
        return;
      }

      setSearchedUser(foundUser);
      const balance = await managerAPI.getUserBalance(foundUser.id);
      setUserBalance(balance);
    } catch (error) {
      setError("Ошибка при поиске пользователя");
      console.error("Ошибка поиска:", error);
    } finally {
      setLoading(false);
    }
  };

  // Показываем только для MANAGER и ADMIN
  if (!user || (user.role !== "MANAGER" && user.role !== "ADMIN")) {
    return null;
  }

  return (
    <div className="manager-panel">
      <h2 className="manager-title">Панель управления</h2>

      {error && (
        <div className="error-message-manager">
          {error}
        </div>
      )}

      <div className="manager-grid">
        {/* Поиск пользователя */}
        <div className="manager-card">
          <h3>Поиск пользователя</h3>
          <div className="user-search">
            <input
              type="text"
              placeholder="Введите логин пользователя"
              value={searchLogin}
              onChange={(e) => setSearchLogin(e.target.value)}
              disabled={loading}
            />
            <button
              className="search-button"
              onClick={handleSearchUser}
              disabled={loading || !searchLogin.trim()}
            >
              {loading ? "Поиск..." : "Найти"}
            </button>
          </div>

          {searchedUser && (
            <div className="user-info">
              <div className="user-info-item">
                <span className="user-info-label">ID:</span>
                <span className="user-info-value">{searchedUser.id}</span>
              </div>
              <div className="user-info-item">
                <span className="user-info-label">Логин:</span>
                <span className="user-info-value">{searchedUser.username}</span>
              </div>
              <div className="user-info-item">
                <span className="user-info-label">Email:</span>
                <span className="user-info-value">{searchedUser.email}</span>
              </div>
              <div className="user-info-item">
                <span className="user-info-label">Роль:</span>
                <span className={`user-info-value ${
                  searchedUser.role === "ADMIN" ? "role-admin" : 
                  searchedUser.role === "MANAGER" ? "role-manager" : "role-user"
                }`}>
                  {searchedUser.role === "ADMIN" ? "Администратор" : 
                   searchedUser.role === "MANAGER" ? "Менеджер" : "Пользователь"}
                </span>
              </div>

              {userBalance && (
                <div className="user-balance">
                  <div className="user-balance-label">Текущий баланс пользователя:</div>
                  <div className="user-balance-amount">
                    {userBalance.balance.toFixed(2)} ₽
                  </div>
                  <div style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    marginTop: '10px',
                    fontSize: '12px',
                    color: '#6b7280'
                  }}>
                    <span>Доходы: +{userBalance.income.toFixed(2)} ₽</span>
                    <span>Расходы: -{userBalance.expenses.toFixed(2)} ₽</span>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Общая статистика */}
        <div className="manager-card">
          <h3>Общая статистика</h3>
          
          {stats ? (
            <>
              <div className="stats-summary">
                <div className="stat-item stat-large">
                  <div className="stat-value">{stats.total_balance?.toFixed(2) || '0.00'} ₽</div>
                  <div className="stat-label">Общий баланс всех пользователей</div>
                </div>
              </div>

              <div className="stats-summary">
                <div className="stat-item">
                  <div className="stat-value">{stats.total_income?.toFixed(2) || '0.00'} ₽</div>
                  <div className="stat-label">Всего доходов</div>
                </div>
                <div className="stat-item">
                  <div className="stat-value">{stats.total_expenses?.toFixed(2) || '0.00'} ₽</div>
                  <div className="stat-label">Всего расходов</div>
                </div>
              </div>

              <div className="stats-summary">
                <div className="stat-item">
                  <div className="stat-value">{stats.total_users || 0}</div>
                  <div className="stat-label">Пользователей</div>
                </div>
                <div className="stat-item">
                  <div className="stat-value">{stats.transactions_count || 0}</div>
                  <div className="stat-label">Транзакций</div>
                </div>
                <div className="stat-item">
                  <div className="stat-value">{stats.categories_count || 0}</div>
                  <div className="stat-label">Категорий</div>
                </div>
              </div>

              <div style={{
                display: 'flex',
                gap: '10px',
                marginTop: '10px',
                padding: '10px',
                background: '#f8fafc',
                borderRadius: '8px'
              }}>
                <div style={{ flex: 1, textAlign: 'center' }}>
                  <div style={{ fontSize: '12px', color: '#6b7280' }}>Админы</div>
                  <div style={{ fontSize: '18px', fontWeight: 'bold', color: '#0060DE' }}>
                    {stats.total_admins || 0}
                  </div>
                </div>
                <div style={{ flex: 1, textAlign: 'center' }}>
                  <div style={{ fontSize: '12px', color: '#6b7280' }}>Менеджеры</div>
                  <div style={{ fontSize: '18px', fontWeight: 'bold', color: '#ffc107' }}>
                    {stats.total_managers || 0}
                  </div>
                </div>
                <div style={{ flex: 1, textAlign: 'center' }}>
                  <div style={{ fontSize: '12px', color: '#6b7280' }}>Пользователи</div>
                  <div style={{ fontSize: '18px', fontWeight: 'bold', color: '#6b7280' }}>
                    {stats.total_regular_users || 0}
                  </div>
                </div>
              </div>
            </>
          ) : (
            <div className="loading-message">Загрузка статистики...</div>
          )}
        </div>
      </div>

      {/* Список всех пользователей */}
      <div className="manager-card" style={{ marginTop: '20px' }}>
        <h3>Все пользователи системы</h3>
        
        {loading && !users.length ? (
          <div className="loading-message">Загрузка пользователей...</div>
        ) : users.length === 0 ? (
          <div className="no-data-message">Нет пользователей</div>
        ) : (
          <div className="users-list">
            {users.map(u => (
              <div key={u.id} className="user-item">
                <div className="user-item-info">
                  <div className="user-item-name">{u.username}</div>
                  <div className="user-item-email">{u.email}</div>
                  <div className={`user-item-role ${
                    u.role === "ADMIN" ? "role-admin" : 
                    u.role === "MANAGER" ? "role-manager" : "role-user"
                  }`}>
                    {u.role === "ADMIN" ? "Администратор" : 
                     u.role === "MANAGER" ? "Менеджер" : "Пользователь"}
                  </div>
                </div>
                <div className="user-item-actions">
                  <span style={{ fontSize: '12px', color: '#6b7280' }}>
                    ID: {u.id}
                  </span>
                  
                  {u.id === user?.id && (
                    <span style={{ fontSize: '12px', color: '#6b7280', marginLeft: '8px' }}>
                      (Это вы)
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}