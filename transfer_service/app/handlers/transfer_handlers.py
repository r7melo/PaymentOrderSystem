from decimal import Decimal
from typing import Any

from pydantic import BaseModel, EmailStr, Field, ValidationError
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rpc_client import AccountServiceError, account_service_rpc
from app.models.transfer import Transfer


class TransferParams(BaseModel):
    to: EmailStr
    amount: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2)


async def handle_transferir(
    session: AsyncSession,
    params: dict[str, Any],
    headers: dict[str, Any],
) -> dict[str, Any]:
    sender = headers.get("user_email")
    if not sender:
        return {"error": {"code": -32001, "message": "Token Bearer obrigatório para este método."}}

    try:
        data = TransferParams.model_validate(params)
    except ValidationError as exc:
        return {
            "error": {
                "code": -32602,
                "message": "Invalid params",
                "data": exc.errors(include_input=False, include_context=False),
            }
        }

    sender = str(sender).lower().strip()
    recipient = str(data.to).lower().strip()
    if recipient == sender:
        return {"error": {"code": -32602, "message": "Não é possível transferir para a própria conta."}}

    transfer = Transfer(
        sender=sender,
        recipient=recipient,
        amount=data.amount,
        status="pending",
    )
    session.add(transfer)
    await session.commit()
    await session.refresh(transfer)

    try:
        response = await account_service_rpc.move_balance(
            {
                "trf_id": transfer.id,
                "sender": transfer.sender,
                "recipient": transfer.recipient,
                "amount": float(transfer.amount),
            }
        )
    except AccountServiceError as exc:
        transfer.status = "failed"
        await session.commit()
        return {"error": {"code": exc.code, "message": exc.message}}

    if "error" in response:
        transfer.status = "failed"
        await session.commit()
        return {"error": response["error"]}

    transfer.status = "completed"
    await session.commit()
    return {
        "result": {
            "id": transfer.id,
            "sender": transfer.sender,
            "recipient": transfer.recipient,
            "amount": float(transfer.amount),
            "status": transfer.status,
            "created_at": transfer.created_at.isoformat(),
        }
    }


async def handle_listar_transferencias(
    session: AsyncSession,
    params: dict[str, Any],
    headers: dict[str, Any],
) -> dict[str, Any]:
    user_email = headers.get("user_email")
    if not user_email:
        return {"error": {"code": -32001, "message": "Token Bearer obrigatório para este método."}}

    transfers = await session.scalars(
        select(Transfer)
        .where(
            or_(
                Transfer.sender == str(user_email).lower().strip(),
                Transfer.recipient == str(user_email).lower().strip(),
            )
        )
        .order_by(Transfer.created_at.desc())
    )
    return {
        "result": [
            {
                "id": transfer.id,
                "sender": transfer.sender,
                "recipient": transfer.recipient,
                "amount": float(transfer.amount),
                "status": transfer.status,
                "created_at": transfer.created_at.isoformat(),
            }
            for transfer in transfers
        ]
    }
