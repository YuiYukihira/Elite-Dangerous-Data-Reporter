from typing import Annotated

from pydantic import Field, RootModel

from eddr.journal_schemas.carrier_jump import CarrierJump
from eddr.journal_schemas.carrier_stats import CarrierStats
from eddr.journal_schemas.commander import Commander
from eddr.journal_schemas.docked import Docked
from eddr.journal_schemas.fsd_jump import FSDJump
from eddr.journal_schemas.heading import Heading
from eddr.journal_schemas.load_game import LoadGame
from eddr.journal_schemas.loadout import Loadout
from eddr.journal_schemas.location import Location
from eddr.journal_schemas.market import Market
from eddr.journal_schemas.mission_abandoned import MissionAbandoned
from eddr.journal_schemas.mission_accepted import MissionAccepted
from eddr.journal_schemas.mission_completed import MissionCompleted
from eddr.journal_schemas.mission_failed import MissionFailed
from eddr.journal_schemas.music import MusicEntry
from eddr.journal_schemas.redeem_voucher import RedeemVoucher
from eddr.journal_schemas.sell_exploration_data import (
    MultiSellExplorationData,
    SellExplorationData,
)
from eddr.journal_schemas.shutdown import Shutdown
from eddr.journal_schemas.supercruise_entry import SuperCruiseEntry
from eddr.journal_schemas.supercruise_exit import SuperCruiseExit
from eddr.journal_schemas.undocked import Undocked

RawJournalEntry = RootModel[
    Annotated[
        Heading
        | Commander
        | Shutdown
        | Location
        | FSDJump
        | CarrierJump
        | SuperCruiseEntry
        | SuperCruiseExit
        | Docked
        | Undocked
        | CarrierStats
        | Loadout
        | Market
        | LoadGame
        | MusicEntry
        | MissionAccepted
        | MissionAbandoned
        | MissionCompleted
        | MissionFailed
        | RedeemVoucher
        | SellExplorationData
        | MultiSellExplorationData,
        Field(discriminator="event"),
    ]
]
