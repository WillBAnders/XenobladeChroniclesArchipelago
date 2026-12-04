from BaseClasses import Item as ArchipelagoItem, ItemClassification
from dataclasses import dataclass
from .data import AREAS, ARTS

@dataclass
class Data:
    classification: ItemClassification
    quantity: int = 1

ITEMS = {}
ITEMS["Area"] = Data(ItemClassification.progression, quantity=len(AREAS))
for name, art in ARTS.items():
    if art["starter"]:
        pass
    elif "Monado" in name or art["inflicts"] is not None:
        ITEMS[name] = Data(ItemClassification.progression)
    else:
        ITEMS[name] = Data(ItemClassification.useful)
for name in [f"{size} {type} Bonus" for size in ["Small", "Medium", "Large"] for type in ["AP", "SP"]]:
    ITEMS[name] = Data(ItemClassification.filler, quantity=3)
NAME_TO_ID = {name: index + 1 for index, name in enumerate(ITEMS.keys())}
ID_TO_NAME = {id: name for name, id in NAME_TO_ID.items()}

class Item(ArchipelagoItem):
    game = "Xenoblade Chronicles"

def create(world):
    itempool = []
    for name in NAME_TO_ID.keys():
        itempool += [world.create_item(name) for _ in range(ITEMS[name].quantity)]
    itempool += [world.create_item("Small AP Bonus") for _ in range(len(world.multiworld.get_unfilled_locations(world.player)) - len(itempool))]
    world.multiworld.itempool += itempool

def create_item(world, name):
    return Item(name, ITEMS[name].classification, NAME_TO_ID[name], world.player)
