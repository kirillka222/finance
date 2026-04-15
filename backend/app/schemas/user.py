from pydantic import BaseModel, EmailStr
from datetime import datetime

class CreateUser(BaseModel):
    login: str
    password: str
    email: EmailStr

class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str