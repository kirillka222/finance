import React, { useState } from 'react';
import { filesAPI } from '../../services/api';
import './FileUpload.css';

const FileUpload = ({ transactionType, transactionId, onUploadComplete }) => {
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState('');
  const [dragActive, setDragActive] = useState(false);

  // 5.4. Ограничения на клиенте
  const MAX_FILE_SIZE = 5 * 1024 * 1024; // 5MB
  const ALLOWED_TYPES = ['image/jpeg', 'image/png', 'application/pdf'];
  const ALLOWED_EXTENSIONS = ['.jpg', '.jpeg', '.png', '.pdf'];

  const validateFile = (file) => {
    // Проверка размера
    if (file.size > MAX_FILE_SIZE) {
      throw new Error(`Файл слишком большой. Максимум 5MB`);
    }

    // Проверка типа по MIME
    if (!ALLOWED_TYPES.includes(file.type)) {
      throw new Error('Недопустимый тип файла. Разрешены: JPG, PNG, PDF');
    }

    // Проверка расширения
    const ext = '.' + file.name.split('.').pop().toLowerCase();
    if (!ALLOWED_EXTENSIONS.includes(ext)) {
      throw new Error('Недопустимое расширение файла');
    }

    return true;
  };

  const handleFileSelect = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;

    await uploadFile(file);
  };

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleDrop = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);

    const file = e.dataTransfer.files?.[0];
    if (!file) return;

    await uploadFile(file);
  };

  const uploadFile = async (file) => {
    setError('');
    setUploading(true);
    setProgress(0);

    try {
      // 5.4. Валидация на клиенте
      validateFile(file);

      // 6.1. Загрузка с индикацией прогресса
      const xhr = new XMLHttpRequest();
      
      xhr.upload.addEventListener('progress', (event) => {
        if (event.lengthComputable) {
          const percentComplete = Math.round((event.loaded * 100) / event.total);
          setProgress(percentComplete);
        }
      });

      const formData = new FormData();
      formData.append('file', file);

      const token = localStorage.getItem('token');

      const response = await new Promise((resolve, reject) => {
        xhr.open('POST', `http://localhost:8000/api/upload/${transactionType}/${transactionId}`, true);
        xhr.setRequestHeader('Authorization', `Bearer ${token}`);
        
        xhr.onload = () => {
          if (xhr.status >= 200 && xhr.status < 300) {
            resolve(JSON.parse(xhr.responseText));
          } else {
            reject(new Error(xhr.responseText || 'Ошибка загрузки'));
          }
        };
        
        xhr.onerror = () => reject(new Error('Ошибка сети'));
        xhr.send(formData);
      });

      // 6.4. Обработка успеха
      if (onUploadComplete) {
        onUploadComplete(response);
      }

      setProgress(100);
      setTimeout(() => setProgress(0), 1000);

    } catch (err) {
      // 6.4. Обработка ошибок
      console.error('Upload error:', err);
      setError(err.message || 'Ошибка загрузки файла');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="file-upload-container">
      <div
        className={`drop-zone ${dragActive ? 'active' : ''} ${uploading ? 'uploading' : ''}`}
        onDragEnter={handleDrag}
        onDragLeave={handleDrag}
        onDragOver={handleDrag}
        onDrop={handleDrop}
        onClick={() => document.getElementById('file-input')?.click()}
      >
        <input
          id="file-input"
          type="file"
          onChange={handleFileSelect}
          accept={ALLOWED_EXTENSIONS.join(',')}
          style={{ display: 'none' }}
          disabled={uploading}
        />
        
        <div className="upload-icon">📎</div>
        <div className="upload-text">
          {uploading ? 'Загрузка...' : 'Перетащите файл или нажмите для выбора'}
        </div>
        <div className="upload-hint">
          Поддерживаются: JPG, PNG, PDF (макс. 5MB)
        </div>

        {uploading && (
          <div className="progress-bar-container">
            <div className="progress-bar" style={{ width: `${progress}%` }}>
              {progress}%
            </div>
          </div>
        )}

        {error && (
          <div className="upload-error">
            ⚠️ {error}
          </div>
        )}
      </div>
    </div>
  );
};

export default FileUpload;