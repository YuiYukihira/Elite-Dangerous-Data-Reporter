from typing import Literal

from eddr.journal_schemas.base import JournalEntryBase, JournalEntryKind


class SellExplorationData(JournalEntryBase):
    event: Literal[JournalEntryKind.SellExplorationData] = (
        JournalEntryKind.SellExplorationData
    )
    TotalEarnings: int


class MultiSellExplorationData(JournalEntryBase):
    event: Literal[JournalEntryKind.MultiSellExplorationData] = (
        JournalEntryKind.MultiSellExplorationData
    )
    TotalEarnings: int
