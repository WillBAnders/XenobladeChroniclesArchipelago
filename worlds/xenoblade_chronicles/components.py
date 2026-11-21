from worlds.LauncherComponents import Component, Type, components, launch

def client(*args):
    from . import client # lazy import to run after world initialization
    launch(client.main, args=args)

components.append(Component(
    "Xenoblade Chronicles Client",
    game_name="Xenoblade Chronicles",
    component_type=Type.CLIENT,
    supports_uri=True,
    func=client,
))
