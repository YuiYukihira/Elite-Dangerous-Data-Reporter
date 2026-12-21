from typing import Literal

from pydantic import BaseModel, Field

from eddr.journal_schemas.base import JournalEntryBase, JournalEntryKind


class Outfitting(JournalEntryBase):
    event: Literal[JournalEntryKind.Outfitting] = JournalEntryKind.Outfitting
    MarketID: int
    StationName: str
    StarSystem: str


class OutfittingItem(BaseModel):
    id: int
    Name: str
    BuyPrice: int
    BuyMercCoinsPrice: int | None = Field(default=None)


class OutfittingFileEntry(Outfitting):
    Items: list[OutfittingItem]
