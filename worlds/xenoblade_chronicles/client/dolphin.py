import asyncio
import dolphin_memory_engine as dme
import struct
from . import patch
from ..data import AREAS

# Exclude Bionis' Interior as it uses the same map as Bionis' Interior (Third Lung) and can be locked via NPCs.
MAP_TO_AREA =  {area["map"]: name for name, area in AREAS.items() if name != "Bionis' Interior"}
MAPCODE_TO_AREA =  {area["mapcode"]: name for name, area in AREAS.items() if name != "Bionis' Interior"}

class Dolphin:

    def __init__(self, ctx: "XenobladeChroniclesContext"):
        self.ctx = ctx
        self.state = {}
        self.call_queue = []

    async def loop(self) -> None:
        while not self.ctx.exit_event.is_set():
            try:
                if not dme.is_hooked():
                    dme.hook()
                    if not dme.is_hooked():
                        self.ctx.logger.info(f"Dolphin connection could not be established (status={dme.get_status()}).")
                    elif (game_id := dme.read_bytes(GAME_ID_ADDRESS, len(GAME_ID)).decode()) != GAME_ID:
                        self.ctx.logger.info(f"Dolphin game ID did not match Xenoblade Chronicles (expected={GAME_ID}, received={game_id}).")
                        dme.un_hook()
                    elif (hooks_hash := dme.read_word(patch.HOOKS_HASH_ADDRESS)) != patch.HOOKS_HASH:
                        self.ctx.logger.info(f"Dolphin patch missing/outdated, run /xc_patch to update (expected={patch.HOOKS_HASH}, received={hooks_hash}).")
                        dme.un_hook()
                    else:
                        self.ctx.logger.info(f"Dolphin connected successfully.")
                if dme.is_hooked():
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
        self.tick_map_locks()
        self.tick_call_queue()
        await self.ctx.check()

    def tick_map_locks(self):
        locked_areas = self.ctx.locked_areas()
        for zone_address in linked_list(MAP_ZONES_ADDRESS):
            target_area = None
            zone_type = dme.read_word(zone_address + MAP_ZONE_TYPE_OFFSET)
            if zone_type == MAP_ZONE_TYPES["exit"] or zone_type == MAP_ZONE_TYPES["warp"]:
                # Note: Bionis' Interior map has two Areas; exits lock the first and NPCs lock the second.
                exit_area = MAPCODE_TO_AREA.get(dme.read_bytes(zone_address + MAP_EXIT_MAPCODE_OFFSET, 4).decode())
                target_area = MAP_LOCKS.get(("exit", MAP_TO_AREA.get(self.state["current_map"]), exit_area), exit_area)
            elif zone_type == MAP_ZONE_TYPES["script"]:
                x, _, z = struct.unpack(">3f", dme.read_bytes(zone_address + MAP_SCRIPT_POSITION_OFFSET, 12))
                target_area = MAP_LOCKS.get(("script", MAP_TO_AREA.get(self.state["current_map"]), int(x), int(z)))
            if target_area is not None:
                flags = dme.read_word(zone_address + MAP_ZONE_FLAGS_OFFSET)
                flags = flags | MAP_ZONE_FLAG_DISABLED if target_area in locked_areas else flags & ~MAP_ZONE_FLAG_DISABLED
                dme.write_word(zone_address + MAP_ZONE_FLAGS_OFFSET, flags)
        if any(type == "npc" and area == MAP_TO_AREA.get(self.state["current_map"]) for type, area, *_ in MAP_LOCKS):
            for npc_address in linked_list(MAP_NPCS_ADDRESS):
                npc_id, = struct.unpack(">H", dme.read_bytes(npc_address + MAP_NPC_ID_OFFSET, 2))
                target_area = MAP_LOCKS.get(("npc", MAP_TO_AREA.get(self.state["current_map"]), npc_id))
                if target_area is not None:
                    flags = dme.read_word(npc_address + MAP_NPC_FLAGS_OFFSET)
                    flags = flags | MAP_NPC_FLAG_HIDDEN if target_area in locked_areas else flags & ~MAP_NPC_FLAG_HIDDEN
                    dme.write_word(npc_address + MAP_NPC_FLAGS_OFFSET, flags)

    def tick_call_queue(self):
        if self.call_queue and dme.read_word(patch.CALL_QUEUE_COUNT_ADDRESS) == 0:
            enqueue, self.call_queue = self.call_queue[:patch.CALL_QUEUE_DATA_CAPACITY], self.call_queue[patch.CALL_QUEUE_DATA_CAPACITY:]
            dme.write_bytes(patch.CALL_QUEUE_DATA_ADDRESS, b"".join(enqueue))
            dme.write_word(patch.CALL_QUEUE_COUNT_ADDRESS, len(enqueue)) # write count last to ensure data is ready

    def give_xpapsp(self, xp: int, ap: int, sp: int):
        save_characters_address = dme.read_word(SAVE_POINTER_ADDRESS) + SAVE_CHARACTERS_OFFSET
        for character_id in range(1, 1 + 8): # Homs Fiora=3 makes 8 characters not 7; see also related note in patch.give_xpapsp_call_data
            character_address = save_characters_address + character_id * SAVE_CHARACTER_SIZE
            self.call_queue.append(patch.give_xpapsp_call_data(character_address, xp, ap, sp))

GAME_ID = "SX4E01"
GAME_ID_ADDRESS = 0x80000000 # must be GAME_ID
CURRENT_MAP_ADDRESS = 0x80664184 # u32: current map id in FLD_maplist (~area, see MAP_TO_AREA)
SCENARIO_FLAG_ADDRESS = 0x805718CA # u16: current scenario (story progress)

SAVE_POINTER_ADDRESS = 0x80663E88 # u32
SAVE_CHARACTERS_OFFSET = 0x41F0 # character data by id, SAVE_CHARACTER_SIZE each
SAVE_CHARACTER_SIZE = 0x3DD4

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

MAP_ZONES_ADDRESS = 0x8057389C # linked_list: see linked_list(...)
MAP_ZONE_FLAGS_OFFSET = 0x68 # u32
MAP_ZONE_FLAG_DISABLED = 0x40000 # disables collision checks
MAP_ZONE_TYPE_OFFSET = 0x94 # u32
MAP_ZONE_TYPES = {"generic": 0, "exit": 1, "event": 2, "town": 3, "location": 4, "script": 5, "warp": 6}
MAP_EXIT_MAPCODE_OFFSET = 0x120 # char[4]: string <chapter><location> of BDAT ma<mapcode> (e.g. 0101)
MAP_SCRIPT_POSITION_OFFSET = 0x3C # f32[3]: xyz
MAP_NPCS_ADDRESS = 0x8057383C # linked_list: see linked_list(...)
MAP_NPC_FLAGS_OFFSET = 0x68 # u32
MAP_NPC_FLAG_HIDDEN = 0x4000 # hides the NPC, effectively preventing talking (hacky but sufficient)
MAP_NPC_ID_OFFSET = 0x8C # u16: NPC id in FLD_npclist
MAP_LOCKS = {
    # (type, current_area, *key): target_area, # scenario at time of trigger -> scenario at time of final map jump
    # exit locks default to the exit_map, but some have cutscenes in non-standard maps and need overrides.
    ("exit", "Bionis' Interior (Third Lung)", "Sword Valley"): "Makna Forest", # scenario 114 -> 115
    ("exit", "Makna Forest", "Sword Valley"): "Valak Mountain", # scenario 229 -> 230
    ("exit", "Central Factory", "Sword Valley"): "Agniratha", # scenario 321 -> 324
    # scripts can trigger at a position; any that force a map change must be locked
    ("script", "Makna Forest", 1230, -281): "Frontier Village", # scenario 129 -> 130
    # ("script", "Makna Forest", 2327, 266): "Frontier Village", # scenario 138 -> 143, only reachable after Frontier Village
    ("script", "Eryth Sea", 1834, -2): "Alcamoth", # scenario 150 -> 153
    ("script", "Eryth Sea", 2953, -2): "High Entia Tomb", # scenario 170 -> 171
    # ("script", "Prison Island", -562, 28): "Alcamoth", # scenario 206 -> 216, only reachable after Alcamoth
    ("script", "Galahad Fortress", -195, 0): "Fallen Arm", # scenario 264 -> 268
    # ("script", "Agniratha", -1428, 0): "Fallen Arm", # scenario 335 -> 340, only reachable after Fallen Arm
    # npcs can have yes/no prompts that advance the story; any that force a map change must be locked.
    ("npc", "Frontier Village", 533): "Eryth Sea", # scenario 146 -> 148
    # ("npc", "Eryth Sea", 808): "Makna Forest", # scenario 227 -> 228, only reachable after Makna Forest
    ("npc", "Colony 6", 37): "Bionis' Interior", # scenario 380 -> 381
}

def linked_list(address: int) -> list[int]:
    # cyclical linked list, with a sentinel start at address + 4, node.next at offset 0, and node.value at offset 8.
    sentinel = dme.read_word(address + 4)
    values = []
    node = dme.read_word(sentinel)
    while node != sentinel and len(values) < 128: # defensive iteration limit, real lengths <100 from testing
        values.append(dme.read_word(node + 8))
        node = dme.read_word(node)
    return values
