from pydantic import BaseModel
from datetime import datetime
from decimal import Decimal

class CreateRecord(BaseModel):
    quantity: Decimal
    category_id: int

class RecordResponse(BaseModel):
    id: int
    quantity: Decimal
    created_at: datetime
    category_id: int

    class Config:
        from_attributes = True