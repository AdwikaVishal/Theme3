"""
NEXUS — Application Settings
Centralized configuration via Pydantic v2 BaseSettings.
All values sourced from environment variables with sane defaults.
"""
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DB_", extra="ignore")

    host: str = Field(default="localhost")
    port: int = Field(default=5432)
    name: str = Field(default="nexus")
    user: str = Field(default="nexus")
    password: SecretStr = Field(default=SecretStr("nexus"))
    pool_size: int = Field(default=20)
    max_overflow: int = Field(default=40)
    pool_timeout: int = Field(default=30)
    echo: bool = Field(default=False)

    @property
    def async_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.user}:{self.password.get_secret_value()}"
            f"@{self.host}:{self.port}/{self.name}"
        )

    @property
    def sync_url(self) -> str:
        return (
            f"postgresql+psycopg2://{self.user}:{self.password.get_secret_value()}"
            f"@{self.host}:{self.port}/{self.name}"
        )


class RedisSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="REDIS_", extra="ignore")

    host: str = Field(default="localhost")
    port: int = Field(default=6379)
    db: int = Field(default=0)
    password: SecretStr | None = Field(default=None)
    max_connections: int = Field(default=50)
    stream_max_len: int = Field(default=10_000)

    @property
    def url(self) -> str:
        if self.password:
            return f"redis://:{self.password.get_secret_value()}@{self.host}:{self.port}/{self.db}"
        return f"redis://{self.host}:{self.port}/{self.db}"


class QdrantSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="QDRANT_", extra="ignore")

    host: str = Field(default="localhost")
    port: int = Field(default=6333)
    api_key: SecretStr | None = Field(default=None)
    collection_incidents: str = Field(default="incidents")
    collection_runbooks: str = Field(default="runbooks")
    vector_size: int = Field(default=1536)


class AnthropicSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ANTHROPIC_", extra="ignore")

    api_key: SecretStr = Field(default=SecretStr(""))
    model: str = Field(default="claude-3-5-sonnet-20241022")
    max_tokens: int = Field(default=8192)
    temperature: float = Field(default=0.1)


class SlackSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SLACK_", extra="ignore")

    bot_token: SecretStr = Field(default=SecretStr(""))
    signing_secret: SecretStr = Field(default=SecretStr(""))
    default_channel: str = Field(default="#incidents")
    ops_channel: str = Field(default="#ops-alerts")


class GitHubSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="GITHUB_", extra="ignore")

    token: SecretStr = Field(default=SecretStr(""))
    webhook_secret: SecretStr = Field(default=SecretStr(""))
    app_id: str = Field(default="")
    private_key_path: str = Field(default="")


class DatadogSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DATADOG_", extra="ignore")

    api_key: SecretStr = Field(default=SecretStr(""))
    app_key: SecretStr = Field(default=SecretStr(""))
    site: str = Field(default="datadoghq.com")


class PagerDutySettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PAGERDUTY_", extra="ignore")

    api_key: SecretStr = Field(default=SecretStr(""))
    webhook_secret: SecretStr = Field(default=SecretStr(""))
    service_id: str = Field(default="")


class SentrySettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SENTRY_", extra="ignore")

    auth_token: SecretStr = Field(default=SecretStr(""))
    org: str = Field(default="")
    dsn: str = Field(default="")


class JiraSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="JIRA_", extra="ignore")

    server: str = Field(default="https://yourorg.atlassian.net")
    email: str = Field(default="")
    api_token: SecretStr = Field(default=SecretStr(""))
    project_key: str = Field(default="OPS")


class KubernetesSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="K8S_", extra="ignore")

    kubeconfig_path: str = Field(default="~/.kube/config")
    in_cluster: bool = Field(default=False)
    namespace: str = Field(default="default")


class TavilySettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TAVILY_", extra="ignore")

    api_key: SecretStr = Field(default=SecretStr(""))


class OTelSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="OTEL_", extra="ignore")

    exporter_otlp_endpoint: str = Field(default="http://localhost:4317")
    service_name: str = Field(default="nexus")
    service_version: str = Field(default="1.0.0")
    enabled: bool = Field(default=True)


class CelerySettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CELERY_", extra="ignore")

    task_serializer: str = Field(default="json")
    result_serializer: str = Field(default="json")
    accept_content: list[str] = Field(default=["json"])
    task_acks_late: bool = Field(default=True)
    worker_prefetch_multiplier: int = Field(default=1)
    task_soft_time_limit: int = Field(default=300)
    task_time_limit: int = Field(default=600)
    max_retries: int = Field(default=5)
    retry_backoff: bool = Field(default=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # App
    app_name: str = Field(default="NEXUS")
    app_version: str = Field(default="1.0.0")
    environment: Literal["development", "staging", "production"] = Field(default="development")
    debug: bool = Field(default=False)
    secret_key: SecretStr = Field(default=SecretStr("change-me-in-production"))
    allowed_origins: list[str] = Field(default=["http://localhost:5173", "http://localhost:3000"])

    # API
    api_prefix: str = Field(default="/api/v1")
    docs_enabled: bool = Field(default=True)

    # Worker
    worker_concurrency: int = Field(default=8)
    heartbeat_interval: int = Field(default=30)
    workflow_timeout: int = Field(default=3600)
    agent_timeout: int = Field(default=120)

    # Confidence thresholds
    auto_action_confidence: float = Field(default=0.85)
    human_approval_confidence: float = Field(default=0.65)

    # Sub-settings (nested)
    db: DatabaseSettings = Field(default_factory=DatabaseSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    qdrant: QdrantSettings = Field(default_factory=QdrantSettings)
    anthropic: AnthropicSettings = Field(default_factory=AnthropicSettings)
    slack: SlackSettings = Field(default_factory=SlackSettings)
    github: GitHubSettings = Field(default_factory=GitHubSettings)
    datadog: DatadogSettings = Field(default_factory=DatadogSettings)
    pagerduty: PagerDutySettings = Field(default_factory=PagerDutySettings)
    sentry: SentrySettings = Field(default_factory=SentrySettings)
    jira: JiraSettings = Field(default_factory=JiraSettings)
    k8s: KubernetesSettings = Field(default_factory=KubernetesSettings)
    tavily: TavilySettings = Field(default_factory=TavilySettings)
    otel: OTelSettings = Field(default_factory=OTelSettings)
    celery: CelerySettings = Field(default_factory=CelerySettings)

    @field_validator("environment", mode="before")
    @classmethod
    def normalize_env(cls, v: str) -> str:
        return v.lower()

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
