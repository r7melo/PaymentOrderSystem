from decimal import Decimal, InvalidOperation

from sqlalchemy.ext.asyncio import AsyncSession

from app.handlers.errors import RpcError


def _parse_amount(raw: object) -> Decimal:
    try:
        amount = Decimal(str(raw)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("Valor monetário inválido.") from exc
    if amount <= Decimal("0.00"):
        raise ValueError("Valor deve ser maior que zero.")
    return amount


async def handle_depositar(
    session: AsyncSession, params: dict, headers: dict | None = None
) -> dict:
    # O e-mail vem do JWT (header injetado pelo gateway), nunca do corpo.
    email = (headers or {}).get("user_email")
    if not email:
        raise RpcError(-32001, "Token Bearer obrigatório para este método.")

    amount = _parse_amount(params.get("amount"))

    # TODO: gravar em `deposits`, chamar cmd.creditar-conta, publicar deposit.completed
    return {"email": str(email).strip().lower(), "amount": float(amount), "status": "stub"}
