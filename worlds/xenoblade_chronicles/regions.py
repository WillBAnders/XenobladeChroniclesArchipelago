from BaseClasses import Region
from dataclasses import dataclass
from .data import AREAS

def create(world):
    menu = Region("Menu", world.player, world.multiworld)
    world.multiworld.regions.append(menu)
    for area in AREAS:
        region = Region(area, world.player, world.multiworld)
        world.multiworld.regions.append(region)
        menu.connect(region, area)
