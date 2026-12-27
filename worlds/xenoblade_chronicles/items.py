from BaseClasses import Item as ArchipelagoItem, ItemClassification
from dataclasses import dataclass
import zlib
from .data import AREAS, ARTS, CHARACTER_ARTS, BONUSES, COLLECTABLES, COLLECTOPAEDIA, COLLECTOPAEDIA_COLLECTABLES, GEMS

@dataclass
class Data:
    classification: ItemClassification
    quantity: int = 1

ITEMS = {}
ITEMS["Area"] = Data(ItemClassification.progression, quantity=len(AREAS))
for name, art in ARTS.items():
    classification = ItemClassification.progression if "Monado" in name or art["type"] in ["Break", "Topple"] else ItemClassification.useful
    quantity = 3 if art["manuals"] else 1 # manuals are itempool-dependent
    ITEMS[name] = Data(classification, quantity)
for name in BONUSES:
    ITEMS[name] = Data(ItemClassification.filler, quantity=0) # itempool-dependent
for name in COLLECTABLES:
    ITEMS[name] = Data(ItemClassification.useful, quantity=0) # fill-dependent for game_balancing
for name, gem in GEMS.items():
    classification = ItemClassification[gem["classification"]]
    quantity = 2 if classification == ItemClassification.useful else 0 # 2 copies of useful, else itempool-dependent
    ITEMS[name] = Data(classification, quantity)

NAME_TO_ID = {name: zlib.crc32(name.encode()) & 0x7FFFFFFF for name in ITEMS}
ID_TO_NAME = {id: name for name, id in NAME_TO_ID.items()}
assert len(NAME_TO_ID) == len(ID_TO_NAME), "INTERNAL FAILURE: New item name hash/id collision, remapping support required."

class Item(ArchipelagoItem):
    game = "Xenoblade Chronicles"

def create(world):
    regions = {region.name: region for region in world.get_regions()}

    precollected = {}
    precollected["Area"] = 1 # Colony 9
    # Art Menus require at least 1 set art (including Monado arts).
    for character, arts in CHARACTER_ARTS.items():
        if world.options.game_balancing == "recommended":
            # Starts with 2 arts, one damage (summon for Melia) and the other non-progressive (heal for Sharla).
            selected_damage = world.random.choice([name for name in arts if ARTS[name]["game_balancing"] == "damage"])
            precollected[selected_damage] = 1
            if character == "Sharla":
                precollected[world.random.choice([name for name in arts if ARTS[name]["game_balancing"] == "heal"])] = 1
            else:
                precollected[world.random.choice([name for name in arts if ARTS[name]["game_balancing"] is not None and name != selected_damage])] = 1
            if character == "Shulk":
                precollected["Monado Enchant"] = 1 # Always start with Monado Enchant for quality of life.
            elif character == "Fiora":
                # Split Fiora's remaining 2 arts between early and local_early items to guarantee some use.
                early, local_early = world.random.sample([name for name in arts if name not in precollected], 2)
                world.multiworld.early_items[world.player][early] = 1
                world.multiworld.local_early_items[world.player][local_early] = 1
        else:
            precollected[world.random.choice([name for name in arts if ITEMS[name].classification != ItemClassification.progression])] = 1
            if character == "Shulk":
                precollected[world.random.choice([name for name in arts if "Monado" in name])] = 1
    for name, quantity in precollected.items():
        for _ in range(quantity):
            world.multiworld.push_precollected(world.create_item(name))

    world.collectopaedia_balancing_locations = {}
    if world.options.game_balancing == "recommended":
        for name, page in COLLECTOPAEDIA.items():
            if (region := regions.get(page["region"])) and page["categories"].keys() & COLLECTOPAEDIA_COLLECTABLES.keys():
                balancing_location = world.random.choice([location for location in region.locations if location.item is None and location.name not in COLLECTOPAEDIA_COLLECTABLES])
                balancing_location.place_locked_item(world.create_item("Small AP Bonus")) # placeholder, overwritten in finalize(...)
                world.collectopaedia_balancing_locations[name] = balancing_location
        world.multiworld.early_items[world.player]["Quick Step"] = 1 # Place one Quick Step early for quality-of-life.

    itempool = []
    for name, item in ITEMS.items():
        quantity = item.quantity
        if name == "Area":
            match world.options.goal.current_key:
                case "metal_face": quantity = list(AREAS).index("Prison Island") + 1
                case "yaldabaoth": quantity = list(AREAS).index("Agniratha") + 1
                case "zanza" | _: pass
        elif art := ARTS.get(name):
            # Limit art manuals by goal: Metal Face = select Intermediate, Yaldabaoth = Intermediate + select Advanced.
            match world.options.goal.current_key:
                case "metal_face" if art["character"] == "Seven": quantity = 0
                case "metal_face": quantity = min(quantity, 1 + int(item.classification == ItemClassification.progression or art["game_balancing"] in ["damage", "heal"]))
                case "yaldabaoth": quantity = min(quantity, 2 + int(item.classification == ItemClassification.progression or art["game_balancing"] in ["damage", "heal"]))
                case "zanza" | _: pass
        itempool += [world.create_item(name) for _ in range(precollected.get(name, 0), quantity)]
    # Limit filler gems by goal: Metal Face = none, Yaldabaoth = 50%.
    filler_gems = [name for name, gem in GEMS.items() if gem["classification"] == "filler"]
    match world.options.goal.current_key:
        case "metal_face": filler_gems = []
        case "yaldabaoth": filler_gems = world.random.sample(filler_gems, len(filler_gems) // 2)
        case "zanza" | _: pass
    itempool += [world.create_item(name) for name in filler_gems]
    itempool += [world.create_item(world.get_filler_item_name()) for _ in range(len(world.multiworld.get_unfilled_locations(world.player)) - len(itempool))]
    world.multiworld.itempool += itempool

def finalize(world):
    # Place Collectopaedia balancing collectables, prioritizing those required for categories with progression items.
    for balancing_location in world.collectopaedia_balancing_locations.values():
        balanced_locations = [location for location in balancing_location.parent_region.locations if location.name in COLLECTOPAEDIA_COLLECTABLES]
        balanced_location = world.random.choice([location for location in balanced_locations if location.item.advancement] or balanced_locations) # prioritize progression
        balancing_location.item = None # place_locked_item asserts is None
        balancing_location.place_locked_item(world.create_item(world.random.choice(COLLECTOPAEDIA_COLLECTABLES[balanced_location.name])))

def create_item(world, name):
    return Item(name, ITEMS[name].classification, NAME_TO_ID[name], world.player)

def get_filler_item_name(world):
    return world.random.choice(list(BONUSES))
