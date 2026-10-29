from BaseClasses import Region
from dataclasses import dataclass
from .data import AREAS

@dataclass
class Data:
    connects: list[str]

REGIONS = {}
REGIONS["Menu"] = Data(["Colony 9"])
for area in AREAS.values():
    for name, data in area["regions"].items():
        REGIONS[name] = Data(data["connects"])

def create(world):
    regions = {name: Region(name, world.player, world.multiworld) for name in REGIONS}
    for name, region in regions.items():
        for connect in REGIONS[name].connects:
            region.connect(regions[connect], connect)
    world.multiworld.regions += regions.values()
