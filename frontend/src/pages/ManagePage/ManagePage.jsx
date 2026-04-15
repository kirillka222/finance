// import React, { useState, useEffect } from "react";
// import { managerAPI } from "../../services/api";
// import "./ManagePage.css";

// export default function ManagePage() {
//   const [users, setUsers] = useState([]);
//   const [stats, setStats] = useState(null);
//   const [loading, setLoading] = useState(true);
//   const [searchQuery, setSearchQuery] = useState('');
//   const [searchResults, setSearchResults] = useState([]);
//   const [searching, setSearching] = useState(false);
//   const [error, setError] = useState('');

//   useEffect(() => {
//     loadData();
//   }, []);

//   const loadData = async () => {
//     setLoading(true);
//     try {
//       const [usersData, statsData] = await Promise.all([
//         managerAPI.getAllUsers(),
//         managerAPI.getSystemStats()
//       ]);
//       setUsers(usersData);
//       setStats(statsData);
//     } catch (error) {
//       console.error('Ошибка загрузки данных:', error);
//       setError('Не удалось загрузить данные');
//     } finally {
//       setLoading(false);
//     }
//   };

//   // 1.1. Поиск пользователей
//   const handleSearch = async () => {
//     if (!searchQuery.trim()) {
//       setSearchResults([]);
//       return;
//     }

//     setSearching(true);
//     setError('');
    
//     try {
//       const results = await managerAPI.searchUsers(searchQuery);
//       setSearchResults(results);
//     } catch (error) {
//       console.error('Ошибка поиска:', error);
//       setError('Ошибка при поиске');
//     } finally {
//       setSearching(false);
//     }
//   };

//   const handleKeyPress = (e) => {
//     if (e.key === 'Enter') {
//       handleSearch();
//     }
//   };

//   return (
//     <div className="manage-page">
//       <h1 className="page-title">Управление пользователями</h1>
      
//       {error && (
//         <div className="error-message">{error}</div>
//       )}
      
//       {/* Статистика */}
//       {stats && (
//         <div className="stats-card">
//           <h2>Статистика системы</h2>
//           <div className="stats-grid">
//             <div className="stat-item">
//               <div className="stat-value">{stats.total_users}</div>
//               <div className="stat-label">Всего пользователей</div>
//             </div>
//             <div className="stat-item">
//               <div className="stat-value">{stats.total_admins}</div>
//               <div className="stat-label">Администраторов</div>
//             </div>
//             <div className="stat-item">
//               <div className="stat-value">{stats.total_managers}</div>
//               <div className="stat-label">Менеджеров</div>
//             </div>
//             <div className="stat-item">
//               <div className="stat-value">{stats.total_regular_users}</div>
//               <div className="stat-label">Пользователей</div>
//             </div>
//             <div className="stat-item">
//               <div className="stat-value">{stats.total_balance.toFixed(2)} ₽</div>
//               <div className="stat-label">Общий баланс</div>
//             </div>
//             <div className="stat-item">
//               <div className="stat-value">{stats.transactions_count}</div>
//               <div className="stat-label">Транзакций</div>
//             </div>
//           </div>
//         </div>
//       )}
      
//       {/* Поиск пользователей */}
//       <div className="search-card">
//         <h2>Поиск пользователей</h2>
//         <div className="search-container">
//           <input
//             type="text"
//             placeholder="Введите логин или email для поиска..."
//             value={searchQuery}
//             onChange={(e) => setSearchQuery(e.target.value)}
//             onKeyPress={handleKeyPress}
//             className="search-input"
//           />
//           <button 
//             onClick={handleSearch}
//             disabled={searching || !searchQuery.trim()}
//             className="search-button"
//           >
//             {searching ? 'Поиск...' : 'Найти'}
//           </button>
//         </div>
        
//         {/* Результаты поиска */}
//         {searchResults.length > 0 && (
//           <div className="search-results">
//             <h3>Результаты поиска:</h3>
//             <div className="users-list">
//               {searchResults.map(user => (
//                 <div key={user.id} className="user-item">
//                   <div className="user-info">
//                     <div className="user-name">{user.username}</div>
//                     <div className="user-email">{user.email}</div>
//                     <div className={`user-role role-${user.role.toLowerCase()}`}>
//                       {user.role === 'ADMIN' ? 'Администратор' : 
//                        user.role === 'MANAGER' ? 'Менеджер' : 'Пользователь'}
//                     </div>
//                   </div>
//                 </div>
//               ))}
//             </div>
//           </div>
//         )}
        
//         {searchQuery && searchResults.length === 0 && !searching && (
//           <div className="no-results">Пользователи не найдены</div>
//         )}
//       </div>
      
//       {/* Список всех пользователей */}
//       <div className="users-card">
//         <h2>Все пользователи</h2>
//         {loading ? (
//           <div className="loading">Загрузка...</div>
//         ) : (
//           <div className="users-list">
//             {users.map(user => (
//               <div key={user.id} className="user-item">
//                 <div className="user-info">
//                   <div className="user-name">{user.username}</div>
//                   <div className="user-email">{user.email}</div>
//                   <div className={`user-role role-${user.role.toLowerCase()}`}>
//                     {user.role === 'ADMIN' ? 'Администратор' : 
//                      user.role === 'MANAGER' ? 'Менеджер' : 'Пользователь'}
//                   </div>
//                 </div>
//                 <div className="user-id">ID: {user.id}</div>
//               </div>
//             ))}
//           </div>
//         )}
//       </div>
//     </div>
//   );
// }