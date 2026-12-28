from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: Literal["local", "demo", "prod"] = "local"
    database_url: str
    cors_origins: list[str] = []
    auth_mode: Literal["cognito", "dev"] = "cognito"
    cognito_issuer: str = ""
    cognito_client_id: str = ""
    bills_bucket: str
    s3_endpoint_url: str | None = None
    aws_region: str = "eu-central-1"
    business_name: str
    business_address: str
    log_level: str = "INFO"
    jwt_secret: str = ""
    jwt_expiry_minutes: int = 480
    # Elasticsearch locally and in CI; Postgres search on AWS (same interface, BE-13).
    search_backend: Literal["elasticsearch", "postgres"] = "postgres"
    elasticsearch_url: str | None = None

    @model_validator(mode="after")
    def _dev_auth_only_locally(self) -> "Settings":
        if self.auth_mode == "dev" and self.environment != "local":
            raise ValueError("AUTH_MODE=dev is only allowed when ENVIRONMENT=local")
        return self

    @model_validator(mode="after")
    def _jwt_secret_is_strong(self) -> "Settings":
        if len(self.jwt_secret) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters")
        return self

    @model_validator(mode="after")
    def _elasticsearch_needs_url(self) -> "Settings":
        if self.search_backend == "elasticsearch" and not self.elasticsearch_url:
            raise ValueError("ELASTICSEARCH_URL is required when SEARCH_BACKEND=elasticsearch")
        return self
