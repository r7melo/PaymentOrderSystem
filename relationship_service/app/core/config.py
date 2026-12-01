from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    RABBITMQ_URL: str = "amqp://guest:guest@rabbitmq:5672/"
    DATABASE_URL: str = (
        "postgresql+asyncpg://relationship_user:relationship_pass@relationship_db:5432/relationship_db"
    )
    EVENTS_EXCHANGE: str = "pos.events"
    RPC_TIMEOUT: float = 8.0


settings = Settings()