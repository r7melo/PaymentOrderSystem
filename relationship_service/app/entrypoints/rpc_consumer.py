import json
from typing import Any

import aio_pika
from aio_pika.abc import AbstractChannel, AbstractIncomingMessage
from pydantic import ValidationError

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.schemas.relationship import (
    ListarVinculosInput,
    ResponderVinculoInput,
    SolicitarVinculoInput,
    ValidarVinculoInput,
)
from app.services.relationship_service import DomainError, RelationshipService


class RelationshipConsumer:
    def __init__(self, channel: AbstractChannel) -> None:
        self.channel = channel
        self.events_exchange: aio_pika.abc.AbstractExchange | None = None

    async def setup(self) -> None:
        self.events_exchange = await self.channel.declare_exchange(
            settings.EVENTS_EXCHANGE,
            aio_pika.ExchangeType.TOPIC,
            durable=True,
        )

        rpc_methods = [
            "cmd.solicitar-vinculo",
            "cmd.responder-vinculo",
            "cmd.listar-vinculos",
            "cmd.validar-vinculo",
        ]
        for queue_name in rpc_methods:
            q = await self.channel.declare_queue(queue_name, durable=False)
            await q.consume(self._on_rpc_command)

    async def _publish_event(self, routing_key: str, payload: dict[str, Any]) -> None:
        if not self.events_exchange:
            return
        body = json.dumps(
            {"event": routing_key, "data": payload}, ensure_ascii=False
        ).encode("utf-8")
        await self.events_exchange.publish(
            aio_pika.Message(body=body, content_type="application/json"),
            routing_key=routing_key,
        )

    async def _on_rpc_command(self, message: AbstractIncomingMessage) -> None:
        async with message.process():
            params = json.loads(message.body.decode("utf-8")) or {}
            method = (message.routing_key or "").removeprefix("cmd.")
            headers = dict(message.headers or {})
            user_email = headers.get("user_email") or headers.get("email")

            try:
                async with AsyncSessionLocal() as session:
                    svc = RelationshipService(session)

                    if method == "solicitar-vinculo":
                        if not user_email:
                            raise DomainError(-32001, "Autenticação obrigatória.")
                        dto = SolicitarVinculoInput(**params)
                        result = await svc.solicitar_vinculo(
                            str(user_email), str(dto.target_email)
                        )
                        await self._publish_event("relationship.requested", result)

                    elif method == "responder-vinculo":
                        if not user_email:
                            raise DomainError(-32001, "Autenticação obrigatória.")
                        dto = ResponderVinculoInput(**params)
                        result, event_name = await svc.responder_vinculo(
                            str(user_email),
                            dto.relationship_id,
                            dto.accept,
                        )
                        await self._publish_event(event_name, result)

                    elif method == "listar-vinculos":
                        if not user_email:
                            raise DomainError(-32001, "Autenticação obrigatória.")
                        dto = ListarVinculosInput(**params)
                        result = await svc.listar_vinculos(
                            str(user_email), dto.status
                        )

                    elif method == "validar-vinculo":
                        dto = ValidarVinculoInput(**params)
                        result = await svc.validar_vinculo(
                            str(dto.email_a), str(dto.email_b)
                        )

                    else:
                        raise DomainError(-32601, f"Método '{method}' não suportado.")

                response_payload = {"result": result}

            except ValidationError as exc:
                response_payload = {
                    "error": {
                        "code": -32602,
                        "message": "Parâmetros inválidos.",
                        "data": exc.errors(),
                    }
                }
            except DomainError as exc:
                response_payload = {
                    "error": {"code": exc.code, "message": exc.message}
                }
            except Exception as exc:
                response_payload = {
                    "error": {"code": -32603, "message": f"Erro interno: {exc}"}
                }

            if message.reply_to:
                await self.channel.default_exchange.publish(
                    aio_pika.Message(
                        body=json.dumps(response_payload, ensure_ascii=False).encode("utf-8"),
                        content_type="application/json",
                        correlation_id=message.correlation_id,
                    ),
                    routing_key=message.reply_to,
                )