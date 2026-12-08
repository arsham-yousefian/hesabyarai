from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "Hesabyar AI"
    environment: str = "development"
    demo_mode: bool = False
    database_url: str = "postgresql+psycopg://hesabyar:hesabyar@localhost:5432/hesabyar"
    jwt_secret_key: str = "CHANGE-ME-IN-PRODUCTION-USE-A-LONG-RANDOM-SECRET"
    access_token_expire_minutes: int = 30
    auth_cookie_name: str = "hesabyar_session"
    auth_cookie_secure: bool = False
    auth_cookie_samesite: str = "lax"
    # Local-first AI configuration. Cloud-compatible providers are opt-in.
    ai_provider: str = "ollama"
    ai_base_url: str = "http://127.0.0.1:11434"
    ai_model: str = "qwen2.5:3b"
    ai_api_key: str = ""
    ai_timeout_seconds: int = 90
    ai_enabled: bool = True
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
