import asyncio
import json
import logging
import uuid
from typing import Any

import aio_pika
from aio_pika.abc import AbstractIncomingMessage, AbstractQueue, AbstractRobustConnection

from app.core.config import settings

logger = logging.getLogger("deposit_service.broker")


class BrokerRpcError(Exception):
    """Falha definitiva: o serviço remoto respondeu com erro ou não tem worker ativo."""

    def __init__(self, code: int, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


class BrokerTimeout(Exception):
    """Sem resposta no prazo: não se sabe se o serviço remoto executou o comando."""


class Broker:
    """Conexão única com o RabbitMQ: cliente RPC (túneis internos) e publicação de eventos."""

    def __init__(self) -> None:
        self.connection: AbstractRobustConnection | None = None
        self._rpc_channel: aio_pika.abc.AbstractChannel | None = None
        self._callback_queue: AbstractQueue | None = None
        self._futures: dict[str, asyncio.Future[dict[str, Any]]] = {}

    async def connect(self, retries: int = 15, delay: float = 3.0) -> None:
        for attempt in range(1, retries + 1):
            try:
                self.connection = await aio_pika.connect_robust(settings.RABBITMQ_URL)
                break
            except Exception as exc:
                logger.warning("Aguardando RabbitMQ (%d/%d): %s", attempt, retries, exc)
                if attempt == retries:
                    raise RuntimeError("Não foi possível conectar ao RabbitMQ.") from exc
                await asyncio.sleep(delay)

        assert self.connection is not None
        self._rpc_channel = await self.connection.channel()
        # Nome explícito para a fila de respostas sobreviver a reconexões automáticas.
        self._callback_queue = await self._rpc_channel.declare_queue(
            f"deposit_service.replies.{uuid.uuid4()}", exclusive=True, auto_delete=True
        )
        await self._callback_queue.consume(self._on_response, no_ack=True)
        logger.info("Broker conectado (cliente RPC e eventos prontos).")

    async def close(self) -> None:
        if self.connection and not self.connection.is_closed:
            await self.connection.close()

    async def _on_response(self, message: AbstractIncomingMessage) -> None:
        future = self._futures.get(message.correlation_id or "")
        if future is None or future.done():
            return
        try:
            data = json.loads(message.body.decode("utf-8"))
            if isinstance(data, str):
                data = json.loads(data)
            future.set_result(data)
        except Exception as exc:
            future.set_exception(exc)

    async def _has_consumer(self, queue_name: str) -> bool:
        # Canal descartável: um passive declare de fila inexistente fecha o canal.
        assert self.connection is not None
        channel = await self.connection.channel()
        try:
            queue = await channel.declare_queue(queue_name, passive=True)
            return queue.declaration_result.consumer_count > 0
        except aio_pika.exceptions.ChannelClosed:
            return False
        finally:
            if not channel.is_closed:
                await channel.close()

    async def call(
        self,
        method: str,
        params: dict[str, Any],
        headers: dict[str, str] | None = None,
        timeout: float | None = None,
    ) -> Any:
        """Chama cmd.<method> em outro serviço e devolve o `result` do JSON-RPC.

        Levanta BrokerRpcError (falha definitiva) ou BrokerTimeout (resultado desconhecido).
        """
        assert self._rpc_channel is not None and self._callback_queue is not None
        queue_name = f"{settings.QUEUE_PREFIX}{method}"

        if not await self._has_consumer(queue_name):
            raise BrokerRpcError(
                -32601, f"Method not found: '{method}' não possui worker ativo."
            )

        effective_timeout = timeout if timeout is not None else settings.RPC_TIMEOUT
        correlation_id = str(uuid.uuid4())
        future: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        self._futures[correlation_id] = future

        message = aio_pika.Message(
            body=json.dumps(params).encode("utf-8"),
            content_type="application/json",
            correlation_id=correlation_id,
            reply_to=self._callback_queue.name,
            headers={"method": method, **(headers or {})},
            expiration=effective_timeout,
        )

        try:
            await self._rpc_channel.default_exchange.publish(message, routing_key=queue_name)
            response = await asyncio.wait_for(future, timeout=effective_timeout)
        except asyncio.TimeoutError as exc:
            raise BrokerTimeout(
                f"Sem resposta de '{method}' em {effective_timeout}s."
            ) from exc
        finally:
            self._futures.pop(correlation_id, None)

        error = response.get("error")
        if error:
            raise BrokerRpcError(
                int(error.get("code", -32000)), str(error.get("message", "Erro desconhecido."))
            )
        return response.get("result")

    async def publish_event(self, name: str, payload: dict[str, Any]) -> None:
        """Publica um evento numa fila durável com TTL e tamanho máximo."""
        assert self.connection is not None
        channel = await self.connection.channel()
        try:
            await channel.declare_queue(
                name,
                durable=True,
                arguments={
                    "x-message-ttl": settings.EVENT_QUEUE_TTL_MS,
                    "x-max-length": settings.EVENT_QUEUE_MAX_LENGTH,
                },
            )
            await channel.default_exchange.publish(
                aio_pika.Message(
                    body=json.dumps(payload).encode("utf-8"),
                    content_type="application/json",
                    message_id=str(uuid.uuid4()),
                    headers={"event": name},
                    delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                ),
                routing_key=name,
            )
        finally:
            if not channel.is_closed:
                await channel.close()


broker = Broker()