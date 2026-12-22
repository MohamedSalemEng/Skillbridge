"""Application settings, read from environment variables (or a .env file)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/skillbridge"
    # No default on purpose: the server refuses to start without a secret.
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    cors_origins: str = "http://localhost:5173"
    seed_password: str = "Demo12345!"
    # Optional separate entry point for administrators, e.g. "admin.localhost" or "admin.example.com".
    # When set, administrators can only sign in on that host and everyone else only on other hosts.
    admin_host: str = ""
    # Address of the web client, used for links in calendar files.
    app_url: str = "http://localhost:5173"
    # Address the calendar feed link uses. Google Calendar fetches the feed from its own servers, so this must
    # be reachable from the internet (a deployment or a tunnel). Empty means APP_URL.
    public_url: str = ""
    # Email (FR-05, FR-06). With no SMTP host, emails go to the development mailbox instead.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "SkillBridge <no-reply@skillbridge.local>"
    smtp_starttls: bool = True
    # The development mailbox page (/dev/mailbox) shows sent emails, links included. Turn it off in deployment.
    dev_mailbox: bool = True
    # Where a local mail catcher such as Mailpit shows its inbox (http://localhost:8025); the web client links to it.
    mail_viewer_url: str = ""
    verify_link_hours: int = 24
    reset_link_minutes: int = 60

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
