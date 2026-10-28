import enum
import os
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, RootModel, TypeAdapter
from sqlalchemy import Dialect
from sqlmodel import JSON, Field, SQLModel, TypeDecorator, create_engine

from eddr.journal_schemas.loadout import Loadout
from eddr.utils import get_app_dir

db_path = os.path.join(get_app_dir(), "eddr.db")
db_exists = os.path.exists(db_path)
if not os.path.exists(get_app_dir()):
    os.makedirs(get_app_dir())
engine = create_engine(f"sqlite:///{db_path}")


class PydanticJSON(TypeDecorator):
    impl = JSON
    cache_ok = True

    def __init__(self, pydantic_type: Any, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.pydantic_type = pydantic_type
        self.adapter = TypeAdapter(pydantic_type)

    def process_bind_param(self, value: Any | None, dialect: Dialect) -> Any:
        if value is None:
            return None

        return self.adapter.dump_python(value, mode="json")

    def process_result_value(self, value: Any | None, dialect: Dialect) -> Any | None:
        if value is None:
            return None

        return self.adapter.validate_python(value)


class JournalFile(SQLModel, table=True):
    filename: str = Field(primary_key=True)
    active: bool
    fid: str
    last_read_offest: int


class CMDRLocationKind(str, enum.Enum):
    SuperCruise = "SuperCruise"
    Station = "Station"
    Carrier = "Carrier"
    Unknown = "Unknown"


class CMDRLocationUnknown(BaseModel):
    location_type: Literal[CMDRLocationKind.Unknown] = CMDRLocationKind.Unknown


class CMDRLocationBase(BaseModel):
    system_name: str
    system_address: int
    system_coords: tuple[float, float, float]


class CMDRLocationSuperCruise(CMDRLocationBase):
    location_type: Literal[CMDRLocationKind.SuperCruise] = CMDRLocationKind.SuperCruise


class CMDRLocationStation(CMDRLocationBase):
    location_type: Literal[CMDRLocationKind.Station] = CMDRLocationKind.Station
    name: str
    market_id: int
    controlling_faction: str = Field(default="")


class CMDRLocationCarrier(CMDRLocationBase):
    location_type: Literal[CMDRLocationKind.Carrier] = CMDRLocationKind.Carrier
    callsign: str
    market_id: int


CMDRLocation = RootModel[
    Annotated[
        CMDRLocationSuperCruise
        | CMDRLocationStation
        | CMDRLocationCarrier
        | CMDRLocationUnknown,
        Field(discriminator="location_type"),
    ]
]


class CMDRStatus(SQLModel, table=True):
    fid: str = Field(primary_key=True)
    name: str
    location: CMDRLocation = Field(sa_type=PydanticJSON(CMDRLocation))
    current_ship_slef: Loadout = Field(sa_type=PydanticJSON(Loadout))
    last_updated: datetime
    silent: bool = Field(default=False)
    gameversion: str
    gamebuild: str
    horizons: bool
    odyssey: bool


class Carrier(SQLModel, table=True):
    market_id: int = Field(primary_key=True)
    callsign: str
    name: str


class TradeProfit(BaseModel):
    commodity: str
    amount: int
    profit: int


class SpaceCombatZone(BaseModel):
    difficulty: Literal["Low", "Medium", "High"]
    capital_ship: bool
    spec_ops: bool
    captain: bool
    propaganda: bool


class GroundCombatZone(BaseModel):
    difficulty: Literal["Low", "Medium", "High"]
    settlement: str


class BGSFaction(BaseModel):
    name: str
    mission_inf: dict[int, int] = Field(default={1: 0, 2: 0, 3: 0, 4: 0, 5: 0})
    bvs: int = Field(default=0)
    carto: int = Field(default=0)
    trade: list[TradeProfit] = Field(default=[])
    fails: int = Field(default=0)
    cbs: int = Field(default=0)
    sczs: list[SpaceCombatZone] = Field(default=[])
    gczs: list[GroundCombatZone] = Field(default=[])


class BGSRecord(SQLModel, table=True):
    system_id: int = Field(primary_key=True)
    system_name: str
    last_updated: datetime
    factions: dict[str, BGSFaction] = Field(
        sa_type=PydanticJSON(dict[str, BGSFaction]), default={}
    )


class Mission(SQLModel, table=True):
    mission_id: int = Field(primary_key=True)
    faction_name: str
    system_address: int
    system_name: str
