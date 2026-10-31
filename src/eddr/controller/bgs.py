from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import requests
from pydantic import BaseModel
from sqlmodel import Session, select

from eddr.db import (
    BGSAction,
    BgsActionKind,
    BGSEvent,
    BVsRedeemed,
    CartoSold,
    CMDRLocationKind,
    CMDRStatus,
    GalaxyTick,
    SystemTick,
    engine,
)
from eddr.journal_reader import JournalEntry
from eddr.journal_schemas.base import JournalEntryKind
from eddr.view import BGSDetailedView

if TYPE_CHECKING:
    from eddr.controller import Controller


# We can be lazy with this, anyone who does 1T deserves to see 1000B
def human_number(n: int) -> str:
    if abs(n) >= 1_000_000_000:
        return f"{n / 1_000_000_000:.1f}B"
    elif abs(n) >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    elif abs(n) >= 1_000:
        return f"{n / 1_000:.1f}K"
    else:
        return str(n)


class BGSFactionReport(BaseModel):
    BVs: int = 0
    Carto: int = 0


class BGSReport(BaseModel):
    system: str
    factions: dict[str, BGSFactionReport] = {}

    def to_str(self) -> str:
        lines = [f"\x1b[37;1m{self.system}\x1b[0m"]
        for faction, report in self.factions.items():
            strings = []
            strings.append(f"\x1b[33;1m{faction}\x1b[0m")
            if report.BVs != 0:
                strings.append(
                    f"\x1b[31mBVs\x1b[0m \x1b[32m{human_number(report.BVs)}\x1b[0m"
                )
            if report.Carto != 0:
                strings.append(
                    f"\x1b[31mCarto\x1b[0m {human_number(report.Carto)}\x1b[0m"
                )
            lines.append(" ".join(strings) + "\n")
        return f"```ansi\n{'\n'.join(lines)}\n```"


class BGSController:
    def __init__(self, parent: "Controller"):
        self.parent = parent
        self.view = self.parent.view.bgs_view
        self.detailed_view: BGSDetailedView | None = None

        self.view.quick_generate_button.configure(command=self.make_quick_report)
        self.view.detailed_view_button.configure(command=self.open_detailed_view)

        if self.latest_galaxy_tick < datetime.now(UTC) - timedelta(days=1):
            res = requests.get("http://tick.infomancer.uk/galtick.json")
            res = res.json()
            galaxy_tick = datetime.strptime(
                res["lastGalaxyTick"], "%Y-%m-%dT%H:%M:%S.%fZ"
            ).astimezone(UTC)
            with Session(engine) as db:
                db.add(GalaxyTick(timestamp=galaxy_tick))
                db.commit()

        # Prepare for next galaxy tick (give 15 minute early grace period, just in case)
        desired_check_time = self.next_galaxy_tick_prediction - timedelta(minutes=15)
        predicted_time_until_next_tick = (
            desired_check_time - datetime.now(UTC)
        ).seconds
        if desired_check_time < datetime.now(UTC):
            predicted_time_until_next_tick = 0
        self.parent.view.root.after(
            predicted_time_until_next_tick * 1000, self._handle_galaxy_tick
        )

        self.parent.view.add_callback(self.update_quick_report_systems)

    def process_event(self, cmdr: CMDRStatus, event: JournalEntry):
        if event.entry.root.timestamp < self.latest_galaxy_tick:
            return

        if cmdr.location.root.location_type == CMDRLocationKind.Unknown:
            return

        bgs_updated = False

        if event.entry.root.event == JournalEntryKind.SellExplorationData:
            if cmdr.location.root.location_type != CMDRLocationKind.Station:
                return

            with Session(engine) as db:
                db.add(
                    BGSEvent(
                        cmdr_fid=cmdr.fid,
                        timestamp=event.entry.root.timestamp,
                        system_address=cmdr.location.root.system_address,
                        system_name=cmdr.location.root.system_name,
                        faction=cmdr.location.root.controlling_faction,
                        action=BGSAction(
                            root=CartoSold(
                                value=event.entry.root.TotalEarnings,
                            )
                        ),
                    )
                )
                db.commit()
            bgs_updated = True
        if event.entry.root.event == JournalEntryKind.MultiSellExplorationData:
            if cmdr.location.root.location_type != CMDRLocationKind.Station:
                return

            with Session(engine) as db:
                db.add(
                    BGSEvent(
                        cmdr_fid=cmdr.fid,
                        timestamp=event.entry.root.timestamp,
                        faction=cmdr.location.root.controlling_faction,
                        system_address=cmdr.location.root.system_address,
                        system_name=cmdr.location.root.system_name,
                        action=BGSAction(
                            root=CartoSold(
                                value=event.entry.root.TotalEarnings,
                            )
                        ),
                    )
                )
                db.commit()
            bgs_updated = True
        if (
            event.entry.root.event == JournalEntryKind.RedeemVoucher
            and event.entry.root.Type.lower() == "bounty"
        ):
            assert event.entry.root.Factions is not None
            system_faction_names = [
                faction for faction in cmdr.location.root.system_factions
            ]
            affected_factions = [
                faction
                for faction in event.entry.root.Factions
                if faction.Faction in system_faction_names
            ]
            with Session(engine) as db:
                for faction in affected_factions:
                    db.add(
                        BGSEvent(
                            cmdr_fid=event.fid,
                            timestamp=event.entry.root.timestamp,
                            system_address=cmdr.location.root.system_address,
                            system_name=cmdr.location.root.system_name,
                            faction=faction.Faction,
                            action=BGSAction(
                                root=BVsRedeemed(
                                    value=faction.Amount,
                                )
                            ),
                        )
                    )
                db.commit()
            bgs_updated = True

        if bgs_updated:
            self.parent.view.add_callback(self.update_quick_report_systems)

    def get_system_tick(self, system_address: int) -> datetime:
        with Session(engine) as db:
            latest_tick = db.exec(
                select(SystemTick)
                .where(SystemTick.system_address == system_address)
                .order_by(SystemTick.timestamp.desc())
            ).first()

            if latest_tick and latest_tick.timestamp > self.latest_galaxy_tick:
                return latest_tick.timestamp

            res = requests.post(
                "http://tickapi.infomancer.uk/system/tick_by_addr",
                params={"sysAddr": system_address},
                data={"SystemAddress": system_address},
            )

            if res.status_code != 200:
                print(f"Error getting sys tick: {res.text}")
                return self.latest_galaxy_tick

            res = res.json()
            tick_time = res.get("timestamp", None)
            if not tick_time:
                return self.latest_galaxy_tick

            tick_time = datetime.strptime(tick_time, "%Y-%m-%dT%H:%M:%SZ").astimezone(
                UTC
            )

            db.add(SystemTick(system_address=system_address, timestamp=tick_time))
            db.commit()

            return tick_time

    @property
    def latest_galaxy_tick(self) -> datetime:
        with Session(engine) as db:
            dt = db.exec(
                select(GalaxyTick).order_by(GalaxyTick.timestamp.desc())
            ).first()
            if not dt:
                return datetime(2000, 1, 1, 0, 0, 0, 0, UTC)
            return dt.timestamp

    @property
    def next_galaxy_tick_prediction(self) -> datetime:
        return self.latest_galaxy_tick + timedelta(hours=24)

    def _handle_galaxy_tick(self):
        res = requests.get("http://tick.infomancer.uk/galtick.json")
        res = res.json()
        galaxy_tick = datetime.strptime(
            res["lastGalaxyTick"], "%Y-%m-%dT%H:%M:%S.%fZ"
        ).astimezone(UTC)

        if galaxy_tick < datetime.now(UTC):
            self.parent.view.root.after(60000, self._handle_galaxy_tick)

        print(f"New tick detected! {galaxy_tick}")
        with Session(engine) as db:
            db.add(GalaxyTick(timestamp=galaxy_tick))
            db.commit()

        def _update_current_system_tick():
            cmdr = self.parent.model.selected_cmdr
            if not cmdr:
                return
            assert cmdr.location.root.location_type != CMDRLocationKind.Unknown
            system_address = cmdr.location.root.system_address
            system_tick = self.get_system_tick(system_address)
            if not system_tick:
                return
            if system_tick < self.latest_galaxy_tick:
                self.parent.view.root.after(60000, _update_current_system_tick)
                return
            with Session(engine) as db:
                db.add(SystemTick(system_address=system_address, timestamp=system_tick))
                db.commit()

    def update_quick_report_systems(self):
        last_tick = self.latest_galaxy_tick
        with Session(engine) as db:
            systems = [
                s
                for s in db.exec(
                    select(BGSEvent.system_name)
                    .where(BGSEvent.timestamp > last_tick)
                    .group_by(BGSEvent.system_name)
                    .order_by(BGSEvent.system_name.asc())
                ).all()
            ]

            self.view.quick_generate_system_combobox.configure(values=systems)

            if len(systems) == 0:
                self.view.quick_generate_system.set("")
                self.view.quick_generate_button.configure(state="disabled")
                self.view.quick_generate_system_combobox.configure(state="disabled")
            elif (
                len(systems) == 1
                or self.view.quick_generate_system.get() not in systems
            ):
                self.view.quick_generate_system.set(systems[0])
                self.view.quick_generate_button.configure(state="normal")
                self.view.quick_generate_system_combobox.configure(state="readonly")

    def make_quick_report(self):
        if report_system := self.view.quick_generate_system.get() == "":
            return

        reports: dict[int, BGSReport] = {}
        last_tick = self.latest_galaxy_tick
        with Session(engine) as db:
            events = db.exec(
                select(BGSEvent)
                .where(BGSEvent.timestamp > last_tick)
                .where(BGSEvent.system_name == report_system)
                .order_by(BGSEvent.timestamp.asc())
            ).all()
            for event in events:
                if not reports.get(event.system_address):
                    reports[event.system_address] = BGSReport(system=event.system_name)
                if not reports[event.system_address].factions.get(event.faction):
                    reports[event.system_address].factions[event.faction] = (
                        BGSFactionReport()
                    )
                if event.action.root.kind == BgsActionKind.BVsRedeemed:
                    reports[event.system_address].factions[
                        event.faction
                    ].BVs += event.action.root.value
                elif event.action.root.kind == BgsActionKind.CartoSold:
                    reports[event.system_address].factions[
                        event.faction
                    ].Carto += event.action.root.value
        full_report = "\n".join([report.to_str() for report in reports.values()])
        self.parent.view.copy_to_clipboard(full_report)

    def open_detailed_view(self):
        if self.detailed_view:
            return
        self.detailed_view = BGSDetailedView(self.parent.view.root)
