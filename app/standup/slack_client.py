"""Slack wrapper around the official slack_sdk WebClient.

Reads messages from public channels and posts a threaded daily report.
Private channels are excluded by construction (we only request
``types="public_channel"``).
"""

from __future__ import annotations

import logging
import time
from typing import Any, Callable, Dict, Iterable, List, Sequence, Tuple

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

logger = logging.getLogger(__name__)

_MAX_RETRIES = 3


def _with_rate_limit_retry(call: Callable[[], Any]) -> Any:
    """Run a Slack API call, retrying a few times on rate limiting."""
    attempt = 0
    while True:
        try:
            return call()
        except SlackApiError as exc:
            error = exc.response.get("error") if exc.response is not None else None
            if error == "ratelimited" and attempt < _MAX_RETRIES:
                retry_after = 1
                headers = getattr(exc.response, "headers", None) or {}
                try:
                    retry_after = int(headers.get("Retry-After", 1))
                except (TypeError, ValueError):
                    retry_after = 1
                logger.warning(
                    "Rate limited by Slack; sleeping %ss (attempt %s)",
                    retry_after,
                    attempt + 1,
                )
                time.sleep(retry_after)
                attempt += 1
                continue
            raise


class SlackService:
    """Thin wrapper providing the reads/writes the standup bot needs."""

    def __init__(self, token: str, auto_join: bool = True) -> None:
        self.client = WebClient(token=token)
        self.auto_join = auto_join
        self._user_cache: Dict[str, str] = {}

    # ---- reads ---------------------------------------------------------

    def list_public_channels(self) -> List[Dict[str, Any]]:
        """List all non-archived public channels (cursor-paginated)."""
        channels: List[Dict[str, Any]] = []
        cursor: str | None = None
        while True:
            kwargs: Dict[str, Any] = {
                "types": "public_channel",
                "exclude_archived": True,
                "limit": 200,
            }
            if cursor:
                kwargs["cursor"] = cursor
            resp = _with_rate_limit_retry(
                lambda: self.client.conversations_list(**kwargs)
            )
            channels.extend(resp.get("channels", []))
            cursor = (resp.get("response_metadata") or {}).get("next_cursor")
            if not cursor:
                break
        return channels

    def ensure_member(self, channel: Dict[str, Any]) -> None:
        """Join a public channel if auto-join is on and we're not a member."""
        if not self.auto_join:
            return
        if channel.get("is_member"):
            return
        channel_id = channel.get("id")
        try:
            _with_rate_limit_retry(
                lambda: self.client.conversations_join(channel=channel_id)
            )
            logger.info("Joined channel %s", channel.get("name", channel_id))
        except SlackApiError as exc:
            error = exc.response.get("error") if exc.response is not None else exc
            logger.warning(
                "Could not join channel %s: %s",
                channel.get("name", channel_id),
                error,
            )

    def fetch_channel_messages(
        self,
        channel_id: str,
        oldest_ts: float,
        latest_ts: float,
        max_messages: int = 1000,
    ) -> List[Dict[str, Any]]:
        """Fetch messages (incl. thread replies) in a time window.

        Errors for a single channel are logged and result in an empty list
        rather than aborting the whole run.
        """
        collected: Dict[str, Dict[str, Any]] = {}
        try:
            cursor: str | None = None
            while len(collected) < max_messages:
                kwargs: Dict[str, Any] = {
                    "channel": channel_id,
                    "oldest": str(oldest_ts),
                    "latest": str(latest_ts),
                    "inclusive": True,
                    "limit": 200,
                }
                if cursor:
                    kwargs["cursor"] = cursor
                resp = _with_rate_limit_retry(
                    lambda: self.client.conversations_history(**kwargs)
                )
                for msg in resp.get("messages", []):
                    self._add_message(collected, msg)
                    # Fetch thread replies for parent messages that have them.
                    reply_count = msg.get("reply_count", 0)
                    thread_ts = msg.get("thread_ts")
                    is_parent = thread_ts == msg.get("ts")
                    if reply_count and (thread_ts is None or is_parent):
                        self._fetch_replies(
                            channel_id, msg["ts"], oldest_ts, latest_ts, collected
                        )
                cursor = (resp.get("response_metadata") or {}).get("next_cursor")
                if not cursor:
                    break
        except SlackApiError as exc:
            error = exc.response.get("error") if exc.response is not None else exc
            logger.warning("Skipping channel %s: %s", channel_id, error)
            return list(collected.values())
        return list(collected.values())

    def _fetch_replies(
        self,
        channel_id: str,
        parent_ts: str,
        oldest_ts: float,
        latest_ts: float,
        collected: Dict[str, Dict[str, Any]],
    ) -> None:
        try:
            cursor: str | None = None
            while True:
                kwargs: Dict[str, Any] = {
                    "channel": channel_id,
                    "ts": parent_ts,
                    "limit": 200,
                }
                if cursor:
                    kwargs["cursor"] = cursor
                resp = _with_rate_limit_retry(
                    lambda: self.client.conversations_replies(**kwargs)
                )
                for msg in resp.get("messages", []):
                    ts = float(msg.get("ts", 0))
                    if oldest_ts <= ts <= latest_ts:
                        self._add_message(collected, msg)
                cursor = (resp.get("response_metadata") or {}).get("next_cursor")
                if not cursor:
                    break
        except SlackApiError as exc:
            error = exc.response.get("error") if exc.response is not None else exc
            logger.warning(
                "Could not fetch replies for %s/%s: %s",
                channel_id,
                parent_ts,
                error,
            )

    @staticmethod
    def _add_message(
        collected: Dict[str, Dict[str, Any]], msg: Dict[str, Any]
    ) -> None:
        ts = msg.get("ts")
        if ts is not None:
            collected[ts] = msg

    def resolve_user_names(self, user_ids: Iterable[str]) -> Dict[str, str]:
        """Resolve user ids to display names, caching results."""
        result: Dict[str, str] = {}
        for uid in user_ids:
            if not uid:
                continue
            if uid in self._user_cache:
                result[uid] = self._user_cache[uid]
                continue
            name = uid
            try:
                resp = _with_rate_limit_retry(
                    lambda: self.client.users_info(user=uid)
                )
                user = resp.get("user", {}) or {}
                profile = user.get("profile", {}) or {}
                name = (
                    profile.get("display_name")
                    or user.get("real_name")
                    or user.get("name")
                    or uid
                )
            except SlackApiError as exc:
                error = (
                    exc.response.get("error") if exc.response is not None else exc
                )
                logger.warning("Could not resolve user %s: %s", uid, error)
            self._user_cache[uid] = name
            result[uid] = name
        return result

    # ---- writes --------------------------------------------------------

    def post_report(
        self,
        target_channel: str,
        title: str,
        per_person: Sequence[Tuple[str, str]],
    ) -> str:
        """Post the parent message then one threaded reply per person.

        Returns the parent message ts.
        """
        parent = _with_rate_limit_retry(
            lambda: self.client.chat_postMessage(channel=target_channel, text=title)
        )
        parent_ts = parent["ts"]
        for name, summary in per_person:
            text = f"*{name}*\n{summary}"
            try:
                _with_rate_limit_retry(
                    lambda: self.client.chat_postMessage(
                        channel=target_channel,
                        thread_ts=parent_ts,
                        text=text,
                    )
                )
            except SlackApiError as exc:
                error = (
                    exc.response.get("error") if exc.response is not None else exc
                )
                logger.warning("Could not post reply for %s: %s", name, error)
        return parent_ts
