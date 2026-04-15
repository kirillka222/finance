FROM python:3.10

WORKDIR /app

# Устанавливаем системные зависимости
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Обновляем pip и устанавливаем setuptools
RUN python -m pip install --upgrade pip setuptools wheel

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Создаем .env файл если его нет
RUN if [ ! -f .env ]; then \
    echo "SECRET_KEY=your-super-secret-jwt-key-change-this-in-production-12345" > .env; \
    fi

EXPOSE 8000

# Запускаем приложение
# CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]