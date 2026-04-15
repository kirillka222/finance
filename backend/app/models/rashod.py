from datetime import datetime

from sqlalchemy import Column, Integer, String, DateTime, Numeric

from app.db.db import Base


class Rashod(Base):
    __tablename__ = "rashods"

    id = Column(Integer, primary_key=True)
    quantity = Column(Numeric(10,2), nullable=False)
    created_at = Column(DateTime, default=datetime.now)
    category_id = Column(Integer, nullable=False)