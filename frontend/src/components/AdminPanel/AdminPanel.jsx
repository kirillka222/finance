import React, { useState, useEffect } from "react";
import "./AdminPanel.css";
import { adminAPI, managerAPI } from "../../services/api";
import { useAuth } from "../../contexts/AuthContext"; // 👈 1. Импортируем хук

export default function AdminPanel() { // 👈 2. Убираем props
  const { user } = useAuth(); // 👈 3. Получаем пользователя из контекста
  
  const [searchLogin, setSearchLogin] = useState("");
  const [searchedUser, setSearchedUser] = useState(null);
  const [userBalance, setUserBalance] = useState(null);
  const [users, setUsers] = useState([]);
  const [overallBalance, setOverallBalance] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [selectedRole, setSelectedRole] = useState({});

  // 👇 4. Используем user из контекста вместо currentUser
  const isAdmin = user?.role === "ADMIN";
  const isManager = user?.role === "MANAGER";
  const canView = isAdmin || isManager;

  useEffect(() => {
    if (canView) {
      loadData();
    }
  }, [user]); // 👈 5. Зависимость от user вместо currentUser

  const loadData = async () => {
    setLoading(true);
    setError("");
    
    try {
      const usersData = await (isAdmin ? adminAPI.getAllUsers() : managerAPI.getAllUsers());
      setUsers(usersData);
      
      if (isAdmin) {
        const roles = {};
        usersData.forEach(user => {
          roles[user.id] = user.role;
        });
        setSelectedRole(roles);
      }
      
      if (isManager) {
        try {
          const balanceData = await managerAPI.getOverallBalance();
          setOverallBalance(balanceData);
        } catch (balanceErr) {
          console.error("Ошибка загрузки общего баланса:", balanceErr);
        }
      }
      
    } catch (error) {
      setError("Ошибка загрузки данных");
      console.error("Ошибка загрузки:", error);
    } finally {
      setLoading(false);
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
      
      // Загружаем баланс пользователя
      try {
        console.log(`🔄 Загрузка баланса для пользователя ${foundUser.username} (ID: ${foundUser.id})...`);
        const balance = await (isAdmin ? adminAPI.getUserBalance(foundUser.id) : managerAPI.getUserBalance(foundUser.id));
        console.log("✅ Баланс пользователя загружен:", balance);
        setUserBalance(balance);
      } catch (balanceError) {
        console.error("❌ Ошибка загрузки баланса:", balanceError);
        setUserBalance(null);
      }
      
    } catch (error) {
      setError("Ошибка при поиске пользователя");
      console.error("Ошибка поиска:", error);
    } finally {
      setLoading(false);
    }
  };

  const handleRoleChange = async (userId, newRole) => {
    if (!isAdmin) return;
    
    if (!window.confirm(`Вы уверены, что хотите изменить роль пользователя на ${newRole}?`)) {
      return;
    }

    setLoading(true);
    setError("");
    setSuccess("");

    try {
      await adminAPI.updateUserRole(userId, newRole);
      
      setSelectedRole(prev => ({ ...prev, [userId]: newRole }));
      setUsers(users.map(u => 
        u.id === userId ? { ...u, role: newRole } : u
      ));
      
      setSuccess(`Роль пользователя успешно изменена на ${newRole}`);
      
      if (searchedUser && searchedUser.id === userId) {
        setSearchedUser({ ...searchedUser, role: newRole });
      }
    } catch (error) {
      setError("Ошибка при изменении роли");
      console.error("Ошибка изменения роли:", error);
    } finally {
      setLoading(false);
    }
  };

  const handleDeleteUser = async (userId, username) => {
    if (!isAdmin) return;
    
    if (!window.confirm(`Вы уверены, что хотите удалить пользователя ${username}?`)) {
      return;
    }

    setLoading(true);
    setError("");
    setSuccess("");

    try {
      await adminAPI.deleteUser(userId);
      setSuccess(`Пользователь ${username} успешно удален`);
      await loadData();
      
      if (searchedUser && searchedUser.id === userId) {
        setSearchedUser(null);
        setUserBalance(null);
        setSearchLogin("");
      }
    } catch (error) {
      setError("Ошибка при удалении пользователя");
      console.error("Ошибка удаления:", error);
    } finally {
      setLoading(false);
    }
  };

  // Если нет прав - ничего не показываем
  if (!canView) {
    return null;
  }

  return (
    <div className="admin-panel">
      <h2 className="admin-title">
        {isAdmin ? "Панель администратора" : "Панель менеджера"}
      </h2>

      {error && (
        <div className="error-message-admin">
          {error}
        </div>
      )}

      {success && (
        <div className="success-message">
          {success}
        </div>
      )}

      {/* Общий баланс - только для менеджера */}
      {isManager && overallBalance && (
        <div className="admin-card" style={{ marginBottom: '20px' }}>
          <h3>Общий баланс всех пользователей</h3>
          <div style={{
            display: 'flex',
            justifyContent: 'space-around',
            alignItems: 'center',
            padding: '20px'
          }}>
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: '14px', color: '#6b7280' }}>Доходы</div>
              <div style={{ fontSize: '24px', fontWeight: 'bold', color: '#00A36E' }}>
                +{overallBalance.summary.total_income.toFixed(2)} ₽
              </div>
            </div>
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: '14px', color: '#6b7280' }}>Расходы</div>
              <div style={{ fontSize: '24px', fontWeight: 'bold', color: '#E7000B' }}>
                -{overallBalance.summary.total_expenses.toFixed(2)} ₽
              </div>
            </div>
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontSize: '14px', color: '#6b7280' }}>Баланс</div>
              <div style={{ fontSize: '28px', fontWeight: 'bold', color: '#0060DE' }}>
                {overallBalance.summary.balance.toFixed(2)} ₽
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="admin-grid">
        {/* Поиск пользователя */}
        <div className="admin-card">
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

              {/* ТОЛЬКО БАЛАНС ПОЛЬЗОВАТЕЛЯ */}
              {userBalance ? (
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
              ) : (
                <div style={{ 
                  marginTop: '15px', 
                  color: '#6b7280', 
                  textAlign: 'center',
                  padding: '15px',
                  background: '#f8fafc',
                  borderRadius: '8px'
                }}>
                  Нет транзакций у пользователя
                </div>
              )}
            </div>
          )}
        </div>

        {/* Статистика */}
        <div className="admin-card">
          <h3>Статистика</h3>
          <div className="stats-summary">
            <div className="stat-item">
              <div className="stat-value">{users.length}</div>
              <div className="stat-label">Всего пользователей</div>
            </div>
            <div className="stat-item">
              <div className="stat-value">
                {users.filter(u => u.role === "ADMIN").length}
              </div>
              <div className="stat-label">Администраторов</div>
            </div>
            <div className="stat-item">
              <div className="stat-value">
                {users.filter(u => u.role === "MANAGER").length}
              </div>
              <div className="stat-label">Менеджеров</div>
            </div>
            <div className="stat-item">
              <div className="stat-value">
                {users.filter(u => u.role === "USER").length}
              </div>
              <div className="stat-label">Пользователей</div>
            </div>
          </div>
        </div>
      </div>

      {/* Список всех пользователей */}
      <div className="admin-card" style={{ marginTop: '20px' }}>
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
                  {/* Только для админа и не для себя - управление */}
                  {isAdmin && u.id !== user?.id && (
                    <>
                      <select
                        value={selectedRole[u.id] || u.role}
                        onChange={(e) => handleRoleChange(u.id, e.target.value)}
                        disabled={loading}
                        className="role-select"
                      >
                        <option value="USER">USER</option>
                        <option value="MANAGER">MANAGER</option>
                        <option value="ADMIN">ADMIN</option>
                      </select>
                      
                      <button
                        className="delete-user-btn"
                        onClick={() => handleDeleteUser(u.id, u.username)}
                        disabled={loading}
                      >
                        Удалить
                      </button>
                    </>
                  )}
                  
                  {/* Менеджер только видит ID */}
                  {isManager && (
                    <span style={{ fontSize: '12px', color: '#6b7280' }}>
                      ID: {u.id}
                    </span>
                  )}

                  {u.id === user?.id && (
                    <span style={{ fontSize: '12px', color: '#6b7280' }}>
                      Это вы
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