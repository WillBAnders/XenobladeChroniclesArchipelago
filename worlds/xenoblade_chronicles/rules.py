from rule_builder.rules import CanReachLocation, CanReachRegion, Has, True_
from .data import AREAS, BATTLES, LANDMARKS, UNIQUES

def set(world):
    regions = {region.name for region in world.get_regions()}
    locations = {location.name for location in world.get_locations()}

    for aindex, area in enumerate(AREAS.values()):
        for rindex, name in enumerate(area["regions"]):
            if name not in regions:
                continue
            rule = True_()
            if rindex == 0:
                rule &= Has("Area", aindex + 1)
            elif name == "Bionis' Interior (Third Lung)":
                rule &= Has("Area", list(AREAS).index("Makna Forest") + 1) # unlocked with Makna Forest
            match name:
                # Restrict area access after bosses requiring special rules
                case "Colony 9 (Mechon Attack)": rule &= Has("Ancient Machines Defeated")
                case "Tephra Cave (Kneecap Hill)": rule &= Has("Arachno Queen Defeated")
                case "Colony 6 (Splintered Path)": rule &= Has("Mysterious Face Defeated")
                case "Makna Forest": rule &= Has("Puera Telethia Defeated")
                case "Eryth Sea": rule &= Has("Leone Telethia Defeated")
                case "Galahad Fortress (Face Maintenance Bay)": rule &= Has("Area", aindex + 2) # Fallen Arm
                case "Prison Island (Sunken Prison Terrace)": rule &= Has("Area", aindex + 2) # Memory Space
            world.set_rule(world.get_entrance(name), rule)

    for name in BATTLES:
        if name not in locations:
            continue
        rule = True_()
        match name:
            case "Mysterious Face": rule &= Has("Mechon M71 Defeated")
            case "Sero Telethia" | "Sureny Telethia (Colony 6)" | "Sani Telethia": rule &= Has("Zanza (Mechonis Core) Defeated")
            case "Leone Telethia": rule &= CanReachRegion("Frontier Village")
        match name:
            # Defeating Ancient Machines triggers Colony 9 Invasion, which
            # requires Shulk and Reyn to have Break and Topple. In theory Turn
            # Strike pre-Monado & Electric Gutbuster post-Monado works, but in
            # practice Dunban being forced last in chain attacks prevents this.
            case "Ancient Machines": rule &= (Has("Stream Edge") | Has("Air Slash")) & Has("Wild Down")
            # Require Monado arts at their appropriate timings.
            case "Arachno Queen": rule &= Has("Monado Shield")
            case "Mechon M71": rule &= Has("Monado Speed")
            case "Puera Telethia": rule &= Has("Monado Purge")
        world.set_rule(world.get_location(name), rule)
        world.set_rule(world.get_location(f"{name} Defeated"), rule)

    for name in LANDMARKS:
        if name not in locations:
            continue
        rule = True_()
        match name:
            case "Imperial Villa": rule &= Has("Tyrea & Solidum Telethia Defeated")
        world.set_rule(world.get_location(name), rule)

    for name, unique in UNIQUES.items():
        if name not in locations:
            continue
        rule = True_()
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
            case l if l > 38: rule &= CanReachLocation("Tyrea & Solidum Telethia")
            case l if l > 37: rule &= CanReachLocation("Leone Telethia")
            case l if l > 31: rule &= CanReachLocation("Satorl Guardian")
            case l if l > 22: rule &= CanReachLocation("Xord (Freight Elevator)")
            case l if l > 18: rule &= CanReachLocation("Mysterious Face")
            case l if l > 15: rule &= CanReachLocation("Arachno Queen")
            case l if l > 10: rule &= CanReachLocation("Metal Face (Colony 9)")
        world.set_rule(world.get_location(name), rule)

    match world.options.goal.current_key:
        case "metal_face": world.set_completion_rule(Has("Metal Face (Prison Island) Defeated"))
        case "yaldabaoth": world.set_completion_rule(Has("Yaldabaoth (Agniratha) Defeated"))
        case "zanza" | _: world.set_completion_rule(Has("Zanza (Memory Space) Defeated"))
