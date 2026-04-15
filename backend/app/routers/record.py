from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from app.schemas.record import CreateRecord, RecordResponse
from app.utils.record import (
    check_category,
    create_record,
    get_all_record,
    get_record_id,
    delete_record_id,
    change_record,
    get_dep_info
)
from app.db.db import get_db
from app.utils.auth import get_current_active_user
from app.models.user import User

router = APIRouter(tags=["record"])

@router.post("/record", response_model=RecordResponse, summary="Добавить доход")
def add_record(
    record: CreateRecord,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    if not check_category(db, record.category_id):
        raise HTTPException(status_code=404, detail="Категория не найдена")
    new_record = create_record(db, record)
    return new_record

@router.get("/record", response_model=list[RecordResponse], summary="Получить все доходы")
def get_records(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    records = get_all_record(db)
    return records

@router.get("/record/{record_id}", response_model=RecordResponse, summary="Получить один доход")
def get_record_by_id(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    record = get_record_id(db, record_id)
    if not record:
        raise HTTPException(status_code=404, detail="Доход не найден")
    return record

@router.delete("/record/{record_id}", summary="Удалить доход")
def delete_record_by_id(
    record_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    success = delete_record_id(db, record_id)
    if not success:
        raise HTTPException(status_code=404, detail="Доход не найден")
    return {"message": "Доход успешно удален"}

@router.put("/record/{record_id}", response_model=RecordResponse, summary="Изменить доход")
def change_record_by_id(
    record_id: int,
    record: CreateRecord,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    if not check_category(db, record.category_id):
        raise HTTPException(status_code=404, detail="Категория не найдена")

    updated_record = change_record(db, record_id, record)
    if not updated_record:
        raise HTTPException(status_code=404, detail="Доход не найден")
    return updated_record

@router.get("/deposit", summary="Расчет депозита")
def get_dep(quant: float, percent: float):
    result = get_dep_info(quant, percent)
    return {"deposit_amount": result}

@router.get("/record/summary/total", summary="Общая сумма доходов")
def get_total_income(db: Session = Depends(get_db)):
    from sqlalchemy import func
    total = db.query(func.sum(Dohod.quantity)).scalar()
    return {"total_income": total or 0}

@router.get("/record/summary/by-category", summary="Доходы по категориям")
def get_income_by_category(db: Session = Depends(get_db)):
    from sqlalchemy import func
    from app.models.category import Category

    result = db.query(
        Category.name,
        func.sum(Dohod.quantity).label('total')
    ).join(Dohod, Dohod.category_id == Category.id) \
        .group_by(Category.id, Category.name) \
        .all()

    return [{"category": name, "total": total} for name, total in result]