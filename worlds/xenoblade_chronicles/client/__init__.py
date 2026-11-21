import argparse
import asyncio
from CommonClient import handle_url_arg
import Utils
from .context import XenobladeChroniclesContext

def main(*args: str) -> None:
    parser = argparse.ArgumentParser(description="Xenoblade Chronicles Client")
    parser.add_argument("url", nargs="?", help="Archipelago connection url")
    parser.add_argument("--connect", default=None, help="Address of the multiworld host.")
    parser.add_argument("--name", default=None, help="Slot of the multiworld host.")
    parser.add_argument("--password", default=None, help="Password of the multiworld host.")
    args = handle_url_arg(parser.parse_args(args)) # sets connect/name/password from url
    asyncio.run(run(args.connect, args.name, args.password))

async def run(connect, name, password):
    Utils.init_logging("Xenoblade Chronicles Client", exception_logger="Client")
    ctx = XenobladeChroniclesContext(connect, name, password)
    if Utils.gui_enabled:
        ctx.run_gui()
    ctx.run_cli()
    await ctx.exit_event.wait()
    await ctx.shutdown()
