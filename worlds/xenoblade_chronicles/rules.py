from rule_builder.rules import CanReachLocation, CanReachRegion, Has, True_
from .data import AREAS, BOSSES, LANDMARKS, UNIQUES

def set(world):
    world.multiworld.push_precollected(world.create_item("Area")) # Colony 9

    for index, name in enumerate(AREAS):
        rule = Has("Area", index + 1)
        match name:
            # Restrict area access after bosses requiring special rules
            case "Bionis' Leg": rule &= Has("Metal Face (Colony 9) Defeated") & Has("Arachno Queen Defeated")
            case "Colony 6": rule &= Has("Mysterious Face Defeated")
            case "Satorl Marsh": rule &= Has("Xord Defeated")
            case "Eryth Sea": rule &= Has("Leone Telethia Defeated")
        world.set_rule(world.get_entrance(name), rule)

    for name in BOSSES:
        rule = True_()
        match name:
            case "Arachno Queen": rule &= Has("Metal Face (Colony 9) Defeated")
            case "Sureny Telethia (Colony 6)" | "Sani Telethia": rule &= Has("Zanza (Mechonis Core) Defeated")
            case "Disciple Lorithia": rule &= Has("Zanza (Mechonis Core) Defeated")
            case "Leone Telethia": rule &= Has("Puera Telethia Defeated")
            case "Mysterious Telethia": rule &= Has("Zanza (Mechonis Core) Defeated")
            case "Demon Pavlovsk" | "Obelis Obart" | "Master Obart" | "Dragon King Alcar": rule &= Has("Disciple Lorithia Defeated")
        match name:
            # Defeating Ancient Machines triggers Colony 9 Invasion, which
            # requires Shulk and Reyn to have Break and Topple. In theory Turn
            # Strike pre-Monado & Electric Gutbuster post-Monado works, but in
            # practice Dunban being forced last in chain attacks prevents this.
            case "Ancient Machine": rule &= (Has("Stream Edge") | Has("Air Slash")) & Has("Wild Down")
            # Require Monado arts at their appropriate timings.
            case "Arachno Queen": rule &= Has("Monado Shield")
            case "Mechon M71": rule &= Has("Monado Speed")
            case "Puera Telethia": rule &= Has("Monado Purge")
        world.set_rule(world.get_location(name), rule)
        world.set_rule(world.get_location(f"{name} Defeated"), rule)

    for name in LANDMARKS:
        rule = True_()
        match name:
            case "Cylinder Hangar": rule &= CanReachRegion("Tephra Cave")
            case "Spring of Grief" | "Vilia Lake" | "Leg Pass": rule &= Has("Metal Face (Colony 9) Defeated")
            case "Heavenly Window" | "Bafalgar Tomb": rule &= Has("Zanza (Mechonis Core) Defeated")
            case "Freight Road" | "Misty Path": rule &= Has("Xord Defeated")
            case "Main Entrance" | "Reconstruction HQ": rule &= Has("Satorl Guardian Defeated")
            case "Interior Landing Site" | "Spinal Nerve Tower" | "Pars Sympathica Tower" | "Terminal Nerve Tower" | "Upper Trachea" | "Heart Entrance": rule &= Has("Zanza (Mechonis Core) Defeated")
            case "Pod Landing Site" | "Valek Mountain", "King Agni's Tomb": rule &= Has("Metal Face (Prison Island) Defeated")
            case "Bridge of Grief" | "Prison Gate (Sunken Prison Island)" | "Empty Throne" | "Gondorl Cathedral" | "Prison Terrace (Sunken Prison Island)": rule &= Has("Disciple Lorithia Defeated")
            case "Ventilation Conduit" | "Bridge to Apocrypha": rule &= Has("Yaldabaoth (Agniratha) Defeated")
        world.set_rule(world.get_location(name), rule)

    for name, unique in UNIQUES.items():
        rule = True_()
        match name:
            # Some of these are also met by level, but being explicit helps.
            case "Gluttonous Eugen": rule &= Has("Metal Face (Colony 9) Defeated")
            case "Musical Vanflare" | "Reckless Galdon" | "Plump Sprahda" | "Dazzling Tolosnia" | "Protective Torquidon" | "Judicious Bunnitzol" | "Erratic Goliante" |  "Reckless Zanden" | "Firework Geldesia": rule &= Has("Zanza (Mechonis Core) Defeated")
            case "Drifter Jutard": rule &= Has("Xord Defeated")
            case "Clandestine Apety" | "Active Impulso" | "Vivid Anstan" | "Mystical Klesida" | "Victorious Gross" | "Officer Robusto" | "Ghostly Mahatos" | "Dark King Barbarus": rule &= Has("Zanza (Mechonis Core) Defeated")
            case "Abnormal Clone Barg" | "Majestic Clone Barg" | "Ageless Moabit" | "Serene Imlaly" | "Cold Ageshu" | "Fiendish Auburn" | "Masterful Gigapur" | "Inferno Heinrich": rule &= Has("Disciple Lorithia Defeated")
        match unique["level"]:
            # Best-effort level thresholds based on the highest level unique
            # monster that is defeatable on first visit to each boss area.
            case l if l > 99: rule &= CanReachLocation("Zanza (Memory Space)")
            case l if l > 85: rule &= CanReachLocation("Dragon King Alcar")
            case l if l > 77: rule &= CanReachLocation("Disciple Lorithia")
            case l if l > 70: rule &= CanReachLocation("Yaldabaoth (Agniratha)")
            case l if l > 61: rule &= CanReachLocation("Jade Face")
            case l if l > 57: rule &= CanReachLocation("Mumkhar (Sword Valley)")
            case l if l > 49: rule &= CanReachLocation("Mumkhar (Valak Mountain)")
            case l if l > 44: rule &= CanReachLocation("Metal Face (Prison Island)")
            case l if l > 38: rule &= CanReachLocation("Tyrea")
            case l if l > 37: rule &= CanReachLocation("Leone Telethia")
            case l if l > 31: rule &= CanReachLocation("Satorl Guardian")
            case l if l > 22: rule &= CanReachLocation("Xord")
            case l if l > 18: rule &= CanReachLocation("Mysterious Face")
            case l if l > 15: rule &= CanReachLocation("Arachno Queen")
            case l if l > 10: rule &= CanReachLocation("Metal Face (Colony 9)")
        world.set_rule(world.get_location(name), rule)

    world.set_completion_rule(Has("Zanza (Memory Space) Defeated"))
