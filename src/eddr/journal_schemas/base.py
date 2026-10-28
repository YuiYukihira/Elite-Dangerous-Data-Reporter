import enum
from datetime import datetime

from pydantic import BaseModel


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
