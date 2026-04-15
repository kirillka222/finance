from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.record import Dohod
from app.models.spend import Rashod
from app.models.category import Category

def get_user_balance(db: Session):
    total_income = db.query(func.coalesce(func.sum(Dohod.quantity), 0)).scalar()
    total_expenses = db.query(func.coalesce(func.sum(Rashod.quantity), 0)).scalar()
    balance = total_income - total_expenses

    return {
        "total_income": float(total_income),
        "total_expenses": float(total_expenses),
        "balance": float(balance)
    }

def get_balance_by_period(db: Session, start_date: str = None, end_date: str = None):
    from datetime import datetime

    income_query = db.query(func.coalesce(func.sum(Dohod.quantity), 0))
    expenses_query = db.query(func.coalesce(func.sum(Rashod.quantity), 0))

    if start_date:
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        income_query = income_query.filter(Dohod.created_at >= start_dt)
        expenses_query = expenses_query.filter(Rashod.created_at >= start_dt)

    if end_date:
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        income_query = income_query.filter(Dohod.created_at <= end_dt)
        expenses_query = expenses_query.filter(Rashod.created_at <= end_dt)

    total_income = income_query.scalar()
    total_expenses = expenses_query.scalar()
    balance = total_income - total_expenses

    return {
        "period": {
            "start_date": start_date,
            "end_date": end_date
        },
        "total_income": float(total_income),
        "total_expenses": float(total_expenses),
        "balance": float(balance)
    }

def get_balance_by_category(db: Session):
    income_by_category = db.query(
        Category.name,
        func.coalesce(func.sum(Dohod.quantity), 0).label('income')
    ).join(Dohod, Dohod.category_id == Category.id) \
        .group_by(Category.id, Category.name) \
        .all()

    expenses_by_category = db.query(
        Category.name,
        func.coalesce(func.sum(Rashod.quantity), 0).label('expenses')
    ).join(Rashod, Rashod.category_id == Category.id) \
        .group_by(Category.id, Category.name) \
        .all()

    categories = {}
    for name, income in income_by_category:
        categories[name] = {"income": float(income), "expenses": 0.0, "balance": float(income)}

    for name, expenses in expenses_by_category:
        if name in categories:
            categories[name]["expenses"] = float(expenses)
            categories[name]["balance"] = categories[name]["income"] - float(expenses)
        else:
            categories[name] = {"income": 0.0, "expenses": float(expenses), "balance": -float(expenses)}

    return categories