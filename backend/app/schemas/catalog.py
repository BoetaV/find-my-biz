from pydantic import BaseModel, ConfigDict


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
