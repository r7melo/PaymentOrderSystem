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


class JsonRpcError(Exception):
    def __init__(self, code: int, message: str, data: Any = None) -> None:
        self.code = code
        self.message = message
        self.data = data
        super().__init__(message)


class DynamicBrokerClient:
    def __init__(self) -> None:
        self.connection: AbstractRobustConnection | None = None
        self.channel: AbstractChannel | None = None
        self.callback_queue: AbstractQueue | None = None
        self.futures: dict[str, asyncio.Future[dict[str, Any]]] = {}

    async def connect(self, retries: int = 15, delay: float = 2.0) -> None:
        for attempt in range(1, retries + 1):
            try:
                self.connection = await aio_pika.connect_robust(settings.RABBITMQ_URL)
                self.channel = await self.connection.channel()
                self.callback_queue = await self.channel.declare_queue(exclusive=True)
                await self.callback_queue.consume(self._on_response, no_ack=True)
                logger.info("Gateway JSON-RPC 2.0 conectado ao RabbitMQ.")
                return
            except Exception as exc:
                logger.warning(
                    "Tentativa %s/%s falhou ao conectar no RabbitMQ (%s). Nova tentativa em %.1fs...",
                    attempt,
                    retries,
                    exc,
                    delay,
                )
                if attempt == retries:
                    raise
                await asyncio.sleep(delay)

    async def close(self) -> None:
        if self.connection and not self.connection.is_closed:
            await self.connection.close()

    async def _on_response(self, message: AbstractIncomingMessage) -> None:
        correlation_id = message.correlation_id
        if not correlation_id:
            return

        future = self.futures.pop(correlation_id, None)
        if future and not future.done():
            try:
                data = json.loads(message.body.decode("utf-8"))
                if isinstance(data, str):
                    data = json.loads(data)
                future.set_result(data)
            except Exception as exc:
                future.set_exception(exc)

    async def _ensure_channel(self) -> AbstractChannel:
        if not self.connection or self.connection.is_closed:
            raise JsonRpcError(-32003, "Broker de mensageria indisponível.")
        if not self.channel or self.channel.is_closed:
            self.channel = await self.connection.channel()
            self.callback_queue = await self.channel.declare_queue(exclusive=True)
            await self.callback_queue.consume(self._on_response, no_ack=True)
        return self.channel

    async def dispatch(
        self,
        method: str,
        params: dict[str, Any],
        request_id: str | int | None = None,
        auth_user: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any] | None:
        channel = await self._ensure_channel()
        queue_name = f"{settings.QUEUE_PREFIX}{method}"

        headers: dict[str, Any] = {"method": method}
        if auth_user:
            if "sub" in auth_user:
                headers["user_id"] = str(auth_user["sub"])
            if "email" in auth_user:
                headers["user_email"] = str(auth_user["email"])

        raw_body = json.dumps(params).encode("utf-8")

        # Notification (sem 'id'): cria fila dinâmica com auto-expiração e retorna None
        if request_id is None:
            await channel.declare_queue(
                queue_name,
                durable=True,
                arguments={
                    "x-expires": settings.ASYNC_QUEUE_EXPIRES_MS,
                    "x-message-ttl": settings.ASYNC_MESSAGE_TTL_MS,
                    "x-max-length": settings.ASYNC_QUEUE_MAX_LENGTH,
                },
            )
            message = aio_pika.Message(
                body=raw_body,
                content_type="application/json",
                message_id=str(uuid.uuid4()),
                headers=headers,
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
            )
            await channel.default_exchange.publish(message, routing_key=queue_name)
            return None

        # Request RPC (com 'id'): exige worker ativo (Method not found = -32601)
        try:
            await channel.declare_queue(queue_name, passive=True)
        except aio_pika.exceptions.ChannelClosed as exc:
            await self._ensure_channel()
            raise JsonRpcError(
                -32601,
                f"Method not found: '{method}' não possui worker ativo.",
            ) from exc

        effective_timeout = timeout if timeout is not None else settings.RPC_TIMEOUT
        correlation_id = str(uuid.uuid4())
        loop = asyncio.get_running_loop()
        future: asyncio.Future[dict[str, Any]] = loop.create_future()
        self.futures[correlation_id] = future

        assert self.callback_queue is not None
        message = aio_pika.Message(
            body=raw_body,
            content_type="application/json",
            correlation_id=correlation_id,
            reply_to=self.callback_queue.name,
            headers=headers,
            expiration=int(effective_timeout * 1000),
        )

        try:
            await channel.default_exchange.publish(message, routing_key=queue_name)
            return await asyncio.wait_for(future, timeout=effective_timeout)
        except asyncio.TimeoutError as exc:
            self.futures.pop(correlation_id, None)
            raise JsonRpcError(
                -32000,
                f"Server error: timeout aguardando '{method}' ({effective_timeout}s).",
            ) from exc
        except Exception:
            self.futures.pop(correlation_id, None)
            raise


broker_client = DynamicBrokerClient()