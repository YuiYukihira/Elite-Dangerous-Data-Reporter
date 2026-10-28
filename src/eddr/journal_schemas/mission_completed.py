from typing import Literal

from pydantic import BaseModel

from eddr.journal_schemas.base import JournalEntryBase, JournalEntryKind


class InfluenceEffect(BaseModel):
    SystemAddress: int
    Influence: str


class FactionEffect(BaseModel):
    Faction: str
    Influence: list[InfluenceEffect]


class MissionCompleted(JournalEntryBase):
    event: Literal[JournalEntryKind.MissionCompleted] = (
        JournalEntryKind.MissionCompleted
    )
    MissionID: int
    FactionEffects: list[FactionEffect]
