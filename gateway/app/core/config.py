from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "PaymentOrderSystem - JSON-RPC 2.0 API Gateway"
    RABBITMQ_URL: str = "amqp://guest:guest@rabbitmq:5672/"
    QUEUE_PREFIX: str = "cmd."
    JWT_SECRET: str = "super-secret-jwt-key-payment-system"
    JWT_ALGORITHM: str = "HS256"
    RPC_TIMEOUT: float = 5.0
    ASYNC_QUEUE_EXPIRES_MS: int = 300_000   # 5 min ociosa -> RabbitMQ apaga
    ASYNC_MESSAGE_TTL_MS: int = 60_000      # 1 min sem consumo -> descarta
    ASYNC_QUEUE_MAX_LENGTH: int = 1_000

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()