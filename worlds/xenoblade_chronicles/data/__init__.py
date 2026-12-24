from importlib import resources
import json

def load(name):
    with (resources.files() / name).open() as f:
        return json.load(f)

AREAS = load("areas.json")
ARTS = load("arts.json")
BATTLES = load("battles.json")
BONUSES = load("bonuses.json")
COLLECTABLES = load("collectables.json")
COLLECTOPAEDIA = load("collectopaedia.json")
GEMS = load("gems.json")
LANDMARKS = load("landmarks.json")
UNIQUES = load("uniques.json")

CHARACTER_ARTS = {}
for name, art in ARTS.items():
    CHARACTER_ARTS.setdefault(art["character"], {})[name] = art

COLLECTOPAEDIA_COLLECTABLES = {}
for name, collectable in COLLECTABLES.items():
    COLLECTOPAEDIA_COLLECTABLES.setdefault(collectable["collectopaedia"], []).append(name)
