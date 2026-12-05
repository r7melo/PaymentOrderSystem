from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    RABBITMQ_URL: str = "amqp://guest:guest@rabbitmq:5672/"
    DATABASE_URL: str = "postgresql+asyncpg://transfer_user:transfer_pass@transfer_db:5432/transfer_db"
    QUEUE_PREFIX: str = "cmd."
    ACCOUNT_SERVICE_METHOD: str = "movimentar-saldo"
    RPC_TIMEOUT: float = 5.0

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
