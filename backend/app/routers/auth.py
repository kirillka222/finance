from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.db.db import get_db
from app.utils.auth import (
    authenticate_user,
    create_access_token,
    get_password_hash,
    get_user_by_username,
    get_user_by_email,
    create_new_user,
    get_current_user
)
from app.utils.roles import require_admin
from app.models.user import User, UserRole
from pydantic import BaseModel
from datetime import timedelta
from typing import List, Optional

router = APIRouter(tags=["auth"])


# Модели для запросов
class UserCreate(BaseModel):
    login: str
    password: str
    email: str
    role: UserRole = UserRole.USER


class AdminUserCreate(BaseModel):
    login: str
    password: str
    email: str
    role: UserRole = UserRole.USER


class SimpleLoginForm(BaseModel):
    username: str
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    role: UserRole

    class Config:
        from_attributes = True


class UserUpdateRole(BaseModel):
    role: UserRole


# Публичная регистрация (только обычные пользователи)
@router.post("/register", response_model=UserResponse, summary="Регистрация нового пользователя")
async def register_user(
        user_data: UserCreate,
        db: Session = Depends(get_db)
):
    # При публичной регистрации можно создать только USER
    if user_data.role != UserRole.USER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Можно создать только обычного пользователя"
        )

    existing_user = get_user_by_username(db, user_data.login)
    if existing_user:
        raise HTTPException(status_code=400, detail="Пользователь с таким именем уже существует")

    existing_email = get_user_by_email(db, user_data.email)
    if existing_email:
        raise HTTPException(status_code=400, detail="Пользователь с таким email уже существует")

    db_user = create_new_user(db, user_data)

    # ЕСЛИ ЭТО ПЕРВЫЙ ПОЛЬЗОВАТЕЛЬ (ID=1) - ДЕЛАЕМ ЕГО АДМИНОМ
    if db_user.id == 1:
        db_user.role = UserRole.ADMIN
        db.commit()
        db.refresh(db_user)
        print(f"✅ Первый пользователь {db_user.username} (ID=1) назначен администратором")

    return UserResponse(
        id=db_user.id,
        username=db_user.username,
        email=db_user.email,
        role=db_user.role
    )


# Создание пользователя админом (можно создать любого пользователя)
@router.post("/admin/register", response_model=UserResponse, summary="Создание пользователя (только для админов)")
async def admin_create_user(
        user_data: AdminUserCreate,
        db: Session = Depends(get_db),
        current_user: User = Depends(require_admin)
):
    existing_user = get_user_by_username(db, user_data.login)
    if existing_user:
        raise HTTPException(status_code=400, detail="Пользователь с таким именем уже существует")

    existing_email = get_user_by_email(db, user_data.email)
    if existing_email:
        raise HTTPException(status_code=400, detail="Пользователь с таким email уже существует")

    db_user = create_new_user(db, user_data)

    return UserResponse(
        id=db_user.id,
        username=db_user.username,
        email=db_user.email,
        role=db_user.role
    )


# Авторизация
@router.post("/token", response_model=Token, summary="Авторизация")
async def login_for_access_token(
        form_data: SimpleLoginForm,
        db: Session = Depends(get_db)
):
    user = authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверное имя пользователя или пароль",
        )

    # Включаем роль в токен
    access_token_expires = timedelta(minutes=30)
    access_token = create_access_token(
        data={"sub": user.username, "role": user.role.value},
        expires_delta=access_token_expires
    )

    return {"access_token": access_token, "token_type": "bearer"}


# Информация о текущем пользователе
@router.get("/me", response_model=UserResponse, summary="Информация о текущем пользователе")
async def read_users_me(current_user: User = Depends(get_current_user)):
    return UserResponse(
        id=current_user.id,
        username=current_user.username,
        email=current_user.email,
        role=current_user.role
    )


# Список всех пользователей (только для админов)
@router.get("/users", response_model=List[UserResponse], summary="Список всех пользователей")
async def get_all_users(
        db: Session = Depends(get_db),
        current_user: User = Depends(require_admin)
):
    users = db.query(User).all()
    return [
        UserResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            role=user.role
        )
        for user in users
    ]


# Список администраторов (только для админов)
@router.get("/admins", response_model=List[UserResponse], summary="Список администраторов")
async def get_admins(
        db: Session = Depends(get_db),
        current_user: User = Depends(require_admin)
):
    admins = db.query(User).filter(User.role == UserRole.ADMIN).all()
    return [
        UserResponse(
            id=admin.id,
            username=admin.username,
            email=admin.email,
            role=admin.role
        )
        for admin in admins
    ]


# Изменение роли пользователя (только для админов)
@router.patch("/users/{user_id}/role", response_model=UserResponse, summary="Изменение роли пользователя")
async def update_user_role(
        user_id: int,
        role_data: UserUpdateRole,
        db: Session = Depends(get_db),
        current_user: User = Depends(require_admin)
):
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Нельзя изменить свою собственную роль")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    user.role = role_data.role
    db.commit()
    db.refresh(user)

    return UserResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        role=user.role
    )


# Назначение пользователя администратором (только для админов)
@router.post("/users/{user_id}/make-admin", response_model=UserResponse,
             summary="Назначить пользователя администратором")
async def make_user_admin(
        user_id: int,
        db: Session = Depends(get_db),
        current_user: User = Depends(require_admin)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    user.role = UserRole.ADMIN
    db.commit()
    db.refresh(user)

    return UserResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        role=user.role
    )


@router.delete("/users/{user_id}", summary="Удаление пользователя по ID")
async def delete_user(
        user_id: int,
        db: Session = Depends(get_db),
        current_user: User = Depends(require_admin)
):
    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Нельзя удалить собственный аккаунт")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    db.delete(user)
    db.commit()

    return {"message": f"Пользователь {user.username} удален"}


@router.get("/verify", summary="Проверка токена")
async def verify_token(current_user: User = Depends(get_current_user)):
    return {
        "message": "Токен действителен",
        "user": current_user.username,
        "role": current_user.role.value
    }