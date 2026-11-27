import json
import struct
import zlib
from pathlib import Path
from . import dolphin

NAME = "Xenoblade Chronicles Archipelago"

# Addresses 0x80001900-0x80002FFF appear free for modding, data starts at 0x80001900 and code at 0x80002000.
# Dolphin's Gecko cheat codes use this as well, which is a good sign but also means this is incompatible with Gecko.
HOOKS_HASH_ADDRESS = 0x80001900 # u32: must be HOOKS_HASH (see below)
GIVE_XPAPSP_DATA_ADDRESS = 0x80001908 # u32 XP, u16 AP, u16 SP: triggers GIVE_XPAPSP_HOOK when nonzero

# Gives XP/AP/SP values stored in GIVE_XPAPSP_DATA_ADDRESS, which are all controlled by a single function.
# Hooks into a part of the message queue after an initial guard for game state (e.g. paused).
GIVE_XPAPSP_HOOK = {
    "hook_address": 0x80191FAC,
    "hook_instruction": 0x4BE70054, # b 0x80002000
    "hook_original": 0x3FE08053, # lis r31, -0x7fad
    "code_address": 0x80002000,
    "code_instructions": [
        # run when GIVE_XPAPSP_DATA_ADDRESS is nonzero
        # r0/r12/r31/cr0 are safe to overwrite, allowing this check before work to save/restore registers
        0x3FE08000, # lis r31, 0x8000
        0x801F1908, # lwz r0, 0x1908(r31)
        0x819F190C, # lwz r12, 0x190c(r31)
        0x7C006379, # or. r0, r0, r12
        0x41820058, # beq original
        # push stack frame & save message queue registers (lr, r3-31)
        0x9421FF80, # stwu r1, -0x80(r1)
        0x7C0802A6, # mflr r0
        0x90010084, # stw r0, 0x84(r1)
        0xBC610008, # stmw r3, 8(r1)
        # initialize loop variable to 1 (character id 1-8)
        0x3BC00001, # li r30, 1
        # loop: for each character, giveXpApSp
        0x7FC3F378, # mr r3, r30
        0x4809D649, # bl 0x8009f674 getCharacter(id)
        0x809F1908, # lwz r4, 0x1908(r31)
        0xA0BF190C, # lhz r5, 0x190c(r31)
        0xA0DF190E, # lhz r6, 0x190e(r31)
        # Note: Homs Fiora (id 3) receives double SP and is skipped when scenario >= 29
        0x480A0B95, # bl 0x800a2bd0: giveXpApSp(character, xp, ap, sp)
        # continue/break loop (character id 1-8)
        0x3BDE0001, # addi r30, r30, 1
        0x2C1E0008, # cmpwi r30, 8
        0x4081FFE0, # ble loop
        # clear GIVE_XPAPSP_DATA_ADDRESS
        0x38000000, # li r0, 0
        0x901F1908, # stw r0, 0x1908(r31)
        0x901F190C, # stw r0, 0x190c(r31)
        # restore message queue registers (lr, r3-31) & pop stack frame
        0xB8610008, # lmw r3, 8(r1)
        0x80010084, # lwz r0, 0x84(r1)
        0x7C0803A6, # mtlr r0
        0x38210080, # addi r1, r1, 0x80
        # original: run the instruction replaced by the hook, then continue the message queue function after it
        0x3FE08053, # lis r31, -0x7fad
        0x4818FF44, # b 0x80191fb0
    ],
}

HOOKS = [GIVE_XPAPSP_HOOK]
HOOKS_HASH = zlib.crc32(json.dumps(HOOKS).encode())

def install(dolphin_user_path: Path):
    # This installs a Riivolution Patch (builtin Dolphin support): See https://riivolution.github.io/wiki/Patch_Format
    patches = [(HOOKS_HASH_ADDRESS, f"{HOOKS_HASH:08X}", 0x0)]
    for hook in HOOKS:
        patches.append((hook["hook_address"], f"{hook["hook_instruction"]:08X}", hook["hook_original"]))
        patches.append((hook["code_address"], struct.pack(f">{len(hook["code_instructions"])}I", *hook["code_instructions"]).hex().upper(), 0x0))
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
    path = dolphin_user_path / "Load" / "Riivolution" / "riivolution" / f"{NAME}.xml"
    path.parent.mkdir(exist_ok=True)
    path.write_text(patch, encoding="utf-8")
