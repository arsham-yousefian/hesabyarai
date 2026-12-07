from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "Hesabyar AI"
    environment: str = "development"
    demo_mode: bool = False
    database_url: str = "postgresql+psycopg://hesabyar:hesabyar@localhost:5432/hesabyar"
    jwt_secret_key: str = "CHANGE-ME-IN-PRODUCTION-USE-A-LONG-RANDOM-SECRET"
    access_token_expire_minutes: int = 30
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
