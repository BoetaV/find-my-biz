import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi import status as http

from app.api.deps import Admin, OwnBusiness, Owner, require_role
from app.core.db import Db
from app.integrations.payments import NotTrustedError, get_provider
from app.models import Role
from app.schemas.billing import (
    AccountOut,
    AdminInvoiceOut,
    AdMoneyIn,
    BillingOut,
    CheckoutIn,
    CheckoutOut,
    InvoiceDetail,
    InvoiceFilter,
    InvoicePage,
    NoteIn,
    PlanIn,
    PlanOut,
    ToCheckOut,
    TransferIn,
)
from app.services import billing, billing_admin

MAX_NOTICE_BYTES = 20_000

router = APIRouter(tags=["billing"])
owner_router = APIRouter(prefix="/owner", tags=["owner"])
admin_router = APIRouter(
    prefix="/admin", tags=["admin"], dependencies=[Depends(require_role(Role.admin))]
)


@router.get("/plans", operation_id="listPlans")
async def list_plans() -> list[PlanOut]:
    return billing.plans()


@router.post("/payments/payfast", include_in_schema=False)
async def payfast_notice(request: Request, db: Db) -> Response:
    """PayFast calls this after a payment. Any answer but 200 makes it try again later."""
    provider = get_provider()
    if provider is None:
        raise HTTPException(http.HTTP_404_NOT_FOUND)
    body = b""
    async for part in request.stream():
        body += part
        if len(body) > MAX_NOTICE_BYTES:
            raise HTTPException(http.HTTP_413_CONTENT_TOO_LARGE)
    try:
        await billing.take_notice(db, provider, body)
    except NotTrustedError as exc:
        raise HTTPException(http.HTTP_400_BAD_REQUEST, "Not accepted") from exc
    return Response()


# --- Owner ---


@owner_router.get("/billing", operation_id="getBilling")
async def get_billing(business: OwnBusiness, db: Db) -> BillingOut:
    return await billing.for_owner(db, business)


@owner_router.post("/subscription", operation_id="choosePlan")
async def choose_plan(data: PlanIn, owner: Owner, business: OwnBusiness, db: Db) -> BillingOut:
    return await billing.choose_plan(db, owner, business, data)


@owner_router.post("/subscription/cancel", operation_id="cancelPlan")
async def cancel_plan(owner: Owner, business: OwnBusiness, db: Db) -> BillingOut:
    return await billing.cancel(db, owner, business)


@owner_router.delete("/card", operation_id="removeCard")
async def remove_card(owner: Owner, business: OwnBusiness, db: Db) -> BillingOut:
    return await billing.remove_card(db, owner, business)


@owner_router.get("/invoices/{invoice_id}", operation_id="getOwnInvoice")
async def get_own_invoice(invoice_id: uuid.UUID, business: OwnBusiness, db: Db) -> InvoiceDetail:
    return await billing.invoice_for_owner(db, business, invoice_id)


@owner_router.post("/invoices/{invoice_id}/checkout", operation_id="payInvoice")
async def pay_invoice(
    invoice_id: uuid.UUID, data: CheckoutIn, owner: Owner, business: OwnBusiness, db: Db
) -> CheckoutOut:
    return await billing.checkout(db, owner, business, invoice_id, save_card=data.save_card)


# --- Admin ---


@admin_router.get("/billing", operation_id="listAccounts")
async def list_accounts(db: Db) -> list[AccountOut]:
    return await billing_admin.accounts(db)


@admin_router.get("/invoices", operation_id="listInvoices")
async def list_invoices(
    db: Db,
    show: InvoiceFilter | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> InvoicePage:
    return await billing_admin.list_invoices(db, show, limit, offset)


@admin_router.post("/invoices/{invoice_id}/transfer", operation_id="recordTransfer")
async def record_transfer(
    invoice_id: uuid.UUID, data: TransferIn, admin: Admin, db: Db
) -> AdminInvoiceOut:
    return await billing_admin.record_transfer(db, admin, invoice_id, data)


@admin_router.post("/invoices/{invoice_id}/void", operation_id="voidInvoice")
async def void_invoice(
    invoice_id: uuid.UUID, data: NoteIn, admin: Admin, db: Db
) -> AdminInvoiceOut:
    return await billing_admin.void_invoice(db, admin, invoice_id, data.note)


@admin_router.get("/payments/to-check", operation_id="listPaymentsToCheck")
async def list_payments_to_check(db: Db) -> ToCheckOut:
    return await billing_admin.to_check(db)


@admin_router.post("/payments/{payment_id}/resolve", operation_id="resolvePayment")
async def resolve_payment(payment_id: uuid.UUID, data: NoteIn, admin: Admin, db: Db) -> ToCheckOut:
    return await billing_admin.resolve_payment(db, admin, payment_id, data.note)


@admin_router.post(
    "/businesses/{business_id}/ad-money",
    status_code=http.HTTP_204_NO_CONTENT,
    operation_id="correctAdMoney",
)
async def correct_ad_money(business_id: uuid.UUID, data: AdMoneyIn, admin: Admin, db: Db) -> None:
    await billing_admin.correct_ad_money(db, admin, business_id, data)
