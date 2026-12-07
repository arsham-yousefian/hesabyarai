from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "Hesabyar AI"
    environment: str = "development"
    database_url: str = "postgresql+psycopg://hesabyar:hesabyar@localhost:5432/hesabyar"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
