import os

from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction

ICON = os.path.join(os.path.dirname(__file__), "icon.png")
MENU = "&CLAUDIA"


class ClaudiaPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.action = None
        self.dialog = None
        self.toolbar = None

    def initGui(self):  # noqa: N802
        self.action = QAction(QIcon(ICON), "CLAUDIA",
                              self.iface.mainWindow())
        self.action.setObjectName("claudia_open")
        self.action.setToolTip("CLAUDIA: arbolado perenne y caducifolio "
                               "con Sentinel")
        self.action.triggered.connect(lambda *_: self.run())
        self.toolbar = self.iface.addToolBar("CLAUDIA")
        if self.toolbar is not None:
            self.toolbar.setObjectName("ClaudiaToolbar")
            self.toolbar.addAction(self.action)
        self.iface.addPluginToMenu(MENU, self.action)
        self.iface.addPluginToRasterMenu(MENU, self.action)

    def unload(self):
        if self.action:
            self.iface.removePluginMenu(MENU, self.action)
            self.iface.removePluginRasterMenu(MENU, self.action)
        if self.toolbar is not None:
            self.toolbar.deleteLater()
            self.toolbar = None
        if self.dialog:
            for t in self.dialog.tasks():
                t.cancel()
            self.dialog.close()
            self.dialog.deleteLater()
            self.dialog = None

    def run(self, tab=0):
        from .gui.main_dialog import ClaudiaDialog
        if self.dialog is None:
            self.dialog = ClaudiaDialog(self.iface, self.iface.mainWindow())
            self.dialog.setWindowIcon(QIcon(ICON))
        self.dialog.tabs.setCurrentIndex(tab or 0)
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()
