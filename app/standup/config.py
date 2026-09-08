"""Environment-driven configuration for the standup bot."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

# .env loading is optional; only used if python-dotenv is installed.
try:  # pragma: no cover - trivial import guard
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass


DEFAULT_TARGET_CHANNEL = "C0C0551DQP5"
DEFAULT_MODEL = "claude-opus-5"
DEFAULT_TIMEZONE = "Asia/Seoul"
DEFAULT_PERIOD = "today"
VALID_PERIODS = ("today", "yesterday", "last24h")


def _parse_bool(value: str | None, default: bool) -> bool:
    """Parse a boolean from an env string, case-insensitively."""
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "y", "on")


def _parse_int(value: str | None, default: int) -> int:
    if value is None or value.strip() == "":
        return default
    try:
        return int(value)
    except ValueError:
        return default


@dataclass
class Config:
    """Runtime configuration for the standup bot."""

    slack_bot_token: str | None = None
    anthropic_api_key: str | None = None
    target_channel: str = DEFAULT_TARGET_CHANNEL
    anthropic_model: str = DEFAULT_MODEL
    timezone: str = DEFAULT_TIMEZONE
    report_period: str = DEFAULT_PERIOD
    slack_auto_join: bool = True
    include_bot_messages: bool = False
    max_messages_per_channel: int = 1000

    def validate_runtime(self) -> None:
        """Validate that secrets required for a real (non-dry) run exist.

        Raises:
            RuntimeError: if a required secret is missing.
        """
        missing = []
        if not self.slack_bot_token:
            missing.append("SLACK_BOT_TOKEN")
        if not self.anthropic_api_key:
            missing.append("ANTHROPIC_API_KEY")
        if missing:
            raise RuntimeError(
                "Missing required environment variables: " + ", ".join(missing)
            )
        if self.report_period not in VALID_PERIODS:
            raise RuntimeError(
                f"Invalid REPORT_PERIOD={self.report_period!r}; "
                f"expected one of {VALID_PERIODS}"
            )


def load_config() -> Config:
    """Build a Config from the process environment."""
    period = os.environ.get("REPORT_PERIOD", DEFAULT_PERIOD).strip().lower()
    if period not in VALID_PERIODS:
        # Keep the raw value so validate_runtime can report it clearly.
        period = os.environ.get("REPORT_PERIOD", DEFAULT_PERIOD)

    return Config(
        slack_bot_token=os.environ.get("SLACK_BOT_TOKEN"),
        anthropic_api_key=os.environ.get("ANTHROPIC_API_KEY"),
        target_channel=os.environ.get("TARGET_CHANNEL", DEFAULT_TARGET_CHANNEL),
        anthropic_model=os.environ.get("ANTHROPIC_MODEL", DEFAULT_MODEL),
        timezone=os.environ.get("TIMEZONE", DEFAULT_TIMEZONE),
        report_period=period,
        slack_auto_join=_parse_bool(os.environ.get("SLACK_AUTO_JOIN"), True),
        include_bot_messages=_parse_bool(
            os.environ.get("INCLUDE_BOT_MESSAGES"), False
        ),
        max_messages_per_channel=_parse_int(
            os.environ.get("MAX_MESSAGES_PER_CHANNEL"), 1000
        ),
    )
