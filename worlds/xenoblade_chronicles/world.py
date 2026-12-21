from typing import ClassVar
from worlds.AutoWorld import World
from . import items, locations, options, regions, rules, settings, web_world

class XenobladeChroniclesWorld(World):
    game = "Xenoblade Chronicles"
    web = web_world.XenobladeChroniclesWebWorld()
    settings: ClassVar[settings.XenobladeChroniclesSettings]
    options_dataclass = options.XenobladeChroniclesOptions
    options: options.XenobladeChroniclesOptions
    origin_region_name = "Menu"
    location_name_to_id = locations.NAME_TO_ID
    item_name_to_id = items.NAME_TO_ID

    collectopaedia_balancing_locations: dict # see items.finalize

    def create_regions(self) -> None:
        regions.create(self)
        locations.create(self)

    def create_items(self) -> None:
        items.create(self)

    def create_item(self, name: str) -> items.Item:
        return items.create_item(self, name)

    def get_filler_item_name(self) -> str:
        return items.get_filler_item_name(self)

    def set_rules(self) -> None:
        rules.set(self)

    def finalize_multiworld(self) -> None:
        items.finalize(self)

    def fill_slot_data(self) -> dict:
        return {
            "goal": self.options.goal.current_key,
            "game_balancing": self.options.game_balancing.current_key,
        }
