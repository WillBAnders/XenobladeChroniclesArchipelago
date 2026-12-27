import asyncio
from BaseClasses import ItemClassification
from collections import Counter
import dolphin_memory_engine as dme
import random
import struct
from . import patch
from ..data import AREAS, ARTS, CHARACTER_ARTS, BATTLES, BONUSES, COLLECTABLES, GEMS
from ..items import ID_TO_NAME as ITEM_ID_TO_NAME, ITEMS

MAP_TO_AREA = {area["map"]: name for name, area in AREAS.items()}
MAPCODE_TO_AREA = {area["mapcode"]: name for name, area in AREAS.items()}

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
                    elif (patch_hash := dme.read_word(patch.PATCH_HASH_ADDRESS)) != patch.PATCH_HASH:
                        self.ctx.logger.info(f"Dolphin patch missing/outdated, run `/xc patch` to update (expected={patch.PATCH_HASH}, received={patch_hash}).")
                        dme.un_hook()
                    else:
                        try:
                            static_bdat_rows_address(BDAT_PC_ARTS_INDEX) # pc_arts is MEM2
                        except RuntimeError:
                            self.ctx.logger.info("Dolphin MEM2 connection idled, save and restart the game (dolphin-memory-engine bug).")
                            dme.un_hook()
                        else:
                            self.ctx.logger.info("Dolphin connected successfully.")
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
        self.tick_state()
        self.tick_map_locks()
        self.tick_art_locks()
        self.tick_quick_step_effects() # before tick_item_unlocks (modifies gem items)
        self.tick_item_unlocks()
        self.tick_call_queue()
        await self.ctx.tick_locations()
        await self.ctx.tick_poptracker()

    def tick_state(self):
        self.state["map"] = dme.read_word(MAP_ID_ADDRESS)
        self.state["area"] = MAP_TO_AREA.get(self.state["map"], "(Untracked)")
        self.state["floor"] = (minimap_address := dme.read_word(MINIMAP_POINTER_ADDRESS)) and dme.read_byte(minimap_address + MINIMAP_FLOOR_OFFSET)
        self.state["scenario"] = int.from_bytes(dme.read_bytes(SCENARIO_FLAG_ADDRESS, 2), "big")
        self.state["landmarks"] = bitflags(LANDMARK_FLAGS_ID, LANDMARK_FLAGS_COUNT)
        self.state["enemies"] = bitflags(ENEMY_FLAGS_ID, ENEMY_FLAGS_COUNT)
        self.state["enemies"][SATORL_GUARDIAN_FLAG_INDEXES["enemy"]] = bitflags(GIMMICK_FLAGS_ID + SATORL_GUARDIAN_FLAG_INDEXES["gimmick"], 1)[0]
        self.state["enemies"][DRAGON_KING_ALCAR_FLAG_INDEXES["enemy"]] = bitflags(GIMMICK_FLAGS_ID + DRAGON_KING_ALCAR_FLAG_INDEXES["gimmick"], 1)[0]
        self.state["collectopaedia"] = bitarray(dme.read_word(SAVE_POINTER_ADDRESS) + COLLECTOPAEDIA_OFFSET, COLLECTOPAEDIA_COUNT)

    def tick_map_locks(self):
        map_locks = self.ctx.locked_areas()
        match self.state["area"]:
            case "Colony 9":
                locked_arts = self.ctx.locked_arts()
                if "Stream Edge" in locked_arts and "Air Slash" in locked_arts or "Wild Down" in locked_arts:
                    map_locks.add("Ancient Machines") # anti-softlock
            case "Makna Forest":
                if "Monado Purge" in self.ctx.locked_arts():
                    map_locks.add("Puera Telethia") # anti-softlock
        for zone_address in linked_list(MAP_ZONES_ADDRESS):
            zone_type = MAP_ZONE_TYPES.get(dme.read_word(zone_address + MAP_ZONE_TYPE_OFFSET))
            self.tick_map_object_lock(map_locks, zone_address, zone_type)
        if any(type == "npc" and area == self.state["area"] for type, area, *_ in MAP_LOCKS):
            for npc_address in linked_list(MAP_NPCS_ADDRESS):
                self.tick_map_object_lock(map_locks, npc_address, "npc")
        if any(type == "barrier" and area == self.state["area"] for type, area, *_ in MAP_LOCKS):
            gimmicks_array = dme.read_word(MAP_GIMMICKS_ADDRESS)
            gimmicks_count = dme.read_word(gimmicks_array + MAP_GIMMICKS_COUNT_OFFSET)
            gimmicks = struct.unpack(f">{gimmicks_count}I", dme.read_bytes(gimmicks_array, 4 * gimmicks_count))
            for gimmick_address in gimmicks:
                if dme.read_word(gimmick_address) == MAP_BARRIER_VTABLE:
                    x, _, z = struct.unpack(">3f", dme.read_bytes(gimmick_address + MAP_BARRIER_POSITION_OFFSET, 12))
                    lock = MAP_LOCKS.get(("barrier", self.state["area"], int(x), int(z)))
                    if lock in map_locks: # lock only, automatically unlocks after scenario_max
                        scenario_min, = struct.unpack(">H", dme.read_bytes(gimmick_address + MAP_BARRIER_SCENARIO_RANGE_OFFSET, 2))
                        if scenario_min != 1:
                            dme.write_bytes(gimmick_address + MAP_BARRIER_SCENARIO_RANGE_OFFSET, struct.pack(">H", 1))

    def tick_map_object_lock(self, map_locks, map_object, type):
        lock = None
        match type:
            case "exit" | "warp": # key=(exit_area)
                exit_area = MAPCODE_TO_AREA.get(dme.read_bytes(map_object + MAP_EXIT_TARGET_OFFSET, 4).decode())
                lock = MAP_LOCKS.get(("exit", self.state["area"], exit_area), exit_area)
            case "interact" | "script":  # key=(position_x, position_z)
                x, _, z = struct.unpack(">3f", dme.read_bytes(map_object + MAP_OBJECT_POSITION_OFFSET, 12))
                lock = MAP_LOCKS.get((type, self.state["area"], int(x), int(z)))
            case "npc": # key=(bdat_id)
                bdat_id, = struct.unpack(">H", dme.read_bytes(map_object + MAP_OBJECT_BDAT_ID_OFFSET, 2))
                lock = MAP_LOCKS.get((type, self.state["area"], bdat_id))
        if lock is not None:
            match type:
                case "interact" | "npc": flag, flag_set = MAP_OBJECT_FLAG_DISPLAYED, lock not in map_locks
                case _: flag, flag_set = MAP_ZONE_FLAG_NO_COLLISION, lock in map_locks
            flags = dme.read_word(map_object + MAP_OBJECT_FLAGS_OFFSET)
            if bool(flags & flag) != flag_set:
                dme.write_word(map_object + MAP_OBJECT_FLAGS_OFFSET, flags ^ flag)

    def tick_art_locks(self):
        if not self.ctx.slot:
            return # do not modify arts before server connected
        locked_arts = self.ctx.locked_arts()
        # The game's syncArts (patch.SYNC_ARTS_ADDRESS) function is called if art learned/palette state may change (such
        # as on level up, equipment changes, or changing set arts) and has the following behavior:
        #  1. Learns all arts with get_type=1 (level) and get_lv <= character level.
        #  2. Adds newly learned arts to the weapon art set palette.
        #     Possible to reimplement in RAM, but has some complexity and edge cases (position, forced add).
        #  3. Calls rebuildArts to rebuild the Battle Palette if the character is in the party.
        #     Unfeasible to reimplement in RAM (loads art data), but can be called directly.
        # Step 1 must be changed to avoid learning locked arts, otherwise the level up caller adds an Art Learnt notice
        # and the Battle Palette flashes the art until the next tick. This can be done via BDAT pc_arts, which can also
        # be used to allow Step 1 to learn unlocked arts using get_type=level and get_lv=0 (100 for locked arts). Once
        # Step 1 learns unlocked arts, Steps 2 & 3 work to handle all art learning updates (but no Art Learnt notice).
        # Note a single-art function exists, but has many subtle differences and the client must call it per art.
        bdat_pc_arts_address = static_bdat_rows_address(BDAT_PC_ARTS_INDEX)
        bdat_pc_arts = bytearray(dme.read_bytes(bdat_pc_arts_address, BDAT_PC_ARTS_COUNT * BDAT_PC_ARTS_ROW_SIZE))
        bdat_pc_arts_updated = False
        for name, art in ARTS.items():
            art_offset = (art["id"] - 1) * BDAT_PC_ARTS_ROW_SIZE
            unlock_lv = 0 if name not in locked_arts else 100
            if bdat_pc_arts[art_offset + BDAT_PC_ARTS_GET_TYPE_OFFSET] != BDAT_PC_ARTS_GET_TYPES["level"] or bdat_pc_arts[art_offset + BDAT_PC_ARTS_GET_LV_OFFSET] != unlock_lv:
                bdat_pc_arts[art_offset + BDAT_PC_ARTS_GET_TYPE_OFFSET] = BDAT_PC_ARTS_GET_TYPES["level"]
                bdat_pc_arts[art_offset + BDAT_PC_ARTS_GET_LV_OFFSET] = unlock_lv
                bdat_pc_arts_updated = True
        if bdat_pc_arts_updated:
            dme.write_bytes(bdat_pc_arts_address, bytes(bdat_pc_arts))
        # Locked arts that are learned must be unlearned. This can occur if arts are learned prior to client setup or
        # the game calls a learnArt function for that specific art, e.g. story arts or read manuals. Only locked arts
        # should be removed as syncArts will only update the set arts palette if not already learned.
        # Manuals for unlocked arts are applied directly (as if read) and only raise the max art level, thus syncArts is
        # not needed. Manual flags are only ever added so that manuals found in-game continue to work.
        copies_received = Counter(ITEM_ID_TO_NAME[item.item] for item in self.ctx.items_received)
        characters_address = dme.read_word(SAVE_POINTER_ADDRESS) + CHARACTERS_OFFSET
        for character, character_id in CHARACTER_IDS.items():
            character_address = characters_address + character_id * CHARACTER_SIZE
            # Art set 2 is used by Shulk (pre-Monado) and Dunban (Monado). Shulk's pre-Monado set contains locked arts
            # but isn't active at the start of the game, so both sets need to be locked. Dunban's Monado arts use
            # incompatible id/idx values, but as they are (intentionally) not randomized locking only art set 1 is fine.
            art_sets_count = 2 if character == "Shulk" else 1
            art_sets = bytearray(dme.read_bytes(character_address + CHARACTER_ART_SETS_OFFSET, art_sets_count * ART_SET_SIZE))
            art_unlearned = False
            art_manual_learned = False
            for name, art in CHARACTER_ARTS[character].items():
                art_bdat_idx = bdat_pc_arts[(art["id"] - 1) * BDAT_PC_ARTS_ROW_SIZE + BDAT_PC_ARTS_IDX_OFFSET]
                for art_set_index in range(art_sets_count):
                    art_sets_learned_offset = art_set_index * ART_SET_SIZE + art_bdat_idx * ART_SET_LEARNED_SIZE
                    if name in locked_arts:
                        if art_sets[art_sets_learned_offset] != 0:
                            art_sets[art_sets_learned_offset] = 0
                            art_sets_palette_offset = art_set_index * ART_SET_SIZE + ART_SET_PALETTE_OFFSET
                            art_palette_index = art_sets.find(art["id"], art_sets_palette_offset, art_sets_palette_offset + ART_SET_PALETTE_COUNT)
                            if art_palette_index >= 0:
                                art_sets[art_palette_index] = 0
                            art_unlearned = True
                    elif art["manuals"]:
                        art_sets_manual_offset = art_sets_learned_offset + ART_SET_MANUAL_OFFSET
                        art_manual_flags = art_sets[art_sets_manual_offset] | ART_SET_MANUAL_FLAGS[min(copies_received[name], 3)]
                        if art_sets[art_sets_manual_offset] != art_manual_flags:
                            art_sets[art_sets_manual_offset] = art_manual_flags
                            art_manual_learned = True
            if art_unlearned or art_manual_learned:
                dme.write_bytes(character_address + CHARACTER_ART_SETS_OFFSET, bytes(art_sets))
                if art_unlearned:
                    self.call_queue.append(patch.sync_arts_call_data(character_address))

    def tick_quick_step_effects(self):
        # Increase Quick Step max skill effect to 100% (original=25%), i.e. double speed.
        quick_step_max_address = static_bdat_rows_address(BDAT_SKILLS_INDEX) + (QUICK_STEP_SKILL_ID - 1) * BDAT_SKILLS_ROW_SIZE + BDAT_SKILLS_MAX_OFFSET
        if struct.unpack(">H", dme.read_bytes(quick_step_max_address, 2))[0] != 100:
            dme.write_bytes(quick_step_max_address, struct.pack(">H", 100))
        # Overwrite Quick Step gem items to be stronger. Only affects AP items (as intended) as the base game never uses
        # the generic Quick Step gem items in favor of reward-specific variants.
        items_address = static_bdat_rows_address(BDAT_ITEMS_INDEX)
        for gem_rank, gem_effect_override in QUICK_STEP_EFFECT_OVERRIDES.items():
            gem_effect_address = items_address + (GEMS["Quick Step"]["ids"][gem_rank] - 1) * BDAT_ITEMS_ROW_SIZE + BDAT_ITEMS_GEM_EFFECT_OFFSET
            if dme.read_byte(gem_effect_address) != gem_effect_override:
                dme.write_byte(gem_effect_address, gem_effect_override)

    def tick_item_unlocks(self):
        # Archipelago makes the client responsible for debouncing consumable items, e.g. XP/AP/SP. The standard approach
        # is to persist the index of the last processed item in self.ctx.items_received within the game save. See
        # patch.CALL_QUEUE_HOOK for details on how this is handled atomically with paused/loading states.
        if self.call_queue or dme.read_word(patch.CALL_QUEUE_COUNT_ADDRESS) > 0:
            return # queue/items pending, wait for commit
        persisted_index = dme.read_word(PERSISTED_ITEMS_RECEIVED_INDEX_ADDRESS)
        if len(self.ctx.items_received) <= persisted_index:
            return # no-op
        # Items are batched to 1) increase throughput, especially for give_xpapsp which requires one call per character,
        # and 2) reduce notices, e.g. give_xpapsp which takes ~5 seconds per call.
        commit_index = persisted_index
        copies_received = Counter(ITEM_ID_TO_NAME[item.item] for item in self.ctx.items_received[:persisted_index])
        available_calls = patch.CALL_QUEUE_DATA_CAPACITY
        available_calls -= 1 # reserve notice message call
        give_xpapsp = Counter({"xp": 0, "ap": 0, "sp": 0})
        sync_arts_characters = set()
        characters_address = dme.read_word(SAVE_POINTER_ADDRESS) + CHARACTERS_OFFSET
        while commit_index < len(self.ctx.items_received):
            name = ITEM_ID_TO_NAME[self.ctx.items_received[commit_index].item]
            if art := ARTS.get(name):
                if copies_received[name] == 0: # art learnt
                    if art["character"] not in sync_arts_characters:
                        if available_calls < 1:
                            break
                        available_calls -= 1
                        sync_arts_characters.add(art["character"])
                        self.call_queue.append(patch.sync_arts_call_data(characters_address + CHARACTER_IDS[art["character"]] * CHARACTER_SIZE))
            elif bonus := BONUSES.get(name):
                if not any(give_xpapsp.values()):
                    if available_calls < len(CHARACTER_IDS):
                        break
                    available_calls -= len(CHARACTER_IDS)
                give_xpapsp.update(bonus)
            elif gem := GEMS.get(name):
                if available_calls < 1:
                    break
                available_calls -= 1
                match self.ctx.slot_data["goal"]:
                    case "metal_face": gem_ranks = ["I", "II", "III", "IV"]
                    case "yaldabaoth": gem_ranks = ["I", "II", "III", "IV", "V"]
                    case "zanza" | _: gem_ranks = ["I", "II", "III", "IV", "V", "VI"]
                if self.ctx.slot_data["game_balancing"] == "recommended":
                    # Gem rank is progressive and also scales with story progress (II/III -> III/IV -> IV/V).
                    # All gems have one of each rank pair II/III, III/IV, IV/V, and V/VI (gives the other if missing).
                    rank_min = 2
                    rank_min += copies_received[name]
                    rank_min += int(self.state["scenario"] > BATTLES["Metal Face (Prison Island)"]["scenario"])
                    rank_min += int(self.state["scenario"] > BATTLES["Yaldabaoth (Agniratha)"]["scenario"])
                    rank_min = min(rank_min, len(gem_ranks) - (1 if gem_ranks[-1] not in gem["ids"] else 0))  # clamp max rank based on gem
                    gem_choices = [gem["ids"][rank] for rank in gem_ranks[rank_min - 1:rank_min + 1] if rank in gem["ids"]]
                else:
                    gem_choices = [gem["ids"][rank] for rank in gem_ranks if rank in gem["ids"]]
                self.call_queue.append(patch.give_item_call_data(random.choice(gem_choices), 1))
            elif collectable := COLLECTABLES.get(name):
                if available_calls < 1:
                    break
                available_calls -= 1
                self.call_queue.append(patch.give_item_call_data(collectable["id"], 1))
            commit_index += 1
            copies_received[name] += 1
        if any(give_xpapsp.values()):
            self.call_queue += [patch.give_xpapsp_call_data(characters_address + character_id * CHARACTER_SIZE, **give_xpapsp) for character_id in CHARACTER_IDS.values()]
        if commit_index - persisted_index == 1:
            notice_message = ITEM_ID_TO_NAME[self.ctx.items_received[persisted_index].item]
        else:
            progression_count = sum(1 for item in self.ctx.items_received[persisted_index:commit_index] if ITEMS[ITEM_ID_TO_NAME[item.item]].classification == ItemClassification.progression)
            notice_message = f"{commit_index - persisted_index} items, {progression_count} progression"
        dme.write_bytes(patch.CALL_QUEUE_BUFFER_ADDRESS, notice_message.encode()[:patch.CALL_QUEUE_BUFFER_CAPACITY - 1] + b"\0")
        self.call_queue.append(patch.queue_notice_call_data(patch.CALL_QUEUE_BUFFER_ADDRESS))
        self.write_call_queue(persisted_index, commit_index)

    def tick_call_queue(self):
        if self.call_queue and dme.read_word(patch.CALL_QUEUE_COUNT_ADDRESS) == 0:
            persistent_index = dme.read_word(PERSISTED_ITEMS_RECEIVED_INDEX_ADDRESS)
            self.write_call_queue(persistent_index, persistent_index)

    def give_item(self, item_id: int, quantity: int):
        self.call_queue.append(patch.give_item_call_data(item_id, quantity))

    def give_xpapsp(self, xp: int, ap: int, sp: int):
        characters_address = dme.read_word(SAVE_POINTER_ADDRESS) + CHARACTERS_OFFSET
        self.call_queue += [patch.give_xpapsp_call_data(characters_address + character_id * CHARACTER_SIZE, xp, ap, sp) for character_id in CHARACTER_IDS.values()]

    def write_call_queue(self, expected_index, commit_index):
        enqueue, self.call_queue = self.call_queue[:patch.CALL_QUEUE_DATA_CAPACITY], self.call_queue[patch.CALL_QUEUE_DATA_CAPACITY:]
        dme.write_word(patch.CALL_QUEUE_EXPECTED_INDEX_ADDRESS, expected_index)
        dme.write_word(patch.CALL_QUEUE_COMMIT_INDEX_ADDRESS, commit_index)
        dme.write_bytes(patch.CALL_QUEUE_DATA_ADDRESS, b"".join(enqueue))
        dme.write_word(patch.CALL_QUEUE_COUNT_ADDRESS, len(enqueue)) # write count last to ensure data is ready

GAME_ID = "SX4E01"
GAME_ID_ADDRESS = 0x80000000 # must be GAME_ID
SCENARIO_FLAG_ADDRESS = 0x805718CA # u16: current scenario (story progress)
MAP_ID_ADDRESS = 0x80664184 # u32: map id in FLD_maplist (~area, see MAP_TO_AREA)
MINIMAP_POINTER_ADDRESS = 0x80663FB0 # u32: minimap pointer, nullptr if map loading
MINIMAP_FLOOR_OFFSET = 0xC9 # u8: map floor id in BDAT minimaplist<mapcode>, 0 if map loading

# Flags are stored in blocks of 32 u32's, 512 u16's, 2048 u8's, and 11440 u1's. Addressing a flag requires computing the
# block address (quantity * size of flags) and the block ID offset (just quantity of flags).
FLAGS_ADDRESS = 0x80571848
# Note: All u32 flags appear unused from testing & review of saves, but starting from the end seems the safest.
PERSISTED_ITEMS_RECEIVED_INDEX_FLAG_ID = 31 # u32: persisted ctx.items_received index of the last committed item, for debouncing
PERSISTED_ITEMS_RECEIVED_INDEX_ADDRESS = FLAGS_ADDRESS + PERSISTED_ITEMS_RECEIVED_INDEX_FLAG_ID * 4
BITFLAGS_ADDRESS = FLAGS_ADDRESS + 32 * 4 + 512 * 2 + 2048 * 1 # quantity * size
BITFLAGS_ID_OFFSET = 32 + 512 + 2048 # quantity
ENEMY_FLAGS_ID = 7492 # flag_id of enemy flag 0 (poplist<mapcode> NAMED_FLG)
ENEMY_FLAGS_COUNT = 242 # enemy flag 0..241
GIMMICK_FLAGS_ID = 11464 # flag_id of gimmick flag 0 (Gimlist<mapcode> ID)
SATORL_GUARDIAN_FLAG_INDEXES = {"gimmick": 180, "enemy": 81} # Remap gimmick flag to unused Satorl Marsh enemy flag
DRAGON_KING_ALCAR_FLAG_INDEXES = {"gimmick": 495, "enemy": 142} # Remap gimmick flag to unused Prison Island enemy flag
LANDMARK_FLAGS_ID = 8392 # flag_id of landmark id 0
LANDMARK_FLAGS_COUNT = 432 # landmark id 0..431

def bitflags(flag_id: int, count: int) -> list[bool]:
    bitflag_id = flag_id - BITFLAGS_ID_OFFSET
    first_word = bitflag_id // 32
    last_word = (bitflag_id + count - 1) // 32
    total_words = last_word - first_word + 1
    words = struct.unpack(f">{total_words}I", dme.read_bytes(BITFLAGS_ADDRESS + 4 * first_word, 4 * total_words))
    bits = [bitflag_id % 32 + i for i in range(count)]
    return [bool(words[bit // 32] >> (bit % 32) & 1) for bit in bits]

MAP_OBJECT_POSITION_OFFSET = 0x3C # f32[3]: xyz
MAP_OBJECT_FLAGS_OFFSET = 0x68 # u32
MAP_OBJECT_FLAG_DISPLAYED = 0x100000 # displays the object & allows interactions (zone type=interact, NPCs)
MAP_OBJECT_BDAT_ID_OFFSET = 0x8C # u16: BDAT id (zone type=interact FLD_pointlist, NPCs FLD_npclist)
MAP_ZONES_ADDRESS = 0x8057389C # linked_list: see linked_list(...)
MAP_ZONE_FLAG_NO_COLLISION = 0x40000 # disables zone enter/exit collision triggers
MAP_ZONE_TYPE_OFFSET = 0x94 # u32
MAP_ZONE_TYPES = {0: "interact", 1: "exit", 2: "event", 3: "town", 4: "location", 5: "script", 6: "warp"}
MAP_EXIT_TARGET_OFFSET = 0x120 # char[4]: string <chapter><location> of BDAT ma<mapcode> (e.g. 0101)
MAP_NPCS_ADDRESS = 0x8057383C # linked_list: see linked_list(...)
MAP_GIMMICKS_ADDRESS = 0x805739D0 # u32[128]: count at MAP_GIMMICKS_COUNT_OFFSET
MAP_GIMMICKS_COUNT_OFFSET = 0x20C # u32
MAP_BARRIER_VTABLE = 0x80535900 # CfGimmickLock instances, barriers from BDAT FieldLock<mapcode>
MAP_BARRIER_POSITION_OFFSET = 0x4 # f32[3]: xyz
MAP_BARRIER_SCENARIO_RANGE_OFFSET = 0x6C # u16[2]: min/max scenarios to enable the barrier
MAP_LOCKS = {
    # (type, area, *key): target (area or battle), # trigger scenario -> final scenario
    # Exits default to the exit target, but Bionis' Interior (Third Lung) is unlocked with Makna Forest instead.
    ("exit", "Satorl Marsh", "Bionis' Interior"): "Makna Forest",
    ("exit", "Makna Forest", "Bionis' Interior"): "Makna Forest",
    # Exits default to the exit target, but some transition through a locked map for cutscenes and need overrides.
    ("exit", "Bionis' Interior", "Sword Valley"): "Makna Forest", # scenario 114 -> 115
    ("exit", "Makna Forest", "Sword Valley"): "Valak Mountain", # scenario 229 -> 230
    ("exit", "Central Factory", "Sword Valley"): "Agniratha", # scenario 321 -> 324
    # Scripts can trigger at a position; lock any that change maps or may result in softlocks.
    ("script", "Colony 9", -841, -270): "Ancient Machines",  # scenario 18, anti-softlock (requires Break/Topple)
    ("script", "Makna Forest", 353, -625): "Puera Telethia",  # scenario 121, anti-softlock (requires Monado Purge)
    ("barrier", "Makna Forest", 343, -614): "Puera Telethia",  # scenario 123, enabled early to block travel through above zone
    ("script", "Makna Forest", 1230, -281): "Frontier Village", # scenario 129 -> 130
    # ("script", "Makna Forest", 2327, 266): "Frontier Village", # scenario 138 -> 143, only reachable after Frontier Village
    ("script", "Eryth Sea", 1834, -2): "Alcamoth", # scenario 150 -> 153
    ("script", "Eryth Sea", 2953, -2): "High Entia Tomb", # scenario 170 -> 171
    # ("script", "Prison Island", -562, 28): "Alcamoth", # scenario 206 -> 216, only reachable after Alcamoth
    ("script", "Galahad Fortress", -240, 0): "Fallen Arm", # scenario 262 -> 268
    # ("script", "Agniratha", -1428, 0): "Fallen Arm", # scenario 335 -> 340, only reachable after Fallen Arm
    # Interacts/NPCs can have yes/no prompts that advance the story; lock any that change maps.
    ("interact", "Prison Island (Sunken)", -506, -27): "Memory Space",  # scenario 390 -> 393
    ("npc", "Frontier Village", 533): "Eryth Sea", # scenario 146 -> 148
    # ("npc", "Eryth Sea", 808): "Makna Forest", # scenario 227 -> 228, only reachable after Makna Forest
    ("npc", "Colony 6", 37): "Bionis' Interior", # scenario 380 -> 381
}

SAVE_POINTER_ADDRESS = 0x80663E88
CHARACTERS_OFFSET = 0x41F0
CHARACTER_IDS = {"Shulk": 1, "Reyn": 2, "Fiora": 3, "Dunban": 4, "Sharla": 5, "Riki": 6, "Melia": 7, "Seven": 8}
CHARACTER_SIZE = 0x3DD4
CHARACTER_ART_SETS_OFFSET = 0xE8
ART_SET_SIZE = 0x49
ART_SET_LEARNED_SIZE = 2 # u8[2]: learned, manuals
ART_SET_MANUAL_OFFSET = 1
ART_SET_MANUAL_FLAGS = {1: 0x00, 2: 0x80, 3: 0x80 | 0x40} # art copies to learned, intermediate, advanced flags
ART_SET_PALETTE_OFFSET = 0x31 # u8[ART_SET_PALETTE_COUNT]: art id in pc_arts
ART_SET_PALETTE_COUNT = 24 # 8 arts, 8 Monado arts (Shulk only), 1-8 Talent arts (e.g. Dunban's is multiple arts)
COLLECTOPAEDIA_OFFSET = 0x3866 # u1[...]: collectable id in ITM_collectlist
COLLECTOPAEDIA_COUNT = 301 # id 0..300 (0 unused, 301+ unused)

def bitarray(address: int, count: int) -> list[bool]:
    # u8[]: least significant bit first (unlike flags, which are u32 words)
    data = dme.read_bytes(address, (count + 7) // 8)
    return [bool(data[i // 8] >> (i % 8) & 1) for i in range(count)]

BDAT_STATIC_SECTION_POINTER_ADDRESS = 0x805705D0 # u32: BDAT section 0 pointer (static data loaded on boot)
BDAT_SECTION_TABLE_OFFSETS_OFFSET = 0x8 # u32[count at 0x0]: array of section bdat table offsets
BDAT_TABLE_ROWS_OFFSET_OFFSET = 0xE
BDAT_PC_ARTS_INDEX = 114
BDAT_PC_ARTS_COUNT = 152
BDAT_PC_ARTS_ROW_SIZE = 0x40
BDAT_PC_ARTS_IDX_OFFSET = 0x36 # u8: index used in character art sets
BDAT_PC_ARTS_GET_TYPE_OFFSET = 0x37 # u8
BDAT_PC_ARTS_GET_TYPES = {"level": 1, "story": 2}
BDAT_PC_ARTS_GET_LV_OFFSET = 0x38 # u8
BDAT_SKILLS_INDEX = 10 # BTL_skilllist
BDAT_SKILLS_ROW_SIZE = 0x2C
BDAT_SKILLS_MAX_OFFSET = 0xE # u16: maximum total value of equipped gems
BDAT_ITEMS_INDEX = 31 # ITM_itemlist
BDAT_ITEMS_ROW_SIZE = 0x10
BDAT_ITEMS_GEM_EFFECT_OFFSET = 0x9 # u8: gem effect value, random if zero (BDAT "percent" column)
QUICK_STEP_SKILL_ID = 77
QUICK_STEP_EFFECT_OVERRIDES = {"I": 15, "II": 30, "III": 50, "IV": 75, "V": 100}

def static_bdat_rows_address(index: int) -> int:
    static_section_address = dme.read_word(BDAT_STATIC_SECTION_POINTER_ADDRESS)
    bdat_table_address = static_section_address + dme.read_word(static_section_address + BDAT_SECTION_TABLE_OFFSETS_OFFSET + 4 * index)
    bdat_rows_offset, = struct.unpack(">H", dme.read_bytes(bdat_table_address + BDAT_TABLE_ROWS_OFFSET_OFFSET, 2))
    return bdat_table_address + bdat_rows_offset

def linked_list(address: int) -> list[int]:
    # cyclical linked list, with a sentinel start at address + 4, node.next at offset 0, and node.value at offset 8.
    sentinel = dme.read_word(address + 4)
    values = []
    node = dme.read_word(sentinel)
    while node != sentinel and len(values) < 128: # defensive iteration limit, real lengths <100 from testing
        values.append(dme.read_word(node + 8))
        node = dme.read_word(node)
    return values
