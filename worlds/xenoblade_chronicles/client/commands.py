from CommonClient import ClientCommandProcessor
from ..data import AREAS, LANDMARKS, UNIQUES

class XenobladeChroniclesCommandProcessor(ClientCommandProcessor):
    ctx: "XenobladeChroniclesContext"

    def _cmd_xc(self):
        """Xenoblade Chronicles base command."""
        self.output("TODO")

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
