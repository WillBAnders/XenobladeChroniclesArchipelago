import settings

class XenobladeChroniclesSettings(settings.Group):

    class RiivolutionPath(settings.OptionalUserFolderPath):
        """Dolphin's Riivolution folder (right-click game -> Start with Riivolution Patches -> Open Riivolution XML...)."""
        description = "Dolphin's Riivolution folder"
    riivolution_path: RiivolutionPath = RiivolutionPath(None)
