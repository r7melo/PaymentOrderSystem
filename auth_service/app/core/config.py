from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    RABBITMQ_URL: str = "amqp://guest:guest@rabbitmq:5672/"
    DATABASE_URL: str = "postgresql+asyncpg://auth_user:auth_pass@auth_db:5432/auth_db"
    QUEUE_PREFIX: str = "cmd."
    JWT_SECRET: str = "super-secret-jwt-key-payment-system"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()