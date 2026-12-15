from pathlib import Path

from pydantic import Field, SecretStr, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "Smart Medical Prescription Verification & Pharmacy Locator API"
    API_V1_STR: str = "/api/v1"

    # Oracle Database Settings
    ORACLE_USER: str = Field(default="system", description="Oracle DB Username")
    ORACLE_PASSWORD: str = Field(default="oracle", description="Oracle DB Password")
    ORACLE_HOST: str = Field(default="localhost", description="Oracle DB Host")
    ORACLE_PORT: int = Field(default=1521, description="Oracle DB Port")
    ORACLE_SERVICE: str = Field(default="xe", description="Oracle Service Name (e.g. xe, orcl, orclpdb1)")

    DB_ECHO: bool = False
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: SecretStr | None = None
    SMTP_FROM_EMAIL: str | None = None
    SMTP_USE_SSL: bool = False
    SMTP_USE_STARTTLS: bool = True
    TWILIO_ACCOUNT_SID: str | None = None
    TWILIO_AUTH_TOKEN: SecretStr | None = None
    TWILIO_FROM_NUMBER: str | None = None
    REGISTRATION_OTP_TTL_MINUTES: int = 10
    REGISTRATION_OTP_RESEND_SECONDS: int = 60

    # Security & JWT
    JWT_SECRET_KEY: str = Field(
        default="CHANGE_THIS_IN_PRODUCTION_SUPER_SECRET_KEY_1234567890",
        description="Secret key for JWT signature encoding/decoding",
    )
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    @computed_field
    @property
    def DATABASE_URL(self) -> str:
        database_path = Path(__file__).resolve().parents[2] / "medbliz.db"
        return f"sqlite:///{database_path.as_posix()}"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
