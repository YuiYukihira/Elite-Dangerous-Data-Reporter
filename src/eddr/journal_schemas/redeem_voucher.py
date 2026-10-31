import enum
from typing import Literal

from pydantic import BaseModel, Field

from eddr.journal_schemas.base import JournalEntryBase, JournalEntryKind


class VoucherFaction(BaseModel):
    Faction: str
    Amount: int


class RedeemVoucher(JournalEntryBase):
    event: Literal[JournalEntryKind.RedeemVoucher] = JournalEntryKind.RedeemVoucher
    Type: str
    Amount: int | None = Field(default=None)
    Faction: str | None = Field(default=None)
    Factions: list[VoucherFaction] | None = Field(default=None)
