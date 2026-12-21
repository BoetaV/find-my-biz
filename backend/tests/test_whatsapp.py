import hashlib
import hmac
import json
import uuid
from typing import Any

import pytest
from httpx import AsyncClient, Response
from pydantic import SecretStr, ValidationError
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import utc_now
from app.core.config import Settings, get_settings
from app.integrations import whatsapp
from app.jobs.worker import run_next
from app.models import Booking, Business, Consent, Job, WhatsappMessage
from tests.test_bookings import at, book, bookable, change, first_id
from tests.test_promotion import as_admin
from tests.test_worker import deliver, empty_queue

__all__ = ["empty_queue"]

YES = "Yes, Khangela may send me WhatsApp messages about this booking."


class FakeMeta:
    """Stands in for Meta's server. Our request is built for real."""

    def __init__(self) -> None:
        self.answer: tuple[int, dict[str, Any]] | Exception | None = None
        self.calls: list[tuple[str, dict[str, Any], dict[str, str]]] = []

    def post(self, url: str, body: bytes, headers: dict[str, str]) -> tuple[int, bytes]:
        self.calls.append((url, json.loads(body), headers))
        if isinstance(self.answer, Exception):
            raise self.answer
        sent = {"messages": [{"id": f"wamid.{uuid.uuid4().hex}"}]}
        status, content = self.answer or (200, sent)
        return status, json.dumps(content).encode()

    def refuse(self, status: int, code: int) -> None:
        self.answer = (status, {"error": {"message": "no", "code": code}})


@pytest.fixture
def meta(monkeypatch: pytest.MonkeyPatch) -> FakeMeta:
    settings = get_settings()
    monkeypatch.setattr(settings, "whatsapp_number_id", "1234567890")
    monkeypatch.setattr(settings, "whatsapp_token", SecretStr("test-token"))
    monkeypatch.setattr(settings, "whatsapp_app_secret", SecretStr("test-secret"))
    monkeypatch.setattr(settings, "whatsapp_verify_token", SecretStr("test-verify"))
    monkeypatch.setattr(settings, "whatsapp_monthly_limit", 1_000_000)
    fake = FakeMeta()
    monkeypatch.setattr(whatsapp, "_post", fake.post)
    return fake


async def confirmed(client: AsyncClient, **customer: Any) -> str:
    """A booking of a customer who ticked the box. Returns their private token."""
    result = await book(
        client, await bookable(client), at(9), **{"whatsapp_consent": YES, **customer}
    )
    assert result.status_code == 201, result.text
    assert await change(client, await first_id(client), "confirmed") == 200
    return str(result.json()["manage_token"])


async def messages(db: AsyncSession, token: str) -> dict[str, WhatsappMessage]:
    rows = await db.scalars(
        select(WhatsappMessage)
        .join(Booking, Booking.id == WhatsappMessage.booking_id)
        .where(Booking.manage_token == token)
        .execution_options(populate_existing=True)
    )
    return {row.kind: row for row in rows}


async def seen_by_owner(client: AsyncClient) -> Any:
    page = await client.get("/owner/bookings", params={"view": "upcoming"})
    return page.json()["items"][0]["whatsapp"]


async def news(client: AsyncClient, value: dict[str, Any], **changes: str) -> Response:
    value = {"metadata": {"phone_number_id": "1234567890"}, **value}
    body = json.dumps({"entry": [{"changes": [{"value": value}]}]}).encode()
    signature = hmac.new(b"test-secret", body, hashlib.sha256).hexdigest()
    headers = {"x-hub-signature-256": f"sha256={signature}", **changes}
    return await client.post("/whatsapp/webhook", content=body, headers=headers)


async def test_nothing_is_offered_or_sent_until_it_is_set_up(
    client: AsyncClient, empty_queue: AsyncSession
) -> None:
    business = await bookable(client)
    page = (await client.get(f"/businesses/{business['slug']}")).json()
    assert page["whatsapp_updates"] is False
    assert (await book(client, business, at(9), whatsapp_consent=YES)).status_code == 201
    await change(client, await first_id(client), "confirmed")
    kinds = (await empty_queue.scalars(select(Job.kind))).all()
    assert not [k for k in kinds if k.startswith("whatsapp")]
    assert (await news(client, {})).status_code == 403


async def test_no_tick_means_no_message(
    client: AsyncClient, empty_queue: AsyncSession, meta: FakeMeta
) -> None:
    token = await confirmed(client, whatsapp_consent=None)
    await deliver(empty_queue)
    assert meta.calls == []
    assert await seen_by_owner(client) is None
    seen = (await client.post("/bookings/lookup", json={"token": token})).json()
    assert seen["whatsapp_updates"] is False


async def test_a_tick_is_recorded_and_the_answer_is_sent_once(
    client: AsyncClient, empty_queue: AsyncSession, meta: FakeMeta
) -> None:
    token = await confirmed(client, phone="0831112222")
    consent = await empty_queue.scalar(
        select(Consent)
        .join(Booking, Booking.id == Consent.booking_id)
        .where(Booking.manage_token == token)
    )
    assert consent
    assert (consent.wording, consent.purpose) == (YES, "booking_messages")
    assert await seen_by_owner(client) == "on"

    await deliver(empty_queue)
    [(url, body, headers)] = meta.calls
    assert url == "https://graph.facebook.com/v27.0/1234567890/messages"
    assert headers["Authorization"] == "Bearer test-token"
    assert body["to"] == "+27831112222"
    template = body["template"]
    assert (template["name"], template["language"]) == ("booking_confirmed", {"code": "en"})
    words = [p["text"] for p in template["components"][0]["parameters"]]
    assert words[0] == "Sipho"
    assert words[2] == "Fix a leak"
    assert words[3].endswith("at 09:00")
    assert template["components"][1]["parameters"][0]["text"] == token

    # The same job again, for example after a restart, sends nothing.
    await empty_queue.execute(
        update(Job).where(Job.kind == "whatsapp_confirmed").values(status="queued")
    )
    await empty_queue.commit()
    await deliver(empty_queue)
    assert len(meta.calls) == 1


async def test_reminder_only_while_the_booking_stands(
    client: AsyncClient, empty_queue: AsyncSession, meta: FakeMeta
) -> None:
    token = await confirmed(client)
    await empty_queue.execute(
        update(Job).where(Job.kind == "whatsapp_reminder").values(run_at=utc_now())
    )
    await empty_queue.commit()
    await deliver(empty_queue)
    assert sorted(c[1]["template"]["name"] for c in meta.calls) == [
        "booking_confirmed",
        "booking_reminder",
    ]

    other = await confirmed(client)
    await client.post("/bookings/cancel", json={"token": other})
    await empty_queue.execute(update(Job).values(run_at=utc_now()))
    await empty_queue.commit()
    await deliver(empty_queue)
    assert await messages(empty_queue, other) == {}
    assert set(await messages(empty_queue, token)) == {"confirmed", "reminder"}


@pytest.mark.parametrize("way", ["button", "Stop.", "STOP asseblief"])
async def test_customers_can_stop_the_messages(
    client: AsyncClient, empty_queue: AsyncSession, meta: FakeMeta, way: str
) -> None:
    token = await confirmed(client, phone="0831113333")
    if way == "button":
        done = await client.post("/bookings/whatsapp/stop", json={"token": token})
        assert done.json()["whatsapp_updates"] is False
    else:
        said = {"messages": [{"from": "27831113333", "text": {"body": way}}]}
        assert (await news(client, said)).status_code == 200
    seen = (await client.post("/bookings/lookup", json={"token": token})).json()
    assert seen["whatsapp_updates"] is False
    assert await seen_by_owner(client) is None
    await deliver(empty_queue)
    assert meta.calls == []


async def test_other_words_stop_nothing(client: AsyncClient, meta: FakeMeta) -> None:
    await confirmed(client, phone="0831114444")
    said = {"messages": [{"from": "27831114444", "text": {"body": "Thanks, see you"}}]}
    await news(client, said)
    assert await seen_by_owner(client) == "on"


async def test_busy_is_tried_again_and_refused_is_not(
    client: AsyncClient, empty_queue: AsyncSession, meta: FakeMeta
) -> None:
    token = await confirmed(client)
    meta.refuse(429, 130429)
    await deliver(empty_queue)
    assert (await messages(empty_queue, token))["confirmed"].status == "waiting"
    meta.answer = None
    await empty_queue.execute(
        update(Job).where(Job.kind == "whatsapp_confirmed").values(run_at=utc_now())
    )
    await empty_queue.commit()
    await deliver(empty_queue)
    assert (await messages(empty_queue, token))["confirmed"].status == "sent"
    assert len(meta.calls) == 2

    token = await confirmed(client)
    meta.refuse(400, 131026)
    await deliver(empty_queue)
    message = (await messages(empty_queue, token))["confirmed"]
    assert (message.status, message.error_code) == ("failed", 131026)
    assert await seen_by_owner(client) == "failed"
    assert len(meta.calls) == 3


@pytest.mark.parametrize("answer", [TimeoutError(), (500, {"error": {"code": 1}}), (200, {})])
async def test_an_unclear_answer_is_never_sent_twice(
    client: AsyncClient, empty_queue: AsyncSession, meta: FakeMeta, answer: Any
) -> None:
    token = await confirmed(client)
    meta.answer = answer
    await deliver(empty_queue)
    assert (await messages(empty_queue, token))["confirmed"].status == "unknown"
    assert await seen_by_owner(client) == "failed"
    job = await empty_queue.scalar(select(Job).where(Job.kind == "whatsapp_confirmed"))
    assert job
    assert job.status == "done"
    assert len(meta.calls) == 1


async def test_the_monthly_limit_stops_sending(
    client: AsyncClient,
    empty_queue: AsyncSession,
    meta: FakeMeta,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await empty_queue.execute(delete(WhatsappMessage))
    await empty_queue.commit()
    monkeypatch.setattr(get_settings(), "whatsapp_monthly_limit", 1)
    first, second = await confirmed(client), await confirmed(client)
    await deliver(empty_queue)
    assert len(meta.calls) == 1
    states = [(await messages(empty_queue, t))["confirmed"].status for t in (first, second)]
    assert states == ["sent", "skipped"]
    assert await seen_by_owner(client) == "failed"
    await as_admin(client)
    use = (await client.get("/admin/overview")).json()["whatsapp"]
    assert use == {"sent": 1, "limit": 1, "not_delivered": 1}


async def test_demo_businesses_send_nothing(
    client: AsyncClient, empty_queue: AsyncSession, meta: FakeMeta
) -> None:
    await confirmed(client)
    await empty_queue.execute(
        update(Business)
        .where(
            Business.id
            == select(Booking.business_id)
            .order_by(Booking.created_at.desc())
            .limit(1)
            .scalar_subquery()
        )
        .values(is_demo=True)
    )
    await empty_queue.commit()
    await deliver(empty_queue)
    assert meta.calls == []


async def test_delivery_news_in_any_order(
    client: AsyncClient, empty_queue: AsyncSession, meta: FakeMeta
) -> None:
    token = await confirmed(client)
    await deliver(empty_queue)
    sent = (await messages(empty_queue, token))["confirmed"].provider_id

    async def after(status: str, **more: Any) -> str:
        item = {"id": sent, "status": status, **more}
        assert (await news(client, {"statuses": [item]})).status_code == 200
        return (await messages(empty_queue, token))["confirmed"].status

    assert await after("failed", errors=[{"code": 131026}]) == "failed"
    assert await seen_by_owner(client) == "failed"
    assert await after("read") == "read"
    assert await after("delivered") == "read"
    assert await after("nonsense") == "read"


async def test_only_meta_is_believed(client: AsyncClient, meta: FakeMeta) -> None:
    await confirmed(client, phone="0831115555")
    said = {"messages": [{"from": "27831115555", "text": {"body": "stop"}}]}
    wrong = {"x-hub-signature-256": "sha256=" + "0" * 64}
    assert (await news(client, said, **wrong)).status_code == 403
    # Signed, but about another number of the same Meta app.
    assert (await news(client, {**said, "metadata": {"phone_number_id": "9"}})).status_code == 200
    assert await seen_by_owner(client) == "on"

    ask = {"hub.mode": "subscribe", "hub.challenge": "12345", "hub.verify_token": "test-verify"}
    right = await client.get("/whatsapp/webhook", params=ask)
    assert (right.status_code, right.text) == (200, "12345")
    ask["hub.verify_token"] = "wrong"
    assert (await client.get("/whatsapp/webhook", params=ask)).status_code == 403


@pytest.mark.parametrize("body", [b"", b"[]", b'{"entry": 1}', b'{"entry": [{"changes": [1]}]}'])
def test_strange_news_is_ignored(meta: FakeMeta, body: bytes) -> None:
    assert whatsapp.read_news(body) == []


def test_half_a_set_up_does_not_start() -> None:
    with pytest.raises(ValidationError, match="WHATSAPP_APP_SECRET"):
        Settings(database_url=SecretStr("x"), whatsapp_number_id="1", whatsapp_token=SecretStr("x"))


async def test_the_log_has_no_number_or_link(
    client: AsyncClient,
    empty_queue: AsyncSession,
    meta: FakeMeta,
    caplog: pytest.LogCaptureFixture,
) -> None:
    token = await confirmed(client, phone="0831116666")
    meta.answer = ValueError(f"+27831116666 {token}")
    while await run_next(empty_queue, None):  # type: ignore[arg-type]
        pass
    assert "no clear answer for booking_confirmed" in caplog.text
    assert "831116666" not in caplog.text
    assert token not in caplog.text
