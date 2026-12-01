import asyncio
import aio_pika

from app.core.config import settings
from app.entrypoints.rpc_consumer import RelationshipConsumer


async def main() -> None:
    connection = await aio_pika.connect_robust(settings.RABBITMQ_URL)
    async with connection:
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=10)

        consumer = RelationshipConsumer(channel)
        await consumer.setup()
        print("[relationship_service] Aguardando comandos e eventos...")
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())