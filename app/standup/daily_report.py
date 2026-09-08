"""Orchestration for the daily Slack work-log (업무일지) bot.

Run as a module:

    python -m app.standup.daily_report [--dry-run]
"""

from __future__ import annotations

import argparse
import logging
from datetime import date, datetime, time as dtime, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo

from app.standup.config import Config, load_config

logger = logging.getLogger(__name__)

# Message subtypes that are noise and must never count as work.
NOISE_SUBTYPES = {
    "channel_join",
    "channel_leave",
    "channel_topic",
    "channel_purpose",
    "channel_name",
    "channel_archive",
    "channel_unarchive",
    "bot_add",
    "bot_remove",
    "pinned_item",
}

NO_MESSAGES_TEXT = "오늘 기록된 업무 대화가 없습니다."


# ---- pure helpers ------------------------------------------------------


def compute_window(
    period: str,
    tz: str,
    now: Optional[datetime] = None,
) -> Tuple[float, float, date]:
    """Compute (oldest_epoch, latest_epoch, report_date) for a period.

    ``now`` is injectable for tests. Returns UNIX epoch floats and the
    calendar date the report title should reflect.
    """
    zone = ZoneInfo(tz)
    if now is None:
        now = datetime.now(zone)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=zone)
    else:
        now = now.astimezone(zone)

    today = now.date()

    if period == "yesterday":
        report_date = today - timedelta(days=1)
        start = datetime.combine(report_date, dtime.min, tzinfo=zone)
        end = datetime.combine(report_date, dtime.max, tzinfo=zone)
    elif period == "last24h":
        report_date = today
        end = now
        start = now - timedelta(hours=24)
    else:  # "today" (default)
        report_date = today
        start = datetime.combine(today, dtime.min, tzinfo=zone)
        end = now

    return start.timestamp(), end.timestamp(), report_date


def group_messages_by_user(
    messages_with_channel: Sequence[Dict[str, Any]],
    include_bots: bool,
) -> Dict[str, List[Dict[str, Any]]]:
    """Group messages by user id, filtering noise and (optionally) bots.

    Skips messages with no ``user``, noise subtypes, and — unless
    ``include_bots`` — bot/app messages. Pure function for testing.
    """
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for msg in messages_with_channel:
        subtype = msg.get("subtype")
        if subtype in NOISE_SUBTYPES:
            continue
        is_bot = bool(msg.get("bot_id")) or subtype == "bot_message"
        if is_bot and not include_bots:
            continue
        user = msg.get("user")
        if not user:
            continue
        grouped.setdefault(user, []).append(msg)
    return grouped


def build_title(report_date: date) -> str:
    """Build the Korean report title, e.g. '9월 8일 업무일지'."""
    return f"{report_date.month}월 {report_date.day}일 업무일지"


def order_people(
    grouped: Dict[str, List[Dict[str, Any]]],
    names: Dict[str, str],
) -> List[Tuple[str, str, List[Dict[str, Any]]]]:
    """Order people by message count desc, tiebreak by name asc.

    Returns a list of (user_id, display_name, messages).
    """
    items = [
        (uid, names.get(uid, uid), msgs) for uid, msgs in grouped.items()
    ]
    items.sort(key=lambda t: (-len(t[2]), t[1]))
    return items


# ---- orchestration -----------------------------------------------------


def run(config: Config, dry_run: bool = False) -> None:
    """Fetch, summarize, and post (or print) the daily work-log."""
    from app.standup.slack_client import SlackService
    from app.standup.summarizer import make_client, summarize_person

    if dry_run:
        # Slack is still needed to read; require its token.
        if not config.slack_bot_token:
            raise RuntimeError(
                "Missing required environment variable: SLACK_BOT_TOKEN"
            )
    else:
        config.validate_runtime()

    oldest_ts, latest_ts, report_date = compute_window(
        config.report_period, config.timezone
    )
    title = build_title(report_date)
    logger.info(
        "Report window %s -> %s (%s)", oldest_ts, latest_ts, config.report_period
    )

    slack = SlackService(
        token=config.slack_bot_token, auto_join=config.slack_auto_join
    )

    # 1. Gather messages across all public channels.
    all_messages: List[Dict[str, Any]] = []
    channels = slack.list_public_channels()
    logger.info("Found %s public channels", len(channels))
    for channel in channels:
        slack.ensure_member(channel)
        channel_name = channel.get("name", channel.get("id"))
        msgs = slack.fetch_channel_messages(
            channel["id"],
            oldest_ts,
            latest_ts,
            max_messages=config.max_messages_per_channel,
        )
        for msg in msgs:
            msg["channel_name"] = channel_name
        all_messages.extend(msgs)
        logger.info("Channel #%s: %s messages", channel_name, len(msgs))

    # 2. Group by user.
    grouped = group_messages_by_user(all_messages, config.include_bot_messages)
    logger.info("Collected messages from %s people", len(grouped))

    # 3. Resolve names and order.
    names = slack.resolve_user_names(grouped.keys())
    ordered = order_people(grouped, names)

    # 4. Handle the empty case.
    if not ordered:
        if dry_run:
            print(title)
            print(NO_MESSAGES_TEXT)
            return
        slack.post_report(config.target_channel, title, [(NO_MESSAGES_TEXT, "")])
        logger.info("Posted empty report to %s", config.target_channel)
        return

    # 5. Summarize each person.
    anthropic_client = None if dry_run else make_client(config.anthropic_api_key)
    per_person: List[Tuple[str, str]] = []
    for uid, name, msgs in ordered:
        if dry_run:
            from app.standup.summarizer import build_user_content

            summary = "(dry-run) " + build_user_content(name, msgs)
        else:
            summary = summarize_person(
                anthropic_client, config.anthropic_model, name, msgs
            )
        per_person.append((name, summary))
        logger.info("Summarized %s (%s messages)", name, len(msgs))

    # 6. Emit.
    if dry_run:
        print(title)
        print("=" * len(title))
        for name, summary in per_person:
            print(f"\n*{name}*\n{summary}")
        return

    parent_ts = slack.post_report(config.target_channel, title, per_person)
    logger.info(
        "Posted report to %s (parent ts=%s, %s people)",
        config.target_channel,
        parent_ts,
        len(per_person),
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Post a daily Slack work-log (업무일지)."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the report to stdout instead of posting to Slack.",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    config = load_config()
    run(config, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
