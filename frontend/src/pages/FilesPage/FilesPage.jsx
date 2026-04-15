import React, { useState, useEffect } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { filesAPI, transactionsAPI, categoriesAPI } from "../../services/api";
import "./FilesPage.css";

export default function FilesPage() {
  const location = useLocation();
  const navigate = useNavigate();
  
  const [filters, setFilters] = useState({
    transactionType: '',
    transactionId: '',
    page: 1,
    per_page: 20
  });

  const [transactions, setTransactions] = useState([]);
  const [categories, setCategories] = useState([]);
  const [files, setFiles] = useState([]);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState('');
  const [selectedTransaction, setSelectedTransaction] = useState(null);

  useEffect(() => {
    loadCategories();
    loadTransactions();
  }, []);

  useEffect(() => {
    if (filters.transactionId) {
      loadFiles();
    }
  }, [filters.transactionId, filters.transactionType]);

  const loadCategories = async () => {
    try {
      const cats = await categoriesAPI.getCategories();
      setCategories(cats);
    } catch (error) {
      console.error('Ошибка загрузки категорий:', error);
    }
  };

  const loadTransactions = async () => {
    try {
      setLoading(true);
      const transactions = await transactionsAPI.getTransactions();
      setTransactions(transactions);
    } catch (error) {
      console.error('Ошибка загрузки транзакций:', error);
    } finally {
      setLoading(false);
    }
  };

  const loadFiles = async () => {
    try {
      setLoading(true);
      const response = await filesAPI.getTransactionFiles(
        filters.transactionType,
        filters.transactionId
      );
      setFiles(response.files || []);
      
      const transaction = transactions.find(t => 
        t.id === parseInt(filters.transactionId) && 
        t.type === filters.transactionType
      );
      setSelectedTransaction(transaction);
      setError('');
    } catch (error) {
      console.error('Ошибка загрузки файлов:', error);
      setError('Не удалось загрузить файлы');
    } finally {
      setLoading(false);
    }
  };

  const handleTransactionSelect = (transaction) => {
    setFilters({
      ...filters,
      transactionType: transaction.type,
      transactionId: transaction.id,
      page: 1
    });
    setSelectedTransaction(transaction);
    setError('');
  };

  const handleFileUpload = async (event) => {
    const file = event.target.files?.[0];
    if (!file || !selectedTransaction) return;

    if (file.size > 5 * 1024 * 1024) {
      alert('Файл слишком большой. Максимальный размер 5MB');
      return;
    }

    const allowedTypes = ['image/jpeg', 'image/png', 'application/pdf'];
    if (!allowedTypes.includes(file.type)) {
      alert('Допустимые типы файлов: JPG, PNG, PDF');
      return;
    }

    setUploading(true);
    setUploadProgress(0);
    setError('');

    try {
      await filesAPI.uploadFileWithProgress(
        selectedTransaction.type,
        selectedTransaction.id,
        file,
        (progress) => setUploadProgress(progress)
      );
      await loadFiles();
      setUploadProgress(0);
    } catch (error) {
      console.error('Upload error:', error);
      setError('Ошибка при загрузке файла');
    } finally {
      setUploading(false);
    }
  };

  const handleDownload = async (fileId, filename) => {
    try {
      console.log('📥 Скачивание файла:', fileId);
      const response = await filesAPI.getDownloadUrl(fileId);
      console.log('✅ Получен URL:', response.url);

      if (!response || !response.url) {
        alert('Не удалось получить ссылку для скачивания');
        return;
      }

      const fileResponse = await fetch(response.url);
      if (!fileResponse.ok) {
        throw new Error(`Ошибка загрузки файла: ${fileResponse.status}`);
      }
      const blob = await fileResponse.blob();

      const blobUrl = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = blobUrl;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(blobUrl);
    } catch (err) {
      console.error('Download error:', err);
      alert('Ошибка при скачивании файла: ' + (err.message || 'Неизвестная ошибка'));
    }
  };

  const handleView = async (file) => {
    console.log('👁️ Просмотр файла:', file);
    if (file.url) {
      window.open(file.url, '_blank');
      return;
    }
    try {
      const response = await filesAPI.getDownloadUrl(file.id);
      if (response && response.url) {
        window.open(response.url, '_blank');
      } else {
        alert('URL файла не доступен');
      }
    } catch (err) {
      console.error('View error:', err);
      alert('Ошибка при открытии файла');
    }
  };

  const handleDelete = async (fileId) => {
    if (!window.confirm('Вы уверены, что хотите удалить этот файл?')) {
      return;
    }
    try {
      await filesAPI.deleteFile(fileId);
      await loadFiles();
    } catch (err) {
      console.error('Delete error:', err);
      alert('Ошибка при удалении файла');
    }
  };

  const formatDate = (dateString) => {
    if (!dateString) return '';
    try {
      return new Date(dateString).toLocaleDateString('ru-RU', {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
      });
    } catch {
      return '';
    }
  };

  const formatFileSize = (bytes) => {
    if (!bytes || bytes === 0) return '0 B';
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  };

  const getFileIcon = (mimeType) => {
    if (mimeType?.startsWith('image/')) return '🖼️';
    if (mimeType === 'application/pdf') return '📄';
    return '📎';
  };

  const getTransactionDisplay = (transaction) => {
    if (!transaction) return '';
    const category = categories.find(c => c.id === transaction.category_id);
    return `${transaction.icon} ${transaction.displayType} - ${category?.name || 'Без категории'} - ${transaction.quantity} ₽`;
  };

  return (
    <div className="files-page">
      <h1 className="page-title">Управление файлами</h1>
      
      <div className="files-container">
        <div className="transactions-sidebar">
          <h2>Транзакции</h2>
          <div className="transactions-list">
            {transactions.length === 0 ? (
              <div className="empty-state">Нет транзакций</div>
            ) : (
              transactions.map(transaction => (
                <div
                  key={`${transaction.type}-${transaction.id}`}
                  className={`transaction-item ${selectedTransaction?.id === transaction.id && selectedTransaction?.type === transaction.type ? 'active' : ''}`}
                  onClick={() => handleTransactionSelect(transaction)}
                >
                  <div className="transaction-type">
                    {transaction.icon}
                  </div>
                  <div className="transaction-info">
                    <div className="transaction-category">
                      {categories.find(c => c.id === transaction.category_id)?.name || 'Без категории'}
                    </div>
                    <div className="transaction-amount">
                      {transaction.quantity} ₽
                    </div>
                    <div className="transaction-date">
                      {formatDate(transaction.created_at)}
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="files-content">
          {selectedTransaction ? (
            <>
              <div className="selected-transaction-info">
                <h2>Файлы транзакции</h2>
                <div className="transaction-details">
                  {getTransactionDisplay(selectedTransaction)}
                </div>
              </div>

              <div className="upload-section">
                <label htmlFor="file-upload" className="upload-button">
                  {uploading ? 'Загрузка...' : '📎 Прикрепить файл'}
                </label>
                <input
                  id="file-upload"
                  type="file"
                  accept=".jpg,.jpeg,.png,.pdf"
                  onChange={handleFileUpload}
                  disabled={uploading}
                  style={{ display: 'none' }}
                />
                {uploading && (
                  <div className="upload-progress">
                    <div
                      className="progress-bar"
                      style={{ width: `${uploadProgress}%` }}
                    >
                      {uploadProgress}%
                    </div>
                  </div>
                )}
              </div>

              {error && (
                <div className="error-message">{error}</div>
              )}

              {loading ? (
                <div className="loading-state">Загрузка файлов...</div>
              ) : files.length === 0 ? (
                <div className="empty-state">
                  <p>Нет прикрепленных файлов</p>
                  <p className="empty-hint">Нажмите кнопку выше, чтобы загрузить файл</p>
                </div>
              ) : (
                <div className="files-grid">
                  {files.map(file => (
                    <div key={file.id} className="file-card">
                      <div
                        className="file-preview"
                        onClick={() => handleView(file)}
                      >
                        {file.mime_type?.startsWith('image/') ? (
                          <>
                            <img
                              src={file.url}
                              alt={file.filename}
                              className="file-image"
                              style={{
                                width: '100%',
                                height: '100%',
                                objectFit: 'cover'
                              }}
                              onError={(e) => {
                                e.target.style.display = 'none';
                                e.target.parentNode.querySelector('.fallback-icon').style.display = 'flex';
                              }}
                            />
                            <div
                              className="fallback-icon"
                              style={{
                                display: 'none',
                                width: '100%',
                                height: '100%',
                                alignItems: 'center',
                                justifyContent: 'center',
                                fontSize: '48px'
                              }}
                            >
                              🖼️
                            </div>
                          </>
                        ) : (
                          <div style={{ fontSize: '48px' }}>
                            {getFileIcon(file.mime_type)}
                          </div>
                        )}
                      </div>
                      <div className="file-details">
                        <div className="file-name" title={file.filename}>
                          {file.filename.length > 30
                            ? file.filename.substring(0, 27) + '...'
                            : file.filename}
                        </div>
                        <div className="file-meta">
                          <span>{formatFileSize(file.file_size)}</span>
                          <span>{formatDate(file.uploaded_at)}</span>
                        </div>
                      </div>
                      <div className="file-actions">
                        <button
                          className="file-action view"
                          onClick={() => handleView(file)}
                          title="Просмотр"
                        >
                          👁️
                        </button>
                        <button
                          className="file-action download"
                          onClick={() => handleDownload(file.id, file.filename)}
                          title="Скачать"
                        >
                          ⬇️
                        </button>
                        <button
                          className="file-action delete"
                          onClick={() => handleDelete(file.id)}
                          title="Удалить"
                        >
                          🗑️
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </>
          ) : (
            <div className="select-transaction-prompt">
              <h2>Выберите транзакцию</h2>
              <p>Чтобы увидеть или прикрепить файлы, выберите транзакцию из списка слева</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}