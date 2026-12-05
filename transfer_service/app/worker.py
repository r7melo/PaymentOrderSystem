import asyncio
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any

import aio_pika
from aio_pika.abc import AbstractChannel, AbstractIncomingMessage
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.rpc_client import account_service_rpc
from app.handlers.transfer_handlers import (
    handle_listar_transferencias,
    handle_transferir,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] transfer_service: %(message)s",
)
logger = logging.getLogger(__name__)

RpcHandler = Callable[[AsyncSession, dict[str, Any], dict[str, Any]], Awaitable[dict[str, Any]]]

ROUTES: dict[str, RpcHandler] = {
    "transferir": handle_transferir,
    "listar-transferencias": handle_listar_transferencias,
}


def make_consumer(channel: AbstractChannel, method: str, handler: RpcHandler):
    async def on_message(message: AbstractIncomingMessage) -> None:
        async with message.process():
            try:
                params = json.loads(message.body.decode("utf-8"))
                if not isinstance(params, dict):
                    params = {}
            except (UnicodeDecodeError, json.JSONDecodeError):
                response_payload: dict[str, Any] = {
                    "error": {"code": -32700, "message": "Parse error: JSON inválido."}
                }
            else:
                headers = dict(message.headers) if message.headers else {}
                try:
                    async with AsyncSessionLocal() as session:
                        response_payload = await handler(session, params, headers)
                except Exception as exc:
                    logger.exception("Erro interno ao executar '%s': %s", method, exc)
                    response_payload = {
                        "error": {"code": -32603, "message": "Internal error no transfer_service."}
                    }

            if message.reply_to:
                reply = aio_pika.Message(
                    body=json.dumps(response_payload).encode("utf-8"),
                    content_type="application/json",
                    correlation_id=message.correlation_id,
                )
                await channel.default_exchange.publish(reply, routing_key=message.reply_to)

    return on_message


async def main() -> None:
    connection = None
    for attempt in range(1, 16):
        try:
            connection = await aio_pika.connect_robust(settings.RABBITMQ_URL)
            break
        except Exception as exc:
            logger.warning("Aguardando RabbitMQ (%s/15): %s", attempt, exc)
            if attempt == 15:
                raise
            await asyncio.sleep(2.0)

    assert connection is not None
    await account_service_rpc.connect()
    channel = await connection.channel()
    await channel.set_qos(prefetch_count=10)

    for method, handler in ROUTES.items():
        queue_name = f"{settings.QUEUE_PREFIX}{method}"
        queue = await channel.declare_queue(queue_name, durable=True)
        await queue.consume(make_consumer(channel, method, handler))
        logger.info("Escutando fila '%s'", queue_name)

    logger.info("transfer_service pronto e aguardando comandos JSON-RPC 2.0.")
    try:
        await asyncio.Future()
    finally:
        await account_service_rpc.close()
        await connection.close()


if __name__ == "__main__":
    asyncio.run(main())
