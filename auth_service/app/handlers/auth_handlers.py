from typing import Any

from pydantic import BaseModel, EmailStr, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User


class RegisterParams(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=72)


class LoginParams(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=72)


async def handle_registrar(
    session: AsyncSession,
    params: dict[str, Any],
    headers: dict[str, Any],
) -> dict[str, Any]:
    try:
        data = RegisterParams.model_validate(params)
    except ValidationError as exc:
        return {"error": {"code": -32602, "message": "Invalid params", "data": exc.errors()}}

    normalized_email = data.email.lower().strip()
    existing = await session.scalar(select(User).where(User.email == normalized_email))
    if existing:
        return {"error": {"code": -32009, "message": "E-mail já cadastrado."}}

    user = User(
        name=data.name.strip(),
        email=normalized_email,
        password_hash=hash_password(data.password),
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)

    token = create_access_token(user_id=user.id, email=user.email)
    return {
        "result": {
            "user": {"id": user.id, "name": user.name, "email": user.email},
            "access_token": token,
            "token_type": "bearer",
        }
    }


async def handle_login(
    session: AsyncSession,
    params: dict[str, Any],
    headers: dict[str, Any],
) -> dict[str, Any]:
    try:
        data = LoginParams.model_validate(params)
    except ValidationError as exc:
        return {"error": {"code": -32602, "message": "Invalid params", "data": exc.errors()}}

    normalized_email = data.email.lower().strip()
    user = await session.scalar(select(User).where(User.email == normalized_email))
    if not user or not verify_password(data.password, user.password_hash):
        return {"error": {"code": -32001, "message": "Credenciais inválidas."}}

    token = create_access_token(user_id=user.id, email=user.email)
    return {
        "result": {
            "user": {"id": user.id, "name": user.name, "email": user.email},
            "access_token": token,
            "token_type": "bearer",
        }
    }


async def handle_me(
    session: AsyncSession,
    params: dict[str, Any],
    headers: dict[str, Any],
) -> dict[str, Any]:
    user_id = headers.get("user_id")
    if not user_id:
        return {"error": {"code": -32001, "message": "Token Bearer obrigatório para este método."}}

    user = await session.scalar(select(User).where(User.id == str(user_id)))
    if not user:
        return {"error": {"code": -32004, "message": "Usuário não encontrado."}}

    return {
        "result": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "created_at": user.created_at.isoformat(),
        }
    }