import argparse
from CommonClient import ClientCommandProcessor
import contextlib
import io
from MultiServer import mark_raw
from pathlib import Path
import settings
import shlex
from . import patch
from ..data import AREAS, LANDMARKS, UNIQUES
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
        parser_patch.add_argument("riivolution_path", type=str, nargs="*", action=SpacedOrQuotedString)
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

    @mark_raw
    def _cmd_xcdebug(self, arguments: str = ""):
        """Debug commands for Xenoblade Chronicles, run /xcdebug --help for usage."""
        if not self.ctx.dolphin.state:
            self.output("Debug commands require Dolphin to be connected.")
            return
        parser = argparse.ArgumentParser("/xcdebug")
        subparsers = parser.add_subparsers(dest="subcommand", required=True)
        parser_state = subparsers.add_parser("state", help="View dolphin state items.")
        parser_landmarks = subparsers.add_parser("landmarks", help="View specific area/map landmarks.")
        parser_landmarks.add_argument("filter", type=str, nargs="*", action=SpacedOrQuotedString)
        parser_uniques = subparsers.add_parser("uniques", help="View specific area/map uniques.")
        parser_uniques.add_argument("filter", type=str, nargs="*", action=SpacedOrQuotedString)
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
            if key in ["collectopaedia", "landmarks", "uniques"]:
                for i in range(0, len(value), 128):
                    bits = "".join(str(int(bit)) for bit in value[i:i + 128]).ljust(128, "0")
                    self.output(f" - {key}[{i:03}:{i + 128}]: 0x{int(bits, 2):032X}")
            else:
                self.output(f" - {key}: {value}")

    def xcdebug_landmarks(self, filter: str = None):
        self.xcdebug_flags("Landmarks", LANDMARKS, "landmarks", "id", filter)

    def xcdebug_uniques(self, filter: str = None):
        self.xcdebug_flags("Unique Monsters", UNIQUES, "uniques", "flag", filter)

    def xcdebug_flags(self, title: str, data: dict, state_key: str, data_key: str, filter: str):
        filter = filter or str(self.ctx.dolphin.state["current_map"])
        regions = [region for name, area in AREAS.items() if filter in [name, str(area["map"])] for region in area["regions"]]
        if not regions:
            self.output(f"Invalid area/map filter: {filter}.")
            return
        self.output(f"{title}:")
        for name, value in data.items():
            if value["region"] in regions:
                self.output(f" - {name}: {self.ctx.dolphin.state[state_key][value[data_key]]}")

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
