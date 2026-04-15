from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime
from app.db.db import Base

class Category(Base):
    __tablename__ = "categorys"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    category_type = Column(String, default="Rashod")