
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    APP_NAME: str = "BM AI"
    APP_VERSION: str = "1.0.0"

    ENVIRONMENT: str = "development"

    DEFAULT_AI_PROVIDER: str = "provider_a"

    PROVIDER_A_API_KEY: str = ""
    PROVIDER_A_BASE_URL: str = ""
    PROVIDER_A_MODEL: str = "llama-3.3-70b-versatile"

    PROVIDER_B_API_KEY: str = ""
    PROVIDER_B_BASE_URL: str = ""

    DATABASE_URL: str = ""

    SECRET_KEY: str = ""

    MODEL_ROUTING_MODE: str = "auto"

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


settings = Settings()
  
