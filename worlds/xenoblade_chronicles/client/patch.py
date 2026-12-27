import json
import struct
import zlib
from pathlib import Path
from . import dolphin

NAME = "Xenoblade Chronicles Archipelago"

# Addresses 0x80001900-0x80002FFF appear free for modding, data starts at 0x80001900 and code at 0x80002000.
# Dolphin's Gecko cheat codes use this as well, which is a good sign but also means this is incompatible with Gecko.
PATCH_HASH_ADDRESS = 0x80001900 # u32: must be PATCH_HASH (see below)

# The CALL_QUEUE_HOOK allows dolphin.py to queue calling arbitrary functions:
#   1. This runs alongside the game's message queue which waits if the game is paused/loading. Consequently, addresses
#      in arguments MUST be stable across game state INCLUDING SAVES: e.g. save data is fine but map data is not.
#   2. This contains built-in support for debouncing calls based on the persisted ctx.items_received index to ensure
#      non-idempotent calls can be processed atomically. Calls are ignored if the EXPECTED_INDEX differs from the
#      persisted index, and if run updates the persisted index to COMMIT_INDEX.
CALL_QUEUE_COUNT_ADDRESS = 0x80001904 # u32: count of calls in CALL_QUEUE_DATA_ADDRESS, nonzero triggers CALL_QUEUE_HOOK
CALL_QUEUE_EXPECTED_INDEX_ADDRESS = 0x80001908 # u32: expected value of persisted index, discards calls if different
CALL_QUEUE_COMMIT_INDEX_ADDRESS = 0x8000190C # u32: commit value to write to persisted index after calls finish
CALL_QUEUE_DATA_ADDRESS = 0x80001910 # CALL_DATA_SIZE[CALL_QUEUE_DATA_CAPACITY]
CALL_QUEUE_DATA_CAPACITY = 64
CALL_DATA_SIZE = 0x14 # u32[1] function address, u32[4] r3-r6 arguments
CALL_QUEUE_BUFFER_ADDRESS = 0x80001E10 # u8[CALL_QUEUE_BUFFER_CAPACITY]: arbitrary storage buffer, e.g. text notices
CALL_QUEUE_BUFFER_CAPACITY = 64
CALL_QUEUE_HOOK = {
    "hook_address": 0x80191FAC,
    "hook_instruction": 0x4BE70054, # b 0x80002000
    "hook_original": 0x3FE08053, # lis r31, -0x7fad
    "code_address": 0x80002000,
    "code_instructions": [
        # run when CALL_QUEUE_COUNT_ADDRESS is nonzero
        # r0/r12/r31/cr0 are safe to overwrite, allowing this check before work to save/restore registers
        0x3FE08000, # lis r31, 0x8000
        0x801F1904, # lwz r0, 0x1904(r31)
        0x2C000000, # cmpwi r0, 0
        0x41820088, # beq original
        # wait for game state flags of map loaded (0x1000) and not map load triggered (0x4) for notice messages
        0x800DA5A4, # lwz r0, -0x5a5c(r13): r13 is the game's global state base address
        0x70001004, # andi. r0, r0, 0x1004
        0x2C001000, # cmpwi r0, 0x1000
        0x40820078, # bne original
        # push stack frame & save message queue registers (lr, r3-31)
        0x9421FF80, # stwu r1, -0x80(r1)
        0x7C0802A6, # mflr r0
        0x90010084, # stw r0, 0x84(r1)
        0xBC610008, # stmw r3, 8(r1)
        # discards calls if the persisted index (0x805718C4) differs from the CALL_QUEUE_EXPECTED_INDEX_ADDRESS value
        0x3F808057, # lis r28, 0x8057
        0x809C18C4, # lwz r4, 0x18c4(r28)
        0x80BF1908, # lwz r5, 0x1908(r31)
        0x7C042800, # cmpw r4, r5
        0x4082003C, # bne clear
        # initialize loop variables to CALL_QUEUE_COUNT_ADDRESS value and CALL_QUEUE_DATA_ADDRESS address
        0x83BF1904, # lwz r29, 0x1904(r31)
        0x3BDF1910, # addi r30, r31, 0x1910
        # loop: iterate calls and call function(r3, r4, r5, r6)
        0x819E0000, # lwz r12, 0(r30)
        0x7D8903A6, # mtctr r12
        0x807E0004, # lwz r3, 4(r30)
        0x809E0008, # lwz r4, 8(r30)
        0x80BE000C, # lwz r5, 0xc(r30)
        0x80DE0010, # lwz r6, 0x10(r30)
        0x4E800421, # bctrl
        # continue/break loop at CALL_QUEUE_COUNT_ADDRESS value
        0x3BDE0014, # addi r30, r30, 0x14
        0x37BDFFFF, # subic. r29, r29, 1
        0x4082FFDC, # bne loop
        # commit: set the persisted index (0x805718C4) to CALL_QUEUE_COMMIT_INDEX_ADDRESS
        0x809F190C, # lwz r4, 0x190c(r31)
        0x909C18C4, # stw r4, 0x18c4(r28)
        # clear: clear CALL_QUEUE_COUNT_ADDRESS
        0x38000000, # li r0, 0
        0x901F1904, # stw r0, 0x1904(r31)
        # restore message queue registers (lr, r3-31) & pop stack frame
        0xB8610008, # lmw r3, 8(r1)
        0x80010084, # lwz r0, 0x84(r1)
        0x7C0803A6, # mtlr r0
        0x38210080, # addi r1, r1, 0x80
        # original: run the instruction replaced by the hook, then continue the message queue function after it
        0x3FE08053, # lis r31, -0x7fad
        0x4818FF18, # b 0x80191fb0
    ],
}
HOOKS = [CALL_QUEUE_HOOK]

INSTRUCTIONS = [
    # XP/AP/SP Bonuses require patching game checks for story progress / party members that would remove bonuses.
    # Allow SP to be earned before the Skills tutorial (scenario 16). Includes landmark SP but not battle SP.
    {"address": 0x80263938, "instruction": 0x60000000, "original": 0x4082003C}, # bne 0x80263974 -> nop: remove skills tutorial flag check
    # Prevent resetting Dunban's stats when joining the party during the Mechon Attack (scenario 29).
    {"address": 0x8004ABF0, "instruction": 0x2C1F000C, "original": 0x2C030000}, # cmpwi r3, 0 -> cmpwi r31, 12: replace NG+ check with "is Prologue Dunban", character_id=12
    # Prevent copying Seven's AP from Fiora when joining the party. Retains 40000 initial AP (Wii bug, fixed in DE).
    {"address": 0x80080170, "instruction": 0x60000000, "original": 0x4E800421}, # bctrl -> nop: remove call setAP

    # Disable player character movement speed limit of 40.0 km/h to allow stronger Quick Step gems to function.
    {"address": 0x8017BC3C, "instruction": 0x60000000, "original": 0xD05F1840}, # stfs f2, 0x1840(r31) -> nop: remove clamp upper speed assignment
]

PATCH_HASH = zlib.crc32(json.dumps([HOOKS, INSTRUCTIONS]).encode())

def install(riivolution_path: Path):
    # This installs a Riivolution Patch (builtin Dolphin support): See https://riivolution.github.io/wiki/Patch_Format
    patches = [(PATCH_HASH_ADDRESS, f"{PATCH_HASH:08X}", 0x0)]
    for hook in HOOKS:
        patches.append((hook["hook_address"], f"{hook["hook_instruction"]:08X}", hook["hook_original"]))
        patches.append((hook["code_address"], struct.pack(f">{len(hook["code_instructions"])}I", *hook["code_instructions"]).hex().upper(), 0x0))
    for instruction in INSTRUCTIONS:
        patches.append((instruction["address"], f"{instruction["instruction"]:08X}", instruction["original"]))
    patch = f"""
    <wiidisc version="1">
        <id game="{dolphin.GAME_ID}"/>
        <options>
            <section name="Options">
                <option name="Archipelago Enabled" default="1">
                    <choice name="Enabled">
                        <patch id="hooks"/>
                    </choice>
                </option>
            </section>
        </options>
        <patch id="hooks">
            {"\n            ".join(f'<memory offset="0x{address:08X}" value="{value}" original="{original:08X}"/>' for address, value, original in patches)}
        </patch>
    </wiidisc>
    """
    path = riivolution_path / "riivolution" / f"{NAME}.xml"
    path.parent.mkdir(exist_ok=True)
    path.write_text(patch, encoding="utf-8")

GIVE_ITEM_ADDRESS = 0x801591A0 # giveItem(u16 item_id, u32 quantity)
def give_item_call_data(item_id: int, quantity: int) -> bytes:
    return struct.pack(">IxxHIII", GIVE_ITEM_ADDRESS, item_id, quantity, 0, 0)

GIVE_XPAPSP_ADDRESS = 0x800A2BD0 # giveXpApSp(character, u32 xp, u16 ap, u16 sp)
# Note: Fiora (character_id 3) receives double SP and is skipped when scenario >= 29
def give_xpapsp_call_data(character_address: int, xp: int, ap: int, sp: int) -> bytes:
    return struct.pack(">IIIxxHxxH", GIVE_XPAPSP_ADDRESS, character_address, xp, ap, sp)

QUEUE_NOTICE_ADDRESS = 0x80135D78 # queueNotice(char* text)
def queue_notice_call_data(text_address: int) -> bytes:
    return struct.pack(">IIIII", QUEUE_NOTICE_ADDRESS, text_address, 0, 0, 0)

SYNC_ARTS_ADDRESS = 0x800A1E34 # syncArts(character): see dolphin.tick_art_locks comments for behavior
def sync_arts_call_data(character_address: int) -> bytes:
    return struct.pack(">IIIII", SYNC_ARTS_ADDRESS, character_address, 0, 0, 0)
