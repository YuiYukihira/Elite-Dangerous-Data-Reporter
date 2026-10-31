import enum
from datetime import datetime

from pydantic import BaseModel, Field


class JournalEntryKind(str, enum.Enum):
    Heading = "Fileheader"
    Commander = "Commander"
    Shutdown = "Shutdown"
    Location = "Location"
    FSDJump = "FSDJump"
    CarrierJump = "CarrierJump"
    SuperCruiseEntry = "SuperCruiseEntry"
    SuperCruiseExit = "SuperCruiseExit"
    Docked = "Docked"
    Undocked = "Undocked"
    CarrierStats = "CarrierStats"
    Loadout = "Loadout"
    Market = "Market"
    LoadGame = "LoadGame"
    Music = "Music"
    MissionAccepted = "MissionAccepted"
    MissionAbandoned = "MissionAbandoned"
    MissionCompleted = "MissionCompleted"
    MissionFailed = "MissionFailed"
    RedeemVoucher = "RedeemVoucher"
    SellExplorationData = "SellExplorationData"
    MultiSellExplorationData = "MultiSellExplorationData"


class JournalEntryBase(BaseModel):
    timestamp: datetime


class ActiveState(BaseModel):
    State: str


class PendingState(BaseModel):
    State: str
    Trend: float


class Faction(BaseModel):
    Name: str
    FactionState: str
    Government: str
    Influence: float
    Allegiance: str
    Happiness: str
    ActiveStates: list[ActiveState] | None = Field(default=None)
    PendingStates: list[PendingState] | None = Field(default=None)
