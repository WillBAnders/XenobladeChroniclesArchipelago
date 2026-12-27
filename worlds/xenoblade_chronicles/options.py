from dataclasses import dataclass
from Options import Choice, PerGameCommonOptions

class Goal(Choice):
    """
    The boss required to complete the game. Earlier bosses have fewer locations and thus fewer/weaker items.
     - metal_face: Metal Face (Prison Island). ~50% of locations, limited intermediate manuals and no filler gems.
     - yaldabaoth: Yaldabaoth (Agniratha). ~80% of locations, limited advanced manuals and filler gems.
     - zanza: Zanza (Memory Space). 100% of locations, all art manuals and filler gems.
    """
    display_name = "Goal"
    option_metal_face = 0
    option_yaldabaoth = 1
    option_zanza = 2
    default = option_zanza

class GameBalancing(Choice):
    """
    Adjustments for generation/item randomization intended for better game balance and difficulty scaling.
     - none: No adjustments, all behavior is randomized using only necessary logic.
     - recommended: All balancing adjustments, currently:
        - Characters start with 2 arts, one damage (summon for Melia) and the other non-progressive (heal for Sharla).
        - Shulk always starts with Monado Enchant for quality of life.
        - Fiora's non-starter arts are located early in the multiworld (Sphere 1) to guarantee some use.
        - Areas where the Collectopaedia requires rare collectables (e.g. Ice Cabbage) have one accessible location
          containing a random rare collectable, prioritizing those required for categories with progression items.
        - Gem ranks are progressive (+1 rank per copy) and also scale based on story progress (II/III initially, III/IV
          after Metal Face (Prison Island), and IV/V after Yaldabaoth (Agniratha)).
        - One Quick Step gem is located early in the multiworld (Sphere 1) for quality of life.
    """
    display_name = "Game Balancing"
    option_none = 0
    option_recommended = 1
    default = option_recommended

@dataclass
class XenobladeChroniclesOptions(PerGameCommonOptions):
    goal: Goal
    game_balancing: GameBalancing
