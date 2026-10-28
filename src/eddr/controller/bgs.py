from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import requests
from sqlmodel import Session, select

from eddr.db import BGSFaction, BGSRecord, CMDRLocationKind, CMDRStatus, Mission, engine
from eddr.journal_reader import JournalEntry
from eddr.journal_schemas.base import JournalEntryKind

if TYPE_CHECKING:
    from eddr.controller import Controller


class BGSController:
    def __init__(self, parent: "Controller"):
        self.parent = parent

        self.system_ticks: dict[int, datetime] = {}

        res = requests.get("http://tick.infomancer.uk/galtick.json")
        res = res.json()
        self.galaxy_tick = datetime.strptime(
            res["lastGalaxyTick"], "%Y-%m-%dT%H:%M:%S.%fZ"
        ).astimezone(UTC)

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

        # Clear out old records
        with Session(engine) as db:
            definitely_stale_records = db.exec(
                select(BGSRecord).where(BGSRecord.last_updated < self.galaxy_tick)
            ).all()
            for record in definitely_stale_records:
                db.delete(record)

            remaining_records = db.exec(select(BGSRecord)).all()

            for record in remaining_records:
                system_tick = self.get_system_tick(record.system_id)
                self.system_ticks[record.system_id]
                if not system_tick:
                    continue
                if system_tick < record.last_updated:
                    continue
                db.delete(record)

            db.commit()

    def process_event(self, cmdr: CMDRStatus, event: JournalEntry):
        if event.entry.root.timestamp < self.galaxy_tick:
            return

        if event.entry.root.event == JournalEntryKind.Location or (
            event.entry.root.event == JournalEntryKind.FSDJump
            or event.entry.root.event == JournalEntryKind.CarrierJump
        ):
            assert cmdr.location.root.location_type != CMDRLocationKind.Unknown
            self.check_if_bgs_record_valid(cmdr.location.root.system_address)
            with Session(engine) as db:
                bgs_record = db.get(BGSRecord, cmdr.location.root.system_address)
                if not bgs_record:
                    bgs_record = BGSRecord(
                        system_id=cmdr.location.root.system_address,
                        system_name=cmdr.location.root.system_name,
                        last_updated=event.entry.root.timestamp,
                    )
                    db.add(bgs_record)
                    db.commit()
        elif event.entry.root.event == JournalEntryKind.MissionAccepted:
            assert cmdr.location.root.location_type != CMDRLocationKind.Unknown
            with Session(engine) as db:
                db.add(
                    Mission(
                        mission_id=event.entry.root.MissionID,
                        faction_name=event.entry.root.Faction,
                        system_address=cmdr.location.root.system_address,
                        system_name=cmdr.location.root.system_name,
                    )
                )
                db.commit()
        elif event.entry.root.event == JournalEntryKind.MissionAbandoned:
            with Session(engine) as db:
                mission = db.get(Mission, event.entry.root.MissionID)
                if mission:
                    db.delete(mission)
                    db.commit()
        elif event.entry.root.event == JournalEntryKind.MissionFailed:
            assert cmdr.location.root.location_type != CMDRLocationKind.Unknown
            self.check_if_bgs_record_valid(cmdr.location.root.system_address)
            with Session(engine) as db:
                mission = db.get(Mission, event.entry.root.MissionID)
                if not mission:
                    return
                db.delete(mission)
                db.commit()
                bgs_record = db.get(BGSRecord, mission.system_address)
                if not bgs_record:
                    bgs_record = BGSRecord(
                        system_id=mission.system_address,
                        system_name=mission.system_name,
                        last_updated=event.entry.root.timestamp,
                    )
                faction_record = bgs_record.factions.get(
                    mission.faction_name,
                    BGSFaction(name=mission.faction_name),
                )
                faction_record.fails += 1
                bgs_record.factions[mission.faction_name] = faction_record
                bgs_record.last_updated = event.entry.root.timestamp
                db.add(bgs_record)
                db.commit()
        elif event.entry.root.event == JournalEntryKind.MissionCompleted:
            assert cmdr.location.root.location_type != CMDRLocationKind.Unknown
            self.check_if_bgs_record_valid(cmdr.location.root.system_address)
            with Session(engine) as db:
                mission = db.get(Mission, event.entry.root.MissionID)
                if not mission:
                    return
                db.delete(mission)
                db.commit()

                for faction_effect in event.entry.root.FactionEffects:
                    for inf_effect in faction_effect.Influence:
                        bgs_record = db.get(BGSRecord, inf_effect.SystemAddress)
                        if not bgs_record:
                            bgs_record = BGSRecord(
                                system_id=inf_effect.SystemAddress,
                                system_name="",
                                last_updated=event.entry.root.timestamp,
                            )
                        faction_record = bgs_record.factions.get(
                            faction_effect.Faction,
                            BGSFaction(name=faction_effect.Faction),
                        )
                        inf_level = len(inf_effect.Influence)
                        faction_record.mission_inf[inf_level] += 1
                        bgs_record.factions[faction_effect.Faction] = faction_record
                        bgs_record.last_updated = event.entry.root.timestamp
                        db.add(bgs_record)
                        db.commit()
        elif (
            event.entry.root.event == JournalEntryKind.SellExplorationData
            or event.entry.root.event == JournalEntryKind.MultiSellExplorationData
        ):
            assert cmdr.location.root.location_type != CMDRLocationKind.Unknown
            self.check_if_bgs_record_valid(cmdr.location.root.system_address)
            if cmdr.location.root.location_type != CMDRLocationKind.Station:
                return
            with Session(engine) as db:
                bgs_record = db.get(BGSRecord, cmdr.location.root.system_address)
                if not bgs_record:
                    bgs_record = BGSRecord(
                        system_id=cmdr.location.root.system_address,
                        system_name=cmdr.location.root.system_name,
                        last_updated=event.entry.root.timestamp,
                    )
                faction_record = bgs_record.factions.get(
                    cmdr.location.root.controlling_faction,
                    BGSFaction(name=cmdr.location.root.controlling_faction),
                )
                faction_record.carto += event.entry.root.TotalEarnings
                bgs_record.factions[cmdr.location.root.controlling_faction] = (
                    faction_record
                )
                bgs_record.last_updated = event.entry.root.timestamp
                db.add(bgs_record)
                db.commit()

    #     elif event.entry.root.event == JournalEntryKind.RedeemVoucher:
    #         self.check_if_bgs_record_valid(cmdr.location.root.system_address)
    #         if event.entry.root.Type == "bounty":
    #             self._handle_redeem_bounty(
    #                 cmdr, event.entry.root.timestamp, event.entry.root
    #             )
    #         elif event.entry.root.Type == "CombatBond":
    #             self._handle_redeem_combat_bond(cmdr, event)

    # def _handle_redeem_bounty(
    #     self, cmdr: CMDRStatus, timestamp: datetime, event: RedeemVoucher
    # ):
    #     if cmdr.location.root.location_type != CMDRLocationKind.Station:
    #         return
    #     with Session(engine) as db:
    #         bgs_record = db.get(BGSRecord, cmdr.location.root.system_address)
    #         if not bgs_record:
    #             bgs_record = BGSRecord(
    #                 system_id=cmdr.location.root.system_address,
    #                 system_name=cmdr.location.root.system_name,
    #                 last_updated=timestamp,
    #             )

    #         assert event.Factions
    #         for faction in event.Factions:
    #             if faction.Faction != cmdr.location.root.
    #             faction_record = bgs_record.factions.get(
    #                 cmdr.location.root.controlling_faction,
    #                 BGSFaction(name=faction.Faction),
    #             )
    #             faction_record.bvs += faction.Amount
    #             bgs_record.factions[faction.Faction] = faction_record
    #         bgs_record.last_updated = timestamp
    #         db.add(bgs_record)
    #         db.commit()

    # def _handle_redeem_bounty(
    #     self, cmdr: CMDRStatus, timestamp: datetime, event: RedeemVoucher
    # ):
    #     if cmdr.location.root.location_type != CMDRLocationKind.Station:
    #         return
    #     with Session(engine) as db:
    #         bgs_record = db.get(BGSRecord, cmdr.location.root.system_address)
    #         if not bgs_record:
    #             bgs_record = BGSRecord(
    #                 system_id=cmdr.location.root.system_address,
    #                 system_name=cmdr.location.root.system_name,
    #                 last_updated=timestamp,
    #             )

    #         assert event.Faction
    #         assert event.Amount
    #         for faction in event.Factions:
    #             faction_record = bgs_record.factions.get(
    #                 cmdr.location.root.controlling_faction,
    #                 BGSFaction(name=faction.Faction),
    #             )
    #             faction_record.bvs += faction.Amount
    #             bgs_record.factions[faction.Faction] = faction_record
    #         bgs_record.last_updated = timestamp
    #         db.add(bgs_record)
    #         db.commit()

    def check_if_bgs_record_valid(self, system_address: int):
        system_tick = self.get_system_tick(system_address)
        with Session(engine) as db:
            bgs_record = db.get(BGSRecord, system_address)
            if bgs_record and bgs_record.last_updated < system_tick:
                db.delete(bgs_record)
                db.commit()

    def get_system_tick(self, system_address: int) -> datetime:
        if cached_sys_tick := self.system_ticks.get(system_address, None):
            if cached_sys_tick >= self.galaxy_tick:
                return cached_sys_tick
            del self.system_ticks[system_address]

        res = requests.post(
            "http://tickapi.infomancer.uk/system/tick_by_addr",
            params={"sysAddr": system_address},
            data={"SystemAddress": system_address},
        )

        if res.status_code != 200:
            self.system_ticks[system_address] = self.galaxy_tick
            return self.galaxy_tick

        res = res.json()
        tick_time = res.get("timestamp", None)
        if not tick_time:
            self.system_ticks[system_address] = self.galaxy_tick
            return self.galaxy_tick

        tick_time = datetime.strptime(tick_time, "%Y-%m-%dT%H:%M:%SZ").astimezone(UTC)
        self.system_ticks[system_address] = tick_time
        return tick_time

    @property
    def next_galaxy_tick_prediction(self) -> datetime:
        return self.galaxy_tick + timedelta(hours=24)

    def _handle_galaxy_tick(self):
        res = requests.get("http://tick.infomancer.uk/galtick.json")
        res = res.json()
        galaxy_tick = datetime.strptime(
            res["lastGalaxyTick"], "%Y-%m-%dT%H:%M:%S.%fZ"
        ).astimezone(UTC)

        if galaxy_tick < datetime.now(UTC):
            self.parent.view.root.after(60000, self._handle_galaxy_tick)

        print(f"New tick detected! {galaxy_tick}")
        self.galaxy_tick = galaxy_tick

        def _update_current_system_tick():
            cmdr = self.parent.model.selected_cmdr
            if not cmdr:
                return
            assert cmdr.location.root.location_type != CMDRLocationKind.Unknown
            system_address = cmdr.location.root.system_address
            system_tick = self.get_system_tick(system_address)
            if not system_tick:
                return
            if system_tick < self.galaxy_tick:
                self.parent.view.root.after(60000, _update_current_system_tick)
                return
            with Session(engine) as db:
                bgs_entry = db.get(BGSRecord, system_address)
                db.delete(bgs_entry)
                db.commit()
            self.system_ticks[system_address] = system_tick
