"""Ads and posts, the owner's approval, monthly figures and reports."""

import uuid
from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import Field, StringConstraints, model_validator

from app.models.marketing import CampaignKind, Channel, Theme
from app.schemas.business import FromRow, PhotoOut, Strict
from app.schemas.marketing import CampaignCounts, CampaignResult

# An owner's own link has no approval, dates or money. See services/links.py.
AdKind = Literal[CampaignKind.ad, CampaignKind.post]
Rand = Annotated[int, Field(ge=0, le=100_000_000)]
Count = Annotated[int, Field(ge=0, le=100_000_000)]
Sentence = Annotated[str, StringConstraints(min_length=2, max_length=300)]


class CampaignState(StrEnum):
    draft = "draft"
    sent = "sent"
    changes = "changes"
    planned = "planned"
    running = "running"
    ended = "ended"
    stopped = "stopped"


class CampaignEdit(Strict):
    name: Annotated[str, StringConstraints(min_length=2, max_length=80)]
    channel: Channel
    kind: AdKind = CampaignKind.ad
    theme: Theme = Theme.problem
    message: Annotated[str, StringConstraints(max_length=600)] = ""
    photo_id: uuid.UUID | None = None
    starts_on: date
    ends_on: date
    budget_cents: Rand = 0

    @model_validator(mode="after")
    def fits_together(self) -> Self:
        if self.starts_on > self.ends_on:
            raise ValueError("The end must not be before the start")
        if self.kind is CampaignKind.post and self.budget_cents:
            raise ValueError("A post is free. Choose an ad to spend money")
        return self


class CampaignIn(CampaignEdit):
    business_id: uuid.UUID


class FiguresIn(Strict):
    month: date
    spend_cents: Rand
    reach: Count | None = None
    link_clicks: Count | None = None


class FiguresOut(FromRow):
    month: date
    spend_cents: int
    reach: int | None
    link_clicks: int | None


class OwnerCampaignOut(FromRow):
    """What the owner approves. They pay for the ads, so they see what each one cost."""

    id: uuid.UUID
    name: str
    channel: Channel
    kind: AdKind
    theme: Theme
    message: str
    photo: PhotoOut | None
    starts_on: date
    ends_on: date
    budget_cents: int
    spend_cents: int
    state: CampaignState
    sent_at: datetime | None
    approved_at: datetime | None
    owner_note: str


class CampaignOut(OwnerCampaignOut, CampaignCounts):
    code: str
    business_id: uuid.UUID
    business_name: str
    business_slug: str
    is_demo: bool
    can_edit: bool
    figures: list[FiguresOut]
    # Months that figures can be entered for.
    months: list[date]
    # Empty while there is no confirmed booking.
    cost_per_booking_cents: int | None


class CampaignPage(FromRow):
    total: int
    items: list[CampaignOut]


class AnswerIn(Strict):
    answer: Literal["approved", "changes"]
    note: Annotated[str, StringConstraints(max_length=300)] = ""
    # Which version the owner saw. An answer to an older one is refused.
    sent_at: datetime

    @model_validator(mode="after")
    def says_what_to_change(self) -> Self:
        if self.answer == "changes" and len(self.note) < 2:
            raise ValueError("Say what to change")
        return self


class CalendarItem(FromRow):
    id: uuid.UUID
    name: str
    business_name: str
    is_demo: bool
    kind: AdKind
    theme: Theme
    channel: Channel
    starts_on: date
    ends_on: date
    state: CampaignState


class ReportAd(CampaignResult):
    spend_cents: int
    reach: int | None
    link_clicks: int | None


class ReportOut(CampaignCounts):
    business_name: str
    month: date
    ads: list[ReportAd]
    spend_cents: int
    # Bookings that came from paid ads only.
    ad_bookings: int
    # Empty while there is no confirmed booking.
    cost_per_booking_cents: int | None
    worked: str
    next_change: str
    published_at: datetime | None


class AdminReportOut(FromRow):
    report: ReportOut
    can_publish: bool


class ReportIn(Strict):
    worked: Sentence
    next_change: Sentence
    publish: bool = False


class ReportRow(FromRow):
    business_id: uuid.UUID
    business_name: str
    is_demo: bool
    state: Literal["to_write", "draft", "published"]
