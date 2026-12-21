import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import Admin, OwnBusiness, Owner, client_ip, require_role
from app.core.config import get_settings
from app.core.db import Db
from app.models import Role
from app.schemas.booking import CustomerBookingOut, TokenIn
from app.schemas.review import (
    AboutThisText,
    AdminReviewOut,
    AdminReviewPage,
    OwnerReviewOut,
    OwnerReviewPage,
    ReplyIn,
    ReportReviewIn,
    ReviewDecisionIn,
    ReviewIn,
)
from app.services import bookings, rate_limit, reviews

router = APIRouter(tags=["reviews"])
owner_router = APIRouter(prefix="/owner/reviews", tags=["owner"])
admin_router = APIRouter(
    prefix="/admin/reviews", tags=["admin"], dependencies=[Depends(require_role(Role.admin))]
)

Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


# The private token travels in the body, because addresses end up in access logs.
@router.post("/bookings/review", operation_id="saveReview")
async def save_review(data: ReviewIn, request: Request, db: Db) -> CustomerBookingOut:
    limit = get_settings().booking_attempts_per_ip
    await rate_limit.hit(db, "review-ip", client_ip(request), limit)
    return await bookings.review_by_customer(db, data.token, data.rating, data.text)


@router.post("/bookings/review/remove", operation_id="removeReview")
async def remove_review(data: TokenIn, db: Db) -> CustomerBookingOut:
    return await bookings.remove_review_by_customer(db, data.token)


@owner_router.get("", operation_id="listOwnReviews")
async def list_own_reviews(
    business: OwnBusiness, db: Db, limit: Limit = 25, offset: Offset = 0
) -> OwnerReviewPage:
    return await reviews.list_for_owner(db, business, limit, offset)


@owner_router.post("/{review_id}/reply", operation_id="replyToReview")
async def reply_to_review(
    review_id: uuid.UUID, data: ReplyIn, owner: Owner, business: OwnBusiness, db: Db
) -> OwnerReviewOut:
    return await reviews.reply(db, owner, business, review_id, data.written_at, data.reply)


@owner_router.post("/{review_id}/report", operation_id="reportReview")
async def report_review(
    review_id: uuid.UUID, data: ReportReviewIn, owner: Owner, business: OwnBusiness, db: Db
) -> OwnerReviewOut:
    return await reviews.report(db, owner, business, review_id, data.written_at, data.reason)


@admin_router.get("", operation_id="listReviews")
async def list_reviews(
    db: Db, view: reviews.View = "reported", limit: Limit = 25, offset: Offset = 0
) -> AdminReviewPage:
    return await reviews.list_for_admin(db, view, limit, offset)


@admin_router.post("/{review_id}/decision", operation_id="decideReview")
async def decide_review(
    review_id: uuid.UUID, data: ReviewDecisionIn, admin: Admin, db: Db
) -> AdminReviewOut:
    return await reviews.decide(db, admin, review_id, data.written_at, data.hidden_for)


@admin_router.post("/{review_id}/remove-reply", operation_id="removeReviewReply")
async def remove_review_reply(
    review_id: uuid.UUID, data: AboutThisText, admin: Admin, db: Db
) -> AdminReviewOut:
    return await reviews.remove_reply(db, admin, review_id, data.written_at)
