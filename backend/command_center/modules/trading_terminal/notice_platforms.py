"""Social platform adapters and the Notice data object.

Discord is the live adapter: the bot posts a notice, then polls the channel for
an owner reply of APPROVE <code> or REJECT <code>. Console is the dry-run
adapter. Add Instagram/Mastodon adapters here by implementing the same two
methods; the service does not care which platform is used.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol
from urllib import error as urlerror
from urllib import request as urlrequest

from .notice_core import APPROVAL_RE, NoticeConfig, NoticeError


@dataclass
class Notice:
    id: str
    key: str
    decision: dict[str, Any]
    message: str
    status: str = "pending"
    platform_message_id: str = ""
    created_at: str = ""
    responded_at: str = ""
    responded_by: str = ""


class PlatformAdapter(Protocol):
    def post(self, notice: Notice) -> dict[str, Any]:
        ...

    def collect(self) -> list[dict[str, Any]]:
        ...


class ConsoleAdapter:
    def post(self, notice: Notice) -> dict[str, Any]:
        print(notice.message)
        return {"id": f"console-{notice.id}", "platform": "console"}

    def collect(self) -> list[dict[str, Any]]:
        return []


class DiscordAdapter:
    def __init__(
        self,
        token: str,
        channel_id: str,
        owner_ids: tuple[str, ...] = (),
        timeout: int = 10,
    ) -> None:
        if not token or not channel_id:
            raise NoticeError("Discord bot token and channel ID are required.")
        self.token = token
        self.channel_id = channel_id
        self.owner_ids = set(owner_ids)
        self.timeout = timeout
        self._bot_id: str | None = None

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
        data = json.dumps(payload).encode() if payload is not None else None
        request = urlrequest.Request(
            f"https://discord.com/api/v10{path}",
            data=data,
            method=method,
            headers={
                "Authorization": f"Bot {self.token}",
                "Content-Type": "application/json",
                "User-Agent": "dev-command-center-notice/1",
            },
        )
        try:
            with urlrequest.urlopen(request, timeout=self.timeout) as response:
                body = response.read(200_000)
                return response.status, json.loads(body or "{}")
        except urlerror.HTTPError as exc:
            body = exc.read(200_000)
            try:
                parsed = json.loads(body or "{}")
            except json.JSONDecodeError:
                parsed = {"message": body.decode("utf-8", "replace")[:300]}
            return exc.code, parsed
        except (urlerror.URLError, TimeoutError, OSError) as exc:
            raise NoticeError(f"Discord request failed: {exc}") from exc

    def _bot_id(self) -> str:
        if self._bot_id is None:
            status, data = self._request("GET", "/users/@me")
            if status != 200:
                raise NoticeError(f"Discord auth failed ({status}).")
            self._bot_id = str(data.get("id", ""))
        return self._bot_id or ""

    def post(self, notice: Notice) -> dict[str, Any]:
        status, data = self._request(
            "POST",
            f"/channels/{self.channel_id}/messages",
            {"content": notice.message, "allowed_mentions": {"parse": []}},
        )
        if status not in {200, 201}:
            raise NoticeError(f"Discord post failed ({status}): {data.get('message', 'unknown error')}")
        return {"id": str(data.get("id", "")), "platform": "discord"}

    def collect(self) -> list[dict[str, Any]]:
        if not self.owner_ids:
            return []
        status, data = self._request("GET", f"/channels/{self.channel_id}/messages?limit=50")
        if status != 200:
            raise NoticeError(f"Discord history failed ({status}).")
        bot_id = self._bot_id()
        events: list[dict[str, Any]] = []
        for message in data:
            author = message.get("author") or {}
            if str(author.get("id", "")) == bot_id or author.get("bot"):
                continue
            if str(author.get("id", "")) not in self.owner_ids:
                continue
            match = APPROVAL_RE.search(str(message.get("content", "")))
            if not match:
                continue
            events.append(
                {
                    "action": match.group(1).lower(),
                    "code": match.group(2),
                    "user_id": str(author.get("id", "")),
                    "message_id": str(message.get("id", "")),
                    "content": str(message.get("content", "")),
                }
            )
        return events


def build_adapter(config: NoticeConfig) -> PlatformAdapter:
    if config.dry_run:
        return ConsoleAdapter()
    if config.platform == "console":
        return ConsoleAdapter()
    if config.platform == "discord":
        if not config.discord_bot_token or not config.discord_channel_id:
            raise NoticeError(
                "Discord bot token and channel ID are required for live notices. "
                "Use --dry-run to test without Discord."
            )
        if not config.discord_owner_ids:
            raise NoticeError("discord_owner_ids is required so only you can approve notices.")
        return DiscordAdapter(
            config.discord_bot_token,
            config.discord_channel_id,
            config.discord_owner_ids,
        )
    raise NoticeError(f"Unsupported notice platform: {config.platform}")