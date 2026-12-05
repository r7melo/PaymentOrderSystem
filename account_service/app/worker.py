import asyncio
import json
import logging
import aio_pika
from aio_pika.abc import AbstractIncomingMessage

from app.core.config import settings
from app.core.database import AsyncSessionLocal, Base, engine
from app.handlers.account_handlers import (
    handle_consultar_saldo,
    handle_creditar_conta,
    handle_movimentar_saldo,
    handle_user_registered,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] account_service: %(message)s",
)
logger = logging.getLogger("account_service")

RPC_HANDLERS = {
    "cmd.consultar-saldo": handle_consultar_saldo,
    "consultar-saldo": handle_consultar_saldo,
    "cmd.creditar-conta": handle_creditar_conta,
    "creditar-conta": handle_creditar_conta,
    "cmd.movimentar-saldo": handle_movimentar_saldo,
    "movimentar-saldo": handle_movimentar_saldo,
    "user.registered": handle_user_registered,
}


async def process_message(
    message: AbstractIncomingMessage,
    routing_key: str,
    channel: aio_pika.abc.AbstractChannel,
) -> None:
    async with message.process(requeue=False):
        raw_text = message.body.decode("utf-8")
        try:
            payload = json.loads(raw_text)
        except Exception as exc:
            logger.error("JSON inválido em %s: %s", routing_key, exc)
            payload = {}

        if isinstance(payload, dict) and "params" in payload and isinstance(payload["params"], dict):
            params = payload["params"]
            req_id = payload.get("id")
        elif isinstance(payload, dict):
            params = payload
            req_id = None
        else:
            params = {}
            req_id = None

        headers = dict(message.headers or {})
        method_name = str(headers.get("method") or routing_key)
        handler = RPC_HANDLERS.get(routing_key) or RPC_HANDLERS.get(method_name)

        if handler is None:
            response: dict = {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {
                    "code": -32601,
                    "message": f"Method not found: '{method_name}' não suportado pelo account_service.",
                },
            }
        else:
            try:
                async with AsyncSessionLocal() as session:
                    result = await handler(session, params, headers)
                response = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": result,
                }
            except ValueError as exc:
                response = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {
                        "code": -32000,
                        "message": str(exc),
                    },
                }
            except Exception as exc:
                logger.exception("Erro interno em %s: %s", routing_key, exc)
                response = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {
                        "code": -32603,
                        "message": "Erro interno no account_service.",
                    },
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


async def main() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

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

    queues_to_listen = [
        "cmd.consultar-saldo",
        "cmd.creditar-conta",
        "cmd.movimentar-saldo",
        "user.registered",
    ]

    for queue_name in queues_to_listen:
        queue = await channel.declare_queue(queue_name, durable=True)
        await queue.consume(
            lambda msg, q=queue_name: asyncio.create_task(
                process_message(msg, q, channel)
            )
        )
        logger.info("Escutando fila '%s'", queue_name)

    logger.info("account_service pronto e aguardando comandos JSON-RPC 2.0.")
    await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())