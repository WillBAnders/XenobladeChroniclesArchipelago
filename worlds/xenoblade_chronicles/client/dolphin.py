import asyncio
import dolphin_memory_engine as dme

GAME_ID = b"SX4E01"
GAME_ID_ADDRESS = 0x80000000 # must be GAME_ID
SCENARIO_FLAG_ADDRESS = 0x805718CA # u16: current scenario (story progress)

class Dolphin:

    def __init__(self, ctx: "XenobladeChroniclesContext"):
        self.ctx = ctx
        self.state = {}

    async def loop(self) -> None:
        while not self.ctx.exit_event.is_set():
            try:
                connecting = not dme.is_hooked()
                if not dme.is_hooked():
                    dme.hook()
                    if not dme.is_hooked():
                        self.ctx.logger.info(f"Dolphin connection could not be established (status={dme.get_status()}).")
                        dme.un_hook()
                if dme.is_hooked():
                    game_id = dme.read_bytes(GAME_ID_ADDRESS, len(GAME_ID))
                    if game_id != GAME_ID:
                        self.ctx.logger.info(f"Dolphin game_id did not match Xenoblade Chronicles (expected={GAME_ID}, received={game_id}).")
                        dme.un_hook()
                if dme.is_hooked():
                    if connecting:
                        self.ctx.logger.info(f"Dolphin connection established.")
                    self.tick()
            except Exception as e:
                self.ctx.logger.exception(e)
                dme.un_hook()
            try:
                timeout = 1 if dme.is_hooked() else 10 # 1s tick, 10s retry
                await asyncio.wait_for(self.ctx.exit_event.wait(), timeout)
            except asyncio.TimeoutError:
                pass

    def tick(self):
        scenario_flag = int.from_bytes(dme.read_bytes(SCENARIO_FLAG_ADDRESS, 2), "big")
        if scenario_flag != self.state.get("scenario_flag"):
            self.ctx.logger.info(f"scenario_flag = {scenario_flag} (previously {self.state.get("scenario_flag")})")
            self.state.update({"scenario_flag": scenario_flag})
