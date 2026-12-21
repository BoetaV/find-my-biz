import asyncio
import uuid
from datetime import date, timedelta
from typing import Any
from urllib.parse import urlencode

import pytest
from httpx import AsyncClient
from pydantic import SecretStr, ValidationError
from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import local_today
from app.core.config import Settings, get_settings
from app.core.db import get_sessionmaker
from app.core.text import rand
from app.integrations import payments
from app.integrations.payments import NotTrustedError, PayFast, to_cents, to_rand
from app.models import AuditLog, Invoice, Job, Payment, Subscription
from app.services.billing import charge_card, month_after, run_billing
from tests.conftest import live_business, log_in, register_owner
from tests.test_leads import back_to
from tests.test_promotion import answer, as_admin, body, figures, own_ads, send

PROMOTE = {"plan": "promote", "ad_budget_cents": 50000}


class FakePayFast:
    """Stands in for PayFast's servers. The signatures are checked for real."""

    def __init__(self) -> None:
        self.known: bytes = b"VALID"
        self.answer: bytes | Exception = b"{}"
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def get(self, url: str, **options: Any) -> bytes:
        self.calls.append((url, options))
        if url.endswith("/eng/query/validate"):
            return self.known
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer

    def charges(self) -> int:
        return sum("/adhoc" in url for url, _ in self.calls)


@pytest.fixture
def payfast(monkeypatch: pytest.MonkeyPatch) -> FakePayFast:
    settings = get_settings()
    monkeypatch.setattr(settings, "payfast_merchant_id", "10009999")
    monkeypatch.setattr(settings, "payfast_merchant_key", SecretStr("test-key"))
    monkeypatch.setattr(settings, "payfast_passphrase", SecretStr("a test phrase"))
    fake = FakePayFast()
    monkeypatch.setattr(payments, "_get", fake.get)
    return fake


def notice(invoice: dict[str, Any], **changes: str) -> bytes:
    """What PayFast posts after a payment, with a real signature."""
    data = {
        "m_payment_id": invoice["id"],
        "pf_payment_id": uuid.uuid4().hex[:10],
        "payment_status": "COMPLETE",
        "item_name": "Khangela invoice ~ test",
        "item_description": "",
        "amount_gross": to_rand(invoice["total_cents"]),
        "amount_fee": "-12.35",
        "amount_net": "1.00",
        "merchant_id": "10009999",
        **changes,
    }
    provider = PayFast("10009999", "", "a test phrase", sandbox=True)
    data.setdefault("signature", provider._signed(payments._query(data.items())))
    return urlencode(data).encode()


async def tell(client: AsyncClient, content: bytes) -> int:
    return (await client.post("/payments/payfast", content=content)).status_code


async def subscribe(client: AsyncClient, **changes: Any) -> dict[str, Any]:
    response = await client.post("/owner/subscription", json={**PROMOTE, **changes})
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


async def money(client: AsyncClient) -> dict[str, Any]:
    result: dict[str, Any] = (await client.get("/owner/billing")).json()
    return result


async def shift(db: AsyncSession, shop: dict[str, Any], days: int) -> None:
    """Pretend that everything was billed some days earlier."""
    key = {"key": shop["id"], "days": days}
    for table, columns in {
        "subscriptions": ("next_invoice_on", "ends_on"),
        "invoices": ("issued_on", "due_on", "period_start", "period_end"),
    }.items():
        moved = ", ".join(f"{c} = {c} - CAST(:days AS int)" for c in columns)
        await db.execute(
            text(f"UPDATE {table} SET {moved} WHERE business_id = :key"),  # noqa: S608
            key,
        )
    await db.commit()


async def audit(db: AsyncSession, action: str, entity: Any) -> int:
    query = select(func.count()).where(
        AuditLog.action == f"billing.{action}", AuditLog.entity_id == str(entity)
    )
    return await db.scalar(query) or 0


# --- Sums ---


def test_money_is_exact() -> None:
    assert [rand(c) for c in (0, 5, 125000, -34900, 123456789)] == [
        "R0.00",
        "R0.05",
        "R1 250.00",
        "-R349.00",
        "R1 234 567.89",
    ]
    assert [to_cents(v) for v in ("349.00", "0.1", "-12.35", "")] == [34900, 10, -1235, 0]
    assert to_rand(34905) == "349.05"
    for wrong in ("1.005", "NaN", "Infinity", "R5"):
        with pytest.raises(NotTrustedError):
            to_cents(wrong)


def test_months_keep_their_day() -> None:
    day, seen = date(2027, 1, 31), []
    for _ in range(3):
        day = month_after(day, 31)
        seen.append(str(day))
    assert seen == ["2027-02-28", "2027-03-31", "2027-04-30"]
    assert month_after(date(2026, 12, 5), 5) == date(2027, 1, 5)


def test_live_site_refuses_test_payments() -> None:
    values: dict[str, Any] = {
        "_env_file": None,
        "database_url": "x",
        "environment": "production",
        "payfast_merchant_id": "1",
        "payfast_merchant_key": "k",
        "payfast_passphrase": "p",
    }
    with pytest.raises(ValidationError, match="PAYFAST_SANDBOX"):
        Settings(**values)
    assert Settings(**values, payfast_sandbox=False).payfast_merchant_id == "1"
    with pytest.raises(ValidationError, match="PAYFAST_PASSPHRASE"):
        Settings(**{**values, "payfast_sandbox": False, "payfast_passphrase": ""})


# --- Plans and invoices ---


async def test_starting_a_plan_sends_an_invoice(client: AsyncClient) -> None:
    plans = {p["plan"]: p for p in (await client.get("/plans")).json()}
    assert plans["promote"]["price_cents"] == 34900
    assert plans["grow"]["price_cents"] == 99900

    await register_owner(client)
    assert (await client.get("/owner/billing")).status_code == 404  # no business yet
    shop = await live_business(client)
    assert (await money(client))["subscription"] is None
    low = {"plan": "grow", "ad_budget_cents": 79999}
    assert (await client.post("/owner/subscription", json=low)).status_code == 422

    data = await subscribe(client)
    today = local_today()
    [invoice] = data["invoices"]
    assert (invoice["service_cents"], invoice["ad_cents"]) == (34900, 50000)
    assert (invoice["total_cents"], invoice["status"]) == (84900, "open")
    assert invoice["billed_to"] == shop["name"]
    assert invoice["due_on"] == str(today + timedelta(days=7))
    assert data["subscription"]["next_invoice_on"] == str(month_after(today, today.day))
    assert data["ad_money"]["available_cents"] == 0  # nothing is paid yet
    again = await client.post("/owner/subscription", json=PROMOTE)
    assert again.status_code == 409


async def test_only_a_live_business_starts_a_plan(client: AsyncClient) -> None:
    from tests.conftest import profile

    await register_owner(client)
    await client.put("/owner/business", json=profile())
    assert (await money(client))["can_start"] is False
    assert (await client.post("/owner/subscription", json=PROMOTE)).status_code == 409


async def test_next_invoice_comes_once_and_after_payment(
    client: AsyncClient, db: AsyncSession, payfast: FakePayFast
) -> None:
    shop = await live_business(client)
    [first] = (await subscribe(client))["invoices"]
    days = (month_after(local_today(), local_today().day) - local_today()).days
    await shift(db, shop, days)
    await run_billing(db)
    assert len((await money(client))["invoices"]) == 1  # the first one is still open

    assert await tell(client, notice(first)) == 200  # late, so the month starts today
    data = await money(client)
    assert data["subscription"]["next_invoice_on"] == str(
        month_after(local_today(), local_today().day)
    )
    assert data["invoices"][0]["period_start"] == str(local_today())

    changed = await subscribe(client, plan="grow", ad_budget_cents=80000)
    assert len(changed["invoices"]) == 1  # the new plan starts with the next invoice
    await shift(db, shop, days)

    async def bill() -> None:
        async with get_sessionmaker()() as session:
            await run_billing(session)

    await asyncio.gather(bill(), bill())
    second, _ = (await money(client))["invoices"]
    assert (second["plan"], second["total_cents"]) == ("grow", 179900)
    numbers = (await db.scalars(select(Invoice.number).order_by(Invoice.number))).all()
    assert list(numbers) == list(range(numbers[0], numbers[0] + len(numbers)))


async def test_no_invoice_while_suspended(
    client: AsyncClient, db: AsyncSession, payfast: FakePayFast
) -> None:
    shop = await live_business(client)
    [first] = (await subscribe(client))["invoices"]
    assert await tell(client, notice(first)) == 200
    owner = await as_admin(client)
    path = f"/admin/businesses/{shop['id']}/status"
    await client.post(path, json={"status": "suspended", "note": "Checking a complaint"})
    await shift(db, shop, 40)
    await run_billing(db)
    back_to(client, owner)
    assert len((await money(client))["invoices"]) == 1


async def test_unpaid_plan_ends(client: AsyncClient, db: AsyncSession) -> None:
    shop = await live_business(client)
    await subscribe(client)
    await shift(db, shop, 37)
    await run_billing(db)
    assert (await money(client))["subscription"] is not None  # 30 days late, not more
    await shift(db, shop, 1)
    await run_billing(db)
    data = await money(client)
    assert data["subscription"] is None
    assert data["invoices"][0]["status"] == "void"
    assert await db.scalar(
        select(Job.id).where(
            Job.kind == "owner_plan_ended", Job.invoice_id == uuid.UUID(data["invoices"][0]["id"])
        )
    )


async def test_cancelling(client: AsyncClient, db: AsyncSession, payfast: FakePayFast) -> None:
    shop = await live_business(client)
    await subscribe(client)
    stopped = (await client.post("/owner/subscription/cancel")).json()
    assert stopped["subscription"] is None  # not paid, so it stops right away
    assert stopped["invoices"][0]["status"] == "void"
    assert (await client.post("/owner/subscription/cancel")).status_code == 409

    [invoice, _] = (await subscribe(client))["invoices"]
    assert await tell(client, notice(invoice)) == 200
    row = (await client.post("/owner/subscription/cancel")).json()["subscription"]
    assert (row["status"], row["ends_on"]) == ("cancelled", invoice["period_end"])
    back = await subscribe(client)  # changed their mind: no second bill for the same month
    assert back["subscription"]["status"] == "active"
    assert len(back["invoices"]) == 2
    await client.post("/owner/subscription/cancel")
    await shift(db, shop, 40)
    await run_billing(db)
    data = await money(client)
    assert data["subscription"] is None
    assert data["ad_money"]["available_cents"] == 50000  # still theirs
    assert (await subscribe(client))["invoices"][0]["status"] == "open"


# --- Payments ---


async def test_a_payment_counts_once(
    client: AsyncClient, db: AsyncSession, payfast: FakePayFast
) -> None:
    await live_business(client)
    [invoice] = (await subscribe(client))["invoices"]
    form = (await client.post(f"/owner/invoices/{invoice['id']}/checkout", json={})).json()
    fields = {f["name"]: f["value"] for f in form["fields"]}
    assert form["url"] == "https://sandbox.payfast.co.za/eng/process"
    assert (fields["amount"], fields["m_payment_id"]) == ("849.00", invoice["id"])
    assert "subscription_type" not in fields

    message = notice(invoice)
    answers = await asyncio.gather(*(tell(client, message) for _ in range(3)))
    assert answers == [200, 200, 200]
    data = await money(client)
    assert data["invoices"][0]["status"] == "paid"
    assert data["ad_money"]["available_cents"] == 50000
    rows = (await db.scalars(select(Payment).where(Payment.invoice_id == invoice["id"]))).all()
    assert [(p.amount_cents, p.fee_cents, p.problem) for p in rows] == [(84900, 1235, None)]
    paid = await client.post(f"/owner/invoices/{invoice['id']}/checkout", json={})
    assert paid.status_code == 409


async def test_forged_messages_change_nothing(client: AsyncClient, payfast: FakePayFast) -> None:
    await live_business(client)
    [invoice] = (await subscribe(client))["invoices"]
    good = notice(invoice)
    assert await tell(client, good.replace(b"849.00", b"848.00")) == 400
    assert await tell(client, notice(invoice, signature="0" * 32)) == 400
    assert await tell(client, notice(invoice, merchant_id="10000001")) == 400
    assert await tell(client, good + b"&amount_gross=849.00") == 400  # the same field twice
    assert await tell(client, b"\xff\xfe") == 400
    assert await tell(client, b"") == 400
    assert await tell(client, b"a=" + b"b" * 30_000) == 413
    assert payfast.calls == []  # PayFast is only asked about well-signed messages
    payfast.known = b"INVALID"
    assert await tell(client, good) == 400
    assert (await money(client))["invoices"][0]["status"] == "open"
    payfast.known = b"VALID"
    assert await tell(client, notice(invoice, payment_status="FAILED")) == 200
    assert await tell(client, notice({**invoice, "id": str(uuid.uuid4())})) == 200
    assert (await money(client))["invoices"][0]["status"] == "open"


async def test_without_an_account_there_is_no_online_payment(client: AsyncClient) -> None:
    await live_business(client)
    [invoice] = (await subscribe(client))["invoices"]
    path = f"/owner/invoices/{invoice['id']}"
    assert (await client.get(path)).json()["can_pay_online"] is False
    assert (await client.post(f"{path}/checkout", json={})).status_code == 409
    assert await tell(client, notice(invoice)) == 404


async def test_money_that_does_not_fit_is_kept_for_us(
    client: AsyncClient, payfast: FakePayFast
) -> None:
    await live_business(client)
    [voided] = (await subscribe(client))["invoices"]
    await client.post("/owner/subscription/cancel")
    [invoice, _] = (await subscribe(client))["invoices"]
    assert await tell(client, notice(voided)) == 200
    assert await tell(client, notice(invoice, amount_gross="10.00")) == 200
    assert (await money(client))["invoices"][0]["status"] == "open"
    assert await tell(client, notice(invoice)) == 200
    assert await tell(client, notice(invoice)) == 200  # another payment for the same invoice
    assert (await money(client))["ad_money"]["paid_in_cents"] == 50000

    owner = await as_admin(client)
    ours = {voided["reference"], invoice["reference"]}

    async def open_problems() -> list[dict[str, Any]]:
        rows = (await client.get("/admin/payments/to-check")).json()["payments"]
        return [r for r in rows if r["invoice_reference"] in ours]

    found = await open_problems()
    assert [r["problem"] for r in found] == ["invoice_void", "wrong_amount", "already_paid"]
    path = f"/admin/payments/{found[0]['id']}/resolve"
    assert (await client.post(path, json={"note": ""})).status_code == 422
    assert (await client.post(path, json={"note": "Refunded by EFT"})).status_code == 200
    assert (await client.post(path, json={"note": "Again"})).status_code == 409
    assert len(await open_problems()) == 2
    back_to(client, owner)
    assert (await client.post(path, json={"note": "Mine"})).status_code == 403


# --- Saved cards ---


async def with_card(client: AsyncClient) -> tuple[dict[str, Any], dict[str, Any], str]:
    """A business that paid its first invoice and saved the card."""
    token = str(uuid.uuid4())
    shop = await live_business(client)
    [invoice] = (await subscribe(client))["invoices"]
    path = f"/owner/invoices/{invoice['id']}/checkout"
    form = (await client.post(path, json={"save_card": True})).json()
    assert {"name": "subscription_type", "value": "2"} in form["fields"]
    assert await tell(client, notice(invoice, token=token)) == 200
    return shop, invoice, token


async def next_bill(client: AsyncClient, db: AsyncSession, shop: dict[str, Any]) -> uuid.UUID:
    await shift(db, shop, 40)
    await run_billing(db)
    return uuid.UUID((await money(client))["invoices"][0]["id"])


async def test_a_saved_card_is_charged_once(
    client: AsyncClient, db: AsyncSession, payfast: FakePayFast
) -> None:
    shop, first, token = await with_card(client)
    seen = await client.get("/owner/billing")
    assert seen.json()["subscription"]["has_card"] is True
    assert token not in seen.text
    assert await audit(db, "card_agreed", first["id"]) == 1
    second = await next_bill(client, db, shop)
    job = await db.scalar(select(Job).where(Job.kind == "charge_card", Job.invoice_id == second))
    assert job is not None
    assert job.run_at.date() > local_today()  # the owner hears about it first

    payfast.answer = b"""{"code": 200, "status": "success", "data":
        {"response": true, "message": "Transaction was successful(00)", "pf_payment_id": "777"}}"""

    async def charge() -> None:
        async with get_sessionmaker()() as session:
            await charge_card(session, second)

    await asyncio.gather(charge(), charge())
    assert payfast.charges() == 1
    url, options = payfast.calls[-1]
    assert url == f"https://api.payfast.co.za/subscriptions/{token}/adhoc?testing=true"
    assert b'"amount": 84900' in options["data"]
    bill = (await money(client))["invoices"][0]
    assert (bill["status"], bill["card_charge"]) == ("paid", "paid")

    # PayFast's own message about the same payment adds the fee, and no second payment.
    assert await tell(client, notice(bill, pf_payment_id="777")) == 200
    rows = (await db.scalars(select(Payment).where(Payment.invoice_id == second))).all()
    assert [(p.reference, p.fee_cents, p.problem) for p in rows] == [("777", 1235, None)]
    logged = await db.scalars(select(AuditLog.detail).where(AuditLog.action.like("billing.%")))
    assert token not in str(logged.all())


async def test_a_refused_card(client: AsyncClient, db: AsyncSession, payfast: FakePayFast) -> None:
    shop, _, _ = await with_card(client)
    second = await next_bill(client, db, shop)
    payfast.answer = b'{"code": 400, "status": "failed", "data": {"response": 4, "message": "No"}}'
    await charge_card(db, second)
    await charge_card(db, second)
    assert payfast.charges() == 1  # never again by ourselves
    bill = (await money(client))["invoices"][0]
    assert (bill["status"], bill["card_charge"]) == ("open", "failed")
    assert await db.scalar(
        select(Job.id).where(Job.kind == "owner_card_failed", Job.invoice_id == second)
    )
    assert (await client.post(f"/owner/invoices/{second}/checkout", json={})).status_code == 200


async def test_a_charge_without_an_answer(
    client: AsyncClient, db: AsyncSession, payfast: FakePayFast
) -> None:
    shop, _, _ = await with_card(client)
    second = await next_bill(client, db, shop)
    payfast.answer = TimeoutError()
    await charge_card(db, second)
    await charge_card(db, second)
    assert payfast.charges() == 1
    path = f"/owner/invoices/{second}/checkout"
    assert (await client.post(path, json={})).status_code == 409  # it may still go through

    hour_ago = func.now() - timedelta(hours=1)
    await db.execute(update(Invoice).where(Invoice.id == second).values(updated_at=hour_ago))
    await db.commit()
    owner = await as_admin(client)
    waiting = (await client.get("/admin/payments/to-check")).json()["unknown_charges"]
    assert str(second) in [row["id"] for row in waiting]
    back_to(client, owner)
    assert (await client.post(path, json={})).status_code == 200


async def test_removing_a_card(client: AsyncClient, db: AsyncSession, payfast: FakePayFast) -> None:
    shop, _, token = await with_card(client)
    payfast.answer = OSError()  # PayFast is down: we still forget the card
    assert (await client.delete("/owner/card")).json()["subscription"]["has_card"] is False
    assert payfast.calls[-1][0].endswith(f"/subscriptions/{token}/cancel?testing=true")
    assert (await client.delete("/owner/card")).status_code == 409
    second = await next_bill(client, db, shop)
    await charge_card(db, second)
    assert payfast.charges() == 0

    _, invoice, token = await with_card(client)
    assert (
        await tell(client, notice(invoice, payment_status="CANCELLED", token=token)) == 200
    )  # removed on PayFast's side
    assert (await money(client))["subscription"]["has_card"] is False
    shop, _, _ = await with_card(client)
    await client.post("/owner/subscription/cancel")
    query = select(func.count()).where(
        Subscription.business_id == uuid.UUID(shop["id"]), Subscription.card_token.is_not(None)
    )
    assert await db.scalar(query) == 0


# --- By hand ---


async def test_a_bank_transfer(client: AsyncClient, db: AsyncSession) -> None:
    shop = await live_business(client)
    [invoice] = (await subscribe(client))["invoices"]
    owner = await as_admin(client)
    path = f"/admin/invoices/{invoice['id']}/transfer"
    today = local_today()
    for wrong in (today + timedelta(days=1), today - timedelta(days=1)):
        data = {"received_on": str(wrong), "reference": "SIPHO"}
        assert (await client.post(path, json=data)).status_code == 409
    data = {"received_on": str(today), "reference": "SIPHO"}
    results = await asyncio.gather(*(client.post(path, json=data) for _ in range(2)))
    assert sorted(r.status_code for r in results) == [200, 409]

    async def listed(show: str) -> bool:
        page = (await client.get("/admin/invoices", params={"show": show, "limit": 100})).json()
        return invoice["id"] in [row["id"] for row in page["items"]]

    assert [await listed(show) for show in ("open", "overdue", "paid")] == [False, False, True]
    account = next(
        a for a in (await client.get("/admin/billing")).json() if a["business_id"] == shop["id"]
    )
    assert account["ad_money"]["available_cents"] == 50000

    # The same bank reference comes back next month. That is no duplicate.
    back_to(client, owner)
    second = await next_bill(client, db, shop)
    await as_admin(client)
    again = await client.post(f"/admin/invoices/{second}/transfer", json=data)
    assert again.status_code == 200


async def test_voiding_and_correcting(client: AsyncClient) -> None:
    shop = await live_business(client)
    [invoice] = (await subscribe(client))["invoices"]
    owner = await as_admin(client)
    path = f"/admin/invoices/{invoice['id']}/void"
    assert (await client.post(path, json={"note": "First month free"})).status_code == 200
    assert (await client.post(path, json={"note": "Again"})).status_code == 409

    ad_money = f"/admin/businesses/{shop['id']}/ad-money"
    for cents, note, status in (
        (0, "Nothing", 422),
        (5000, "", 422),
        (5000, "Goodwill", 204),
        (-5001, "Refund", 409),
        (-2000, "Refund", 204),
    ):
        sent = await client.post(ad_money, json={"amount_cents": cents, "note": note})
        assert sent.status_code == status, (cents, note)
    back_to(client, owner)
    data = await money(client)
    assert data["subscription"]["status"] == "active"
    assert data["ad_money"]["available_cents"] == 3000


async def test_owners_reach_only_their_own_bills(client: AsyncClient) -> None:
    shop = await live_business(client)
    [invoice] = (await subscribe(client))["invoices"]
    path = f"/owner/invoices/{invoice['id']}"
    assert (await client.get(path)).json()["reference"] == invoice["reference"]
    await live_business(client)  # now logged in as another owner
    assert (await client.get(path)).status_code == 404
    assert (await client.post(f"{path}/checkout", json={})).status_code == 404
    assert (await money(client))["invoices"] == []
    for admin_path in ("billing", "invoices", "payments/to-check"):
        assert (await client.get(f"/admin/{admin_path}")).status_code == 403
    transfer = {"received_on": str(local_today()), "reference": "Mine"}
    sent = await client.post(f"/admin/invoices/{invoice['id']}/transfer", json=transfer)
    assert sent.status_code == 403
    sent = await client.post(
        f"/admin/businesses/{shop['id']}/ad-money", json={"amount_cents": 100, "note": "Mine"}
    )
    assert sent.status_code == 403
    client.cookies.clear()
    assert (await client.get("/owner/billing")).status_code == 401


# --- Ads only run on money that is paid in ---


async def bare_draft(client: AsyncClient, shop: dict[str, Any], **changes: Any) -> dict[str, Any]:
    response = await client.post(
        "/admin/campaigns", json={"business_id": shop["id"], **body(**changes)}
    )
    result: dict[str, Any] = response.json()
    return result


async def test_ads_wait_for_the_money(client: AsyncClient, payfast: FakePayFast) -> None:
    shop = await live_business(client)
    [invoice] = (await subscribe(client))["invoices"]
    owner = await as_admin(client)
    first = await bare_draft(client, shop, budget_cents=30000)
    refused = await client.post(f"/admin/campaigns/{first['id']}/send")
    assert refused.status_code == 409
    assert "R0.00" in refused.json()["detail"]
    post = await bare_draft(client, shop, kind="post", budget_cents=0)
    assert await send(client, post) == 200  # a post costs nothing

    assert await tell(client, notice(invoice)) == 200
    second = await bare_draft(client, shop, budget_cents=30000)
    # R500 is paid, so only one of two R300 ads fits, even when both are sent at once.
    sent = await asyncio.gather(send(client, first), send(client, second))
    assert sorted(sent) == [200, 409]
    back_to(client, owner)
    assert (await money(client))["ad_money"] == {
        "paid_in_cents": 50000,
        "spent_cents": 0,
        "held_cents": 30000,
        "available_cents": 20000,
    }


async def test_unspent_money_comes_free(client: AsyncClient, db: AsyncSession) -> None:
    shop = await live_business(client)
    owner = await as_admin(client)
    await client.post(
        f"/admin/businesses/{shop['id']}/ad-money", json={"amount_cents": 50000, "note": "Paid in"}
    )
    ad = await bare_draft(client, shop, starts_on=str(local_today()), budget_cents=40000)
    assert await send(client, ad) == 200
    back_to(client, owner)
    [seen] = await own_ads(client)
    assert await answer(client, seen, "approved") == 200

    async def balance() -> tuple[int, int, int]:
        back_to(client, owner)
        now = (await money(client))["ad_money"]
        await as_admin(client)
        return now["spent_cents"], now["held_cents"], now["available_cents"]

    assert await balance() == (0, 40000, 10000)
    await figures(client, ad, local_today(), spend_cents=15000)
    assert await balance() == (15000, 25000, 10000)
    await client.post(f"/admin/campaigns/{ad['id']}/stop")
    assert await balance() == (15000, 0, 35000)
    await figures(client, ad, local_today(), spend_cents=60000)  # Meta can overspend a little
    assert await balance() == (60000, 0, -10000)
    back_to(client, owner)
    assert (await own_ads(client))[0]["spend_cents"] == 60000

    # Approved but stopped before the first day: nothing was spent, also not later.
    await as_admin(client)
    await client.post(
        f"/admin/businesses/{shop['id']}/ad-money", json={"amount_cents": 60000, "note": "More"}
    )
    later = await bare_draft(client, shop, budget_cents=50000)
    assert await send(client, later) == 200
    back_to(client, owner)
    waiting = next(a for a in await own_ads(client) if a["id"] == later["id"])
    assert await answer(client, waiting, "approved") == 200
    await as_admin(client)
    stopped = (await client.post(f"/admin/campaigns/{later['id']}/stop")).json()
    assert stopped["months"] == []
    assert await balance() == (60000, 0, 50000)


async def test_an_overdue_invoice_pauses_new_ads(client: AsyncClient, db: AsyncSession) -> None:
    async def overdue() -> int:
        await log_in(client, "admin@demo.example")
        return int((await client.get("/admin/overview")).json()["invoices_overdue"])

    before = await overdue()
    shop = await live_business(client)
    owner = await as_admin(client)
    await client.post(
        f"/admin/businesses/{shop['id']}/ad-money", json={"amount_cents": 99900, "note": "Paid in"}
    )
    waiting = await bare_draft(client, shop, budget_cents=10000)
    assert await send(client, waiting) == 200
    back_to(client, owner)
    await subscribe(client)
    await shift(db, shop, 7)  # due today
    await as_admin(client)
    second = await bare_draft(client, shop, budget_cents=10000)
    assert await send(client, second) == 200
    await shift(db, shop, 1)
    third = await bare_draft(client, shop, budget_cents=10000)
    assert await send(client, third) == 409
    assert await overdue() == before + 1
    back_to(client, owner)
    assert (await money(client))["invoices"][0]["is_overdue"] is True
    ad = (await own_ads(client))[0]
    assert await answer(client, ad, "approved") == 409
    assert await answer(client, ad, "changes", "Other photo") == 200
    # The free part of Khangela keeps working.
    assert (await client.get(f"/businesses/{shop['slug']}")).status_code == 200
