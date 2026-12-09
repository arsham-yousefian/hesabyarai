from urllib.parse import urlsplit

from pydantic import Field, SecretStr, model_validator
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
    public_origin: str = "http://127.0.0.1:8000"
    smtp_host: str = ""
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_from: str = ""
    smtp_implicit_tls: bool = False
    support_email: str = ""
    metrics_enabled: bool = False

    @property
    def mail_enabled(self):
        return bool(self.smtp_host and self.smtp_from)

    @property
    def production(self):
        return self.environment.strip().lower() == "production"

    @model_validator(mode="after")
    def validate_deployment(self):
        origin = urlsplit(self.public_origin)
        if (
            origin.scheme not in {"http", "https"}
            or not origin.hostname
            or origin.username
            or origin.password
            or origin.path
            or origin.query
            or origin.fragment
            or origin.port == 0
            or any(c.isspace() for c in self.public_origin)
        ):
            raise ValueError(
                "PUBLIC_ORIGIN must be the site origin, without a trailing slash."
            )
        if self.production:
            from sqlalchemy.engine import make_url

            secret = self.jwt_secret_key
            database = make_url(self.database_url)
            if (
                len(secret) < 48
                or len(set(secret)) < 16
                or secret.upper().startswith(("CHANGE", "REPLACE"))
            ):
                raise ValueError("Production requires a strong random JWT_SECRET_KEY.")
            if not database.password or len(database.password) < 20:
                raise ValueError("Production requires a strong database password.")
            if (
                not self.auth_cookie_secure
                or origin.scheme != "https"
                or self.demo_mode
            ):
                raise ValueError(
                    "Production requires HTTPS, secure cookies and demo mode disabled."
                )
            if self.auth_cookie_samesite.lower() not in {"strict", "lax"}:
                raise ValueError("Production requires SameSite lax or strict.")
        return self

    # Local-first AI configuration. Cloud-compatible providers are opt-in.
    ai_provider: str = "ollama"
    ai_base_url: str = "http://127.0.0.1:11434"
    ai_model: str = "qwen2.5:3b"
    ai_api_key: str = ""
    ai_timeout_seconds: int = Field(default=180, ge=1, le=600)
    ai_enabled: bool = True
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", hide_input_in_errors=True
    )


settings = Settings()
