from typing import Literal

from pydantic import BaseModel

from eddr.journal_schemas.base import JournalEntryBase, JournalEntryKind


class Shipyard(JournalEntryBase):
    event: Literal[JournalEntryKind.Shipyard] = JournalEntryKind.Shipyard
    MarketID: int
    StationName: str
    StarSystem: str


class ShipyardItem(BaseModel):
    ShipType: str


class ShipyardFileEntry(Shipyard):
    PriceList: list[ShipyardItem]
    AllowCobraMkIV: bool
