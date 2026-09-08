"""Per-person work summarization via the Anthropic Python SDK."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence

logger = logging.getLogger(__name__)

SYSTEM_PROMPT_KOREAN = (
    "당신은 팀의 데일리 스크럼 진행자입니다. "
    "주어진 Slack 메시지만을 근거로 해당 팀원이 오늘 무엇을 했는지 "
    "간결한 한국어 불릿(-)으로 요약하세요. "
    "잡담, 인사, 이모지 반응 등 업무와 무관한 내용은 무시하세요. "
    "메시지를 지어내지 말고 근거가 있는 내용만 작성하세요. "
    "업무와 관련된 실질적인 내용이 없으면 정확히 "
    "'특별한 업무 논의 없음' 이라고만 답하세요. "
    "출력은 반드시 한국어여야 합니다."
)

NO_WORK_MESSAGE = "특별한 업무 논의 없음"


def _format_ts(ts: Any) -> str:
    """Format a Slack ts (epoch string/float) as HH:MM, best-effort."""
    try:
        dt = datetime.fromtimestamp(float(ts), tz=timezone.utc)
        return dt.strftime("%H:%M")
    except (TypeError, ValueError):
        return "--:--"


def build_user_content(name: str, messages: Sequence[Dict[str, Any]]) -> str:
    """Format a person's messages into a plain-text block for the prompt.

    Each line looks like ``[#channel 14:03] 메시지 내용``. Pure function
    for unit testing.
    """
    lines = [f"팀원: {name}", "", "메시지 목록:"]
    for msg in messages:
        channel = msg.get("channel_name") or msg.get("channel") or "unknown"
        text = (msg.get("text") or "").replace("\n", " ").strip()
        when = _format_ts(msg.get("ts"))
        lines.append(f"[#{channel} {when}] {text}")
    return "\n".join(lines)


def summarize_person(
    client: Any,
    model: str,
    name: str,
    messages: Sequence[Dict[str, Any]],
) -> str:
    """Summarize one person's work using Claude.

    ``client`` is an ``anthropic.Anthropic`` instance. Returns markdown
    (Slack mrkdwn) text. On error, returns a safe fallback note.
    """
    if not messages:
        return NO_WORK_MESSAGE

    user_content = build_user_content(name, messages)
    try:
        resp = client.messages.create(
            model=model,
            max_tokens=1024,
            output_config={"effort": "low"},
            system=SYSTEM_PROMPT_KOREAN,
            messages=[{"role": "user", "content": user_content}],
        )
        text = "".join(
            b.text for b in resp.content if getattr(b, "type", None) == "text"
        ).strip()
        return text or NO_WORK_MESSAGE
    except Exception as exc:  # noqa: BLE001 - one bad summary must not abort
        logger.warning("Failed to summarize for %s: %s", name, exc)
        return NO_WORK_MESSAGE


def make_client(api_key: Optional[str] = None) -> Any:
    """Build an Anthropic client. Reads ANTHROPIC_API_KEY if key omitted."""
    import anthropic

    if api_key:
        return anthropic.Anthropic(api_key=api_key)
    return anthropic.Anthropic()


__all__ = [
    "SYSTEM_PROMPT_KOREAN",
    "NO_WORK_MESSAGE",
    "build_user_content",
    "summarize_person",
    "make_client",
]
