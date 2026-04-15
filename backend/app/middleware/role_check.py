from fastapi import Request, HTTPException, status
from app.models.user import UserRole

# Админские эндпоинты
ADMIN_PATHS = [
    "/auth/admin/",
    "/auth/users",
    "/auth/users/"
]


async def role_check_middleware(request: Request, call_next):
    # Пропускаем публичные эндпоинты
    public_paths = ["/", "/health", "/docs", "/redoc", "/openapi.json", "/auth/register", "/auth/token"]
    if any(request.url.path == path or request.url.path.startswith(path + "/") for path in public_paths):
        return await call_next(request)

    # Проверяем если эндпоинт требует админских прав
    if any(request.url.path.startswith(path) for path in ADMIN_PATHS):
        if not hasattr(request.state, 'user'):
            raise HTTPException(status_code=401, detail="Требуется авторизация")

        user_role = request.state.user.get("role")
        if user_role != UserRole.ADMIN.value:
            raise HTTPException(status_code=403, detail="Требуются права администратора")

    response = await call_next(request)
    return response