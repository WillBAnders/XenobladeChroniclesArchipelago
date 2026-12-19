from dataclasses import dataclass
from Options import Choice, PerGameCommonOptions

class GameBalancing(Choice):
    """
    Adjustments for generation/item randomization intended for better game balance and difficulty scaling.
     - none: No adjustments, all behavior is randomized using only necessary logic.
     - recommended: Recommenced adjustments, currently:
        - Characters start with 2 arts, one damage (summon for Melia) and the other non-progressive (heal for Sharla).
        - Shulk always starts with Monado Enchant for quality of life.
        - Gem ranks are progressive (+1 rank per copy) and also scale based on story progress (II/III initially, III/IV
          after Metal Face (Prison Island), and IV/V after Yaldabaoth (Agniratha)).
    """
    display_name = "Game Balancing"
    option_none = 0
    option_recommended = 1
    default = option_recommended

@dataclass
class XenobladeChroniclesOptions(PerGameCommonOptions):
    game_balancing: GameBalancing
