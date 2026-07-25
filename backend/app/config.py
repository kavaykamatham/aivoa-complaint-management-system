from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Postgres by default; swap for a MySQL URL if you prefer
    # e.g. mysql+pymysql://user:pass@localhost:3306/complaints
    database_url: str = "postgresql://postgres:postgres@localhost:5432/complaints"
    groq_api_key: str = ""
    groq_extract_model: str = "gemma2-9b-it"
    groq_context_model: str = "llama-3.3-70b-versatile"


settings = Settings()
