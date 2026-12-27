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
    match world.options.goal.current_key:
        case "metal_face": goal_region = "Prison Island"
        case "yaldabaoth": goal_region = "Agniratha"
        case "zanza" | _: goal_region = "Memory Space"
    regions = {}
    for name in list(REGIONS)[:list(REGIONS).index(goal_region) + 1]:
        if goal_region in ["Prison Island", "Agniratha"] and (name in REGIONS[goal_region].connects or name in REGIONS["Mechonis Core"].connects):
            continue
        regions[name] = Region(name, world.player, world.multiworld)
    regions["Bionis' Interior (Third Lung)"] = Region("Bionis' Interior (Third Lung)", world.player, world.multiworld) # required for all goals
    for name, region in regions.items():
        for connect in REGIONS[name].connects:
            if connect not in regions:
                continue
            region.connect(regions[connect], connect)
    world.multiworld.regions += regions.values()
