from CommonClient import ClientCommandProcessor
from pathlib import Path
from . import patch
from ..data import AREAS, LANDMARKS, UNIQUES

class XenobladeChroniclesCommandProcessor(ClientCommandProcessor):
    ctx: "XenobladeChroniclesContext"

    def _cmd_xc(self):
        """Xenoblade Chronicles base command."""
        self.output("TODO")

    def _cmd_xc_patch(self, dolphin_user_directory: str) -> bool:
        """Install the patch (see https://wiki.dolphin-emu.org/index.php?title=Controlling_the_Global_User_Directory)."""
        dolphin_user_path = Path(dolphin_user_directory)
        if not dolphin_user_path.exists():
            self.output(f"Provided directory does not exist: {dolphin_user_path}.")
            self.output(f" 1. In Dolphin, right-click the ROM and select `Start with Riivolution Patches...`.")
            self.output(f" 2. Select `Open Riivolution XML...` to view Dolphin's Riivolution folder.")
            self.output(f" 3. The directory is the path before `/Load/Riivolution` (likely containing `dolphin`).")
            return False
        patch.install(dolphin_user_path)
        self.output(f"Patch installed, restart the game and ensure Riivolution Patches are running:")
        self.output(f" 1. In Dolphin, right-click the ROM and select `Start with Riivolution Patches...`.")
        self.output(f" 2. Verify that the `Xenoblade Chronicles Archipelago.xml` patch is listed and Enabled.")
        self.output(f" 3. Select `Start`, or `Save as Preset...` to save a ROM preset that can be launched directly.")
        return True

    def _cmd_xc_debug_state(self) -> bool:
        """Display all state."""
        if not self.ctx.dolphin.state:
            self.output("Dolphin state is not available (is it connected?).")
            return False
        self.output("Dolphin State:")
        for key, value in self.ctx.dolphin.state.items():
            if key in ["landmarks", "uniques"]:
                for i in range(0, len(value), 128):
                    bits = "".join(str(int(flag)) for flag in value[i:i + 128]).ljust(128, "0")
                    self.output(f" - {key}[{i:03}:{i + 128}]: 0x{int(bits, 2):032X}")
            else:
                self.output(f" - {key}: {value}")
        return True

    def _cmd_xc_debug_landmarks(self, filter: str = None) -> bool:
        """Display landmark state filtered by area/map (default = current map)."""
        return self._debug_flags("Landmarks", LANDMARKS, "landmarks", "id", filter)

    def _cmd_xc_debug_uniques(self, filter: str = None) -> bool:
        """Display unique monster state filtered by area/map (default = current map)."""
        return self._debug_flags("Unique Monsters", UNIQUES, "uniques", "flag", filter)

    def _debug_flags(self, title: str, data: dict, state_key: str, data_key: str, filter: str | None) -> bool:
        if not self.ctx.dolphin.state:
            self.output("Dolphin state is not available (is it connected?).")
            return False
        filter = filter if filter is not None else str(self.ctx.dolphin.state["current_map"])
        regions = [region for name, area in AREAS.items() if filter in [name, str(area["map"])] for region in area["regions"]]
        if not regions:
            self.output(f"Invalid area/map filter: {filter}.")
            return False
        self.output(f"{title}:")
        for name, value in data.items():
            if value["region"] in regions:
                self.output(f" - {name}: {self.ctx.dolphin.state[state_key][value[data_key]]}")
        return True

    def _cmd_xc_debug_give_xpapsp(self, xp: str, ap: str = "0", sp: str = "0") -> bool:
        """Give XP/AP/SP to all characters (ap default = 0, sp default = 0)."""
        if not self.ctx.dolphin.state:
            self.output("Dolphin state is not available (is it connected?).")
            return False
        if not all(value.isdigit() for value in [xp, ap, sp]):
            self.output(f"Invalid XP/AP/SP: {xp} {ap} {sp}.")
            return False
        self.ctx.dolphin.give_xpapsp(int(xp), int(ap), int(sp))
        self.output(f"Send XP/AP/SP data to game for processing.")
        return True
