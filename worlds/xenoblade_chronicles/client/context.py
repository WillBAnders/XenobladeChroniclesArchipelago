import asyncio
from CommonClient import CommonContext, server_loop
import logging
from .commands import XenobladeChroniclesCommandProcessor
from ..data import LANDMARKS, UNIQUES
from .dolphin import Dolphin
from ..locations import NAME_TO_ID

class XenobladeChroniclesContext(CommonContext):
    game = "Xenoblade Chronicles"
    logger = logging.getLogger("Client")
    items_handling = 0b111  # remote, local, starting
    command_processor = XenobladeChroniclesCommandProcessor

    def __init__(self, connect, username, password):
        super().__init__(connect, password)
        self.username = username
        self.server_task = asyncio.create_task(server_loop(self), name="server loop")
        self.dolphin = Dolphin(self)
        self.dolphin_task = asyncio.create_task(self.dolphin.loop(), name="dolphin loop")

    async def server_auth(self, password_requested=False) -> None:
        await self.get_username()
        await super().server_auth(password_requested)
        await self.send_connect()

    def on_package(self, cmd, args) -> None:
        match cmd:
            case "Connected": self.logger.info("Connected!")

    async def check(self):
        locations = set()
        locations |= {NAME_TO_ID[name] for name, landmark in LANDMARKS.items() if self.dolphin.state["landmarks"][landmark["id"]]}
        locations |= {NAME_TO_ID[name] for name, unique in UNIQUES.items() if self.dolphin.state["uniques"][unique["flag"]]}
        await self.check_locations(locations)

    async def shutdown(self):
        await self.dolphin_task
        await super().shutdown()
