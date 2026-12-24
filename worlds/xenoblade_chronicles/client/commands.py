import argparse
from collections import Counter
from CommonClient import ClientCommandProcessor
import contextlib
import io
from MultiServer import mark_raw
from pathlib import Path
import settings
import shlex
from Utils import get_intended_text
from . import patch
from ..data import AREAS, ARTS, BATTLES, COLLECTOPAEDIA, LANDMARKS, UNIQUES
from ..items import ID_TO_NAME as ITEM_ID_TO_NAME
from ..locations import NAME_TO_ID as LOCATION_NAME_TO_ID
from ..world import XenobladeChroniclesWorld

class XenobladeChroniclesCommandProcessor(ClientCommandProcessor):
    ctx: "XenobladeChroniclesContext"

    @mark_raw
    def _cmd_xc(self, arguments: str = ""):
        """Commands for Xenoblade Chronicles, run /xc --help for usage."""
        parser = argparse.ArgumentParser("/xc")
        subparsers = parser.add_subparsers(dest="subcommand", required=True)
        parser_patch = subparsers.add_parser("patch",
          help="Install the Riivolution patch (`/xc patch --help` for details).",
          description="Install the Riivolution patch to Dolphin's Riivolution folder (right-click game -> `Start with Riivolution Patches...` -> `Open Riivolution XML...`).",
        )
        parser_patch.add_argument("riivolution_path", type=str, nargs="*", action=SpacedOrQuotedString, help="Dolphin's Riivolution folder path, defaulting to the last used path.")
        parser_tracker = subparsers.add_parser("tracker",
          help="Display information on received items and checked locations.",
          description="Display information on received items (Areas/Arts) and checked locations for an area (Landmarks, Battles, Unique Monsters, & Collectopaedia Pages).",
        )
        parser_tracker.add_argument("area", type=str, nargs="*", action=SpacedOrQuotedString, help="Area of displayed locations, defaulting to current area in-game.")
        if (args := self.parse(parser, arguments)) is not None:
            getattr(self, f"xc_{args.pop("subcommand")}")(**args)

    def xc_patch(self, riivolution_path: str):
        riivolution_path = Path(riivolution_path or XenobladeChroniclesWorld.settings.riivolution_path)
        if not riivolution_path.is_dir():
            self.output(f"Provided path does not exist: {riivolution_path}.")
            self.output(f" 1. In Dolphin, right-click the game and select `Start with Riivolution Patches...`.")
            self.output(f" 2. Select `Open Riivolution XML...` to view Dolphin's Riivolution folder.")
            self.output(f" 3. Copy the folder path to use in `/xc patch <riivolution_path>`.")
        else:
            patch.install(riivolution_path)
            XenobladeChroniclesWorld.settings.riivolution_path = str(riivolution_path)
            settings.get_settings().save() # settings only autosaves on exit
            self.output(f"Patch installed, restart the game with Riivolution Patches enabled:")
            self.output(f" 1. In Dolphin, right-click the game and select `Start with Riivolution Patches...`.")
            self.output(f" 2. Verify that the `Xenoblade Chronicles Archipelago.xml` patch is listed and `Enabled`.")
            self.output(f" 3. Select `Start`, or `Save as Preset...` to save a Game Mod preset that can be launched directly.")

    def xc_tracker(self, area: str):
        if not self.ctx.dolphin.state or self.ctx.slot is None:
            self.output("Tracker commands require Dolphin and the server to be connected.")
            return
        area = area or self.ctx.dolphin.state["current_area"]
        area, area_usable, area_response = get_intended_text(area, AREAS.keys())
        if not area_usable:
            self.output(f"Invalid area: {area_response}.")
            return
        copies_received = Counter(ITEM_ID_TO_NAME[item.item] for item in self.ctx.items_received)
        match self.ctx.slot_data["goal"]:
            case "metal_face": goal_area = "Prison Island"
            case "yaldabaoth": goal_area = "Agniratha"
            case "zanza" | _: goal_area = "Memory Space"
        areas = list(AREAS)[:list(AREAS).index(goal_area) + 1]
        areas_unlocked = min(copies_received["Area"], len(areas))
        self.output(f"Areas: {areas_unlocked}/{len(areas)} unlocked (Current: {areas[areas_unlocked - 1]})")
        arts = [name for name, art in ARTS.items() if not (self.ctx.slot_data["goal"] == "metal_face" and art["character"] == "Seven")]
        arts_learned = [name for name in arts if copies_received[name]]
        arts_intermediate = [name for name in arts_learned if len(ARTS[name]["manuals"]) >= 1 and copies_received[name] >= 2]
        arts_advanced = [name for name in arts_intermediate if len(ARTS[name]["manuals"]) >= 2 and copies_received[name] >= 3]
        self.output(f"Arts: {len(arts_learned)}/{len(arts)} unlocked (Intermediate: {len(arts_intermediate)}, Advanced: {len(arts_advanced)})")
        self.output(f"{area} Locations (*total*, not in-logic):")
        regions = AREAS[area]["regions"]
        self.output_tracker_locations("Landmarks", {name: name for name, landmark in LANDMARKS.items() if landmark["region"] in regions})
        self.output_tracker_locations("Battles", {name: name for name, battle in BATTLES.items() if battle["region"] in regions})
        self.output_tracker_locations("Unique Monsters", {name: name for name, unique in UNIQUES.items() if unique["region"] in regions})
        self.output_tracker_locations("Collectopaedia Pages", {name: name.removeprefix(f"{area} ") for area, page in COLLECTOPAEDIA.items() if page["region"] in regions for name in page["categories"]})

    def output_tracker_locations(self, title: str, locations: dict[str, str]):
        locations = {name: display for name, display in locations.items() if LOCATION_NAME_TO_ID[name] in self.ctx.server_locations}
        missing = [display for name, display in locations.items() if LOCATION_NAME_TO_ID[name] not in self.ctx.checked_locations]
        self.output(f" - {title}: {len(locations) - len(missing)}/{len(locations)}{f" (Missing: {', '.join(missing)})" if missing else ""}")

    @mark_raw
    def _cmd_xcdebug(self, arguments: str = ""):
        """Debug commands for Xenoblade Chronicles, run /xcdebug --help for usage."""
        if not self.ctx.dolphin.state:
            self.output("Debug commands require Dolphin to be connected.")
            return
        parser = argparse.ArgumentParser("/xcdebug")
        subparsers = parser.add_subparsers(dest="subcommand", required=True)
        parser_state = subparsers.add_parser("state", help="View dolphin state items.")
        parser_give_item = subparsers.add_parser("give_item", help="Queue give_item call.")
        parser_give_item.add_argument("item_id", type=int)
        parser_give_item.add_argument("quantity", type=int, nargs="?", default=1)
        parser_give_xpapsp = subparsers.add_parser("give_xpapsp", help="Queue give_xpapsp call.")
        parser_give_xpapsp.add_argument("xp", type=int)
        parser_give_xpapsp.add_argument("ap", type=int, nargs="?", default=0)
        parser_give_xpapsp.add_argument("sp", type=int, nargs="?", default=0)
        if (args := self.parse(parser, arguments)) is not None:
            getattr(self, f"xcdebug_{args.pop("subcommand")}")(**args)

    def xcdebug_state(self):
        self.output("Dolphin State:")
        for key, value in self.ctx.dolphin.state.items():
            if key in ["collectopaedia", "enemies", "landmarks"]:
                for i in range(0, len(value), 128):
                    bits = "".join(str(int(bit)) for bit in value[i:i + 128]).ljust(128, "0")
                    self.output(f" - {key}[{i:03}:{i + 128}]: 0x{int(bits, 2):032X}")
            else:
                self.output(f" - {key}: {value}")

    def xcdebug_give_item(self, item_id: int, quantity: int):
        self.ctx.dolphin.give_item(item_id, quantity)
        self.output(f"Sent give_item call to game for processing.")

    def xcdebug_give_xpapsp(self, xp: int, ap: int, sp: int):
        self.ctx.dolphin.give_xpapsp(xp, ap, sp)
        self.output(f"Sent give_xpapsp call to game for processing.")

    def parse(self, parser, arguments):
        try:
            with contextlib.redirect_stdout(io.StringIO()) as out: # --help
                with contextlib.redirect_stderr(out): # parse errors
                    return vars(parser.parse_args(shlex.split(arguments, posix=False))) # disable backslash escapes
        except SystemExit: # --help
            self.output(out.getvalue())
        except ValueError as e: # shlex.split unclosed quote
            self.output(e)
        return None

class SpacedOrQuotedString(argparse.Action):
    def __call__(self, _parser, namespace, values, _option_string):
        setattr(namespace, self.dest, " ".join(values).strip("\""))
