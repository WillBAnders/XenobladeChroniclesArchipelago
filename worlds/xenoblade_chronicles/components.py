from worlds.LauncherComponents import Component, Type, components, icon_paths, launch

def client(*args):
    from . import client # lazy import to run after world initialization
    launch(client.main, args=args)

icon_paths["xenoblade_chronicles"] = "ap:worlds.xenoblade_chronicles/assets/icon.png" # icon by Nova (@sparnova)

components.append(Component(
    "Xenoblade Chronicles Client",
    game_name="Xenoblade Chronicles",
    component_type=Type.CLIENT,
    supports_uri=True,
    func=client,
    icon="xenoblade_chronicles",
))
