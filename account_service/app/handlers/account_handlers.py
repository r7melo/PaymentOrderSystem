from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account


def _parse_amount(raw: object) -> Decimal:
    try:
        amount = Decimal(str(raw)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("Valor monetário inválido.") from exc
    if amount <= Decimal("0.00"):
        raise ValueError("Valor deve ser maior que zero.")
    return amount


def _normalize_email(raw: object) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("E-mail é obrigatório.")
    return raw.strip().lower()


async def handle_consultar_saldo(
    session: AsyncSession, params: dict, headers: dict | None = None
) -> dict:
    email = _normalize_email(params.get("email"))
    stmt = (
        insert(Account)
        .values(
            email=email,
            balance=Decimal("0.00"),
            updated_at=datetime.now(timezone.utc),
        )
        .on_conflict_do_nothing(index_elements=[Account.email])
    )
    await session.execute(stmt)
    await session.commit()

    account = await session.scalar(select(Account).where(Account.email == email))
    if account is None:
        return {"email": email, "balance": 0.0, "updated_at": None}

    return {
        "email": account.email,
        "balance": float(account.balance),
        "updated_at": account.updated_at.isoformat(),
    }


async def handle_creditar_conta(
    session: AsyncSession, params: dict, headers: dict | None = None
) -> dict:
    email = _normalize_email(params.get("email"))
    amount = _parse_amount(params.get("amount"))
    now = datetime.now(timezone.utc)

    stmt = (
        insert(Account)
        .values(email=email, balance=amount, updated_at=now)
        .on_conflict_do_update(
            index_elements=[Account.email],
            set_={
                "balance": Account.balance + amount,
                "updated_at": now,
            },
        )
        .returning(Account)
    )
    account = (await session.execute(stmt)).scalar_one()
    await session.commit()

    return {
        "email": account.email,
        "balance": float(account.balance),
        "updated_at": account.updated_at.isoformat(),
    }


async def handle_movimentar_saldo(
    session: AsyncSession, params: dict, headers: dict | None = None
) -> dict:
    sender_email = _normalize_email(params.get("sender") or params.get("from"))
    recipient_email = _normalize_email(params.get("recipient") or params.get("to"))
    amount = _parse_amount(params.get("amount"))

    if sender_email == recipient_email:
        raise ValueError("Conta de origem e destino não podem ser iguais.")

    now = datetime.now(timezone.utc)

    # Garante existência das contas via upsert antes de travar linhas
    for addr in (sender_email, recipient_email):
        await session.execute(
            insert(Account)
            .values(email=addr, balance=Decimal("0.00"), updated_at=now)
            .on_conflict_do_nothing(index_elements=[Account.email])
        )

    first_email, second_email = sorted([sender_email, recipient_email])
    accounts_map: dict[str, Account] = {}

    for addr in (first_email, second_email):
        acc = await session.scalar(
            select(Account).where(Account.email == addr).with_for_update()
        )
        if acc is None:
            raise ValueError(f"Conta não encontrada para {addr}.")
        accounts_map[addr] = acc

    sender_acc = accounts_map[sender_email]
    recipient_acc = accounts_map[recipient_email]

    if sender_acc.balance < amount:
        await session.rollback()
        raise ValueError("Saldo insuficiente para transferência.")

    sender_acc.balance = (sender_acc.balance - amount).quantize(Decimal("0.01"))
    sender_acc.updated_at = now

    recipient_acc.balance = (recipient_acc.balance + amount).quantize(Decimal("0.01"))
    recipient_acc.updated_at = now

    await session.commit()

    return {
        "sender": sender_acc.email,
        "recipient": recipient_acc.email,
        "amount": float(amount),
        "sender_balance": float(sender_acc.balance),
        "recipient_balance": float(recipient_acc.balance),
        "status": "completed",
    }


async def handle_user_registered(
    session: AsyncSession, params: dict, headers: dict | None = None
) -> dict:
    raw_email = params.get("email")
    if not isinstance(raw_email, str) or not raw_email.strip():
        return {"ignored": True, "reason": "missing_email"}

    email = raw_email.strip().lower()
    stmt = (
        insert(Account)
        .values(
            email=email,
            balance=Decimal("0.00"),
            updated_at=datetime.now(timezone.utc),
        )
        .on_conflict_do_nothing(index_elements=[Account.email])
    )
    await session.execute(stmt)
    await session.commit()
    return {"email": email, "created": True}