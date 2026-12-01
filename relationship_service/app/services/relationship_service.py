import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.relationship import Relationship


class DomainError(Exception):
    def __init__(self, code: int, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class RelationshipService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def solicitar_vinculo(
        self, requester_email: str, target_email: str
    ) -> dict[str, Any]:
        req = requester_email.lower().strip()
        addr = target_email.lower().strip()

        if req == addr:
            raise DomainError(-32002, "Você não pode criar um vínculo consigo mesmo.")

        stmt = select(Relationship).where(
            or_(
                and_(
                    Relationship.requester_email == req,
                    Relationship.addressee_email == addr,
                ),
                and_(
                    Relationship.requester_email == addr,
                    Relationship.addressee_email == req,
                ),
            )
        )
        existing = (await self.session.execute(stmt)).scalar_one_or_none()

        if existing:
            if existing.status == "ACCEPTED":
                raise DomainError(-32003, "Vocês já possuem um vínculo ativo.")
            if existing.status == "PENDING":
                raise DomainError(-32003, "Já existe uma solicitação pendente entre vocês.")

            existing.requester_email = req
            existing.addressee_email = addr
            existing.status = "PENDING"
            existing.updated_at = datetime.now(timezone.utc)
            rel = existing
        else:
            rel = Relationship(
                requester_email=req,
                addressee_email=addr,
                status="PENDING",
            )
            self.session.add(rel)

        await self.session.commit()
        await self.session.refresh(rel)

        return {
            "id": str(rel.id),
            "requester_email": rel.requester_email,
            "addressee_email": rel.addressee_email,
            "status": rel.status,
            "created_at": rel.created_at.isoformat(),
        }

    async def responder_vinculo(
        self, actor_email: str, relationship_id: uuid.UUID, accept: bool
    ) -> tuple[dict[str, Any], str]:
        actor = actor_email.lower().strip()
        rel = await self.session.get(Relationship, relationship_id)
        if not rel:
            raise DomainError(-32004, "Solicitação de vínculo não encontrada.")

        if rel.addressee_email != actor:
            raise DomainError(-32001, "Apenas o destinatário pode responder esta solicitação.")

        if rel.status != "PENDING":
            raise DomainError(-32003, "Esta solicitação já foi respondida.")

        rel.status = "ACCEPTED" if accept else "REJECTED"
        rel.updated_at = datetime.now(timezone.utc)
        await self.session.commit()

        result = {
            "id": str(rel.id),
            "requester_email": rel.requester_email,
            "addressee_email": rel.addressee_email,
            "status": rel.status,
            "updated_at": rel.updated_at.isoformat(),
        }
        routing_key = "relationship.accepted" if accept else "relationship.rejected"
        return result, routing_key

    async def listar_vinculos(
        self, user_email: str, filter_status: str
    ) -> list[dict[str, Any]]:
        me = user_email.lower().strip()

        if filter_status == "PENDING_INCOMING":
            stmt = select(Relationship).where(
                Relationship.addressee_email == me,
                Relationship.status == "PENDING",
            )
        elif filter_status == "PENDING_OUTGOING":
            stmt = select(Relationship).where(
                Relationship.requester_email == me,
                Relationship.status == "PENDING",
            )
        else:
            stmt = select(Relationship).where(
                or_(
                    Relationship.requester_email == me,
                    Relationship.addressee_email == me,
                ),
                Relationship.status == "ACCEPTED",
            )

        rows = (await self.session.execute(stmt)).scalars().all()
        return [
            {
                "id": str(rel.id),
                "requester_email": rel.requester_email,
                "addressee_email": rel.addressee_email,
                "contact_email": (
                    rel.addressee_email if rel.requester_email == me else rel.requester_email
                ),
                "direction": "OUTGOING" if rel.requester_email == me else "INCOMING",
                "status": rel.status,
                "created_at": rel.created_at.isoformat(),
                "updated_at": rel.updated_at.isoformat(),
            }
            for rel in rows
        ]

    async def validar_vinculo(
        self, email_a: str, email_b: str
    ) -> dict[str, Any]:
        a = email_a.lower().strip()
        b = email_b.lower().strip()

        stmt = select(Relationship).where(
            or_(
                and_(
                    Relationship.requester_email == a,
                    Relationship.addressee_email == b,
                ),
                and_(
                    Relationship.requester_email == b,
                    Relationship.addressee_email == a,
                ),
            ),
            Relationship.status == "ACCEPTED",
        )
        rel = (await self.session.execute(stmt)).scalar_one_or_none()
        return {
            "connected": rel is not None,
            "relationship_id": str(rel.id) if rel else None,
        }