import asyncio
import json
import logging

import aio_pika
from aio_pika.abc import AbstractChannel, AbstractIncomingMessage

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.handlers.deposit_handlers import handle_depositar
from app.handlers.errors import RpcError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] deposit_service: %(message)s",
)
logger = logging.getLogger("deposit_service")

# método (sem prefixo) -> handler; a fila é f"{QUEUE_PREFIX}{método}"
RPC_HANDLERS = {
    "depositar": handle_depositar,
}


def make_consumer(channel: AbstractChannel, method: str, handler):
    async def on_message(message: AbstractIncomingMessage) -> None:
        async with message.process(requeue=False):
            try:
                params = json.loads(message.body.decode("utf-8"))
                if not isinstance(params, dict):
                    params = {}
            except Exception as exc:
                logger.error("JSON inválido em %s: %s", method, exc)
                params = {}

            headers = dict(message.headers or {})

            try:
                async with AsyncSessionLocal() as session:
                    result = await handler(session, params, headers)
                response: dict = {"jsonrpc": "2.0", "result": result}
            except RpcError as exc:
                response = {"jsonrpc": "2.0", "error": {"code": exc.code, "message": exc.message}}
            except ValueError as exc:
                response = {"jsonrpc": "2.0", "error": {"code": -32000, "message": str(exc)}}
            except Exception as exc:
                logger.exception("Erro interno em %s: %s", method, exc)
                response = {
                    "jsonrpc": "2.0",
                    "error": {"code": -32603, "message": "Erro interno no deposit_service."},
                }

            if message.reply_to:
                await channel.default_exchange.publish(
                    aio_pika.Message(
                        body=json.dumps(response).encode("utf-8"),
                        correlation_id=message.correlation_id,
                        content_type="application/json",
                    ),
                    routing_key=message.reply_to,
                )

    return on_message


async def main() -> None:
    connection = None
    for attempt in range(1, 16):
        try:
            connection = await aio_pika.connect_robust(settings.RABBITMQ_URL)
            break
        except Exception as exc:
            logger.warning("Aguardando RabbitMQ (%d/15): %s", attempt, exc)
            await asyncio.sleep(3)

    if connection is None:
        raise RuntimeError("Não foi possível conectar ao RabbitMQ.")

    channel = await connection.channel()
    await channel.set_qos(prefetch_count=10)

    for method, handler in RPC_HANDLERS.items():
        queue_name = f"{settings.QUEUE_PREFIX}{method}"
        queue = await channel.declare_queue(queue_name, durable=True)
        await queue.consume(make_consumer(channel, method, handler))
        logger.info("Escutando fila '%s'", queue_name)

    logger.info("deposit_service pronto e aguardando comandos JSON-RPC 2.0.")
    await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
