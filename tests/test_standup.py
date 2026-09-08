"""Unit tests for the standup bot's pure logic (no network required)."""

from __future__ import annotations

import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

# Allow running directly: `python tests/test_standup.py`
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.standup.config import _parse_bool, load_config  # noqa: E402
from app.standup.daily_report import (  # noqa: E402
    build_title,
    compute_window,
    group_messages_by_user,
    order_people,
)
from app.standup.summarizer import build_user_content  # noqa: E402

KST = ZoneInfo("Asia/Seoul")


def test_compute_window_today():
    now = datetime(2026, 9, 8, 11, 10, tzinfo=KST)
    oldest, latest, report_date = compute_window("today", "Asia/Seoul", now=now)

    start = datetime.fromtimestamp(oldest, tz=KST)
    assert start == datetime(2026, 9, 8, 0, 0, tzinfo=KST)
    assert latest == now.timestamp()
    assert report_date == now.date()
    assert (report_date.month, report_date.day) == (9, 8)


def test_compute_window_yesterday():
    now = datetime(2026, 9, 8, 11, 10, tzinfo=KST)
    oldest, latest, report_date = compute_window(
        "yesterday", "Asia/Seoul", now=now
    )

    start = datetime.fromtimestamp(oldest, tz=KST)
    end = datetime.fromtimestamp(latest, tz=KST)
    assert start == datetime(2026, 9, 7, 0, 0, tzinfo=KST)
    assert start.date() == report_date == datetime(2026, 9, 7).date()
    assert end.date() == report_date  # full previous day
    assert end.hour == 23 and end.minute == 59


def test_compute_window_last24h():
    now = datetime(2026, 9, 8, 11, 10, tzinfo=KST)
    oldest, latest, report_date = compute_window(
        "last24h", "Asia/Seoul", now=now
    )
    assert latest - oldest == 24 * 3600
    assert report_date == now.date()


def test_group_messages_by_user_filters_noise_and_bots():
    messages = [
        {"user": "U1", "text": "작업 A 진행", "ts": "1", "channel_name": "dev"},
        {"user": "U1", "text": "작업 A 완료", "ts": "2", "channel_name": "dev"},
        {"user": "U2", "text": "리뷰함", "ts": "3", "channel_name": "dev"},
        # bot message excluded when include_bots=False
        {"user": "U3", "bot_id": "B1", "text": "deploy done", "ts": "4"},
        # channel_join subtype excluded
        {"user": "U4", "subtype": "channel_join", "text": "joined", "ts": "5"},
        # message with no user excluded
        {"text": "no user", "ts": "6"},
    ]
    grouped = group_messages_by_user(messages, include_bots=False)
    assert set(grouped.keys()) == {"U1", "U2"}
    assert len(grouped["U1"]) == 2
    assert len(grouped["U2"]) == 1

    grouped_with_bots = group_messages_by_user(messages, include_bots=True)
    assert "U3" in grouped_with_bots
    # noise subtype still excluded even with bots included
    assert "U4" not in grouped_with_bots


def test_order_people_by_count_then_name():
    grouped = {
        "U1": [{"ts": "1"}],
        "U2": [{"ts": "1"}, {"ts": "2"}],
        "U3": [{"ts": "1"}],
    }
    names = {"U1": "Zed", "U2": "Ann", "U3": "Amy"}
    ordered = order_people(grouped, names)
    # U2 has most messages; then Amy < Zed alphabetically.
    assert [name for _, name, _ in ordered] == ["Ann", "Amy", "Zed"]


def test_build_user_content_includes_channel_and_text():
    messages = [
        {"channel_name": "dev", "text": "API 리팩터링", "ts": "1725763800"},
    ]
    content = build_user_content("홍길동", messages)
    assert "홍길동" in content
    assert "#dev" in content
    assert "API 리팩터링" in content


def test_build_title():
    from datetime import date

    assert build_title(date(2026, 9, 8)) == "9월 8일 업무일지"
    assert build_title(date(2026, 12, 25)) == "12월 25일 업무일지"


def test_parse_bool():
    assert _parse_bool("TRUE", False) is True
    assert _parse_bool("false", True) is False
    assert _parse_bool("YeS", False) is True
    assert _parse_bool(None, True) is True
    assert _parse_bool("", False) is False


def test_load_config_defaults():
    # Clear relevant env vars for a clean default read.
    for var in (
        "SLACK_BOT_TOKEN",
        "ANTHROPIC_API_KEY",
        "TARGET_CHANNEL",
        "ANTHROPIC_MODEL",
        "TIMEZONE",
        "REPORT_PERIOD",
        "SLACK_AUTO_JOIN",
        "INCLUDE_BOT_MESSAGES",
        "MAX_MESSAGES_PER_CHANNEL",
    ):
        os.environ.pop(var, None)
    cfg = load_config()
    assert cfg.target_channel == "C0C0551DQP5"
    assert cfg.anthropic_model == "claude-opus-5"
    assert cfg.timezone == "Asia/Seoul"
    assert cfg.report_period == "today"
    assert cfg.slack_auto_join is True
    assert cfg.include_bot_messages is False
    assert cfg.max_messages_per_channel == 1000


def _run_all():
    """Plain runner so the file works without pytest installed."""
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for test in tests:
        try:
            test()
            print(f"PASS {test.__name__}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"FAIL {test.__name__}: {exc}")
    if failed:
        print(f"\n{failed} test(s) failed")
        return 1
    print(f"\nAll {len(tests)} tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(_run_all())
