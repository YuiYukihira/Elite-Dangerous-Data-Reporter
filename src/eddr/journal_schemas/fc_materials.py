from typing import Literal

from pydantic import BaseModel

from eddr.journal_schemas.base import JournalEntryBase, JournalEntryKind


class FCMaterials(JournalEntryBase):
    event: Literal[JournalEntryKind.FCMaterials] = JournalEntryKind.FCMaterials
    MarketID: int
    CarrierName: str
    CarrierID: str


class FCMaterialsItem(BaseModel):
    id: int
    Name: str
    Price: int
    Stock: int
    Demand: int


class FCMaterialsFileEntry(FCMaterials):
    Items: list[FCMaterialsItem]
