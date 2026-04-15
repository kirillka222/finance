from fastapi import FastAPI, HTTPException, Depends, Header, Response, Cookie, Query, UploadFile, File as FastAPIFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import PlainTextResponse, JSONResponse
from pydantic import BaseModel
from typing import List, Optional, Tuple
import sqlite3
import hashlib
import secrets
from contextlib import contextmanager
import time
from fastapi import Request
from jose import JWTError, jwt
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv
import traceback
import uuid
import magic  # для определения MIME-типа
from minio import Minio
from minio.error import S3Error
from io import BytesIO
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
import asyncio
import httpx
import xml.etree.ElementTree as ET

# Загружаем переменные окружения
load_dotenv()

app = FastAPI()

# Конфигурация JWT
SECRET_KEY = os.getenv("SECRET_KEY", "your-super-secret-jwt-key-change-this-in-production-12345")
REFRESH_SECRET_KEY = os.getenv("REFRESH_SECRET_KEY", "your-refresh-secret-key-change-this-in-production-67890")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 15  # 15 минут для access token
REFRESH_TOKEN_EXPIRE_DAYS = 7  # 7 дней для refresh token

# 5.4. Конфигурация MinIO (S3-совместимое хранилище)
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "minio:9000")
MINIO_PUBLIC_ENDPOINT = os.getenv("MINIO_PUBLIC_ENDPOINT", "localhost:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin")
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "finance-app")
MINIO_SECURE = os.getenv("MINIO_SECURE", "false").lower() == "true"

# 5.4. Ограничения для файлов
ALLOWED_MIME_TYPES = ["image/jpeg", "image/png", "application/pdf"]
ALLOWED_EXTENSIONS = [".jpg", ".jpeg", ".png", ".pdf"]
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB

# Создаем пул потоков для генерации URL
executor = ThreadPoolExecutor(max_workers=10)

# Кэш для pre-signed URLs
url_cache = {}
url_cache_timestamp = {}


class MinIOManager:
    """Менеджер для работы с MinIO"""

    def __init__(self):
        self.internal_client = None  # upload/delete — через minio:9000
        self.public_client = None    # pre-signed URLs — через localhost:9000
        self._init_clients()

    def _init_clients(self):
        """
        Два клиента MinIO:
        - internal_client (minio:9000)     — upload, delete, проверка бакета.
        - public_client   (localhost:9000) — ТОЛЬКО генерация pre-signed URLs.

        MinIO включает hostname в подпись AWS Signature V4, поэтому URL нужно
        генерировать с тем hostname, по которому браузер обратится к файлу.

        Чтобы backend достучался до localhost:9000 изнутри контейнера,
        в docker-compose добавьте для сервиса backend:
            extra_hosts:
              - "localhost:host-gateway"
        """
        # Внутренний клиент
        try:
            self.internal_client = Minio(
                MINIO_ENDPOINT,
                access_key=MINIO_ACCESS_KEY,
                secret_key=MINIO_SECRET_KEY,
                secure=MINIO_SECURE
            )
            if not self.internal_client.bucket_exists(MINIO_BUCKET):
                self.internal_client.make_bucket(MINIO_BUCKET)
                print(f"✅ Created MinIO bucket: {MINIO_BUCKET}")
            else:
                print(f"✅ MinIO bucket exists: {MINIO_BUCKET}")
            print(f"✅ MinIO internal client OK ({MINIO_ENDPOINT})")
        except Exception as e:
            print(f"❌ MinIO internal client error: {str(e)}")
            self.internal_client = None

        # Публичный клиент не нужен — URL генерируем через internal_client,
        # затем заменяем hostname. MINIO_SERVER_URL в docker-compose гарантирует,
        # что MinIO принимает запросы с любым hostname (в т.ч. localhost:9000).
        self.public_client = None  # оставлен для совместимости, не используется
        print(f"✅ MinIO URL rewrite mode: {MINIO_ENDPOINT} → {MINIO_PUBLIC_ENDPOINT}")

    def upload_file(self, file_key: str, file_data: BytesIO, file_size: int, content_type: str):
        """Загрузить файл в MinIO через внутренний клиент"""
        if not self.internal_client:
            raise Exception("MinIO client not initialized")

        start_time = time.time()
        self.internal_client.put_object(
            MINIO_BUCKET,
            file_key,
            file_data,
            file_size,
            content_type=content_type
        )
        upload_time = time.time() - start_time
        print(f"📤 File uploaded in {upload_time:.3f}s")

    def delete_file(self, file_key: str):
        """Удалить файл из MinIO через внутренний клиент"""
        if not self.internal_client:
            raise Exception("MinIO client not initialized")

        self.internal_client.remove_object(MINIO_BUCKET, file_key)

    def get_presigned_url(self, file_key: str, expires: int = 3600) -> Optional[str]:
        """
        Возвращаем прямой публичный URL.
        Бакет MinIO сделан публичным командой:
            mc anonymous set public local/finance-app
        Поэтому подпись не нужна — файлы доступны напрямую.
        """
        url = f"http://{MINIO_PUBLIC_ENDPOINT}/{MINIO_BUCKET}/{file_key}"
        print(f"📋 Public URL: {url[:120]}...")
        return url

    async def get_presigned_url_async(self, file_key: str, expires: int = 3600) -> Optional[str]:
        """Асинхронное получение pre-signed URL"""
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            executor,
            self.get_presigned_url,
            file_key,
            expires
        )


# Инициализируем менеджер MinIO
minio_manager = MinIOManager()

security = HTTPBearer(auto_error=False)


# Middleware для логирования
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()

    print(f"\n📨 {'=' * 50}")
    print(f"📨 {request.method} {request.url}")
    print(f"📨 Headers:")

    headers = dict(request.headers)

    for key, value in headers.items():
        key_lower = key.lower()
        if key_lower == 'authorization' and value:
            if value.startswith('Bearer '):
                token_part = value[7:100]
                print(f"     {key}: Bearer {token_part}... (total: {len(value)} chars)")
            else:
                print(f"     {key}: {value[:100]}... (total: {len(value)} chars)")
        else:
            print(f"     {key}: {value}")

    try:
        response = await call_next(request)
    except Exception as e:
        print(f"❌ Error in request: {str(e)}")
        traceback.print_exc()
        raise

    process_time = time.time() - start_time
    print(f"📤 Response: {response.status_code} - Time: {process_time:.2f}s")
    print(f"📨 {'=' * 50}\n")

    return response


# Настраиваем CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://frontend:3000",
        "http://localhost:8000",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:8000"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*", "Authorization"],
    expose_headers=["*"]
)


# ==================== СХЕМЫ PYDANTIC (DTO) ====================

class UserCreate(BaseModel):
    login: str
    password: str
    email: str
    role: str = "USER"


class LoginRequest(BaseModel):
    username: str
    password: str
    remember_me: bool = False


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    expires_in: int


class RefreshTokenResponse(BaseModel):
    access_token: str
    token_type: str
    expires_in: int


class LogoutResponse(BaseModel):
    message: str


class CreateSpend(BaseModel):
    quantity: float
    category_id: int


class CreateRecord(BaseModel):
    quantity: float
    category_id: int


class CreateDeposit(BaseModel):
    amount: float
    percent: float
    months: int = 12


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    role: str


class CategoryCreate(BaseModel):
    name: str
    category_type: str = "Rashod"


class CategoryResponse(BaseModel):
    id: int
    name: str
    category_type: str


class UserRoleUpdate(BaseModel):
    role: str


class SystemStatsResponse(BaseModel):
    total_users: int
    total_admins: int
    total_managers: int
    total_regular_users: int
    total_income: float
    total_expenses: float
    total_balance: float
    transactions_count: int
    categories_count: int


class TransactionFilter(BaseModel):
    category_id: Optional[int] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    min_amount: Optional[float] = None
    max_amount: Optional[float] = None
    search: Optional[str] = None


# 2.3. Модель параметров пагинации
class PaginationParams(BaseModel):
    page: int = 1
    per_page: int = 20
    sort_by: str = "created_at"
    sort_order: str = "desc"


# 2.3. Модель ответа с пагинацией
class PaginatedResponse(BaseModel):
    items: List[dict]
    total: int
    page: int
    per_page: int
    total_pages: int


# 5.1. Схема для информации о файле
class FileInfo(BaseModel):
    id: int
    filename: str
    file_size: int
    mime_type: str
    uploaded_at: datetime
    url: Optional[str] = None  # pre-signed URL


class FileUploadResponse(BaseModel):
    id: int
    filename: str
    file_size: int
    mime_type: str
    message: str = "Файл успешно загружен"


# ==================== РАБОТА С БД ====================

class UserRepository:
    @staticmethod
    def get_by_username(username: str) -> Optional[dict]:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, username, email, role, hashed_password FROM users WHERE username = ?",
                (username,)
            )
            user = cursor.fetchone()
            return dict(user) if user else None

    @staticmethod
    def get_by_id(user_id: int) -> Optional[dict]:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, username, email, role FROM users WHERE id = ?",
                (user_id,)
            )
            user = cursor.fetchone()
            return dict(user) if user else None

    @staticmethod
    def create_user(username: str, email: str, password_hash: str, role: str) -> int:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO users (username, email, hashed_password, role) VALUES (?, ?, ?, ?)",
                (username, email, password_hash, role)
            )
            user_id = cursor.lastrowid
            conn.commit()
            return user_id

    @staticmethod
    def update_role(user_id: int, new_role: str):
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE users SET role = ? WHERE id = ?",
                (new_role, user_id)
            )
            conn.commit()

    @staticmethod
    def delete_user(user_id: int):
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM dohods WHERE user_id = ?", (user_id,))
            cursor.execute("DELETE FROM rashods WHERE user_id = ?", (user_id,))
            cursor.execute("DELETE FROM categories WHERE user_id = ?", (user_id,))
            cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
            conn.commit()

    @staticmethod
    def get_all_users() -> List[dict]:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, username, email, role 
                FROM users 
                ORDER BY id
            """)
            return [dict(row) for row in cursor.fetchall()]

    @staticmethod
    def search_users(search_term: str) -> List[dict]:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, username, email, role 
                FROM users 
                WHERE username LIKE ? OR email LIKE ?
                ORDER BY username
            """, (f'%{search_term}%', f'%{search_term}%'))
            return [dict(row) for row in cursor.fetchall()]


class TokenRepository:
    @staticmethod
    def create_refresh_token(user_id: int, token: str, expires_at: datetime):
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO refresh_tokens (user_id, token, expires_at) VALUES (?, ?, ?)",
                (user_id, token, expires_at)
            )
            conn.commit()

    @staticmethod
    def verify_refresh_token(token: str) -> Optional[int]:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT user_id FROM refresh_tokens WHERE token = ? AND expires_at > datetime('now')",
                (token,)
            )
            result = cursor.fetchone()
            return result["user_id"] if result else None

    @staticmethod
    def revoke_refresh_token(token: str):
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM refresh_tokens WHERE token = ?", (token,))
            conn.commit()

    @staticmethod
    def revoke_all_user_tokens(user_id: int):
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM refresh_tokens WHERE user_id = ?", (user_id,))
            conn.commit()


class CategoryRepository:
    @staticmethod
    def get_user_categories(user_id: int) -> List[dict]:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, name, category_type 
                FROM categories 
                WHERE user_id = ? 
                ORDER BY name
            """, (user_id,))
            return [dict(row) for row in cursor.fetchall()]

    @staticmethod
    def get_by_id(category_id: int) -> Optional[dict]:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, name, category_type, user_id FROM categories WHERE id = ?",
                (category_id,)
            )
            category = cursor.fetchone()
            return dict(category) if category else None

    @staticmethod
    def create_category(name: str, category_type: str, user_id: int) -> int:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO categories (name, category_type, user_id) VALUES (?, ?, ?)",
                (name, category_type, user_id)
            )
            category_id = cursor.lastrowid
            conn.commit()
            return category_id

    @staticmethod
    def delete_category(category_id: int):
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM categories WHERE id = ?", (category_id,))
            conn.commit()

    @staticmethod
    def category_has_records(category_id: int) -> bool:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM dohods WHERE category_id = ?", (category_id,))
            income_count = cursor.fetchone()[0]
            cursor.execute("SELECT COUNT(*) FROM rashods WHERE category_id = ?", (category_id,))
            expense_count = cursor.fetchone()[0]
            return (income_count + expense_count) > 0


class RecordRepository:
    @staticmethod
    def get_user_records(user_id: int, limit: int = 1000) -> List[dict]:
        """Получить все доходы пользователя"""
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT d.id, d.quantity, d.category_id, d.created_at, c.name as category_name 
                FROM dohods d
                LEFT JOIN categories c ON d.category_id = c.id
                WHERE d.user_id = ?
                ORDER BY d.created_at DESC
                LIMIT ?
            """, (user_id, limit))
            return [dict(row) for row in cursor.fetchall()]

    @staticmethod
    def create_record(quantity: float, category_id: int, user_id: int) -> int:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO dohods (quantity, category_id, user_id) VALUES (?, ?, ?)",
                (quantity, category_id, user_id)
            )
            record_id = cursor.lastrowid
            conn.commit()
            return record_id

    @staticmethod
    def get_by_id(record_id: int) -> Optional[dict]:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT d.id, d.quantity, d.category_id, d.user_id, d.created_at, c.name as category_name 
                FROM dohods d
                LEFT JOIN categories c ON d.category_id = c.id
                WHERE d.id = ?
            """, (record_id,))
            record = cursor.fetchone()
            return dict(record) if record else None

    @staticmethod
    def update_record(record_id: int, quantity: float, category_id: int) -> Optional[dict]:
        """Обновить доход"""
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE dohods SET quantity = ?, category_id = ? WHERE id = ?",
                (quantity, category_id, record_id)
            )
            conn.commit()
            return RecordRepository.get_by_id(record_id)

    @staticmethod
    def delete_record(record_id: int):
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM dohods WHERE id = ?", (record_id,))
            conn.commit()

    @staticmethod
    def get_user_income_sum(user_id: int) -> float:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT COALESCE(SUM(quantity), 0) as total FROM dohods WHERE user_id = ?",
                (user_id,)
            )
            return cursor.fetchone()["total"] or 0


class SpendRepository:
    @staticmethod
    def get_user_spends(user_id: int, limit: int = 1000) -> List[dict]:
        """Получить все расходы пользователя"""
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT r.id, r.quantity, r.category_id, r.created_at, c.name as category_name 
                FROM rashods r
                LEFT JOIN categories c ON r.category_id = c.id
                WHERE r.user_id = ?
                ORDER BY r.created_at DESC
                LIMIT ?
            """, (user_id, limit))
            return [dict(row) for row in cursor.fetchall()]

    @staticmethod
    def create_spend(quantity: float, category_id: int, user_id: int) -> int:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO rashods (quantity, category_id, user_id) VALUES (?, ?, ?)",
                (quantity, category_id, user_id)
            )
            spend_id = cursor.lastrowid
            conn.commit()
            return spend_id

    @staticmethod
    def get_by_id(spend_id: int) -> Optional[dict]:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT r.id, r.quantity, r.category_id, r.user_id, r.created_at, c.name as category_name 
                FROM rashods r
                LEFT JOIN categories c ON r.category_id = c.id
                WHERE r.id = ?
            """, (spend_id,))
            spend = cursor.fetchone()
            return dict(spend) if spend else None

    @staticmethod
    def update_spend(spend_id: int, quantity: float, category_id: int) -> Optional[dict]:
        """Обновить расход"""
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE rashods SET quantity = ?, category_id = ? WHERE id = ?",
                (quantity, category_id, spend_id)
            )
            conn.commit()
            return SpendRepository.get_by_id(spend_id)

    @staticmethod
    def delete_spend(spend_id: int):
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM rashods WHERE id = ?", (spend_id,))
            conn.commit()

    @staticmethod
    def get_user_expenses_sum(user_id: int) -> float:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT COALESCE(SUM(quantity), 0) as total FROM rashods WHERE user_id = ?",
                (user_id,)
            )
            return cursor.fetchone()["total"] or 0


# 5.1. Репозиторий для работы с файлами в БД
class FileRepository:
    @staticmethod
    def create_file(
            transaction_id: int,
            transaction_type: str,
            filename: str,
            file_key: str,
            file_size: int,
            mime_type: str,
            uploaded_by: int
    ) -> int:
        """Сохранить метаданные файла в БД"""
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO files 
                (transaction_id, transaction_type, filename, file_key, file_size, mime_type, uploaded_by) 
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (transaction_id, transaction_type, filename, file_key, file_size, mime_type, uploaded_by))
            file_id = cursor.lastrowid
            conn.commit()
            return file_id

    @staticmethod
    def get_files_for_transaction(transaction_id: int, transaction_type: str) -> List[dict]:
        """Получить все файлы, прикрепленные к транзакции"""
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, filename, file_key, file_size, mime_type, uploaded_at
                FROM files
                WHERE transaction_id = ? AND transaction_type = ?
                ORDER BY uploaded_at DESC
            """, (transaction_id, transaction_type))
            return [dict(row) for row in cursor.fetchall()]

    @staticmethod
    def get_file_by_id(file_id: int) -> Optional[dict]:
        """Получить файл по ID"""
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, transaction_id, transaction_type, filename, file_key, file_size, mime_type, uploaded_by
                FROM files
                WHERE id = ?
            """, (file_id,))
            file = cursor.fetchone()
            return dict(file) if file else None

    @staticmethod
    def delete_file(file_id: int):
        """Удалить запись о файле из БД"""
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM files WHERE id = ?", (file_id,))
            conn.commit()

    @staticmethod
    def delete_files_for_transaction(transaction_id: int, transaction_type: str):
        """Удалить все файлы транзакции"""
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM files WHERE transaction_id = ? AND transaction_type = ?",
                (transaction_id, transaction_type)
            )
            conn.commit()


# ==================== СЛОЙ СЕРВИСОВ ====================

class AuthService:
    def __init__(self):
        self.user_repo = UserRepository()
        self.token_repo = TokenRepository()

    def hash_password(self, password: str) -> str:
        return hashlib.sha256(password.encode()).hexdigest()

    def authenticate_user(self, username: str, password: str) -> Optional[dict]:
        user = self.user_repo.get_by_username(username)
        if not user:
            return None
        expected_hash = self.hash_password(password)
        if expected_hash != user["hashed_password"]:
            return None
        return user

    def create_access_token(self, user_data: dict) -> str:
        to_encode = {
            "sub": user_data["username"],
            "user_id": user_data["id"],
            "role": user_data["role"]
        }
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        to_encode.update({
            "exp": expire,
            "iat": datetime.utcnow(),
            "type": "access"
        })
        return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

    def create_refresh_token(self, user_id: int) -> str:
        token = str(uuid.uuid4()) + secrets.token_urlsafe(32)
        expires_at = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
        self.token_repo.create_refresh_token(user_id, token, expires_at)
        return token

    def verify_refresh_token(self, token: str) -> Optional[int]:
        return self.token_repo.verify_refresh_token(token)

    def revoke_refresh_token(self, token: str):
        self.token_repo.revoke_refresh_token(token)

    def revoke_all_user_tokens(self, user_id: int):
        self.token_repo.revoke_all_user_tokens(user_id)

    def register_user(self, login: str, email: str, password: str, role: str = "USER") -> dict:
        existing = self.user_repo.get_by_username(login)
        if existing:
            raise HTTPException(status_code=400, detail="Пользователь уже существует")
        password_hash = self.hash_password(password)
        user_id = self.user_repo.create_user(login, email, password_hash, role)
        CategoryService.create_default_categories(user_id)
        return {
            "id": user_id,
            "username": login,
            "email": email,
            "role": role
        }


class TokenService:
    @staticmethod
    def verify_access_token(token: str) -> Optional[dict]:
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            return payload
        except jwt.ExpiredSignatureError:
            return None
        except JWTError:
            return None


class UserService:
    def __init__(self):
        self.user_repo = UserRepository()

    def get_current_user(self, username: str) -> Optional[dict]:
        return self.user_repo.get_by_username(username)

    def get_user_by_id(self, user_id: int) -> Optional[dict]:
        return self.user_repo.get_by_id(user_id)

    def get_all_users(self) -> List[dict]:
        return self.user_repo.get_all_users()

    def update_user_role(self, user_id: int, new_role: str):
        self.user_repo.update_role(user_id, new_role)

    def delete_user(self, user_id: int):
        self.user_repo.delete_user(user_id)

    def search_users(self, search_term: str) -> List[dict]:
        return self.user_repo.search_users(search_term)


class CategoryService:
    def __init__(self):
        self.category_repo = CategoryRepository()

    @staticmethod
    def create_default_categories(user_id: int):
        default_categories = [
            ('Зарплата', 'Dohod', user_id),
            ('Инвестиции', 'Dohod', user_id),
            ('Развлечения', 'Rashod', user_id),
            ('Еда', 'Rashod', user_id),
            ('Транспорт', 'Rashod', user_id),
            ('Жилье', 'Rashod', user_id),
            ('Образование', 'Rashod', user_id),
            ('Здоровье', 'Rashod', user_id),
        ]
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.executemany(
                "INSERT INTO categories (name, category_type, user_id) VALUES (?, ?, ?)",
                default_categories
            )
            conn.commit()

    def get_user_categories(self, user_id: int) -> List[dict]:
        return self.category_repo.get_user_categories(user_id)

    def get_category(self, category_id: int) -> Optional[dict]:
        return self.category_repo.get_by_id(category_id)

    def create_category(self, name: str, category_type: str, user_id: int) -> dict:
        existing = self.category_repo.get_user_categories(user_id)
        if any(cat["name"] == name for cat in existing):
            raise HTTPException(status_code=400, detail="Category already exists for this user")
        category_id = self.category_repo.create_category(name, category_type, user_id)
        return {
            "id": category_id,
            "name": name,
            "category_type": category_type
        }

    def delete_category(self, category_id: int, user_id: int):
        category = self.category_repo.get_by_id(category_id)
        if not category or category["user_id"] != user_id:
            raise HTTPException(status_code=404, detail="Category not found")
        if self.category_repo.category_has_records(category_id):
            raise HTTPException(
                status_code=400,
                detail="Cannot delete category with existing records"
            )
        self.category_repo.delete_category(category_id)


class RecordService:
    def __init__(self):
        self.record_repo = RecordRepository()
        self.category_repo = CategoryRepository()

    def get_user_records(self, user_id: int) -> List[dict]:
        return self.record_repo.get_user_records(user_id)

    def get_user_records_filtered(
            self,
            user_id: int,
            filters: TransactionFilter,
            pagination: PaginationParams
    ) -> dict:
        try:
            all_records = self.get_user_records(user_id)

            if filters.category_id:
                all_records = [r for r in all_records if r["category_id"] == filters.category_id]

            total = len(all_records)

            if pagination.sort_by == "created_at":
                all_records.sort(key=lambda x: x["created_at"], reverse=(pagination.sort_order == "desc"))
            elif pagination.sort_by == "quantity":
                all_records.sort(key=lambda x: x["quantity"], reverse=(pagination.sort_order == "desc"))

            start = (pagination.page - 1) * pagination.per_page
            end = start + pagination.per_page
            paginated_records = all_records[start:end] if start < total else []

            return {
                "items": paginated_records,
                "total": total,
                "page": pagination.page,
                "per_page": pagination.per_page,
                "total_pages": (total + pagination.per_page - 1) // pagination.per_page if total > 0 else 0
            }
        except Exception as e:
            print(f"❌ Error in get_user_records_filtered: {str(e)}")
            traceback.print_exc()
            return {
                "items": [],
                "total": 0,
                "page": pagination.page,
                "per_page": pagination.per_page,
                "total_pages": 0
            }

    def create_record(self, quantity: float, category_id: int, user_id: int) -> dict:
        category = self.category_repo.get_by_id(category_id)
        if not category or category["user_id"] != user_id:
            raise HTTPException(status_code=404, detail="Категория не найдена")
        record_id = self.record_repo.create_record(quantity, category_id, user_id)
        return self.record_repo.get_by_id(record_id)

    def update_record(self, record_id: int, quantity: float, category_id: int) -> dict:
        self.record_repo.update_record(record_id, quantity, category_id)
        return self.record_repo.get_by_id(record_id)

    def delete_record(self, record_id: int, user_id: int):
        record = self.record_repo.get_by_id(record_id)
        if not record or record["user_id"] != user_id:
            raise HTTPException(status_code=404, detail="Доход не найден")
        self.record_repo.delete_record(record_id)


class SpendService:
    def __init__(self):
        self.spend_repo = SpendRepository()
        self.category_repo = CategoryRepository()

    def get_user_spends(self, user_id: int) -> List[dict]:
        return self.spend_repo.get_user_spends(user_id)

    def get_user_spends_filtered(
            self,
            user_id: int,
            filters: TransactionFilter,
            pagination: PaginationParams
    ) -> dict:
        try:
            all_spends = self.get_user_spends(user_id)

            if filters.category_id:
                all_spends = [s for s in all_spends if s["category_id"] == filters.category_id]

            total = len(all_spends)

            if pagination.sort_by == "created_at":
                all_spends.sort(key=lambda x: x["created_at"], reverse=(pagination.sort_order == "desc"))
            elif pagination.sort_by == "quantity":
                all_spends.sort(key=lambda x: x["quantity"], reverse=(pagination.sort_order == "desc"))

            start = (pagination.page - 1) * pagination.per_page
            end = start + pagination.per_page
            paginated_spends = all_spends[start:end] if start < total else []

            return {
                "items": paginated_spends,
                "total": total,
                "page": pagination.page,
                "per_page": pagination.per_page,
                "total_pages": (total + pagination.per_page - 1) // pagination.per_page if total > 0 else 0
            }
        except Exception as e:
            print(f"❌ Error in get_user_spends_filtered: {str(e)}")
            traceback.print_exc()
            return {
                "items": [],
                "total": 0,
                "page": pagination.page,
                "per_page": pagination.per_page,
                "total_pages": 0
            }

    def create_spend(self, quantity: float, category_id: int, user_id: int) -> dict:
        category = self.category_repo.get_by_id(category_id)
        if not category or category["user_id"] != user_id:
            raise HTTPException(status_code=404, detail="Категория не найдена")
        spend_id = self.spend_repo.create_spend(quantity, category_id, user_id)
        return self.spend_repo.get_by_id(spend_id)

    def update_spend(self, spend_id: int, quantity: float, category_id: int) -> dict:
        self.spend_repo.update_spend(spend_id, quantity, category_id)
        return self.spend_repo.get_by_id(spend_id)

    def delete_spend(self, spend_id: int, user_id: int):
        spend = self.spend_repo.get_by_id(spend_id)
        if not spend or spend["user_id"] != user_id:
            raise HTTPException(status_code=404, detail="Расход не найден")
        self.spend_repo.delete_spend(spend_id)


class BalanceService:
    def __init__(self):
        self.record_repo = RecordRepository()
        self.spend_repo = SpendRepository()

    def get_user_balance(self, user_id: int) -> dict:
        total_income = self.record_repo.get_user_income_sum(user_id)
        total_expenses = self.spend_repo.get_user_expenses_sum(user_id)
        balance = total_income - total_expenses
        return {
            "summary": {
                "total_income": float(total_income),
                "total_expenses": float(total_expenses),
                "balance": float(balance)
            }
        }

    def get_overall_balance(self) -> dict:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COALESCE(SUM(quantity), 0) as total FROM dohods")
            total_income = cursor.fetchone()["total"] or 0
            cursor.execute("SELECT COALESCE(SUM(quantity), 0) as total FROM rashods")
            total_expenses = cursor.fetchone()["total"] or 0
            cursor.execute("SELECT COUNT(*) as count FROM users")
            total_users = cursor.fetchone()["count"] or 0
            cursor.execute("SELECT COUNT(*) as count FROM users WHERE role = 'ADMIN'")
            total_admins = cursor.fetchone()["count"] or 0
            cursor.execute("SELECT COUNT(*) as count FROM users WHERE role = 'MANAGER'")
            total_managers = cursor.fetchone()["count"] or 0
            cursor.execute("SELECT COUNT(*) as count FROM users WHERE role = 'USER'")
            total_regular = cursor.fetchone()["count"] or 0
            balance = total_income - total_expenses
            return {
                "summary": {
                    "total_income": float(total_income),
                    "total_expenses": float(total_expenses),
                    "balance": float(balance)
                },
                "users": {
                    "total": total_users,
                    "admins": total_admins,
                    "managers": total_managers,
                    "regular": total_regular
                }
            }


# 5.1. Сервис для работы с файлами
class FileService:
    def __init__(self):
        self.file_repo = FileRepository()

    def get_transaction_files(self, transaction_id: int, transaction_type: str) -> List[dict]:
        """Получить файлы транзакции"""
        return self.file_repo.get_files_for_transaction(transaction_id, transaction_type)

    def get_file_by_id(self, file_id: int) -> Optional[dict]:
        """Получить файл по ID"""
        return self.file_repo.get_file_by_id(file_id)

    def delete_file(self, file_id: int):
        """Удалить запись о файле из БД"""
        self.file_repo.delete_file(file_id)

    def delete_transaction_files(self, transaction_id: int, transaction_type: str):
        """Удалить все файлы транзакции"""
        self.file_repo.delete_files_for_transaction(transaction_id, transaction_type)


# ==================== ФАБРИКИ ДЛЯ ВНЕДРЕНИЯ ЗАВИСИМОСТЕЙ ====================

def get_auth_service() -> AuthService:
    return AuthService()


def get_user_service() -> UserService:
    return UserService()


def get_category_service() -> CategoryService:
    return CategoryService()


def get_record_service() -> RecordService:
    return RecordService()


def get_spend_service() -> SpendService:
    return SpendService()


def get_balance_service() -> BalanceService:
    return BalanceService()


def get_file_service() -> FileService:
    return FileService()


# ==================== ЗАВИСИМОСТИ ДЛЯ АВТОРИЗАЦИИ ====================

async def get_current_user(
        credentials: HTTPAuthorizationCredentials = Depends(security),
        user_service: UserService = Depends(get_user_service)
):
    print(f"🔍 Checking authentication...")

    if not credentials:
        print("❌ No authorization credentials")
        raise HTTPException(
            status_code=401,
            detail="Требуется авторизация",
            headers={"WWW-Authenticate": "Bearer"}
        )

    token = credentials.credentials
    payload = TokenService.verify_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=401,
            detail="Недействительный или просроченный токен",
            headers={"WWW-Authenticate": "Bearer"}
        )

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=401,
            detail="Неверный тип токена",
            headers={"WWW-Authenticate": "Bearer"}
        )

    username = payload.get("sub")
    if not username:
        raise HTTPException(
            status_code=401,
            detail="Недействительный токен",
            headers={"WWW-Authenticate": "Bearer"}
        )

    user = user_service.get_current_user(username)
    if not user:
        raise HTTPException(
            status_code=401,
            detail="Пользователь не найден",
            headers={"WWW-Authenticate": "Bearer"}
        )

    print(f"✅ User authenticated: {user['username']} (ID: {user['id']}, Role: {user['role']})")
    return user


async def get_optional_user(
        credentials: HTTPAuthorizationCredentials = Depends(security),
        user_service: UserService = Depends(get_user_service)
):
    if not credentials:
        return None
    token = credentials.credentials
    payload = TokenService.verify_access_token(token)
    if not payload or payload.get("type") != "access":
        return None
    username = payload.get("sub")
    if not username:
        return None
    return user_service.get_current_user(username)


def require_admin(current_user: dict = Depends(get_current_user)):
    if current_user.get("role") != "ADMIN":
        raise HTTPException(status_code=403, detail="Доступ запрещен. Требуются права администратора")
    return current_user


def require_manager_or_admin(current_user: dict = Depends(get_current_user)):
    if current_user.get("role") not in ["MANAGER", "ADMIN"]:
        raise HTTPException(status_code=403, detail="Доступ запрещен. Требуются права менеджера или администратора")
    return current_user


# ==================== КОНТЕКСТНЫЙ МЕНЕДЖЕР ДЛЯ БД ====================

DB_PATH = os.getenv("DATABASE_PATH", "app.db")

@contextmanager
def get_db():
    conn = None
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        yield conn
        conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        print(f"❌ Database error: {str(e)}")
        traceback.print_exc()
        raise
    finally:
        if conn:
            conn.close()


# ==================== ИНИЦИАЛИЗАЦИЯ БАЗЫ ДАННЫХ ====================

def init_db():
    try:
        with get_db() as conn:
            cursor = conn.cursor()

            print("📊 Checking existing tables...")

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    hashed_password TEXT NOT NULL,
                    role TEXT DEFAULT 'USER',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS refresh_tokens (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    token TEXT UNIQUE NOT NULL,
                    expires_at TIMESTAMP NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS categories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    category_type TEXT DEFAULT 'Rashod',
                    user_id INTEGER NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id),
                    UNIQUE(name, user_id)
                )
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS dohods (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    quantity REAL NOT NULL,
                    category_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (category_id) REFERENCES categories(id),
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            ''')

            cursor.execute('''
                CREATE TABLE IF NOT EXISTS rashods (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    quantity REAL NOT NULL,
                    category_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (category_id) REFERENCES categories(id),
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            ''')

            print("🔨 Creating indexes for better performance...")

            cursor.execute("CREATE INDEX IF NOT EXISTS idx_dohods_user_id ON dohods(user_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_dohods_created_at ON dohods(created_at)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_dohods_category_id ON dohods(category_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_dohods_quantity ON dohods(quantity)")

            cursor.execute("CREATE INDEX IF NOT EXISTS idx_rashods_user_id ON rashods(user_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_rashods_created_at ON rashods(created_at)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_rashods_category_id ON rashods(category_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_rashods_quantity ON rashods(quantity)")

            cursor.execute("CREATE INDEX IF NOT EXISTS idx_categories_user_id ON categories(user_id)")
            print("✅ Indexes created successfully")

            # 5.1. Таблица для хранения метаданных файлов
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    transaction_id INTEGER NOT NULL,
                    transaction_type TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    file_key TEXT NOT NULL,
                    file_size INTEGER NOT NULL,
                    mime_type TEXT NOT NULL,
                    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    uploaded_by INTEGER NOT NULL,
                    FOREIGN KEY (uploaded_by) REFERENCES users(id)
                )
            ''')

            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_files_transaction ON files(transaction_id, transaction_type)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_files_uploaded_by ON files(uploaded_by)")
            print("✅ Files table created with indexes")

            try:
                cursor.execute("ALTER TABLE dohods ADD COLUMN user_id INTEGER")
            except:
                pass

            try:
                cursor.execute("ALTER TABLE rashods ADD COLUMN user_id INTEGER")
            except:
                pass

            try:
                cursor.execute("ALTER TABLE categories ADD COLUMN user_id INTEGER")
            except:
                pass

            try:
                cursor.execute("ALTER TABLE categories ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
            except:
                pass

            cursor.execute("SELECT COUNT(*) FROM users")
            if cursor.fetchone()[0] == 0:
                password_hash = hashlib.sha256("admin123".encode()).hexdigest()
                cursor.execute(
                    "INSERT INTO users (username, email, hashed_password, role) VALUES (?, ?, ?, ?)",
                    ("admin", "admin@example.com", password_hash, "ADMIN")
                )
                admin_id = cursor.lastrowid
                print(f"✅ Created admin user: admin / admin123 (ID: {admin_id})")

                demo_categories = [
                    ('Зарплата', 'Dohod', admin_id),
                    ('Инвестиции', 'Dohod', admin_id),
                    ('Развлечения', 'Rashod', admin_id),
                    ('Еда', 'Rashod', admin_id),
                    ('Транспорт', 'Rashod', admin_id),
                    ('Жилье', 'Rashod', admin_id),
                    ('Образование', 'Rashod', admin_id),
                    ('Здоровье', 'Rashod', admin_id),
                ]
                cursor.executemany(
                    "INSERT INTO categories (name, category_type, user_id) VALUES (?, ?, ?)",
                    demo_categories
                )
                print(f"✅ Created {len(demo_categories)} demo categories for admin")

            cursor.execute("SELECT COUNT(*) FROM categories WHERE user_id IS NULL")
            null_categories = cursor.fetchone()[0]
            if null_categories > 0:
                cursor.execute("SELECT id FROM users ORDER BY id LIMIT 1")
                first_user = cursor.fetchone()
                if first_user:
                    cursor.execute(
                        "UPDATE categories SET user_id = ? WHERE user_id IS NULL",
                        (first_user[0],)
                    )
                    print(f"✅ Updated {null_categories} categories to user {first_user[0]}")

            cursor.execute("""
                UPDATE dohods 
                SET user_id = (
                    SELECT user_id FROM categories 
                    WHERE categories.id = dohods.category_id
                )
                WHERE user_id IS NULL
            """)

            cursor.execute("""
                UPDATE rashods 
                SET user_id = (
                    SELECT user_id FROM categories 
                    WHERE categories.id = rashods.category_id
                )
                WHERE user_id IS NULL
            """)

            conn.commit()
            print("✅ Database initialization complete")

    except Exception as e:
        print(f"❌ Database initialization error: {str(e)}")
        traceback.print_exc()


init_db()


# ==================== БАЗОВЫЕ ЭНДПОИНТЫ ====================

@app.get("/")
def read_root():
    return {"message": "Finance API is working!"}


@app.get("/api/health")
def health_check():
    return {"status": "healthy", "timestamp": time.time()}


# ==================== ЭНДПОЙНТЫ АУТЕНТИФИКАЦИИ ====================

@app.post("/api/auth/register", response_model=UserResponse)
def register(
        user_data: UserCreate,
        auth_service: AuthService = Depends(get_auth_service)
):
    result = auth_service.register_user(
        user_data.login,
        user_data.email,
        user_data.password,
        user_data.role
    )
    return result


@app.post("/api/auth/login", response_model=TokenResponse)
async def login(
        request: LoginRequest,
        response: Response,
        auth_service: AuthService = Depends(get_auth_service)
):
    user = auth_service.authenticate_user(request.username, request.password)
    if not user:
        raise HTTPException(status_code=401, detail="Неверные учетные данные")

    access_token = auth_service.create_access_token(user)
    refresh_token = auth_service.create_refresh_token(user["id"])

    max_age = REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        secure=False,
        samesite="lax",
        max_age=max_age,
        path="/api/auth/refresh"
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60
    }


@app.post("/api/auth/refresh", response_model=RefreshTokenResponse)
async def refresh_token(
        refresh_token: Optional[str] = Cookie(None, alias="refresh_token"),
        auth_service: AuthService = Depends(get_auth_service),
        user_service: UserService = Depends(get_user_service)
):
    if not refresh_token:
        raise HTTPException(status_code=401, detail="Refresh token отсутствует")

    user_id = auth_service.verify_refresh_token(refresh_token)
    if not user_id:
        raise HTTPException(status_code=401, detail="Недействительный или просроченный refresh token")

    user = user_service.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=401, detail="Пользователь не найден")

    access_token = auth_service.create_access_token(user)

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60
    }


@app.post("/api/auth/logout", response_model=LogoutResponse)
async def logout(
        response: Response,
        refresh_token: Optional[str] = Cookie(None, alias="refresh_token"),
        current_user: Optional[dict] = Depends(get_optional_user),
        auth_service: AuthService = Depends(get_auth_service)
):
    if refresh_token:
        auth_service.revoke_refresh_token(refresh_token)

    response.delete_cookie(
        key="refresh_token",
        path="/api/auth/refresh"
    )

    return {"message": "Успешный выход из системы"}


@app.post("/api/auth/logout-all")
async def logout_all(
        response: Response,
        current_user: dict = Depends(get_current_user),
        auth_service: AuthService = Depends(get_auth_service)
):
    auth_service.revoke_all_user_tokens(current_user["id"])

    response.delete_cookie(
        key="refresh_token",
        path="/api/auth/refresh"
    )

    return {"message": "Все сессии завершены"}


@app.get("/api/auth/me", response_model=UserResponse)
async def get_current_user_info(current_user: dict = Depends(get_current_user)):
    return current_user


# ==================== ЭНДПОЙНТЫ КАТЕГОРИЙ ====================

@app.get("/api/category", response_model=List[CategoryResponse])
async def get_categories(
        current_user: dict = Depends(get_current_user),
        category_service: CategoryService = Depends(get_category_service)
):
    categories = category_service.get_user_categories(current_user['id'])
    return categories


@app.post("/api/category", response_model=CategoryResponse)
async def create_category(
        category_data: CategoryCreate,
        current_user: dict = Depends(get_current_user),
        category_service: CategoryService = Depends(get_category_service)
):
    return category_service.create_category(
        category_data.name,
        category_data.category_type,
        current_user['id']
    )


@app.delete("/api/category/{category_id}")
async def delete_category(
        category_id: int,
        current_user: dict = Depends(get_current_user),
        category_service: CategoryService = Depends(get_category_service)
):
    category_service.delete_category(category_id, current_user['id'])
    return {"message": "Category deleted successfully"}


# ========== ЭНДПОЙНТЫ ДЛЯ ПОЛУЧЕНИЯ СПИСКОВ ==========

@app.get("/api/record/list")
async def get_records_list(
        current_user: dict = Depends(get_current_user),
        record_service: RecordService = Depends(get_record_service)
):
    print(f"📊 Getting records list for user: {current_user['username']}")
    try:
        records = record_service.get_user_records(current_user["id"])
        return records
    except Exception as e:
        print(f"❌ Error getting records list: {str(e)}")
        traceback.print_exc()
        return []


@app.get("/api/spend/list")
async def get_spends_list(
        current_user: dict = Depends(get_current_user),
        spend_service: SpendService = Depends(get_spend_service)
):
    print(f"📊 Getting spends list for user: {current_user['username']}")
    try:
        spends = spend_service.get_user_spends(current_user["id"])
        return spends
    except Exception as e:
        print(f"❌ Error getting spends list: {str(e)}")
        traceback.print_exc()
        return []


# ========== ЭНДПОЙНТЫ ПОИСКА ==========

@app.get("/api/record/search")
async def search_records(
        current_user: dict = Depends(get_current_user),
        record_service: RecordService = Depends(get_record_service),
        category_id: Optional[int] = Query(None, description="ID категории"),
        page: int = Query(1, ge=1, description="Номер страницы"),
        per_page: int = Query(20, ge=1, le=100, description="Записей на странице"),
        sort_by: str = Query("created_at", description="Поле для сортировки"),
        sort_order: str = Query("desc", regex="^(asc|desc)$", description="Направление сортировки")
):
    print(f"📊 Searching records for user: {current_user['username']}, category_id={category_id}")

    filters = TransactionFilter(category_id=category_id)
    pagination = PaginationParams(
        page=page,
        per_page=per_page,
        sort_by=sort_by,
        sort_order=sort_order
    )

    try:
        result = record_service.get_user_records_filtered(current_user["id"], filters, pagination)
        return result
    except Exception as e:
        print(f"❌ Error in search_records: {str(e)}")
        traceback.print_exc()
        return {
            "items": [],
            "total": 0,
            "page": page,
            "per_page": per_page,
            "total_pages": 0
        }


@app.get("/api/spend/search")
async def search_spends(
        current_user: dict = Depends(get_current_user),
        spend_service: SpendService = Depends(get_spend_service),
        category_id: Optional[int] = Query(None, description="ID категории"),
        page: int = Query(1, ge=1, description="Номер страницы"),
        per_page: int = Query(20, ge=1, le=100, description="Записей на странице"),
        sort_by: str = Query("created_at", description="Поле для сортировки"),
        sort_order: str = Query("desc", regex="^(asc|desc)$", description="Направление сортировки")
):
    print(f"📊 Searching spends for user: {current_user['username']}, category_id={category_id}")

    filters = TransactionFilter(category_id=category_id)
    pagination = PaginationParams(
        page=page,
        per_page=per_page,
        sort_by=sort_by,
        sort_order=sort_order
    )

    try:
        result = spend_service.get_user_spends_filtered(current_user["id"], filters, pagination)
        return result
    except Exception as e:
        print(f"❌ Error in search_spends: {str(e)}")
        traceback.print_exc()
        return {
            "items": [],
            "total": 0,
            "page": page,
            "per_page": per_page,
            "total_pages": 0
        }


# ========== ЭНДПОЙНТЫ ТРАНЗАКЦИЙ ==========

@app.post("/api/record")
async def add_income(
        record: CreateRecord,
        current_user: dict = Depends(get_current_user),
        record_service: RecordService = Depends(get_record_service)
):
    result = record_service.create_record(record.quantity, record.category_id, current_user["id"])
    return result


@app.put("/api/record/{record_id}")
async def update_income(
        record_id: int,
        record: CreateRecord,
        current_user: dict = Depends(get_current_user),
        record_service: RecordService = Depends(get_record_service)
):
    existing = record_service.record_repo.get_by_id(record_id)
    if not existing or existing["user_id"] != current_user["id"]:
        raise HTTPException(status_code=404, detail="Доход не найден")

    category = record_service.category_repo.get_by_id(record.category_id)
    if not category or category["user_id"] != current_user["id"]:
        raise HTTPException(status_code=404, detail="Категория не найдена")

    updated = record_service.update_record(record_id, record.quantity, record.category_id)
    return updated


@app.delete("/api/record/{record_id}")
async def delete_income(
        record_id: int,
        current_user: dict = Depends(get_current_user),
        record_service: RecordService = Depends(get_record_service)
):
    record_service.delete_record(record_id, current_user["id"])
    return {"message": "Доход успешно удален"}


@app.post("/api/spend")
async def add_expense(
        spend: CreateSpend,
        current_user: dict = Depends(get_current_user),
        spend_service: SpendService = Depends(get_spend_service)
):
    result = spend_service.create_spend(spend.quantity, spend.category_id, current_user["id"])
    return result


@app.put("/api/spend/{spend_id}")
async def update_expense(
        spend_id: int,
        spend: CreateSpend,
        current_user: dict = Depends(get_current_user),
        spend_service: SpendService = Depends(get_spend_service)
):
    existing = spend_service.spend_repo.get_by_id(spend_id)
    if not existing or existing["user_id"] != current_user["id"]:
        raise HTTPException(status_code=404, detail="Расход не найден")

    category = spend_service.category_repo.get_by_id(spend.category_id)
    if not category or category["user_id"] != current_user["id"]:
        raise HTTPException(status_code=404, detail="Категория не найдена")

    updated = spend_service.update_spend(spend_id, spend.quantity, spend.category_id)
    return updated


@app.delete("/api/spend/{spend_id}")
async def delete_expense(
        spend_id: int,
        current_user: dict = Depends(get_current_user),
        spend_service: SpendService = Depends(get_spend_service)
):
    spend_service.delete_spend(spend_id, current_user["id"])
    return {"message": "Расход успешно удален"}


# ==================== ЭНДПОЙНТЫ БАЛАНСА ====================

@app.get("/api/balance/detailed")
async def get_detailed_balance(
        current_user: dict = Depends(get_current_user),
        balance_service: BalanceService = Depends(get_balance_service)
):
    result = balance_service.get_user_balance(current_user["id"])
    return result


@app.get("/api/manager/overall-balance")
async def get_overall_balance(
        current_user: dict = Depends(require_manager_or_admin),
        balance_service: BalanceService = Depends(get_balance_service)
):
    result = balance_service.get_overall_balance()
    return result


@app.get("/api/manager/users", response_model=List[UserResponse])
async def get_all_users_for_manager(
        current_user: dict = Depends(require_manager_or_admin),
        user_service: UserService = Depends(get_user_service)
):
    users = user_service.get_all_users()
    return users


@app.get("/api/manager/users/search", response_model=List[UserResponse])
async def search_users(
        q: str = Query(..., min_length=1, description="Поисковый запрос"),
        current_user: dict = Depends(require_manager_or_admin),
        user_service: UserService = Depends(get_user_service)
):
    print(f"🔍 Searching users with query: {q}")
    users = user_service.search_users(q)
    return users


@app.get("/api/manager/users/{user_id}/balance")
async def get_user_balance_for_manager(
        user_id: int,
        current_user: dict = Depends(require_manager_or_admin),
        balance_service: BalanceService = Depends(get_balance_service)
):
    result = balance_service.get_user_balance(user_id)
    return {
        "user_id": user_id,
        "income": result["summary"]["total_income"],
        "expenses": result["summary"]["total_expenses"],
        "balance": result["summary"]["balance"]
    }


@app.get("/api/manager/stats")
async def get_manager_stats(
        current_user: dict = Depends(require_manager_or_admin),
        user_service: UserService = Depends(get_user_service),
        balance_service: BalanceService = Depends(get_balance_service)
):
    try:
        users = user_service.get_all_users()
        overall = balance_service.get_overall_balance()

        admins = sum(1 for u in users if u["role"] == "ADMIN")
        managers = sum(1 for u in users if u["role"] == "MANAGER")
        regular = sum(1 for u in users if u["role"] == "USER")

        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) as count FROM categories")
            categories_count = cursor.fetchone()["count"] or 0

        return {
            "total_users": len(users),
            "total_admins": admins,
            "total_managers": managers,
            "total_regular_users": regular,
            "total_income": overall["summary"]["total_income"],
            "total_expenses": overall["summary"]["total_expenses"],
            "total_balance": overall["summary"]["balance"],
            "transactions_count": 0,
            "categories_count": categories_count
        }
    except Exception as e:
        print(f"❌ Error getting stats: {str(e)}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail="Error getting stats")


# ==================== АДМИНСКИЕ ЭНДПОЙНТЫ ====================

@app.get("/api/admin/users", response_model=List[UserResponse])
async def get_all_users_admin(
        current_user: dict = Depends(require_admin),
        user_service: UserService = Depends(get_user_service)
):
    users = user_service.get_all_users()
    return users


@app.get("/api/admin/users/{user_id}/balance")
async def get_user_balance_admin(
        user_id: int,
        current_user: dict = Depends(require_admin),
        balance_service: BalanceService = Depends(get_balance_service),
        user_service: UserService = Depends(get_user_service)
):
    user = user_service.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    result = balance_service.get_user_balance(user_id)

    return {
        "user_id": user_id,
        "username": user["username"],
        "income": result["summary"]["total_income"],
        "expenses": result["summary"]["total_expenses"],
        "balance": result["summary"]["balance"]
    }


@app.patch("/api/admin/users/{user_id}/role")
async def update_user_role(
        user_id: int,
        role_data: UserRoleUpdate,
        current_user: dict = Depends(require_admin),
        user_service: UserService = Depends(get_user_service)
):
    if role_data.role not in ["USER", "MANAGER", "ADMIN"]:
        raise HTTPException(status_code=400, detail="Недопустимая роль")

    user_service.update_user_role(user_id, role_data.role)
    return {"message": f"Роль пользователя обновлена на {role_data.role}"}


@app.delete("/api/admin/users/{user_id}")
async def delete_user(
        user_id: int,
        current_user: dict = Depends(require_admin),
        user_service: UserService = Depends(get_user_service)
):
    if user_id == current_user.get("id"):
        raise HTTPException(status_code=400, detail="Нельзя удалить свой собственный аккаунт")

    user_service.delete_user(user_id)
    return {"message": "Пользователь успешно удален"}


# ==================== ЭНДПОЙНТЫ ДЛЯ РАБОТЫ С ФАЙЛАМИ ====================

# 5.1. Загрузка файла
@app.post("/api/upload/{transaction_type}/{transaction_id}")
async def upload_file(
        transaction_type: str,
        transaction_id: int,
        file: UploadFile = FastAPIFile(...),
        current_user: dict = Depends(get_current_user),
        file_service: FileService = Depends(get_file_service)
):
    """
    5.1. Загрузка файла и привязка к транзакции
    5.4. Ограничение допустимых типов и размеров файлов
    """
    try:
        print(f"📤 Uploading file: {file.filename} for {transaction_type} {transaction_id}")

        # Проверяем расширение файла
        filename = file.filename
        file_ext = os.path.splitext(filename)[1].lower()
        if file_ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Недопустимый тип файла. Разрешены: {', '.join(ALLOWED_EXTENSIONS)}"
            )

        # Читаем содержимое файла
        file_content = await file.read()
        file_size = len(file_content)

        # Проверяем размер файла
        if file_size > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=400,
                detail=f"Файл слишком большой. Максимум {MAX_FILE_SIZE / 1024 / 1024:.1f}MB"
            )

        # Определяем MIME-тип
        mime_type = magic.from_buffer(file_content, mime=True)

        # Проверяем MIME-тип
        if mime_type not in ALLOWED_MIME_TYPES:
            raise HTTPException(
                status_code=400,
                detail=f"Недопустимый MIME-тип. Разрешены: {', '.join(ALLOWED_MIME_TYPES)}"
            )

        # Генерируем уникальный ключ для файла в S3
        file_key = f"users/{current_user['id']}/{transaction_type}/{uuid.uuid4()}_{filename}"

        # Загружаем файл в MinIO через менеджер
        file_data = BytesIO(file_content)
        minio_manager.upload_file(file_key, file_data, file_size, mime_type)

        # Сохраняем метаданные в БД
        file_id = file_service.file_repo.create_file(
            transaction_id=transaction_id,
            transaction_type=transaction_type,
            filename=filename,
            file_key=file_key,
            file_size=file_size,
            mime_type=mime_type,
            uploaded_by=current_user["id"]
        )

        print(f"✅ File uploaded successfully: ID={file_id}, key={file_key}")

        return FileUploadResponse(
            id=file_id,
            filename=filename,
            file_size=file_size,
            mime_type=mime_type,
            message="Файл успешно загружен"
        )

    except S3Error as e:
        print(f"❌ MinIO upload error: {str(e)}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail="Ошибка загрузки файла в хранилище")
    except Exception as e:
        print(f"❌ File upload error: {str(e)}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail="Внутренняя ошибка сервера")


# 5.2. Получение pre-signed URL для скачивания
@app.get("/api/files/{file_id}/download")
async def download_file(
        file_id: int,
        current_user: dict = Depends(get_current_user),
        file_service: FileService = Depends(get_file_service)
):
    """
    5.2. Получение защищенной ссылки на файл (pre-signed URL).
    URL генерируется через внутренний MinIO клиент, затем hostname
    заменяется на публичный, чтобы браузер мог открыть файл напрямую.
    """
    print(f"📥 Download request for file {file_id}")

    # Получаем метаданные файла
    file = file_service.get_file_by_id(file_id)
    if not file:
        print(f"❌ File {file_id} not found")
        raise HTTPException(status_code=404, detail="Файл не найден")

    print(f"📥 File found: {file['filename']}, key: {file['file_key']}")

    # Проверка прав доступа
    if file["uploaded_by"] != current_user["id"] and current_user["role"] not in ["ADMIN", "MANAGER"]:
        print(f"❌ Access denied for user {current_user['id']} to file {file_id}")
        raise HTTPException(status_code=403, detail="Нет доступа к файлу")

    # Генерируем pre-signed URL (с заменой hostname на публичный)
    url = minio_manager.get_presigned_url(file["file_key"])

    if not url:
        raise HTTPException(status_code=500, detail="Ошибка генерации ссылки на файл")

    print(f"✅ Generated URL: {url[:100]}...")

    return {
        "url": url,
        "filename": file["filename"],
        "expires_in": 3600
    }


# 5.3. Удаление файла
@app.delete("/api/files/{file_id}")
async def delete_file(
        file_id: int,
        current_user: dict = Depends(get_current_user),
        file_service: FileService = Depends(get_file_service)
):
    """
    5.3. Удаление файла и очистка метаданных
    """
    print(f"🗑️ Delete request for file {file_id}")

    # Получаем метаданные файла
    file = file_service.get_file_by_id(file_id)
    if not file:
        print(f"❌ File {file_id} not found")
        raise HTTPException(status_code=404, detail="Файл не найден")

    # Проверка прав доступа
    if file["uploaded_by"] != current_user["id"] and current_user["role"] != "ADMIN":
        print(f"❌ Access denied for user {current_user['id']} to delete file {file_id}")
        raise HTTPException(status_code=403, detail="Нет прав на удаление файла")

    try:
        # Удаляем файл из MinIO через менеджер
        minio_manager.delete_file(file["file_key"])
        print(f"✅ File removed from MinIO: {file['file_key']}")

        # Удаляем запись из БД
        file_service.delete_file(file_id)
        print(f"✅ File record deleted from DB: {file_id}")

        return {"message": "Файл успешно удален"}
    except S3Error as e:
        print(f"❌ MinIO delete error: {str(e)}")
        raise HTTPException(status_code=500, detail="Ошибка удаления файла из хранилища")


# 5.2. Получение списка файлов транзакции (с pre-signed URLs)
@app.get("/api/transactions/{transaction_type}/{transaction_id}/files")
async def get_transaction_files(
        transaction_type: str,
        transaction_id: int,
        current_user: dict = Depends(get_current_user),
        file_service: FileService = Depends(get_file_service)
):
    """
    5.2. Получение списка файлов транзакции с pre-signed URLs.
    URLs генерируются параллельно для ускорения ответа.
    """
    start_time = time.time()
    print(f"📋 Getting files for {transaction_type} {transaction_id}")

    # Получаем файлы из БД
    db_start = time.time()
    files = file_service.get_transaction_files(transaction_id, transaction_type)
    db_time = time.time() - db_start
    print(f"📋 DB query took: {db_time:.3f}s, found {len(files)} files")

    if not files:
        print(f"📋 No files found")
        return {"files": []}

    # Генерируем pre-signed URL для каждого файла асинхронно
    url_gen_start = time.time()

    async def process_file(file):
        try:
            file_start = time.time()

            # Генерируем pre-signed URL через асинхронный метод
            url = await minio_manager.get_presigned_url_async(file["file_key"])

            file_time = time.time() - file_start
            if file_time > 0.1:
                print(f"⚠️ Slow URL gen for file {file['id']}: {file_time:.3f}s")

            return {
                "id": file["id"],
                "filename": file["filename"],
                "file_size": file["file_size"],
                "mime_type": file["mime_type"],
                "uploaded_at": file["uploaded_at"],
                "url": url
            }
        except Exception as e:
            print(f"❌ Error for file {file['id']}: {str(e)}")
            return {
                "id": file["id"],
                "filename": file["filename"],
                "file_size": file["file_size"],
                "mime_type": file["mime_type"],
                "uploaded_at": file["uploaded_at"],
                "url": None
            }

    # Запускаем все задачи параллельно
    tasks = [process_file(file) for file in files]
    result = await asyncio.gather(*tasks)

    url_gen_time = time.time() - url_gen_start
    total_time = time.time() - start_time

    print(f"📋 URL generation total: {url_gen_time:.3f}s for {len(files)} files")
    print(f"📋 Average per file: {url_gen_time / len(files):.3f}s")
    print(f"📋 Total time: {total_time:.3f}s")
    print(f"📋 Returning {len(result)} files with URLs")

    return {"files": result}


# ==================== ПУБЛИЧНЫЕ ЭНДПОЙНТЫ ====================

@app.post("/api/deposit/calculate")
def calculate_deposit(deposit: CreateDeposit):
    amount = deposit.amount
    percent = deposit.percent
    months = deposit.months

    monthly_rate = percent / 100 / 12
    total_amount = amount * ((1 + monthly_rate) ** months)
    profit = total_amount - amount

    return {
        "initial_amount": amount,
        "annual_percent": percent,
        "months": months,
        "final_amount": round(total_amount, 2),
        "total_profit": round(profit, 2)
    }


# ==================== SEO: ROBOTS.TXT ====================

@app.get("/robots.txt", response_class=PlainTextResponse)
def robots_txt():
    """
    3.2. robots.txt — правила обхода для поисковых роботов.
    Закрытые страницы (личный кабинет, API, файлы) исключены из индексации.
    """
    content = """User-agent: *
Allow: /
Allow: /login
Allow: /signup

# Закрытые страницы — не индексировать
Disallow: /api/
Disallow: /files
Disallow: /search
Disallow: /admin

# Sitemap
Sitemap: http://localhost:3000/sitemap.xml
"""
    return PlainTextResponse(content=content, media_type="text/plain")


# ==================== SEO: SITEMAP.XML ====================

@app.get("/sitemap.xml")
def sitemap_xml():
    """
    3.1. sitemap.xml — список публичных индексируемых страниц.
    Включает только публичные маршруты: главная, вход, регистрация.
    """
    base_url = "http://localhost:3000"
    today = datetime.utcnow().strftime("%Y-%m-%d")

    # Публичные страницы с приоритетами
    pages = [
        {"loc": f"{base_url}/",        "priority": "1.0", "changefreq": "daily"},
        {"loc": f"{base_url}/login",   "priority": "0.8", "changefreq": "monthly"},
        {"loc": f"{base_url}/signup",  "priority": "0.7", "changefreq": "monthly"},
    ]

    # Строим XML вручную для контроля над форматом
    lines = ['<?xml version="1.0" encoding="UTF-8"?>']
    lines.append('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">')
    for page in pages:
        lines.append("  <url>")
        lines.append(f"    <loc>{page['loc']}</loc>")
        lines.append(f"    <lastmod>{today}</lastmod>")
        lines.append(f"    <changefreq>{page['changefreq']}</changefreq>")
        lines.append(f"    <priority>{page['priority']}</priority>")
        lines.append("  </url>")
    lines.append("</urlset>")

    xml_content = "\n".join(lines)
    return Response(content=xml_content, media_type="application/xml")


# ==================== SEO: JSON-LD СТРУКТУРИРОВАННЫЕ ДАННЫЕ ====================

@app.get("/api/seo/jsonld")
def get_jsonld():
    """
    3.4. JSON-LD структурированные данные для главной страницы.
    Тип: WebApplication — описывает финансовое приложение для поисковых роботов.
    """
    jsonld = {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "FinTrack",
        "description": "Личный финансовый учёт — управляйте доходами, расходами и накоплениями",
        "url": "http://localhost:3000",
        "applicationCategory": "FinanceApplication",
        "operatingSystem": "Web",
        "offers": {
            "@type": "Offer",
            "price": "0",
            "priceCurrency": "RUB"
        },
        "featureList": [
            "Учёт доходов и расходов",
            "Категории транзакций",
            "Расчёт депозитов",
            "Курсы валют ЦБ РФ",
            "Прикрепление файлов к транзакциям"
        ]
    }
    return JSONResponse(content=jsonld)


# ==================== ИНТЕГРАЦИЯ: КУРСЫ ВАЛЮТ ЦБ РФ ====================

# Кэш курсов валют (обновляем не чаще раза в час)
_currency_cache: dict = {}
_currency_cache_time: float = 0
CURRENCY_CACHE_TTL = 3600  # 1 час

CBR_URL = "https://www.cbr.ru/scripts/XML_daily.asp"

# Список популярных валют для отображения
POPULAR_CURRENCIES = ["USD", "EUR", "CNY", "GBP", "JPY", "CHF", "BYR", "KZT"]


async def fetch_cbr_rates() -> dict:
    """
    5.2. Серверный слой интеграции с ЦБ РФ.
    5.4. Таймаут 10с, повторная попытка при ошибке, ограничение частоты через кэш.
    """
    global _currency_cache, _currency_cache_time

    # Проверяем кэш
    if _currency_cache and (time.time() - _currency_cache_time) < CURRENCY_CACHE_TTL:
        print(f"💰 Using cached currency rates ({len(_currency_cache)} currencies)")
        return _currency_cache

    print("💰 Fetching currency rates from CBR...")

    # 5.4. Настройки таймаута и повторных попыток
    max_retries = 3
    timeout = httpx.Timeout(10.0, connect=5.0)

    for attempt in range(max_retries):
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.get(CBR_URL)
                response.raise_for_status()

            # Парсим XML от ЦБ РФ
            root = ET.fromstring(response.text)
            rates = {}

            for valute in root.findall("Valute"):
                char_code = valute.findtext("CharCode", "").strip()
                name      = valute.findtext("Name", "").strip()
                nominal   = valute.findtext("Nominal", "1").strip()
                value_str = valute.findtext("Value", "0").strip().replace(",", ".")

                try:
                    value   = float(value_str)
                    nominal = int(nominal)
                    rate    = round(value / nominal, 4)  # курс за 1 единицу валюты
                except ValueError:
                    continue

                # 5.5. Нормализуем в единый формат приложения
                rates[char_code] = {
                    "code":     char_code,
                    "name":     name,
                    "rate":     rate,       # сколько рублей за 1 единицу
                    "nominal":  nominal,
                    "raw_value": value
                }

            # Сохраняем в кэш
            _currency_cache = rates
            _currency_cache_time = time.time()
            print(f"✅ Loaded {len(rates)} currency rates from CBR")
            return rates

        except httpx.TimeoutException:
            print(f"⚠️ CBR timeout (attempt {attempt + 1}/{max_retries})")
            if attempt < max_retries - 1:
                await asyncio.sleep(1)
        except httpx.HTTPStatusError as e:
            print(f"❌ CBR HTTP error: {e.response.status_code}")
            break
        except ET.ParseError as e:
            print(f"❌ CBR XML parse error: {str(e)}")
            break
        except Exception as e:
            print(f"❌ CBR unexpected error: {str(e)}")
            if attempt < max_retries - 1:
                await asyncio.sleep(1)

    # 6.3. Graceful degradation — возвращаем кэш если есть, иначе пустой dict
    if _currency_cache:
        print("⚠️ Using stale currency cache due to CBR error")
        return _currency_cache

    print("❌ CBR unavailable, returning empty rates")
    return {}


@app.get("/api/currency/rates")
async def get_currency_rates():
    """
    5.1. Сценарий: показываем актуальные курсы валют ЦБ РФ
    на странице добавления транзакции и в калькуляторе депозитов.
    6.1. Возвращает нормализованный список популярных валют.
    6.2. Включает статус источника данных (live/cached/unavailable).
    """
    rates = await fetch_cbr_rates()

    if not rates:
        # 6.3. Graceful degradation — API недоступен
        return {
            "status": "unavailable",
            "message": "Курсы валют временно недоступны",
            "date": datetime.utcnow().strftime("%d.%m.%Y"),
            "rates": []
        }

    # Фильтруем популярные валюты
    popular = [
        rates[code]
        for code in POPULAR_CURRENCIES
        if code in rates
    ]

    # Добавляем все остальные (для расширенного режима)
    all_rates = list(rates.values())

    is_cached = (time.time() - _currency_cache_time) > 10
    status = "cached" if is_cached else "live"

    # Дата из кэша (если есть) или текущая
    date_str = datetime.utcnow().strftime("%d.%m.%Y")

    return {
        "status": status,
        "date": date_str,
        "rates": popular,
        "all_rates": all_rates,
        "cached_at": datetime.utcfromtimestamp(_currency_cache_time).strftime("%H:%M:%S") if _currency_cache_time else None
    }


@app.get("/api/currency/convert")
async def convert_currency(
    amount: float = Query(..., description="Сумма для конвертации"),
    from_currency: str = Query("USD", description="Исходная валюта (код ISO)"),
    to_currency: str = Query("RUB", description="Целевая валюта (код ISO)")
):
    """
    Конвертация суммы между валютами через курсы ЦБ РФ.
    Базовая валюта — рубль (RUB).
    """
    rates = await fetch_cbr_rates()

    if not rates:
        raise HTTPException(
            status_code=503,
            detail="Сервис курсов валют временно недоступен"
        )

    from_currency = from_currency.upper()
    to_currency   = to_currency.upper()

    # Конвертация через рубль как базу
    if from_currency == "RUB" and to_currency == "RUB":
        result = amount
    elif from_currency == "RUB":
        if to_currency not in rates:
            raise HTTPException(status_code=404, detail=f"Валюта {to_currency} не найдена")
        result = amount / rates[to_currency]["rate"]
    elif to_currency == "RUB":
        if from_currency not in rates:
            raise HTTPException(status_code=404, detail=f"Валюта {from_currency} не найдена")
        result = amount * rates[from_currency]["rate"]
    else:
        if from_currency not in rates:
            raise HTTPException(status_code=404, detail=f"Валюта {from_currency} не найдена")
        if to_currency not in rates:
            raise HTTPException(status_code=404, detail=f"Валюта {to_currency} не найдена")
        # from → RUB → to
        in_rub = amount * rates[from_currency]["rate"]
        result = in_rub / rates[to_currency]["rate"]

    return {
        "amount":        amount,
        "from_currency": from_currency,
        "to_currency":   to_currency,
        "result":        round(result, 2),
        "rate_used":     rates.get(from_currency, {}).get("rate") if from_currency != "RUB" else None
    }


if __name__ == "__main__":
    import uvicorn

    print("🚀 Starting Finance API server with MinIO integration...")
    print(f"📦 MinIO Config:")
    print(f"   - Internal Endpoint: {MINIO_ENDPOINT}")
    print(f"   - Public Endpoint:   {MINIO_PUBLIC_ENDPOINT}")
    print(f"   - Bucket: {MINIO_BUCKET}")
    print(f"   - Secure: {MINIO_SECURE}")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")