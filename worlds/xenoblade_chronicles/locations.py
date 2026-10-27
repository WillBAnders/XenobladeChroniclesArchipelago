from BaseClasses import Location as ArchipelagoLocation
from dataclasses import dataclass
from .data import BOSSES, LANDMARKS, MAP_AREAS, UNIQUES
from . import items

@dataclass
class Data:
    area: str
    event: bool = False

LOCATIONS = {}
for name, boss in BOSSES.items():
    LOCATIONS[name] = Data(boss["area"])
    LOCATIONS[f"{name} Defeated"] = Data(boss["area"], event=True)
for name, landmark in LANDMARKS.items():
    LOCATIONS[name] = Data(MAP_AREAS[landmark["map"]])
for name, unique in UNIQUES.items():
    LOCATIONS[name] = Data(unique["area"])
NAME_TO_ID = {name: index + 1 for index, (name, item) in enumerate(LOCATIONS.items()) if not item.event}

class Location(ArchipelagoLocation):
    game = "Xenoblade Chronicles"

def create(world):
    for name, data in LOCATIONS.items():
        region = world.get_region(data.area)
        if data.event:
            region.add_event(name, name, location_type=Location, item_type=items.Item)
        else:
            region.locations.append(Location(world.player, name, NAME_TO_ID[name], region))
