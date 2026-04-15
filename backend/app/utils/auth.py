from datetime import datetime, timedelta
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.models.user import User, BlacklistedToken
from app.db.db import get_db

SECRET_KEY = "your-secret-key-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/token")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        # Проверяем что хеш валидный
        if not hashed_password or not hashed_password.startswith('$2b$'):
            print(f"Invalid hash format: {hashed_password}")
            return False

        return pwd_context.verify(plain_password, hashed_password)
    except Exception as e:
        print(f"Password verification error: {e}")
        print(f"Hash value: {hashed_password}")
        return False


def get_password_hash(password: str) -> str:
    if len(password.encode('utf-8')) > 72:
        password = password[:72]
    return pwd_context.hash(password)


def get_user_by_username(db: Session, username: str) -> User:
    return db.query(User).filter(User.username == username).first()


def get_user_by_email(db: Session, email: str) -> User:
    return db.query(User).filter(User.email == email).first()


def authenticate_user(db: Session, username: str, password: str) -> User:
    user = get_user_by_username(db, username)
    if not user:
        print(f"User {username} not found")
        return None

    print(f"Verifying password for user: {username}")
    print(f"Stored hash: {user.hashed_password}")

    if not verify_password(password, user.hashed_password):
        print("Password verification failed")
        return None

    print("Password verification successful")
    return user


def create_access_token(data: dict, expires_delta: timedelta = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({
        "exp": expire,
        "iat": datetime.utcnow(),
        "type": "access"
    })
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def verify_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None


def is_token_blacklisted(db: Session, token: str) -> bool:
    blacklisted = db.query(BlacklistedToken).filter(BlacklistedToken.token == token).first()
    return blacklisted is not None


def blacklist_token(db: Session, token: str):
    if not is_token_blacklisted(db, token):
        blacklisted_token = BlacklistedToken(token=token)
        db.add(blacklisted_token)
        db.commit()


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Недействительные учетные данные",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if not token:
        raise credentials_exception

    if is_token_blacklisted(db, token):
        raise credentials_exception

    payload = verify_token(token)
    if payload is None:
        raise credentials_exception

    username: str = payload.get("sub")
    token_type: str = payload.get("type")

    if username is None or token_type != "access":
        raise credentials_exception

    user = get_user_by_username(db, username)
    if user is None:
        raise credentials_exception

    return user


def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    return current_user


# Функции для обратной совместимости
def get_user_by_login(db: Session, login: str):
    return get_user_by_username(db, login)


def create_new_user(db: Session, user_data):
    hashed_password = get_password_hash(user_data.password)
    db_user = User(
        username=user_data.login,
        hashed_password=hashed_password,
        email=user_data.email,
        role=user_data.role
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


def validate_password(user_db, password: str):
    return verify_password(password, user_db.hashed_password)


def create_token(data: dict) -> dict:
    access_token = create_access_token(data)
    return {"access_token": access_token, "token_type": "bearer"}