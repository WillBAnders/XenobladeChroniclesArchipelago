from importlib import resources
import json

def load(name):
    with (resources.files() / name).open() as f:
        return json.load(f)

AREAS = {area["name"]: area for area in load("areas.json")}
MAP_AREAS = {map: area["name"] for area in AREAS.values() for map in area["maps"] + area["variants"]}
ARTS = {art["name"]: art for art in load("arts.json")}
BOSSES = {boss["name"]: boss for boss in load("bosses.json")}
LANDMARKS = {landmark["name"]: landmark for landmark in load("landmarks.json")}
UNIQUES = {unique["name"]: unique for unique in load("uniques.json")}
