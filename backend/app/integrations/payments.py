"""Card and Instant EFT payments. PayFast is the only provider for now.

Rules and field names: https://developers.payfast.co.za (read in December 2026).
"""

import hashlib
import json
import re
import urllib.error
import urllib.request
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol
from urllib.parse import parse_qsl, quote_plus

from app.core.clock import LOCAL
from app.core.config import get_settings

TIMEOUT_SECONDS = 20
_TOKEN = re.compile(r"[0-9A-Za-z-]{8,64}")


class NotTrustedError(Exception):
    """A payment message that does not come from the provider, or was changed on the way."""


@dataclass(frozen=True)
class Checkout:
    """A form the owner's browser sends to the provider. Card details never reach us."""

    url: str
    fields: list[tuple[str, str]]


@dataclass(frozen=True)
class Notice:
    """What the provider says about one payment, after we checked it."""

    invoice_id: str
    reference: str
    paid: bool
    cancelled: bool
    amount_cents: int
    fee_cents: int
    card_token: str | None


@dataclass(frozen=True)
class ChargeResult:
    paid: bool
    reference: str | None = None


class PaymentProvider(Protocol):
    def checkout(
        self, invoice_id: str, name: str, amount_cents: int, return_path: str, *, save_card: bool
    ) -> Checkout: ...

    def read_notice(self, body: bytes) -> Notice:
        """Raises NotTrustedError. Any other error means: ask the provider to send it again."""
        ...

    def charge(self, token: str, invoice_id: str, name: str, amount_cents: int) -> ChargeResult:
        """Raises when the result is unknown. Then never try again without looking it up."""
        ...

    def forget_card(self, token: str) -> None: ...


def to_rand(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02}"


def to_cents(rand: str) -> int:
    """ "349.00" becomes 34900, and "-4.03" becomes -403. Without floats."""
    try:
        cents = Decimal(rand or "0") * 100
    except InvalidOperation as exc:
        raise NotTrustedError("Not an amount") from exc
    if not cents.is_finite() or cents != cents.to_integral_value():
        raise NotTrustedError("Not an amount")
    return int(cents)


def _encode(value: str) -> str:
    # PayFast encodes as PHP does, which differs from Python in one character.
    return quote_plus(value).replace("~", "%7E")


def _query(pairs: Iterable[tuple[str, str]]) -> str:
    return "&".join(f"{key}={_encode(value)}" for key, value in pairs)


def _md5(value: str) -> str:
    # Their scheme, not our choice. Each notice is also confirmed with their server.
    return hashlib.md5(value.encode(), usedforsecurity=False).hexdigest()


def _get(url: str, **options: Any) -> bytes:
    """Only ever called with the fixed https addresses in this file."""
    request = urllib.request.Request(url, **options)  # noqa: S310
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
        result: bytes = response.read(100_000)
    return result


class PayFast:
    api = "https://api.payfast.co.za"

    def __init__(self, merchant_id: str, key: str, passphrase: str, *, sandbox: bool) -> None:
        self.merchant_id = merchant_id
        self.key = key
        self.passphrase = passphrase
        self.sandbox = sandbox
        self.site = f"https://{'sandbox' if sandbox else 'www'}.payfast.co.za"

    def _signed(self, query: str) -> str:
        return _md5(f"{query}&passphrase={_encode(self.passphrase)}")

    def checkout(
        self, invoice_id: str, name: str, amount_cents: int, return_path: str, *, save_card: bool
    ) -> Checkout:
        site = get_settings().site_url.rstrip("/")
        # The order matters: the signature covers the fields in PayFast's own order.
        fields = [
            ("merchant_id", self.merchant_id),
            ("merchant_key", self.key),
            ("return_url", f"{site}{return_path}?payment=done"),
            ("cancel_url", f"{site}{return_path}?payment=cancelled"),
            ("notify_url", f"{site}/api/v1/payments/payfast"),
            ("m_payment_id", invoice_id),
            ("amount", to_rand(amount_cents)),
            ("item_name", name),
        ]
        if save_card:  # tokenization: PayFast keeps the card, and charges it when we ask
            fields.append(("subscription_type", "2"))
        fields.append(("signature", self._signed(_query(fields))))
        return Checkout(f"{self.site}/eng/process", fields)

    def read_notice(self, body: bytes) -> Notice:
        try:
            pairs = parse_qsl(body.decode(), keep_blank_values=True, strict_parsing=True)
        except ValueError as exc:
            raise NotTrustedError("Not a form") from exc
        data = dict(pairs)
        query = _query((key, value) for key, value in pairs if key != "signature")
        if len(data) != len(pairs) or data.get("signature") != self._signed(query):
            raise NotTrustedError("Wrong signature")
        if data.get("merchant_id") != self.merchant_id:
            raise NotTrustedError("Another merchant")
        answer = _get(
            f"{self.site}/eng/query/validate",
            data=query.encode(),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        if answer.strip() != b"VALID":
            raise NotTrustedError("PayFast does not know this message")
        token = data.get("token", "")
        return Notice(
            invoice_id=data.get("m_payment_id", ""),
            reference=data.get("pf_payment_id", ""),
            paid=data.get("payment_status") == "COMPLETE",
            cancelled=data.get("payment_status") == "CANCELLED",
            amount_cents=to_cents(data.get("amount_gross", "")),
            fee_cents=abs(to_cents(data.get("amount_fee", ""))),
            card_token=token if _TOKEN.fullmatch(token) else None,
        )

    def _call(self, method: str, path: str, body: Mapping[str, str | int]) -> dict[str, Any]:
        headers = {
            "merchant-id": self.merchant_id,
            "version": "v1",
            "timestamp": datetime.now(LOCAL).isoformat(timespec="seconds"),
        }
        signed = {**headers, **body, "passphrase": self.passphrase}
        headers["signature"] = _md5(_query((key, str(signed[key])) for key in sorted(signed)))
        try:
            answer = _get(
                f"{self.api}{path}{'?testing=true' if self.sandbox else ''}",
                method=method,
                data=json.dumps(body).encode() if body else None,
                headers={**headers, "Content-Type": "application/json"},
            )
        except urllib.error.HTTPError as exc:
            if exc.code >= 500:
                raise
            answer = exc.read(100_000)  # a refusal, with its reason
        result: dict[str, Any] = json.loads(answer)
        return result

    def charge(self, token: str, invoice_id: str, name: str, amount_cents: int) -> ChargeResult:
        result = self._call(
            "POST",
            f"/subscriptions/{_checked(token)}/adhoc",
            {"amount": amount_cents, "item_name": name, "m_payment_id": invoice_id},
        )
        data = result.get("data")
        data = data if isinstance(data, dict) else {}
        if result.get("status") == "success" and data.get("response") in (True, "true"):
            reference = data.get("pf_payment_id")
            return ChargeResult(paid=True, reference=str(reference) if reference else None)
        return ChargeResult(paid=False)

    def forget_card(self, token: str) -> None:
        self._call("PUT", f"/subscriptions/{_checked(token)}/cancel", {})


def _checked(token: str) -> str:
    if not _TOKEN.fullmatch(token):
        raise ValueError("Not a card token")
    return token


def get_provider() -> PaymentProvider | None:
    """None while no account is set up. Owners can then only pay by bank transfer."""
    settings = get_settings()
    if not settings.payfast_merchant_id:
        return None
    return PayFast(
        settings.payfast_merchant_id,
        settings.payfast_merchant_key.get_secret_value(),
        settings.payfast_passphrase.get_secret_value(),
        sandbox=settings.payfast_sandbox,
    )
