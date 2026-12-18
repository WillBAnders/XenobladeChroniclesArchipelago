from BaseClasses import Location as ArchipelagoLocation
from dataclasses import dataclass
from .data import BOSSES, LANDMARKS, UNIQUES, COLLECTOPAEDIA
from . import items

@dataclass
class Data:
    region: str
    event: bool = False

LOCATIONS = {}
for name, boss in BOSSES.items():
    LOCATIONS[name] = Data(boss["region"])
    LOCATIONS[f"{name} Defeated"] = Data(boss["region"], event=True)
for name, page in COLLECTOPAEDIA.items():
    for category in page["categories"]:
        LOCATIONS[f"{name} {category}"] = Data(page["region"])
for name, landmark in LANDMARKS.items():
    LOCATIONS[name] = Data(landmark["region"])
for name, unique in UNIQUES.items():
    LOCATIONS[name] = Data(unique["region"])
NAME_TO_ID = {name: index + 1 for index, (name, item) in enumerate(LOCATIONS.items()) if not item.event}

class Location(ArchipelagoLocation):
    game = "Xenoblade Chronicles"

def create(world):
    for name, data in LOCATIONS.items():
        region = world.get_region(data.region)
        if data.event:
            region.add_event(name, name, location_type=Location, item_type=items.Item)
        else:
            region.locations.append(Location(world.player, name, NAME_TO_ID[name], region))
