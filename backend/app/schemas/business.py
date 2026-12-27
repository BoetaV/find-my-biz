import uuid
from datetime import date, datetime, time
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.models.business import (
    BusinessStatus,
    PriceType,
    RegistrationType,
    SecondTradeStatus,
    VerificationStatus,
)
from app.schemas.auth import Name, Phone
from app.schemas.catalog import PlaceOut, PlaceRef, TradeOut, TradeServiceOut

Cents = Annotated[int, Field(ge=1, le=100_000_000)]


def _unique(values: list[str]) -> list[str]:
    return list(dict.fromkeys(values))


Slug = Annotated[str, Field(max_length=120)]
Slugs = Annotated[list[Slug], AfterValidator(_unique)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class FromRow(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ServiceIn(Strict):
    id: uuid.UUID | None = None
    # A job from the list of the trade. Its name in the list then replaces `name`.
    trade_service_id: uuid.UUID | None = None
    name: Annotated[str, StringConstraints(min_length=2, max_length=80)]
    price_type: PriceType
    price_cents: Cents | None = None
    per_hour: bool = False
    callout_fee_cents: Annotated[int, Field(ge=0, le=100_000_000)] | None = None
    duration_minutes: Annotated[int, Field(ge=15, le=720, multiple_of=15)] = 60
    # Shown large at the top of the page.
    featured: bool = False

    @model_validator(mode="after")
    def price_matches_type(self) -> Self:
        if (self.price_type is PriceType.quote) != (self.price_cents is None):
            raise ValueError("Give a price, or choose quote and leave the price out")
        if self.per_hour and self.price_cents is None:
            raise ValueError("A price per hour needs a price")
        return self


class HoursIn(Strict):
    weekday: Annotated[int, Field(ge=0, le=6)]
    opens: time
    closes: time

    @model_validator(mode="after")
    def in_order(self) -> Self:
        if self.opens.tzinfo or self.closes.tzinfo or self.opens >= self.closes:
            raise ValueError("Closing time must be after opening time")
        return self


class RegistrationIn(Strict):
    type: RegistrationType
    registration_number: Annotated[str, StringConstraints(min_length=2, max_length=40)]


class ProfileIn(Strict):
    name: Name
    description: Annotated[str, StringConstraints(max_length=600)] = ""
    whatsapp_phone: Phone
    bookings_at_once: Annotated[int, Field(ge=1, le=50)] = 1
    trade: Slug
    # Works only after an admin has approved it.
    second_trade: Slug | None = None
    other_jobs: bool = True
    areas: Annotated[Slugs, Field(min_length=1, max_length=30)]
    services: Annotated[list[ServiceIn], Field(max_length=20)] = []
    hours: Annotated[list[HoursIn], Field(max_length=7)] = []
    registrations: Annotated[list[RegistrationIn], Field(max_length=4)] = []

    @model_validator(mode="after")
    def no_repeats(self) -> Self:
        if len({h.weekday for h in self.hours}) != len(self.hours):
            raise ValueError("Give each day once")
        if len({r.type for r in self.registrations}) != len(self.registrations):
            raise ValueError("Give each registration once")
        if self.second_trade == self.trade:
            raise ValueError("The second trade must be another one")
        if sum(s.featured for s in self.services) > 1:
            raise ValueError("Only one service can stand at the top")
        listed = [s.trade_service_id for s in self.services if s.trade_service_id]
        if len(set(listed)) != len(listed):
            raise ValueError("Give each service once")
        return self


class PhotoOut(FromRow):
    id: uuid.UUID
    width: int
    height: int


class ServiceOut(FromRow):
    id: uuid.UUID
    trade_service_id: uuid.UUID | None
    name: str
    price_type: PriceType
    price_cents: int | None
    per_hour: bool
    callout_fee_cents: int | None
    duration_minutes: int
    featured: bool
    # A picture of what the service is about. It is not a photo of a job they did.
    photo: PhotoOut | None


class HoursOut(FromRow):
    weekday: int
    opens: time
    closes: time


class RegistrationOut(FromRow):
    id: uuid.UUID
    type: RegistrationType
    registration_number: str
    status: VerificationStatus
    expires_on: date | None


class VerifiedOut(BaseModel):
    """What an admin checked, and when. Safe to show in public."""

    type: RegistrationType
    checked_on: date


class BusinessListItem(FromRow):
    id: uuid.UUID
    slug: str
    name: str
    status: BusinessStatus
    is_demo: bool
    trades: list[TradeOut]
    second_trade: TradeOut | None
    second_trade_status: SecondTradeStatus | None
    areas: list[PlaceRef]


class OwnBusinessOut(BusinessListItem):
    main_trade: TradeOut
    other_jobs: bool
    description: str
    whatsapp_phone: str | None
    bookings_at_once: int
    review_note: str | None
    # After approval the name and the main trade stay as we checked them.
    name_locked: bool
    services: list[ServiceOut]
    hours: list[HoursOut]
    photos: list[PhotoOut]
    logo: PhotoOut | None
    flyer: PhotoOut | None
    registrations: list[RegistrationOut]
    # Parts still needed before the listing can be sent for approval.
    missing: list[Literal["whatsapp", "services", "hours"]]


class AdminBusinessOut(OwnBusinessOut):
    owner_name: str
    owner_email: str
    owner_phone: str


class BusinessPage(BaseModel):
    total: int
    items: list[BusinessListItem]


class StatusIn(Strict):
    status: BusinessStatus
    note: Annotated[str, StringConstraints(max_length=500)] = ""


class SecondTradeIn(Strict):
    approved: bool


class TradeServiceIn(Strict):
    """A service that owners typed themselves, to add to the list of a trade."""

    trade: Slug
    name: Annotated[str, StringConstraints(min_length=2, max_length=80)]


class RegistrationCheckIn(Strict):
    verified: bool
    expires_on: date | None = None


class RatingOut(BaseModel):
    """Always shown together: an average means little without the number of reviews."""

    average: float
    count: int


class PublicReviewOut(BaseModel):
    name: str
    rating: int
    text: str
    written_at: datetime
    reply: str | None


class PublicBusinessOut(FromRow):
    slug: str
    name: str
    description: str
    whatsapp_phone: str | None
    is_demo: bool
    trades: list[TradeOut]
    areas: list[PlaceRef]
    services: list[ServiceOut]
    # Whether customers can ask for a job that is not in `services`.
    other_jobs: bool
    hours: list[HoursOut]
    photos: list[PhotoOut]
    logo: PhotoOut | None
    # Their price list or advert.
    flyer: PhotoOut | None
    verified: list[VerifiedOut]
    rating: RatingOut | None
    # The newest ones.
    reviews: list[PublicReviewOut]
    # Whether customers can choose to get booking messages on WhatsApp.
    whatsapp_updates: bool


class BusinessCard(BaseModel):
    slug: str
    name: str
    is_demo: bool
    areas: list[str]
    photo: PhotoOut | None
    logo: PhotoOut | None
    whatsapp_phone: str | None
    from_price_cents: int | None
    # The service that was searched for, with the price of this business.
    service: ServiceOut | None
    verified: list[VerifiedOut]
    rating: RatingOut | None


class TradeCount(TradeOut):
    # Live businesses of this trade that work in the place.
    count: int


class CategoryCount(TradeOut):
    trades: list[TradeCount]


class PlaceTradesOut(BaseModel):
    """The trades a customer can find in one town or suburb."""

    place: PlaceOut
    categories: list[CategoryCount]


class SearchOut(BaseModel):
    trade: TradeOut
    place: PlaceOut
    # The chosen service, and all that the businesses in this place offer.
    service: TradeServiceOut | None
    services: list[TradeServiceOut]
    total: int
    businesses: list[BusinessCard]
    # Towns that do have this trade, filled in only when nothing was found.
    nearby: list[PlaceRef]
    # False when a search engine should skip the page: nothing real to show.
    indexable: bool


class SitemapBusiness(FromRow):
    slug: str
    updated_at: datetime


class SitemapPage(BaseModel):
    trade: str
    place: str


class SitemapOut(BaseModel):
    businesses: list[SitemapBusiness]
    pages: list[SitemapPage]
