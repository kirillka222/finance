from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.utils.balance import get_user_balance, get_balance_by_period, get_balance_by_category
from app.db.db import get_db
from app.utils.auth import get_current_active_user
from app.models.user import User

router = APIRouter(tags=["balance"])

@router.get("/balance", summary="Получить общий баланс")
def get_balance(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    return get_user_balance(db)

@router.get("/balance/period", summary="Получить баланс за период")
def get_balance_period(
    start_date: str = None,
    end_date: str = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    return get_balance_by_period(db, start_date, end_date)

@router.get("/balance/categories", summary="Получить баланс по категориям")
def get_balance_categories(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    return get_balance_by_category(db)

@router.get("/balance/detailed", summary="Получить детализированный баланс")
def get_detailed_balance(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    from sqlalchemy import func
    from app.models.record import Dohod
    from app.models.spend import Rashod

    total_income = db.query(func.coalesce(func.sum(Dohod.quantity), 0)).scalar()
    total_expenses = db.query(func.coalesce(func.sum(Rashod.quantity), 0)).scalar()
    balance = total_income - total_expenses

    income_count = db.query(Dohod).count()
    expenses_count = db.query(Rashod).count()

    avg_income = total_income / income_count if income_count > 0 else 0
    avg_expense = total_expenses / expenses_count if expenses_count > 0 else 0

    return {
        "summary": {
            "total_income": float(total_income),
            "total_expenses": float(total_expenses),
            "balance": float(balance),
            "income_count": income_count,
            "expenses_count": expenses_count,
            "avg_income": float(avg_income),
            "avg_expense": float(avg_expense)
        },
        "by_category": get_balance_by_category(db),
        "period_balance": get_balance_by_period(db)
    }