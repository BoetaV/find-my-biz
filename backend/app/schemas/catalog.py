import uuid

from pydantic import BaseModel, ConfigDict


class TradeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    name: str


class TradeServiceOut(TradeOut):
    id: uuid.UUID


class TradeWithServices(TradeOut):
    services: list[TradeServiceOut]


class TradeCategoryOut(TradeOut):
    trades: list[TradeWithServices]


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
