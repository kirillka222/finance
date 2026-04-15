const API_URL = '/api';

// 5.3. Переменные для управления обновлением токена
let isRefreshing = false;
let failedQueue = [];

// 👇 Функция для проверки валидности строки для HTTP заголовков
const isValidHeaderString = (str) => {
  if (!str) return true;
  // HTTP заголовки должны быть только в ASCII (ISO-8859-1)
  for (let i = 0; i < str.length; i++) {
    const code = str.charCodeAt(i);
    if (code > 255) { // Выходит за пределы ISO-8859-1
      console.log(`❌ Найден недопустимый символ: ${str[i]} (code: ${code})`);
      return false;
    }
  }
  return true;
};

// 👇 Функция для очистки токена от недопустимых символов
const sanitizeToken = (token) => {
  if (!token) return token;
  // Оставляем только ASCII символы (коды 32-126 + некоторые служебные)
  let clean = '';
  for (let i = 0; i < token.length; i++) {
    const code = token.charCodeAt(i);
    // Разрешаем: буквы, цифры, знаки пунктуации, -, _, ., =
    if ((code >= 32 && code <= 126) || code === 9 || code === 10 || code === 13) {
      clean += token[i];
    } else {
      console.log(`🧹 Удален недопустимый символ: ${token[i]} (code: ${code})`);
    }
  }
  return clean;
};

// Обработка очереди запросов при обновлении токена
const processQueue = (error, token = null) => {
  failedQueue.forEach(prom => {
    if (error) {
      prom.reject(error);
    } else {
      prom.resolve(token);
    }
  });
  failedQueue = [];
};

// Функция для выполнения запросов с авторизацией и автоматическим обновлением токена
export const apiRequest = async (endpoint, options = {}) => {
  // Обработка params для GET запросов
  let url = endpoint;
  if (options.params && Object.keys(options.params).length > 0) {
    const queryParams = new URLSearchParams();
    Object.entries(options.params).forEach(([key, value]) => {
      if (value !== '' && value !== null && value !== undefined) {
        queryParams.append(key, value);
      }
    });
    const queryString = queryParams.toString();
    if (queryString) {
      url = `${endpoint}?${queryString}`;
    }
    delete options.params; // Удаляем params из options, чтобы не мешали
  }
  
  // Получаем токен при каждом запросе
  const getToken = () => {
    const token = localStorage.getItem('token');
    // 👇 ВАЖНО: проверяем токен на валидность перед использованием
    if (token && !isValidHeaderString(token)) {
      console.error('❌ Токен содержит недопустимые символы!');
      // Очищаем токен
      localStorage.removeItem('token');
      return null;
    }
    return token;
  };
  
  const executeRequest = async (token) => {
    const headers = {
      'Content-Type': 'application/json',
      ...options.headers,
    };

    if (token) {
      // 👇 ОЧИЩАЕМ токен перед отправкой
      const cleanToken = sanitizeToken(token);
      if (cleanToken !== token) {
        console.log('🧹 Токен был очищен от недопустимых символов');
        // Сохраняем очищенный токен обратно
        localStorage.setItem('token', cleanToken);
      }
      
      headers['Authorization'] = `Bearer ${cleanToken}`;
      console.log(`🔑 Request to ${url} - Token length: ${cleanToken.length}`);
      console.log(`🔑 Token preview: ${cleanToken.substring(0, 20)}...`);
    } else {
      console.log(`⚠️ Request to ${url} - No token`);
    }

    try {
      const response = await fetch(`${API_URL}${url}`, {
        ...options,
        headers,
        credentials: 'include' // Важно для cookies с refresh token
      });
      
      console.log(`📊 Ответ от ${url}: статус ${response.status}`);
      
      // 👇 ВАЖНО: проверяем текст ответа для отладки
      if (!response.ok) {
        const responseText = await response.text().catch(() => 'Не удалось прочитать ответ');
        console.log(`📝 Текст ошибки: ${responseText.substring(0, 200)}`);
        
        // Пытаемся распарсить как JSON для деталей
        try {
          const errorJson = JSON.parse(responseText);
          console.log('📝 Детали ошибки:', errorJson);
        } catch (e) {
          // Не JSON, уже вывели как текст
        }
      }
      
      return response;
    } catch (fetchError) {
      // 👇 Обрабатываем ошибку с недопустимыми символами
      if (fetchError.message.includes('String contains non ISO-8859-1 code point')) {
        console.error('❌ Обнаружены недопустимые символы в заголовках!');
        // Очищаем токен и перенаправляем
        localStorage.removeItem('token');
        
        // 👇 ФОРСИРОВАННЫЙ РЕДИРЕКТ
        console.log('🚨 Перенаправление на страницу входа...');
        
        // Пробуем разные способы
        try {
          window.location.href = '/login';
        } catch (e) {
          // Если не сработало, пробуем через replace
          window.location.replace('/login');
        }
        
        throw new Error('Токен содержит недопустимые символы');
      }
      throw fetchError;
    }
  };

  try {
    // Первая попытка с текущим токеном
    let response = await executeRequest(getToken());

    // 👇 ДОБАВЛЕНО: проверка на любую ошибку авторизации (не только 401)
    const isAuthError = response.status === 401 || response.status === 403 || response.status === 422;
    
    if (isAuthError && !options._retry) {
      console.log(`🔄 Ошибка авторизации (${response.status}), пробуем обновить токен...`);
      
      if (isRefreshing) {
        // Если уже обновляем - добавляем в очередь
        console.log('⏳ Ожидание обновления токена...');
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        })
          .then(token => {
            options._retry = true;
            return apiRequest(endpoint, options);
          })
          .catch(err => {
            throw err;
          });
      }

      options._retry = true;
      isRefreshing = true;

      try {
        // 5.3. Вызов эндпоинта обновления токена
        console.log('🔄 Отправка запроса на обновление токена...');
        const refreshResponse = await fetch(`${API_URL}/auth/refresh`, {
          method: 'POST',
          credentials: 'include', // Важно - токен в cookie
        });

        console.log(`📊 Ответ от /auth/refresh: статус ${refreshResponse.status}`);

        if (!refreshResponse.ok) {
          const refreshErrorText = await refreshResponse.text().catch(() => 'Неизвестная ошибка');
          console.error('❌ Ошибка обновления токена:', refreshErrorText);
          throw new Error(`Не удалось обновить токен: ${refreshResponse.status}`);
        }

        const refreshData = await refreshResponse.json();
        
        // 👇 Проверяем новый токен
        if (!isValidHeaderString(refreshData.access_token)) {
          throw new Error('Новый токен содержит недопустимые символы');
        }
        
        console.log('✅ Токен успешно обновлен:', refreshData);
        
        // Сохраняем новый токен
        localStorage.setItem('token', refreshData.access_token);
        console.log('✅ Новый токен сохранен в localStorage');

        // Обрабатываем очередь
        processQueue(null, refreshData.access_token);
        
        // Повторяем исходный запрос
        response = await executeRequest(refreshData.access_token);
      } catch (refreshError) {
        // 5.5. Ошибка обновления - очищаем состояние
        console.error('❌ Критическая ошибка обновления токена:', refreshError);
        processQueue(refreshError, null);
        
        // Очищаем невалидный токен
        console.log('🧹 Очищаем токен и перенаправляем на логин');
        localStorage.removeItem('token');
        
        // 👇 УСИЛЕННЫЙ редирект
        console.log('🚨 Перенаправление на страницу входа...');
        
        // Пробуем несколько способов
        try {
          window.location.href = '/login';
        } catch (e) {
          // Запасной вариант через replace
          window.location.replace('/login');
        }
        
        // Еще один запасной вариант
        setTimeout(() => {
          if (window.location.pathname !== '/login') {
            window.location.assign('/login');
          }
        }, 200);
        
        throw new Error('Сессия истекла. Пожалуйста, войдите снова.');
      } finally {
        isRefreshing = false;
      }
    }

    // Обработка не-успешных ответов
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      const errorMessage = errorData.detail || errorData.message || `Ошибка ${response.status}`;
      console.error(`❌ API Error (${response.status}):`, errorMessage);
      throw new Error(errorMessage);
    }

    return response.json();
  } catch (error) {
    console.error(`❌ API Request failed (${endpoint}):`, error.message);
    
    // 👇 Проверяем, не из-за плохих символов ли ошибка
    if (error.message.includes('non ISO-8859-1') || 
        error.message.includes('недопустимые символы') ||
        error.message.includes('Failed to execute')) {
      console.log('🧹 Очищаем все и редирект на логин');
      localStorage.removeItem('token');
      
      // Финальный редирект
      try {
        window.location.href = '/login';
      } catch (e) {
        window.location.replace('/login');
      }
    }
    
    throw error;
  }
};

// API для авторизации
export const authAPI = {
  login: async (username, password) => {
    console.log('🔄 Login attempt with username:', username);
    return apiRequest('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ 
        username, 
        password,
        remember_me: false 
      }),
    });
  },

  register: async (userData) => {
    console.log('🔄 Register attempt with login:', userData.login);
    return apiRequest('/auth/register', {
      method: 'POST',
      body: JSON.stringify({
        login: userData.login,
        password: userData.password,
        email: userData.email,
        role: userData.role || "USER"
      }),
    });
  },

  getMe: async () => {
    const token = localStorage.getItem('token');
    console.log('🔍 Getting user info, token exists:', !!token);

    if (!token) {
      console.log('❌ No token found for /auth/me');
      throw new Error('Токен не найден');
    }

    try {
      return await apiRequest('/auth/me');
    } catch (error) {
      console.error('❌ Error getting user info:', error.message);
      throw error;
    }
  },

  logout: async () => {
    console.log('🔄 Logout request');
    return apiRequest('/auth/logout', {
      method: 'POST',
    });
  }
};

// API для транзакций - ОБНОВЛЕНО для dohod/rashod
export const transactionsAPI = {
  getTransactions: async () => {
    console.log('📊 Loading transactions list...');
    try {
      const [income, expenses] = await Promise.all([
        apiRequest('/record/list').catch(() => []),
        apiRequest('/spend/list').catch(() => [])
      ]);

      // Добавляем displayType для отображения (Доход/Расход)
      const combined = [
        ...income.map(item => ({ 
          ...item, 
          type: 'dohod', 
          displayType: 'Доход',
          icon: '💰'
        })),
        ...expenses.map(item => ({ 
          ...item, 
          type: 'rashod', 
          displayType: 'Расход',
          icon: '💸'
        }))
      ];

      const sorted = combined.sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
      console.log(`✅ Loaded ${sorted.length} transactions`);
      return sorted;
    } catch (error) {
      console.error('❌ Error loading transactions:', error);
      return [];
    }
  },

  searchTransactions: async (endpoint, params) => {
    console.log('🔍 Searching transactions with params:', params);
    
    try {
      const response = await apiRequest(endpoint, {
        method: 'GET',
        params: params
      });
      return response;
    } catch (error) {
      console.error('❌ Search failed:', error);
      throw error;
    }
  },

  addIncome: async (data) => {
    console.log('➕ Adding income:', data);
    return apiRequest('/record', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  addExpense: async (data) => {
    console.log('➕ Adding expense:', data);
    return apiRequest('/spend', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  deleteTransaction: async (id, type) => {
    console.log(`🗑 Deleting ${type} record: ${id}`);
    const endpoint = type === 'dohod' ? `/record/${id}` : `/spend/${id}`;
    return apiRequest(endpoint, {
      method: 'DELETE',
    });
  }
};

// API для баланса
export const balanceAPI = {
  getBalance: async () => {
    console.log('💰 Loading balance...');
    try {
      const data = await apiRequest('/balance/detailed');
      console.log('✅ Balance loaded:', data.summary);
      return data;
    } catch (error) {
      console.error('❌ Error loading balance:', error);
      return {
        summary: {
          total_income: 0,
          total_expenses: 0,
          balance: 0,
          income_count: 0,
          expenses_count: 0,
          avg_income: 0,
          avg_expense: 0
        }
      };
    }
  }
};

// API для категорий
export const categoriesAPI = {
  getCategories: async () => {
    console.log('🏷 Loading categories...');
    try {
      const categories = await apiRequest('/category');
      console.log(`✅ Loaded ${categories.length} categories`);
      return categories;
    } catch (error) {
      console.error('❌ Error loading categories:', error);
      return [];
    }
  },

  createCategory: async (data) => {
    console.log('➕ Creating category:', data);
    return apiRequest('/category', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  },

  deleteCategory: async (id) => {
    console.log(`🗑 Deleting category: ${id}`);
    return apiRequest(`/category/${id}`, {
      method: 'DELETE',
    });
  }
};

// API для депозита
export const depositAPI = {
  calculate: async (data) => {
    console.log('🧮 Calculating deposit:', data);
    return apiRequest('/deposit/calculate', {
      method: 'POST',
      body: JSON.stringify(data),
    });
  }
};

// API для менеджера
export const managerAPI = {
  getOverallBalance: async () => {
    console.log('💰 Getting overall balance...');
    return apiRequest('/manager/overall-balance');
  },

  getAllUsers: async () => {
    console.log('👥 Getting all users...');
    return apiRequest('/manager/users');
  },

  searchUsers: async (query) => {
    console.log(`🔍 Searching users with query: ${query}`);
    return apiRequest(`/manager/users/search?q=${encodeURIComponent(query)}`);
  },

  getUserBalance: async (userId) => {
    console.log(`💰 Getting balance for user ${userId}...`);
    return apiRequest(`/manager/users/${userId}/balance`);
  },

  getSystemStats: async () => {
    console.log('📊 Getting system stats...');
    try {
      const stats = await apiRequest('/manager/stats');
      console.log('✅ System stats loaded:', stats);
      return stats;
    } catch (error) {
      console.error('❌ Error loading system stats:', error);
      return {
        total_users: 0,
        total_admins: 0,
        total_managers: 0,
        total_regular_users: 0,
        total_income: 0,
        total_expenses: 0,
        total_balance: 0,
        transactions_count: 0,
        categories_count: 0
      };
    }
  }
};

// API для администратора
export const adminAPI = {
  getAllUsers: async () => {
    console.log('👥 Getting all users (admin)...');
    return apiRequest('/admin/users');
  },

  getUserBalance: async (userId) => {
    console.log(`💰 Getting balance for user ${userId}...`);
    return apiRequest(`/admin/users/${userId}/balance`);
  },

  updateUserRole: async (userId, role) => {
    console.log(`🔄 Updating role for user ${userId} to ${role}...`);
    return apiRequest(`/admin/users/${userId}/role`, {
      method: 'PATCH',
      body: JSON.stringify({ role }),
    });
  },

  deleteUser: async (userId) => {
    console.log(`🗑 Deleting user ${userId}...`);
    return apiRequest(`/admin/users/${userId}`, {
      method: 'DELETE',
    });
  },

  debugUser: async (userId) => {
    console.log(`🔍 Debugging user ${userId}...`);
    return apiRequest(`/admin/debug/user/${userId}`);
  },

  fixUserData: async (userId) => {
    console.log(`🔧 Fixing user ${userId} data...`);
    return apiRequest(`/admin/fix/user/${userId}`, {
      method: 'POST',
    });
  }
};

// ========== API ДЛЯ РАБОТЫ С ФАЙЛАМИ ==========
export const filesAPI = {
  // 5.1. Загрузка файла с отслеживанием прогресса
  uploadFileWithProgress: (transactionType, transactionId, file, onProgress) => {
    return new Promise((resolve, reject) => {
      console.log(`📤 Uploading file with progress for ${transactionType} ${transactionId}:`, file.name);
      
      const formData = new FormData();
      formData.append('file', file);
      
      const token = localStorage.getItem('token');
      const xhr = new XMLHttpRequest();
      
      xhr.upload.addEventListener('progress', (event) => {
        if (event.lengthComputable && onProgress) {
          const percentComplete = Math.round((event.loaded * 100) / event.total);
          onProgress(percentComplete);
        }
      });
      
      xhr.addEventListener('load', () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            const result = JSON.parse(xhr.responseText);
            console.log('✅ File uploaded with progress:', result);
            resolve(result);
          } catch (e) {
            reject(new Error('Invalid response from server'));
          }
        } else {
          try {
            const error = JSON.parse(xhr.responseText);
            reject(new Error(error.detail || `Upload failed with status ${xhr.status}`));
          } catch (e) {
            reject(new Error(`Upload failed with status ${xhr.status}`));
          }
        }
      });
      
      xhr.addEventListener('error', () => {
        reject(new Error('Network error during upload'));
      });
      
      xhr.open('POST', `http://localhost:8000/api/upload/${transactionType}/${transactionId}`);
      xhr.setRequestHeader('Authorization', `Bearer ${token}`);
      xhr.send(formData);
    });
  },
  
  // 6.2. Получение списка файлов транзакции
  getTransactionFiles: async (transactionType, transactionId) => {
    console.log(`📋 Getting files for ${transactionType} ${transactionId}`);
    try {
      const response = await apiRequest(`/transactions/${transactionType}/${transactionId}/files`);
      console.log(`✅ Found ${response.files?.length || 0} files`);
      return response;
    } catch (error) {
      console.error('❌ Error getting files:', error);
      throw error;
    }
  },
  
  // 5.2. Получение pre-signed URL для скачивания
  getDownloadUrl: async (fileId) => {
    console.log(`🔗 Getting download URL for file ${fileId}`);
    try {
      const response = await apiRequest(`/files/${fileId}/download`);
      console.log('✅ Download URL received');
      return response;
    } catch (error) {
      console.error('❌ Error getting download URL:', error);
      throw error;
    }
  },
  
  // 5.3. Удаление файла
  deleteFile: async (fileId) => {
    console.log(`🗑 Deleting file ${fileId}`);
    try {
      const response = await apiRequest(`/files/${fileId}`, {
        method: 'DELETE',
      });
      console.log('✅ File deleted:', response);
      return response;
    } catch (error) {
      console.error('❌ Error deleting file:', error);
      throw error;
    }
  }
};

// Утилиты
export const testConnection = async () => {
  try {
    const response = await fetch(`${API_URL}/health`);
    const data = await response.json();
    console.log('🔌 API Connection test:', data);
    return data.status === 'healthy';
  } catch (error) {
    console.error('🔌 Connection test failed:', error);
    return false;
  }
};

export const checkAuth = () => {
  const token = localStorage.getItem('token');
  console.log('🔐 Auth check:', token ? 'Token exists' : 'No token');
  return !!token;
};

export const debugToken = async () => {
  try {
    console.log('🧪 Testing token transfer...');
    const token = localStorage.getItem('token');
    if (!token) {
      console.log('🧪 No token in localStorage');
      return { error: 'No token' };
    }

    console.log('🧪 Token in localStorage:', token.length, 'chars');
    console.log('🧪 Token prefix:', token.substring(0, 50));

    const result = await apiRequest('/debug/token');
    console.log('🧪 Debug result:', result);
    return result;
  } catch (error) {
    console.error('🧪 Debug failed:', error);
    return { error: error.message };
  }
};