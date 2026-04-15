from decimal import Decimal
from sqlalchemy.orm import Session
from app.models.spend import Rashod
from app.models.category import Category
from app.schemas.spend import CreateSpend

def check_category(category_id: int, db: Session) -> bool:
    category = db.query(Category).filter(Category.id == category_id).first()
    return category is not None

def create_spend(db: Session, spend_data: CreateSpend) -> Rashod:
    db_spend = Rashod(
        quantity=spend_data.quantity,
        category_id=spend_data.category_id
    )
    db.add(db_spend)
    db.commit()
    db.refresh(db_spend)
    return db_spend

def get_all_spend(db: Session) -> list[Rashod]:
    return db.query(Rashod).all()

def get_spend_id(db: Session, spend_id: int) -> Rashod:
    return db.query(Rashod).filter(Rashod.id == spend_id).first()

def delete_spend_id(db: Session, spend_id: int) -> bool:
    spend = db.query(Rashod).filter(Rashod.id == spend_id).first()
    if spend:
        db.delete(spend)
        db.commit()
        return True
    return False

def change_spend(db: Session, spend_id: int, spend_data: CreateSpend) -> Rashod:
    spend = db.query(Rashod).filter(Rashod.id == spend_id).first()
    if spend:
        spend.quantity = spend_data.quantity
        spend.category_id = spend_data.category_id
        db.commit()
        db.refresh(spend)
    return spend