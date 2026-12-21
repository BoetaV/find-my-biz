import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AwareDatetime, Field, StringConstraints

from app.models.review import HiddenFor
from app.schemas.booking import Token
from app.schemas.business import FromRow, RatingOut, Strict


class ReviewIn(Strict):
    token: Token
    rating: Annotated[int, Field(ge=1, le=5)]
    text: Annotated[str, StringConstraints(max_length=600)] = ""


class OwnerReviewOut(FromRow):
    id: uuid.UUID
    rating: int
    text: str
    name: str
    reference: str
    written_at: datetime
    reply: str | None
    report: str | None
    checked_at: datetime | None
    hidden_for: HiddenFor | None


class OwnerReviewPage(FromRow):
    total: int
    rating: RatingOut | None
    items: list[OwnerReviewOut]


class AdminReviewOut(OwnerReviewOut):
    business_name: str
    business_slug: str
    is_demo: bool


class AdminReviewPage(FromRow):
    total: int
    items: list[AdminReviewOut]


class AboutThisText(Strict):
    # The text that was on the screen. A changed review has to be read again first.
    written_at: AwareDatetime


class ReplyIn(AboutThisText):
    # Empty takes the reply away.
    reply: Annotated[str, StringConstraints(max_length=500)]


class ReportReviewIn(AboutThisText):
    reason: Annotated[str, StringConstraints(min_length=3, max_length=300)]


class ReviewDecisionIn(AboutThisText):
    # None keeps the review public, or puts it back.
    hidden_for: HiddenFor | None
