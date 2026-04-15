from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.db import get_db
from app.models.category import Category
from app.models.spend import Rashod
from app.models.record import Dohod
from app.schemas.category import CategoryOut, CategoryCreate, CategoryUpdate
from app.utils.auth import get_current_active_user
from app.models.user import User

router = APIRouter(prefix="/category", tags=["Category"])


@router.get("/", summary="Получить все категории", response_model=List[CategoryOut])
def get_categories(
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_active_user)
):
    categories = db.query(Category).all()
    return categories


@router.post("/", summary="Создать категорию", response_model=CategoryOut)
def create_category(
        category_data: CategoryCreate,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_active_user)
):
    existing_category = db.query(Category).filter(Category.name == category_data.name).first()
    if existing_category:
        raise HTTPException(status_code=409, detail="Категория с таким именем уже существует")

    category = Category(name=category_data.name, category_type=category_data.category_type)
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


@router.get("/{category_id}", summary="Получить категорию по ID", response_model=CategoryOut)
def get_category(
        category_id: int,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_active_user)
):
    category = db.query(Category).filter(Category.id == category_id).first()
    if not category:
        raise HTTPException(status_code=404, detail="Категория не найдена")
    return category


@router.put("/{category_id}", summary="Изменить категорию", response_model=CategoryOut)
def update_category(
        category_id: int,
        category_data: CategoryUpdate,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_active_user)
):
    category = db.query(Category).filter(Category.id == category_id).first()
    if not category:
        raise HTTPException(status_code=404, detail="Категория не найдена")

    if category_data.name is not None:
        existing_category = db.query(Category).filter(
            Category.name == category_data.name,
            Category.id != category_id
        ).first()
        if existing_category:
            raise HTTPException(status_code=409, detail="Категория с таким именем уже существует")

    if category_data.name is not None:
        category.name = category_data.name
    if category_data.category_type is not None:
        category.category_type = category_data.category_type

    db.commit()
    db.refresh(category)
    return category


@router.delete("/{category_id}", summary="Удалить категорию")
def delete_category(
        category_id: int,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_active_user)
):
    category = db.query(Category).filter(Category.id == category_id).first()
    if not category:
        raise HTTPException(status_code=404, detail="Категория не найдена")

    related_spends = db.query(Rashod).filter(Rashod.category_id == category_id).first()
    related_income = db.query(Dohod).filter(Dohod.category_id == category_id).first()

    if related_spends or related_income:
        raise HTTPException(
            status_code=400,
            detail="Нельзя удалить категорию, так как с ней связаны записи"
        )

    db.delete(category)
    db.commit()
    return {"message": "Категория успешно удалена"}


@router.get("/type/{category_type}", summary="Получить категории по типу", response_model=List[CategoryOut])
def get_categories_by_type(
        category_type: str,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_active_user)
):
    categories = db.query(Category).filter(Category.category_type == category_type).all()
    return categories


@router.get("/{category_id}/exists", summary="Проверить существование категории")
def check_category_exists(
        category_id: int,
        db: Session = Depends(get_db),
        current_user: User = Depends(get_current_active_user)
):
    category = db.query(Category).filter(Category.id == category_id).first()
    return {"exists": category is not None}