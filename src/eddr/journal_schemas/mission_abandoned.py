from typing import Literal

from eddr.journal_schemas.base import JournalEntryBase, JournalEntryKind


class MissionAbandoned(JournalEntryBase):
    event: Literal[JournalEntryKind.MissionAbandoned] = (
        JournalEntryKind.MissionAbandoned
    )
    MissionID: int
