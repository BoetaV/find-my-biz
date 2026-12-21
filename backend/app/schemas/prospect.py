import uuid
from datetime import date
from typing import Annotated, Self

from pydantic import StringConstraints, model_validator

from app.models.prospect import OPEN_STAGES, ProspectConsent, ProspectSource, ProspectStage
from app.schemas.auth import Name, Phone
from app.schemas.business import FromRow, Strict
from app.schemas.catalog import PlaceRef, TradeOut


class ProspectIn(Strict):
    business_name: Name
    trade: str
    town: str
    contact_name: Annotated[str, StringConstraints(max_length=120)] = ""
    phone: Phone
    source: ProspectSource
    found_on: date
    consent: ProspectConsent = ProspectConsent.unknown
    consent_note: Annotated[str, StringConstraints(max_length=300)] = ""
    next_action_on: date | None = None
    notes: Annotated[str, StringConstraints(max_length=1000)] = ""
    is_busy: bool = False
    no_online_booking: bool = False
    stage: ProspectStage = ProspectStage.identified

    @model_validator(mode="after")
    def complete(self) -> Self:
        if self.stage in OPEN_STAGES and self.next_action_on is None:
            raise ValueError("Give the date of the next step")
        if self.consent is ProspectConsent.given and not self.consent_note:
            raise ValueError("Say how and when they agreed")
        return self


class ProspectOut(FromRow):
    id: uuid.UUID
    business_name: str
    trade: TradeOut
    town: PlaceRef
    contact_name: str
    phone: str
    source: ProspectSource
    found_on: date
    consent: ProspectConsent
    consent_on: date | None
    consent_note: str
    next_action_on: date | None
    notes: str
    is_busy: bool
    no_online_booking: bool
    stage: ProspectStage
    # 0 to 100: who to visit first.
    score: int
    is_due: bool


class ProspectPage(FromRow):
    total: int
    items: list[ProspectOut]


class NameCount(FromRow):
    name: str
    count: int


class StageCount(FromRow):
    stage: ProspectStage
    count: int


class CoverageRow(FromRow):
    town: str
    # In the order of `core_trades`.
    counts: list[int]


class MissedSearch(FromRow):
    trade: str
    place: str
    count: int


class TypedService(FromRow):
    """A service that owners typed themselves, because the list of their trade does not have it."""

    trade: str
    trade_slug: str
    name: str
    count: int


class WhatsappUse(FromRow):
    """Automatic booking messages this month."""

    sent: int
    limit: int
    not_delivered: int


class OverviewOut(FromRow):
    due_today: int
    # Ads an owner wants changed, and reports for last month that are not published yet.
    ads_to_change: int
    reports_to_write: int
    invoices_overdue: int
    # Money that arrived but does not fit, or a card charge without an answer.
    payments_to_check: int
    reviews_reported: int
    second_trades: int
    whatsapp: WhatsappUse | None
    stages: list[StageCount]
    towns: list[NameCount]
    core_trades: list[str]
    coverage: list[CoverageRow]
    coverage_target: int
    missed_searches: list[MissedSearch]
    typed_services: list[TypedService]
