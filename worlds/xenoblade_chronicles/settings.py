import settings

class XenobladeChroniclesSettings(settings.Group):

    class RiivolutionPath(settings.OptionalUserFolderPath):
        """Dolphin's Riivolution folder (right-click ROM -> Start with Riivolution Patches -> Open Riivolution XML folder)."""
        description = "Dolphin's Riivolution folder"
    riivolution_path: RiivolutionPath = RiivolutionPath(None)
