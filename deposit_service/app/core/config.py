from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    RABBITMQ_URL: str = "amqp://guest:guest@rabbitmq:5672/"
    DATABASE_URL: str = (
        "postgresql+asyncpg://deposit_user:deposit_pass@deposit_db:5432/deposit_db"
    )
    QUEUE_PREFIX: str = "cmd."

    # Chamadas RPC internas (ex.: cmd.creditar-conta)
    RPC_TIMEOUT: float = 3.0

    # Fila de eventos publicados (ex.: deposit.completed): evita acúmulo sem consumidor
    EVENT_QUEUE_TTL_MS: int = 3_600_000
    EVENT_QUEUE_MAX_LENGTH: int = 10_000


settings = Settings()