import asyncio
import dolphin_memory_engine as dme
import struct

GAME_ID = b"SX4E01"
GAME_ID_ADDRESS = 0x80000000 # must be GAME_ID
CURRENT_MAP_ADDRESS = 0x80664184 # u32: current map id in FLD_maplist (area)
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
                    await self.tick()
            except Exception as e:
                self.ctx.logger.exception(e)
                dme.un_hook()
            try:
                timeout = 1 if dme.is_hooked() else 10 # 1s tick, 10s retry
                await asyncio.wait_for(self.ctx.exit_event.wait(), timeout)
            except asyncio.TimeoutError:
                pass

    async def tick(self):
        self.state["current_map"] = dme.read_word(CURRENT_MAP_ADDRESS)
        self.state["scenario_flag"] = int.from_bytes(dme.read_bytes(SCENARIO_FLAG_ADDRESS, 2), "big")
        self.state["landmarks"] = bitflags(LANDMARK_FLAGS_ID, LANDMARK_FLAGS_COUNT)
        self.state["uniques"] = bitflags(UNIQUE_FLAGS_ID, UNIQUE_FLAGS_COUNT)
        await self.ctx.check()

# Flags are stored in blocks of 32 u32's, 512 u16's, 2048 u8's, and 11440 (?) u1's. Addressing a flag requires computing
# the block address (quantity * size of flags) and the block ID offset (just quantity of flags).
FLAGS_ADDRESS = 0x80571848
BITFLAGS_ADDRESS = FLAGS_ADDRESS + 32 * 4 + 512 * 2 + 2048 * 1 # quantity * size
BITFLAGS_ID_OFFSET = 32 + 512 + 2048 # quantity
LANDMARK_FLAGS_ID = 8392 # flag_id of landmark id 0
LANDMARK_FLAGS_COUNT = 432 # landmark id 0..431
UNIQUE_FLAGS_ID = 7492 # flag_id of unique flag 0 (poplist NAMED_FLG)
UNIQUE_FLAGS_COUNT = 242 # unique flag 0..241

def bitflags(flag_id: int, count: int) -> list[bool]:
    bitflag_id = flag_id - BITFLAGS_ID_OFFSET
    first_word = bitflag_id // 32
    last_word = (bitflag_id + count - 1) // 32
    total_words = last_word - first_word + 1
    words = struct.unpack(f">{total_words}I", dme.read_bytes(BITFLAGS_ADDRESS + 4 * first_word, 4 * total_words))
    bits = [bitflag_id % 32 + i for i in range(count)]
    return [bool(words[bit // 32] >> (bit % 32) & 1) for bit in bits]
