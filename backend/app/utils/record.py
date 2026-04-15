from decimal import Decimal
from sqlalchemy.orm import Session
from app.models.record import Dohod
from app.models.category import Category
from app.schemas.record import CreateRecord

def check_category(db: Session, category_id: int) -> bool:
    category = db.query(Category).filter(Category.id == category_id).first()
    return category is not None

def create_record(db: Session, record_data: CreateRecord) -> Dohod:
    db_record = Dohod(
        quantity=record_data.quantity,
        category_id=record_data.category_id
    )
    db.add(db_record)
    db.commit()
    db.refresh(db_record)
    return db_record

def get_all_record(db: Session) -> list[Dohod]:
    return db.query(Dohod).all()

def get_record_id(db: Session, record_id: int) -> Dohod:
    return db.query(Dohod).filter(Dohod.id == record_id).first()

def delete_record_id(db: Session, record_id: int) -> bool:
    record = db.query(Dohod).filter(Dohod.id == record_id).first()
    if record:
        db.delete(record)
        db.commit()
        return True
    return False

def change_record(db: Session, record_id: int, record_data: CreateRecord) -> Dohod:
    record = db.query(Dohod).filter(Dohod.id == record_id).first()
    if record:
        record.quantity = record_data.quantity
        record.category_id = record_data.category_id
        db.commit()
        db.refresh(record)
    return record

def get_dep_info(quant: Decimal, percent: Decimal) -> Decimal:
    return quant * (percent / 100)