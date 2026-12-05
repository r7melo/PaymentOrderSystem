import asyncio
import json
import logging
import uuid
from typing import Any

import aio_pika
from aio_pika.abc import (
    AbstractChannel,
    AbstractIncomingMessage,
    AbstractQueue,
    AbstractRobustConnection,
)

from app.core.config import settings

logger = logging.getLogger(__name__)


class AccountServiceError(Exception):
    def __init__(self, code: int, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


class AccountServiceRpcClient:
    def __init__(self) -> None:
        self.connection: AbstractRobustConnection | None = None
        self.channel: AbstractChannel | None = None
        self.callback_queue: AbstractQueue | None = None
        self.futures: dict[str, asyncio.Future[dict[str, Any]]] = {}

    async def connect(self, retries: int = 15, delay: float = 2.0) -> None:
        for attempt in range(1, retries + 1):
            try:
                self.connection = await aio_pika.connect_robust(settings.RABBITMQ_URL)
                await self._initialize_channel()
                return
            except Exception as exc:
                logger.warning(
                    "Tentativa %s/%s falhou ao conectar RPC interno ao RabbitMQ: %s",
                    attempt,
                    retries,
                    exc,
                )
                if attempt == retries:
                    raise
                await asyncio.sleep(delay)

    async def close(self) -> None:
        if self.connection and not self.connection.is_closed:
            await self.connection.close()

    async def _initialize_channel(self) -> AbstractChannel:
        if not self.connection or self.connection.is_closed:
            raise AccountServiceError(-32003, "Broker de mensageria indisponível.")
        self.channel = await self.connection.channel()
        self.callback_queue = await self.channel.declare_queue(exclusive=True)
        await self.callback_queue.consume(self._on_response, no_ack=True)
        return self.channel

    async def _ensure_channel(self) -> AbstractChannel:
        if not self.connection or self.connection.is_closed:
            raise AccountServiceError(-32003, "Broker de mensageria indisponível.")
        if not self.channel or self.channel.is_closed:
            return await self._initialize_channel()
        return self.channel

    async def _on_response(self, message: AbstractIncomingMessage) -> None:
        correlation_id = message.correlation_id
        if not correlation_id:
            return

        future = self.futures.pop(correlation_id, None)
        if future and not future.done():
            try:
                response = json.loads(message.body.decode("utf-8"))
                if not isinstance(response, dict):
                    raise ValueError("Resposta RPC inválida.")
                future.set_result(response)
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                future.set_exception(exc)

    async def move_balance(self, params: dict[str, Any]) -> dict[str, Any]:
        channel = await self._ensure_channel()
        queue_name = f"{settings.QUEUE_PREFIX}{settings.ACCOUNT_SERVICE_METHOD}"
        try:
            await channel.declare_queue(queue_name, passive=True)
        except aio_pika.exceptions.ChannelClosed as exc:
            await self._ensure_channel()
            raise AccountServiceError(
                -32601, "account-service não possui worker ativo para movimentar-saldo."
            ) from exc

        if not self.callback_queue:
            raise AccountServiceError(-32003, "Fila de resposta RPC indisponível.")

        correlation_id = str(uuid.uuid4())
        future: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        self.futures[correlation_id] = future

        message = aio_pika.Message(
            body=json.dumps(params).encode("utf-8"),
            content_type="application/json",
            correlation_id=correlation_id,
            reply_to=self.callback_queue.name,
            headers={"method": settings.ACCOUNT_SERVICE_METHOD},
            expiration=int(settings.RPC_TIMEOUT * 1000),
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        )
        try:
            await channel.default_exchange.publish(message, routing_key=queue_name)
            return await asyncio.wait_for(future, timeout=settings.RPC_TIMEOUT)
        except asyncio.TimeoutError as exc:
            raise AccountServiceError(-32000, "Timeout aguardando account-service.") from exc
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
            raise AccountServiceError(-32603, "Resposta inválida do account-service.") from exc
        finally:
            self.futures.pop(correlation_id, None)


account_service_rpc = AccountServiceRpcClient()
