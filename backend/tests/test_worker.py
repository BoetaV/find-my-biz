from datetime import timedelta
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import local_today, utc_now
from app.integrations.email import OutboxSender, _message
from app.jobs.worker import MAX_ATTEMPTS, run_next
from app.models import Job
from app.services.reports import last_month
from tests.conftest import live_business, log_in
from tests.test_bookings import at, book, bookable, change, first_id
from tests.test_promotion import draft


class FakeSender:
    def __init__(self, error: Exception | None = None) -> None:
        self.sent: list[tuple[str, str, str]] = []
        self.error = error

    def send(self, to: str, subject: str, body: str) -> None:
        if self.error:
            raise self.error
        self.sent.append((to, subject, body))


@pytest.fixture
async def empty_queue(db: AsyncSession) -> AsyncSession:
    await db.execute(delete(Job))
    await db.commit()
    return db


async def deliver(db: AsyncSession) -> list[tuple[str, str, str]]:
    sender = FakeSender()
    while await run_next(db, sender):
        pass
    return sender.sent


async def booked(client: AsyncClient, **changes: Any) -> str:
    result = await book(client, await bookable(client), at(9), email="sipho@example.com", **changes)
    assert result.status_code == 201
    return str(result.json()["manage_token"])


async def test_request_then_confirmation(client: AsyncClient, empty_queue: AsyncSession) -> None:
    token = await booked(client)
    owner = (await client.get("/auth/me")).json()["email"]
    sent = await deliver(empty_queue)
    assert {to for to, _, _ in sent} == {owner, "sipho@example.com"}
    to_customer = next(body for to, _, body in sent if to != owner)
    assert "not confirmed yet" in to_customer
    assert f"/booking/{token}" in to_customer
    # The owner's email must not give away the customer's private link or number.
    to_owner = next(body for to, _, body in sent if to == owner)
    assert token not in to_owner
    assert "+27" not in to_owner

    assert await change(client, await first_id(client), "confirmed", "See you then") == 200
    [(to, subject, body)] = await deliver(empty_queue)
    assert to == "sipho@example.com"
    assert subject.startswith("Confirmed:")
    assert "See you then" in body
    assert "at 09:00" in body  # South African time


async def test_no_customer_email_without_an_address(
    client: AsyncClient, empty_queue: AsyncSession
) -> None:
    await booked(client)
    await empty_queue.execute(delete(Job))
    await empty_queue.commit()
    await book(client, await bookable(client), at(9))
    assert len(await deliver(empty_queue)) == 1  # the owner only


async def test_reminder_waits_and_is_dropped_after_a_cancellation(
    client: AsyncClient, empty_queue: AsyncSession
) -> None:
    token = await booked(client)
    await change(client, await first_id(client), "confirmed")
    await deliver(empty_queue)
    reminder = await empty_queue.scalar(select(Job).where(Job.kind == "customer_reminder"))
    assert reminder is not None
    assert reminder.status == "queued"
    assert timedelta(0) < reminder.run_at - utc_now() < timedelta(days=2)

    async def make_due() -> list[str]:
        await empty_queue.execute(
            update(Job)
            .where(Job.kind == "customer_reminder")
            .values(run_at=utc_now(), status="queued")
        )
        await empty_queue.commit()
        return [subject for _, subject, _ in await deliver(empty_queue)]

    [subject] = await make_due()
    assert subject.startswith("Reminder:")
    await client.post("/bookings/cancel", json={"token": token})
    assert not [s for s in await make_due() if s.startswith("Reminder:")]


async def test_owner_hears_about_ads_and_reports(
    client: AsyncClient, empty_queue: AsyncSession
) -> None:
    shop = await live_business(client)
    owner = (await client.get("/auth/me")).json()["email"]
    await log_in(client, "admin@demo.example")
    ad = await draft(client, shop)
    path = f"/admin/campaigns/{ad['id']}"
    await client.post(f"{path}/send")
    [(to, subject, body)] = await deliver(empty_queue)
    assert (to, subject) == (owner, "Please check this ad: Leaking taps")
    assert "/dashboard/ads" in body
    # Stopped before the email went out: there is nothing left to approve.
    second = await draft(client, shop)
    await client.post(f"/admin/campaigns/{second['id']}/send")
    await client.post(f"/admin/campaigns/{second['id']}/stop")
    assert await deliver(empty_queue) == []

    words = {"worked": "Photos", "next_change": "More", "publish": True}
    await client.put(f"/admin/reports/{shop['id']}/{last_month()}", json=words)
    [(to, subject, body)] = await deliver(empty_queue)
    assert to == owner
    assert subject.startswith("Your report for ")
    assert f"/dashboard/reports/{last_month():%Y-%m}" in body


async def test_owner_hears_about_invoices(client: AsyncClient, empty_queue: AsyncSession) -> None:
    await live_business(client)
    owner = (await client.get("/auth/me")).json()["email"]
    plan = {"plan": "promote", "ad_budget_cents": 90100}
    await empty_queue.execute(delete(Job))
    await empty_queue.commit()
    [invoice] = (await client.post("/owner/subscription", json=plan)).json()["invoices"]
    [(to, subject, body)] = await deliver(empty_queue)
    assert (to, subject) == (owner, f"Invoice {invoice['reference']}: R1 250.00")
    assert f"/dashboard/billing/{invoice['id']}" in body

    async def remind() -> list[str]:
        await empty_queue.execute(
            update(Job)
            .where(Job.kind == "owner_invoice_late")
            .values(run_at=utc_now(), status="queued")
        )
        await empty_queue.commit()
        return [subject for _, subject, _ in await deliver(empty_queue)]

    assert await remind() == [f"Invoice {invoice['reference']} is overdue"]
    await log_in(client, "admin@demo.example")
    paid = {"received_on": str(local_today()), "reference": "SIPHO"}
    await client.post(f"/admin/invoices/{invoice['id']}/transfer", json=paid)
    # Paid in the meantime, so only the thank-you goes out.
    assert await remind() == [f"Thank you: invoice {invoice['reference']} is paid"]


async def test_failures_are_retried_then_given_up(
    client: AsyncClient, empty_queue: AsyncSession
) -> None:
    await book(client, await bookable(client), at(9))
    await empty_queue.execute(delete(Job).where(Job.kind != "owner_new_request"))
    await empty_queue.commit()
    broken = FakeSender(ConnectionError("cannot reach sipho@example.com"))
    for attempt in range(1, MAX_ATTEMPTS + 1):
        assert await run_next(empty_queue, broken)
        job = await empty_queue.scalar(select(Job).execution_options(populate_existing=True))
        assert job is not None
        assert job.attempts == attempt
        assert job.last_error == "ConnectionError"  # no address in the stored error
        assert not await run_next(empty_queue, broken)  # it waits before the next try
        job.run_at = utc_now()
        await empty_queue.commit()
        status = job.status
    assert status == "failed"


def test_subject_cannot_add_headers() -> None:
    message = _message("a@example.com", "Hi\r\nBcc: other@example.com", "Body")
    assert message["Bcc"] is None
    assert message["Subject"] == "Hi Bcc: other@example.com"


def test_outbox_writes_a_file() -> None:
    from app.core.config import get_settings

    folder = get_settings().email_outbox_dir
    before = len(list(folder.glob("*.eml")))
    OutboxSender().send("a@example.com", "Hello", "Body")
    assert len(list(folder.glob("*.eml"))) == before + 1
