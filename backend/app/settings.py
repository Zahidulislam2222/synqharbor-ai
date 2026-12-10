"""The sole owner of environment-dependent backend configuration."""
import functools
import re
from functools import lru_cache
from pathlib import Path
from typing import Self

from pydantic import BaseModel, ConfigDict, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

GITHUB_API = "https://api.github.com"


def loopback_test_api(url: str) -> bool:
    """Only plain http on 127.0.0.1 with a port and no credentials, path or query."""
    from urllib.parse import urlsplit

    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return False
    return (parts.scheme == "http" and parts.hostname == "127.0.0.1" and port is not None
            and not parts.username and not parts.password and parts.path in {"", "/"}
            and not parts.query and not parts.fragment and "@" not in parts.netloc)


NOT_ZONES = frozenset({"Factory", "localtime", "posixrules"})  # tz database files, not places


@functools.cache
def known_zones() -> frozenset[str]:
    from zoneinfo import available_timezones

    return frozenset(available_timezones()) - NOT_ZONES


def checked_zone(value: str) -> str:
    """An IANA zone name that names a place and loads here; ValueError otherwise."""
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    if value not in known_zones():
        raise ValueError("unknown time zone")
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("unknown time zone") from exc
    return value


class GitHubTarget(BaseModel):
    """An operator-approved GitHub repository branch that deliveries are proposed against."""
    model_config = ConfigDict(extra="forbid", frozen=True)
    repository: str
    branch: str = "main"

    @model_validator(mode="after")
    def safe_names(self) -> Self:
        if not re.fullmatch(r"[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}", self.repository) or ".." in self.repository:
            raise ValueError("GitHub repository must be owner/name")
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}(?:/[A-Za-z0-9._-]{1,100}){0,3}", self.branch) or ".." in self.branch:
            raise ValueError("GitHub branch name is not allowed")
        return self


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SH_", env_file=".env", extra="ignore")
    database_url: SecretStr
    migration_database_url: SecretStr | None = None
    session_secret: SecretStr
    public_origin: str
    secure_cookies: bool = True
    registration_enabled: bool = True
    cookie_name: str = "__Host-synqharbor"
    session_hours: int = 24
    invite_hours: int = 24
    database_pool_size: int = 5
    database_max_overflow: int = 5
    database_pool_timeout: int = 15
    sqlite_timeout: int = 10
    api_prefix: str = "/api/v1"
    api_title: str = "SynqHarbor API"
    release: str = "0.4.0"
    max_body_bytes: int = 65536
    list_limit: int = 100
    max_tasks: int = 1000
    max_messages: int = 1000
    max_rooms: int = 50
    # Characters of a mentioning message shown in the mention list.
    mention_excerpt_chars: int = 140
    rate_window_seconds: int = 600
    auth_rate_limit: int = 30
    contact_rate_limit: int = 5
    session_rate_limit: int = 900
    write_rate_limit: int = 120
    retention_days: int = 30
    mfa_issuer: str = "SynqHarbor"
    mfa_window_steps: int = 1
    mfa_recovery_codes: int = 10
    mfa_pending_minutes: int = 10
    mfa_max_failures: int = 10
    mfa_required_for_owners: bool = False
    allowed_hosts: list[str] = []
    inference_url: str | None = None
    inference_bridge: Path | None = None
    model_digests: dict[str, str] = {}
    builder_model: str | None = None
    code_builder_model: str | None = None
    reviewer_model: str | None = None
    inference_timeout: int = 180
    inference_max_bytes: int = 131072
    inference_tokens: int = 2048
    inference_context: int = 8192
    inference_threads: int = 2
    inference_temperature: float = 0
    inference_think: bool = False
    run_lease_seconds: int = 900
    worker_poll_seconds: float = 2
    max_run_attempts: int = 2
    max_builder_iterations: int = 2
    max_runs: int = 1000
    max_sources: int = 100
    max_active_runs: int = 10
    source_context_bytes: int = 8000
    data_directory: Path = Path(__file__).resolve().parents[1] / "data"
    # Private uploads (None turns uploads off). Must be a real directory, not a link.
    upload_directory: Path | None = None
    # Append-only erasure log kept outside the database and file backups; replayed after
    # restores with `python -m app.manage reapply-erasures`.
    erasure_log: Path | None = None
    erased_source_label: str = "Erased source"
    # Scheduled drafting runs (app/schedules.py).
    max_schedules: int = 20
    schedule_default_timezone: str = "Asia/Dhaka"
    schedule_catch_up_seconds: int = 3600
    schedule_batch: int = 20
    # Appended to a scheduled task's title (strftime, in the schedule's zone).
    schedule_title_format: str = " · %Y-%m-%d %H:%M"
    upload_max_bytes: int = 10485760
    upload_workspace_bytes: int = 209715200
    # Matches the nightly files backup bound (held in memory while encrypting).
    upload_total_bytes: int = 536870912
    upload_min_free_bytes: int = 21474836480
    upload_concurrency: int = 2
    upload_max_files: int = 200
    upload_image_pixels: int = 50000000
    upload_types: list[str] = ["txt", "md", "csv", "json", "pdf", "png", "jpg", "jpeg"]
    # Deleted content is kept this long so a backup taken during deletion stays complete.
    upload_trash_seconds: int = 172800
    # Whole-body deadline for an upload, so slow senders release their slot.
    upload_read_seconds: float = 60
    frontend_directory: Path | None = None
    runner_binary: Path | None = None
    runner_rootfs: Path | None = None
    runner_directory: Path | None = None
    runner_timeout: int = 15
    runner_cleanup_timeout: int = 10
    runner_memory_bytes: int = 268435456
    runner_output_bytes: int = 8192
    runner_cpu_seconds: int = 3
    runner_process_limit: int = 32
    git_binary: str = "git"
    release_repository: Path | None = None
    repository_targets: dict[str, Path] = {}
    repository_context_bytes: int = 12000
    # GitHub delivery targets (pull requests on approved repositories). Names share one
    # namespace with repository_targets. The token needs only Contents and Pull requests
    # write on those repositories; the webhook secret signs incoming GitHub events.
    github_targets: dict[str, GitHubTarget] = {}
    github_token: SecretStr | None = None
    github_webhook_secret: SecretStr | None = None
    github_api_url: str = GITHUB_API
    github_timeout: float = 20
    # Total budget for one connector operation (snapshot, publish or reconcile).
    github_operation_seconds: float = 60
    github_dedupe_seconds: int = 604800
    github_branch_prefix: str = "synqharbor/"
    git_timeout: int = 120
    # Help assistant (read-only, local model). Off unless explicitly enabled and qualified.
    assistant_enabled: bool = False
    assistant_model: str | None = None
    assistant_knowledge: Path | None = None
    assistant_concurrency: int = 1
    assistant_rate_limit: int = 20
    assistant_sections: int = 4
    assistant_context_chars: int = 6000
    assistant_state_items: int = 10
    assistant_visitor_rate_limit: int = 200
    # Live workspace updates (Server-Sent Events over the transactional outbox).
    stream_poll_seconds: float = 1.0
    stream_heartbeat_seconds: float = 15
    # Short enough that a service stop, which waits for open responses, stays brief.
    stream_max_seconds: float = 60
    stream_retry_seconds: float = 3
    # Rescan window for transactions that committed after a higher outbox id was sent.
    stream_lookback_seconds: float = 30
    # Bounds the per-process polling load (one short query per stream per poll interval).
    stream_max_connections: int = 24
    stream_user_connections: int = 3
    stream_batch: int = 100
    event_retention_seconds: int = 86400
    assistant_tokens: int = 600
    assistant_timeout: int = 90

    def builder_for(self, mode: str) -> str | None:
        return self.code_builder_model if mode == "code" and self.code_builder_model else self.builder_model

    @field_validator("session_secret")
    @classmethod
    def strong_secret(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("Session secret must contain at least 32 characters")
        return value

    @model_validator(mode="after")
    def validate_deployment(self) -> Self:
        from urllib.parse import urlsplit

        origin = urlsplit(self.public_origin)
        if (origin.scheme not in {"http", "https"} or not origin.hostname or origin.path
                or origin.username or origin.password or origin.query or origin.fragment):
            raise ValueError("Public origin must be an HTTP(S) origin without a path")
        if self.secure_cookies and origin.scheme != "https":
            raise ValueError("Secure deployment requires HTTPS")
        if self.cookie_name.startswith("__Host-") and not self.secure_cookies:
            raise ValueError("Host-prefixed cookies require Secure")
        if not self.allowed_hosts:
            self.allowed_hosts = [origin.hostname]
        if self.inference_url:
            import ipaddress

            endpoint = urlsplit(self.inference_url)
            try:
                local = ipaddress.ip_address(endpoint.hostname or "").is_loopback
            except ValueError:
                local = endpoint.hostname == "localhost"
            if (not local or endpoint.scheme != "http" or endpoint.username
                    or endpoint.password or endpoint.query or endpoint.fragment):
                raise ValueError("Only explicit loopback Ollama endpoints are supported")
        if self.run_lease_seconds <= 2 * self.inference_timeout + self.runner_timeout + 3 * self.runner_cleanup_timeout:
            raise ValueError("Run lease must exceed the bounded builder/reviewer execution")
        for name in ["session_hours", "invite_hours", "list_limit", "max_tasks", "max_messages", "max_rooms", "mention_excerpt_chars",
                     "upload_max_bytes", "upload_workspace_bytes", "upload_total_bytes",
                     "upload_concurrency", "upload_max_files", "upload_image_pixels", "upload_trash_seconds",
                     "max_body_bytes", "database_pool_size", "database_pool_timeout", "runner_cleanup_timeout",
                     "rate_window_seconds", "auth_rate_limit", "contact_rate_limit",
                     "session_rate_limit", "write_rate_limit", "retention_days", "sqlite_timeout", "inference_timeout",
                     "inference_max_bytes", "inference_tokens", "inference_context", "inference_threads", "run_lease_seconds",
                     "max_run_attempts", "max_builder_iterations", "max_runs", "max_sources", "max_active_runs", "source_context_bytes", "runner_timeout", "runner_memory_bytes",
                     "runner_output_bytes", "runner_cpu_seconds", "runner_process_limit", "repository_context_bytes", "git_timeout",
                     "mfa_recovery_codes", "mfa_pending_minutes", "mfa_max_failures",
                     "assistant_concurrency", "assistant_rate_limit", "assistant_sections", "assistant_context_chars",
                     "assistant_state_items", "assistant_visitor_rate_limit", "assistant_tokens", "assistant_timeout",
                     "stream_max_connections", "stream_user_connections", "stream_batch", "event_retention_seconds"]:
            if int(getattr(self, name)) <= 0:
                raise ValueError("Limits must be positive")
        for name in ["stream_poll_seconds", "stream_heartbeat_seconds", "stream_max_seconds", "stream_retry_seconds",
                     "stream_lookback_seconds", "upload_read_seconds"]:
            if float(getattr(self, name)) <= 0:
                raise ValueError("Limits must be positive")
        if self.erasure_log is not None and not self.erasure_log.is_absolute():
            raise ValueError("SH_ERASURE_LOG must be an absolute path")
        checked_zone(self.schedule_default_timezone)
        if not 0 < len(self.schedule_title_format) <= 40:
            raise ValueError("SH_SCHEDULE_TITLE_FORMAT must be 1-40 characters")
        import datetime

        try:
            datetime.datetime(2026, 1, 1).strftime(self.schedule_title_format)  # fail at start, not per slot
        except ValueError as exc:
            raise ValueError("SH_SCHEDULE_TITLE_FORMAT is not a valid strftime format") from exc
        if min(self.max_schedules, self.schedule_catch_up_seconds, self.schedule_batch) <= 0:
            raise ValueError("Limits must be positive")
        if not 0 < len(self.erased_source_label) <= 80:
            raise ValueError("Erased source label must be 1-80 characters")
        if set(self.github_targets) & set(self.repository_targets):
            raise ValueError("GitHub and local repository target names must differ")
        if self.github_targets and self.github_token is None:
            raise ValueError("GitHub targets need SH_GITHUB_TOKEN")
        if self.github_api_url != GITHUB_API and not loopback_test_api(self.github_api_url):
            raise ValueError("GitHub API must be api.github.com (or a loopback test server)")
        if (self.github_timeout <= 0 or self.github_operation_seconds < self.github_timeout
                or self.github_dedupe_seconds <= 0
                or not re.fullmatch(r"[a-z0-9-]{1,30}/", self.github_branch_prefix)):
            raise ValueError("Invalid GitHub delivery configuration")
        if self.upload_min_free_bytes < 0:  # zero turns the free-space floor off
            raise ValueError("Limits must not be negative")
        if not 0 <= self.mfa_window_steps <= 2:
            raise ValueError("MFA window must be between 0 and 2 steps")
        # The issuer prefixes the authenticator label "issuer:account"; a colon would split it.
        if not self.mfa_issuer.strip() or ":" in self.mfa_issuer or len(self.mfa_issuer) > 64:
            raise ValueError("MFA issuer must be 1-64 characters without a colon")
        if self.worker_poll_seconds <= 0 or self.database_max_overflow < 0:
            raise ValueError("Invalid worker/pool configuration")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
