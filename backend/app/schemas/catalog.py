import uuid

from pydantic import BaseModel, ConfigDict

from app.models.business import BusinessStatus


class TradeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    name: str


class TradeCategoryOut(TradeOut):
    trades: list[TradeOut]


class PlaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    name: str
    kind: str
    aliases: list[str]
    parent_name: str | None


class PlaceRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    name: str


class BusinessOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    name: str
    status: BusinessStatus
    is_demo: bool
    trades: list[TradeOut]
    areas: list[PlaceRef]
