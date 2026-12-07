import logging
from decimal import Decimal, InvalidOperation

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.broker import BrokerRpcError, BrokerTimeout, broker
from app.handlers.errors import RpcError
from app.models.deposit import Deposit

logger = logging.getLogger("deposit_service")


def _parse_amount(raw: object) -> Decimal:
    try:
        amount = Decimal(str(raw)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("Valor monetário inválido.") from exc
    if amount <= Decimal("0.00"):
        raise ValueError("Valor deve ser maior que zero.")
    return amount


async def _set_status(session: AsyncSession, deposit: Deposit, status: str) -> None:
    deposit.status = status
    await session.commit()


async def handle_depositar(
    session: AsyncSession, params: dict, headers: dict | None = None
) -> dict:
    headers = headers or {}

    # O e-mail vem do JWT (header injetado pelo gateway), nunca do corpo.
    raw_email = headers.get("user_email")
    if not raw_email:
        raise RpcError(-32001, "Token Bearer obrigatório para este método.")
    email = str(raw_email).strip().lower()

    amount = _parse_amount(params.get("amount"))

    # 1) Registra o depósito como pending ANTES de chamar a conta.
    deposit = Deposit(email=email, amount=amount, status="pending")
    session.add(deposit)
    await session.commit()

    # 2) Credita a conta (túnel interno). O dep_id é a chave de idempotência.
    forwarded = {"user_email": email}
    if headers.get("user_id"):
        forwarded["user_id"] = str(headers["user_id"])

    try:
        account = await broker.call(
            "creditar-conta",
            {"email": email, "amount": str(amount), "dep_id": deposit.id},
            headers=forwarded,
        )
    except BrokerRpcError as exc:
        # Falha definitiva: a conta não foi creditada.
        await _set_status(session, deposit, "failed")
        logger.warning("Depósito %s falhou: %s", deposit.id, exc.message)
        raise RpcError(-32000, f"Não foi possível creditar a conta: {exc.message}") from exc
    except BrokerTimeout as exc:
        # Resultado desconhecido: mantém pending para conciliação, não marca como failed.
        logger.error("Depósito %s sem confirmação da conta: %s", deposit.id, exc)
        raise RpcError(
            -32002,
            "Depósito registrado, mas a confirmação do crédito demorou. "
            "Confira o saldo antes de tentar novamente.",
        ) from exc

    await _set_status(session, deposit, "completed")

    # 3) Publica o evento. Falha aqui não desfaz o depósito (a conta já foi creditada).
    try:
        await broker.publish_event(
            "deposit.completed",
            {
                "deposit_id": deposit.id,
                "email": email,
                "amount": str(amount),
                "created_at": deposit.created_at.isoformat(),
            },
        )
    except Exception:
        logger.exception("Falha ao publicar deposit.completed (depósito %s)", deposit.id)

    return {
        "deposit_id": deposit.id,
        "email": email,
        "amount": float(amount),
        "status": deposit.status,
        "balance": (account or {}).get("balance"),
        "created_at": deposit.created_at.isoformat(),
    }
