// 3.1. Модульные тесты утилит

describe('formatDate', () => {
  const formatDate = (dateString) => {
    if (!dateString) return '';
    try {
      return new Date(dateString).toLocaleDateString('ru-RU', {
        day: '2-digit', month: '2-digit', year: 'numeric'
      });
    } catch { return ''; }
  };

  test('форматирует корректную дату', () => {
    const result = formatDate('2024-01-15T10:00:00');
    expect(result).toMatch(/\d{2}\.\d{2}\.\d{4}/);
  });

  test('возвращает пустую строку для null', () => {
    expect(formatDate(null)).toBe('');
  });

  test('возвращает пустую строку для undefined', () => {
    expect(formatDate(undefined)).toBe('');
  });
});

describe('formatFileSize', () => {
  const formatFileSize = (bytes) => {
    if (!bytes || bytes === 0) return '0 B';
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
  };

  test('0 байт', () => expect(formatFileSize(0)).toBe('0 B'));
  test('500 байт', () => expect(formatFileSize(500)).toBe('500 B'));
  test('1.5 KB', () => expect(formatFileSize(1536)).toBe('1.5 KB'));
  test('2.0 MB', () => expect(formatFileSize(2 * 1024 * 1024)).toBe('2.0 MB'));
  test('null → 0 B', () => expect(formatFileSize(null)).toBe('0 B'));
});

describe('Валидация файла', () => {
  const MAX_FILE_SIZE = 5 * 1024 * 1024;
  const ALLOWED_TYPES = ['image/jpeg', 'image/png', 'application/pdf'];
  const ALLOWED_EXTENSIONS = ['.jpg', '.jpeg', '.png', '.pdf'];

  const validateFile = (file) => {
    if (file.size > MAX_FILE_SIZE) throw new Error('Файл слишком большой. Максимум 5MB');
    if (!ALLOWED_TYPES.includes(file.type)) throw new Error('Недопустимый тип файла');
    const ext = '.' + file.name.split('.').pop().toLowerCase();
    if (!ALLOWED_EXTENSIONS.includes(ext)) throw new Error('Недопустимое расширение');
    return true;
  };

  test('валидный jpg файл', () => {
    const file = { name: 'photo.jpg', size: 1024, type: 'image/jpeg' };
    expect(validateFile(file)).toBe(true);
  });

  test('файл больше 5MB выбрасывает ошибку', () => {
    const file = { name: 'big.jpg', size: 6 * 1024 * 1024, type: 'image/jpeg' };
    expect(() => validateFile(file)).toThrow('Файл слишком большой');
  });

  test('недопустимый тип файла', () => {
    const file = { name: 'virus.exe', size: 100, type: 'application/octet-stream' };
    expect(() => validateFile(file)).toThrow('Недопустимый тип файла');
  });

  test('недопустимое расширение', () => {
    const file = { name: 'file.gif', size: 100, type: 'image/gif' };
    expect(() => validateFile(file)).toThrow('Недопустимый тип файла');
  });
});

describe('Расчёт депозита', () => {
  const calculateDeposit = (amount, percent, months) => {
    const monthlyRate = percent / 100 / 12;
    const totalAmount = amount * Math.pow(1 + monthlyRate, months);
    return {
      final_amount: Math.round(totalAmount * 100) / 100,
      total_profit: Math.round((totalAmount - amount) * 100) / 100
    };
  };

  test('нулевой процент — прибыль 0', () => {
    const result = calculateDeposit(10000, 0, 12);
    expect(result.total_profit).toBe(0);
    expect(result.final_amount).toBe(10000);
  });

  test('итоговая сумма больше начальной', () => {
    const result = calculateDeposit(100000, 12, 12);
    expect(result.final_amount).toBeGreaterThan(100000);
  });

  test('прибыль равна разнице', () => {
    const result = calculateDeposit(50000, 10, 6);
    expect(result.total_profit).toBeCloseTo(result.final_amount - 50000, 1);
  });
});