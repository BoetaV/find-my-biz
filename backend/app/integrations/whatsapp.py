"""Sends booking messages through Meta's WhatsApp Cloud API, and reads its news.

Read in December 2026: https://developers.facebook.com/docs/whatsapp/cloud-api
Meta charges for each delivered message, so the caller keeps a monthly limit.
"""

import hashlib
import hmac
import json
import socket
import urllib.error
import urllib.request
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import quote

from app.core.config import get_settings

TIMEOUT_SECONDS = 20
# Too many messages in a short time. Meta did not send this one, so trying again is safe.
_BUSY = {4, 80007, 130429, 131048, 131056}


class BusyError(Exception):
    """The message was certainly not sent, and a later try can work."""


class RefusedError(Exception):
    """The message was certainly not sent, and trying again does not help."""

    def __init__(self, code: int | None) -> None:
        super().__init__(f"code {code}")
        self.code = code


@dataclass(frozen=True)
class StatusNews:
    provider_id: str
    status: str
    error_code: int | None


@dataclass(frozen=True)
class Incoming:
    """A message from a customer. Used only to see whether they want us to stop."""

    phone: str
    text: str


class WhatsappSender(Protocol):
    def send(self, phone: str, template: str, words: Sequence[str], link_end: str) -> str:
        """Returns WhatsApp's id. An error other than the two above means: we do not know."""
        ...


def _post(url: str, body: bytes, headers: dict[str, str]) -> tuple[int, bytes]:
    request = urllib.request.Request(url, body, headers, method="POST")  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
            return response.status, response.read(100_000)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(100_000)
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, ConnectionRefusedError | socket.gaierror):
            raise BusyError from exc  # We never reached them.
        raise


@dataclass(frozen=True)
class CloudApi:
    url: str
    number_id: str
    token: str
    language: str

    def send(self, phone: str, template: str, words: Sequence[str], link_end: str) -> str:
        # Meta refuses line breaks and long gaps in the parts we fill in.
        filled = [{"type": "text", "text": " ".join(w.split())[:200] or "-"} for w in words]
        end = {"type": "text", "text": quote(link_end, safe="")}
        body = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": phone,
            "type": "template",
            "template": {
                "name": template,
                "language": {"code": self.language},
                "components": [
                    {"type": "body", "parameters": filled},
                    {"type": "button", "sub_type": "url", "index": "0", "parameters": [end]},
                ],
            },
        }
        status, answer = _post(
            f"{self.url}/{self.number_id}/messages",
            json.dumps(body).encode(),
            {"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"},
        )
        result = json.loads(answer)
        if status == 200:
            return str(result["messages"][0]["id"])
        code = result["error"].get("code")
        if status == 429 or code in _BUSY:
            raise BusyError
        if 400 <= status < 500:
            raise RefusedError(code if isinstance(code, int) else None)
        raise RuntimeError("no clear answer")


def get_sender() -> WhatsappSender | None:
    """None when WhatsApp is not set up. Then nothing offers it and nothing is sent."""
    settings = get_settings()
    if not settings.whatsapp_number_id:
        return None
    return CloudApi(
        settings.whatsapp_api_url.rstrip("/"),
        settings.whatsapp_number_id,
        settings.whatsapp_token.get_secret_value(),
        settings.whatsapp_language,
    )


# --- What Meta sends us ---


def is_right_verify_token(token: str) -> bool:
    ours = get_settings().whatsapp_verify_token.get_secret_value()
    return bool(ours) and hmac.compare_digest(ours.encode(), token.encode())


def is_from_meta(body: bytes, signature: str) -> bool:
    secret = get_settings().whatsapp_app_secret.get_secret_value()
    ours = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return bool(secret) and hmac.compare_digest(ours.encode(), signature.encode())


def _dicts(value: Any) -> Iterator[dict[str, Any]]:
    if isinstance(value, list):
        yield from (item for item in value if isinstance(item, dict))


def read_news(body: bytes) -> list[StatusNews | Incoming]:
    """Only what is about our own number. Anything we do not know is left out."""
    try:
        data = json.loads(body)
    except ValueError:
        return []
    news: list[StatusNews | Incoming] = []
    for entry in _dicts(data.get("entry") if isinstance(data, dict) else None):
        for change in _dicts(entry.get("changes")):
            value = change.get("value")
            about = value.get("metadata") if isinstance(value, dict) else None
            if (
                not isinstance(value, dict)
                or not isinstance(about, dict)
                or about.get("phone_number_id") != get_settings().whatsapp_number_id
            ):
                continue
            for item in _dicts(value.get("statuses")):
                code = next((e.get("code") for e in _dicts(item.get("errors"))), None)
                news.append(
                    StatusNews(
                        str(item.get("id")),
                        str(item.get("status")),
                        code if isinstance(code, int) else None,
                    )
                )
            for item in _dicts(value.get("messages")):
                # Typed words, or a tap on a quick reply button.
                text = item.get("text") or {}
                button = item.get("button") or {}
                words = text.get("body") if isinstance(text, dict) else None
                words = words or (button.get("text") if isinstance(button, dict) else None)
                news.append(Incoming(f"+{item.get('from')}", str(words or "")))
    return news
