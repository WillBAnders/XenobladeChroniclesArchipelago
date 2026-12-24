from BaseClasses import Location as ArchipelagoLocation
from dataclasses import dataclass
from .data import BATTLES, LANDMARKS, UNIQUES, COLLECTOPAEDIA
from . import items

@dataclass
class Data:
    region: str
    event: bool = False

LOCATIONS = {}
for name, battle in BATTLES.items():
    LOCATIONS[name] = Data(battle["region"])
    LOCATIONS[f"{name} Defeated"] = Data(battle["region"], event=True)
for page in COLLECTOPAEDIA.values():
    for name in page["categories"]:
        LOCATIONS[name] = Data(page["region"])
for name, landmark in LANDMARKS.items():
    LOCATIONS[name] = Data(landmark["region"])
for name, unique in UNIQUES.items():
    LOCATIONS[name] = Data(unique["region"])
NAME_TO_ID = {name: index + 1 for index, (name, item) in enumerate(LOCATIONS.items()) if not item.event}

class Location(ArchipelagoLocation):
    game = "Xenoblade Chronicles"

def create(world):
    regions = {region.name: region for region in world.get_regions()}

    for name, data in LOCATIONS.items():
        if not (region := regions.get(data.region)):
            continue
        elif name in ["Sero Telethia", "Sureny Telethia (Colony 6)", "Sani Telethia"] and world.options.goal.current_key != "zanza":
            continue
        elif unique := UNIQUES.get(name):
            match world.options.goal.current_key:
                case "metal_face" if unique["level"] > 44: continue
                case "yaldabaoth" if unique["level"] > 70: continue
                case "zanza" | _: pass
        if data.event:
            region.add_event(name, name, location_type=Location, item_type=items.Item)
        else:
            region.locations.append(Location(world.player, name, NAME_TO_ID[name], region))
