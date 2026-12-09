from lmgcommon import *
from settings_more import L


class Page(PageBase):
    """LMG Driver as its own page: drivers, firmware and extra packages that fit exactly this computer (search online, download, install after a restart)."""
    def on_show(self): self.drv.start()
    def on_hide(self): self.drv.stop()

    def __init__(self, win=None):
        super().__init__(win)
        self.box.pack_start(heading(t("drivers_title"), t("drivers_sub")), False, False, 0)
        from driverui import DriverCard
        self.drv = DriverCard()
        self.box.pack_start(self.drv, False, False, 0)
