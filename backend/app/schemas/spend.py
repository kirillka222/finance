from pydantic import BaseModel
from datetime import datetime
from decimal import Decimal
from typing import Optional

class CreateSpend(BaseModel):
    quantity: Decimal
    category_id: int

class SpendResponse(BaseModel):
    id: int
    quantity: Decimal
    created_at: datetime
    category_id: int

    class Config:
        from_attributes = True

class CategoryResponse(BaseModel):
    id: int
    name: str
    category_type: str

    class Config:
        from_attributes = True

class UpdateSpend(BaseModel):
    quantity: Optional[Decimal] = None
    category_id: Optional[int] = None