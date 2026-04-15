import React, { useState, useEffect } from 'react';
import { filesAPI } from '../../services/api';
import './FileList.css';

const FileList = ({ transactionType, transactionId }) => {
  const [files, setFiles] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Загрузка списка файлов
  const loadFiles = async () => {
    try {
      setLoading(true);
      const response = await filesAPI.getTransactionFiles(transactionType, transactionId);
      setFiles(response.files || []);
      setError('');
    } catch (err) {
      console.error('Error loading files:', err);
      setError('Не удалось загрузить список файлов');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (transactionId) {
      loadFiles();
    }
  }, [transactionType, transactionId]);

  // Скачивание файла
  const handleDownload = async (fileId, filename) => {
    try {
      const response = await filesAPI.getDownloadUrl(fileId);
      
      // Создаем временную ссылку и скачиваем
      const link = document.createElement('a');
      link.href = response.url;
      link.target = '_blank';
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    } catch (err) {
      console.error('Download error:', err);
      alert('Ошибка при скачивании файла');
    }
  };

  // Просмотр файла
  const handleView = (url) => {
    window.open(url, '_blank');
  };

  // Удаление файла
  const handleDelete = async (fileId) => {
    if (!window.confirm('Вы уверены, что хотите удалить этот файл?')) {
      return;
    }

    try {
      await filesAPI.deleteFile(fileId);
      // Обновляем список после удаления
      await loadFiles();
    } catch (err) {
      console.error('Delete error:', err);
      alert('Ошибка при удалении файла');
    }
  };

  const formatFileSize = (bytes) => {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  };

  const formatDate = (dateString) => {
    return new Date(dateString).toLocaleDateString('ru-RU', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  const getFileIcon = (mimeType) => {
    if (mimeType?.startsWith('image/')) return '🖼️';
    if (mimeType === 'application/pdf') return '📄';
    return '📎';
  };

  if (loading) {
    return <div className="file-list-loading">Загрузка файлов...</div>;
  }

  if (error) {
    return <div className="file-list-error">{error}</div>;
  }

  if (files.length === 0) {
    return (
      <div className="file-list-empty">
        <p>Нет прикрепленных файлов</p>
      </div>
    );
  }

  return (
    <div className="file-list">
      <h4>Прикрепленные файлы ({files.length})</h4>
      <div className="file-items">
        {files.map((file) => (
          <div key={file.id} className="file-item">
            <div className="file-icon">{getFileIcon(file.mime_type)}</div>
            <div className="file-info">
              <div className="file-name">{file.filename}</div>
              <div className="file-meta">
                <span className="file-size">{formatFileSize(file.file_size)}</span>
                <span className="file-date">{formatDate(file.uploaded_at)}</span>
              </div>
            </div>
            <div className="file-actions">
              <button
                className="file-action-btn view"
                onClick={() => handleView(file.url)}
                title="Просмотр"
                disabled={!file.url}
              >
                👁️
              </button>
              <button
                className="file-action-btn download"
                onClick={() => handleDownload(file.id, file.filename)}
                title="Скачать"
              >
                ⬇️
              </button>
              <button
                className="file-action-btn delete"
                onClick={() => handleDelete(file.id)}
                title="Удалить"
              >
                🗑️
              </button>
            </div>
            {file.error && (
              <div className="file-error">⚠️ {file.error}</div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};

export default FileList;