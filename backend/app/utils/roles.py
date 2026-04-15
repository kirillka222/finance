from fastapi import Depends, HTTPException, status
from app.models.user import User, UserRole
from app.utils.auth import get_current_user

def require_role(required_roles: list[UserRole]):
    def role_checker(current_user: User = Depends(get_current_user)):
        if current_user.role not in required_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Недостаточно прав для выполнения операции",
            )
        return current_user
    return role_checker

# Готовые зависимости
require_admin = require_role([UserRole.ADMIN])
require_any_auth = require_role([UserRole.USER, UserRole.ADMIN])