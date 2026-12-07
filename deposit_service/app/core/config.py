from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    RABBITMQ_URL: str = "amqp://guest:guest@rabbitmq:5672/"
    DATABASE_URL: str = (
        "postgresql+asyncpg://deposit_user:deposit_pass@deposit_db:5432/deposit_db"
    )
    QUEUE_PREFIX: str = "cmd."


settings = Settings()
