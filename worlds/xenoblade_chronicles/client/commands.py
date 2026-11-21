from CommonClient import ClientCommandProcessor

class XenobladeChroniclesCommandProcessor(ClientCommandProcessor):
    ctx: "XenobladeChroniclesContext"

    def _cmd_xc(self):
        """Xenoblade Chronicles base command."""
        self.output("TODO")
