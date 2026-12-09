from BaseClasses import Tutorial
from worlds.AutoWorld import WebWorld

class XenobladeChroniclesWebWorld(WebWorld):
    game = "Xenoblade Chronicles"
    bug_report_page = "https://github.com/WillBAnders/XenobladeChroniclesArchipelago/issues"
    tutorials = [
        Tutorial(
            "Multiworld Setup Guide",
            "A guide to setting up Xenoblade Chronicles for Archipelago.",
            "English",
            "setup_en.md",
            "setup/en",
            ["WillBAnders"],
        ),
    ]
