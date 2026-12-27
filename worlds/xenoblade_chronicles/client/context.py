import asyncio
from CommonClient import CommonContext, server_loop
import logging
from NetUtils import ClientStatus
from .commands import XenobladeChroniclesCommandProcessor
from ..data import AREAS, ARTS, BATTLES, COLLECTOPAEDIA, LANDMARKS, UNIQUES
from .dolphin import Dolphin
from ..items import NAME_TO_ID as ITEM_NAME_TO_ID
from ..locations import NAME_TO_ID as LOCATION_NAME_TO_ID

class XenobladeChroniclesContext(CommonContext):
    game = "Xenoblade Chronicles"
    logger = logging.getLogger("Client")
    items_handling = 0b111  # remote, local, starting
    command_processor = XenobladeChroniclesCommandProcessor

    def __init__(self, connect, username, password):
        super().__init__(connect, password)
        self.username = username
        self.slot_data = {}
        self.server_task = asyncio.create_task(server_loop(self), name="server loop")
        self.dolphin = Dolphin(self)
        self.dolphin_task = asyncio.create_task(self.dolphin.loop(), name="dolphin loop")

    async def server_auth(self, password_requested=False) -> None:
        await self.get_username()
        await super().server_auth(password_requested)
        await self.send_connect()

    def on_package(self, cmd, args) -> None:
        match cmd:
            case "Connected":
                self.logger.info("Server connected successfully.")
                self.slot_data = args["slot_data"]

    async def tick_locations(self):
        locations = set()
        locations |= {LOCATION_NAME_TO_ID[name] for name, landmark in LANDMARKS.items() if self.dolphin.state["landmarks"][landmark["id"]]}
        locations |= {LOCATION_NAME_TO_ID[name] for name, battle in BATTLES.items() if "scenario" in battle and self.dolphin.state["scenario_flag"] > battle["scenario"]}
        locations |= {LOCATION_NAME_TO_ID[name] for name, battle in BATTLES.items() if "flags" in battle and all(self.dolphin.state["enemies"][flag] for flag in battle["flags"])}
        locations |= {LOCATION_NAME_TO_ID[name] for name, unique in UNIQUES.items() if self.dolphin.state["enemies"][unique["flag"]]}
        locations |= {LOCATION_NAME_TO_ID[name] for page in COLLECTOPAEDIA.values() for name, ids in page["categories"].items() if all(self.dolphin.state["collectopaedia"][id] for id in ids)}
        await self.check_locations(locations)
        if self.slot is not None and not self.finished_game:
            match self.slot_data["goal"]:
                case "metal_face": self.finished_game = LOCATION_NAME_TO_ID["Metal Face (Prison Island)"] in locations
                case "yaldabaoth": self.finished_game = LOCATION_NAME_TO_ID["Yaldabaoth (Agniratha)"] in locations
                case "zanza" | _: self.finished_game = LOCATION_NAME_TO_ID["Zanza (Memory Space)"] in locations
            if self.finished_game:
                await self.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])

    async def tick_poptracker(self):
        if self.slot is not None:
            key = f"xenoblade_chronicles_poptracker_{self.team}_{self.slot}"
            value = {"area": self.dolphin.state["current_area"], "floor": self.dolphin.state["current_floor"]}
            if self.stored_data.get(key) != value and value["area"] != "(Untracked)" and value["floor"] > 0:
                await self.send_msgs([{
                    "cmd": "Set",
                    "key": key,
                    "operations": [{"operation": "replace", "value": value}],
                    "want_reply": True, # updates self.stored_data when committed by the server
                }])

    def locked_areas(self) -> set[str]:
        locked_areas = set()
        if self.slot is not None:
            areas_received = sum(1 for item in self.items_received if item.item == ITEM_NAME_TO_ID["Area"])
            locked_areas |= {name for index, name in enumerate(AREAS) if index + 1 > areas_received}
        return locked_areas

    def locked_arts(self) -> set[str]:
        locked_arts = set()
        if self.slot is not None:
            items_received = {item.item for item in self.items_received}
            locked_arts |= {name for name in ARTS if ITEM_NAME_TO_ID[name] not in items_received}
        return locked_arts

    async def shutdown(self):
        await self.dolphin_task
        await super().shutdown()
