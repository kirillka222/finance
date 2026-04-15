from typing import Optional
from pydantic import BaseModel, ConfigDict

class CategoryOut(BaseModel):
    id: int
    name: str
    category_type: str
    model_config = ConfigDict(from_attributes=True)

class CategoryCreate(BaseModel):
    name: str
    category_type: str = "Rashod"

class CategoryUpdate(BaseModel):
    name: Optional[str] = None
    category_type: Optional[str] = None