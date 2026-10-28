from typing import Literal

from eddr.journal_schemas.base import JournalEntryBase, JournalEntryKind


class MissionFailed(JournalEntryBase):
    event: Literal[JournalEntryKind.MissionFailed] = JournalEntryKind.MissionFailed
    MissionID: int
