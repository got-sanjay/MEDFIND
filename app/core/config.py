from pathlib import Path

from pydantic import Field, computed_field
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
