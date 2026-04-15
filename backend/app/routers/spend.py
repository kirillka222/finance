from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from app.schemas.spend import CreateSpend, SpendResponse
from app.utils.spend import (
    check_category,
    create_spend,
    get_all_spend,
    get_spend_id,
    delete_spend_id,
    change_spend
)
from app.db.db import get_db
from app.utils.auth import get_current_active_user
from app.models.user import User

router = APIRouter(tags=["spend"])

@router.post("/spend", response_model=SpendResponse, summary="Добавить трату")
def add_spend(
    spend: CreateSpend,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    if not check_category(spend.category_id, db):
        raise HTTPException(status_code=404, detail="Категория не найдена")
    new_spend = create_spend(db, spend)
    return new_spend

@router.get("/spend", response_model=list[SpendResponse], summary="Получить все траты")
def get_spends(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    spends = get_all_spend(db)
    return spends

@router.get("/spend/{spend_id}", response_model=SpendResponse, summary="Получить одну трату")
def get_spend_by_id(
    spend_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    spend = get_spend_id(db, spend_id)
    if not spend:
        raise HTTPException(status_code=404, detail="Трата не найдена")
    return spend

@router.delete("/spend/{spend_id}", summary="Удалить трату")
def delete_spend_by_id(
    spend_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    success = delete_spend_id(db, spend_id)
    if not success:
        raise HTTPException(status_code=404, detail="Трата не найдена")
    return {"message": "Трата успешно удалена"}

@router.put("/spend/{spend_id}", response_model=SpendResponse, summary="Изменить трату")
def change_spend_by_id(
    spend_id: int,
    spend: CreateSpend,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    if not check_category(spend.category_id, db):
        raise HTTPException(status_code=404, detail="Категория не найдена")

    updated_spend = change_spend(db, spend_id, spend)
    if not updated_spend:
        raise HTTPException(status_code=404, detail="Трата не найдена")
    return updated_spend