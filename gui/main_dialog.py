"""Single CLAUDIA window: cover (credits), home, images, evergreen,
deciduous."""

from qgis.PyQt.QtWidgets import QDialog, QTabWidget, QVBoxLayout

from ..core import i18n
from ..core.i18n import tr
from .credits_tab import CreditsTab
from .deciduous_tab import DeciduousTab
from .evergreen_tab import EvergreenTab
from .home_tab import HomeTab
from .images_tab import ImagesTab
from .report_tab import ReportTab

import os

from qgis.PyQt.QtGui import QIcon

# The credits are the cover: first tab, no title, only the icon
TAB_KEYS = (None, "tab.home", "tab.images", "tab.evergreen",
            "tab.deciduous", "tab.report")
ICON = os.path.join(os.path.dirname(os.path.dirname(__file__)), "icon.png")


class ClaudiaDialog(QDialog):
    def __init__(self, iface, parent=None):
        i18n.set_lang(i18n.default_lang())
        super().__init__(parent)
        self.resize(860, 960)
        self.tabs = QTabWidget()
        self.home = HomeTab(self)
        self.images = ImagesTab(iface, self)
        self.evergreen = EvergreenTab(iface, self)
        self.deciduous = DeciduousTab(iface, self.evergreen, self)
        self.report = ReportTab(iface, self)
        self.credits = CreditsTab(self)
        self.pages = (self.credits, self.home, self.images,
                      self.evergreen, self.deciduous, self.report)
        for w in self.pages:
            self.tabs.addTab(w, "")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        lay.addWidget(self.tabs)
        self._titles()

        im = self.images
        # same folder in every tab
        im.fw_out.fileChanged.connect(self.evergreen.set_folder)
        im.fw_out.fileChanged.connect(self.deciduous.set_folder)
        im.fw_out.fileChanged.connect(self.report.set_folder)
        if im.fw_out.filePath():
            self.evergreen.set_folder(im.fw_out.filePath())
            self.deciduous.set_folder(im.fw_out.filePath())
            self.report.set_folder(im.fw_out.filePath())
        # radar window = dry window (trees without leaves)
        for d in (im.d_dry0, im.d_dry1):
            d.dateChanged.connect(self._s1_dates)
        self._s1_dates()
        im.finished.connect(self._after_images)
        im.pc_key = lambda: (self.deciduous.le_pc.text().strip()
                             if self.deciduous.g_s1.isChecked() else "")
        self.home.languageChanged.connect(self._retranslate)

    def _s1_dates(self, *_):
        self.deciduous.set_s1_dates(self.images.d_dry0.date(),
                                    self.images.d_dry1.date())

    def _titles(self):
        self.setWindowTitle(tr("win.title"))
        for n, key in enumerate(TAB_KEYS):
            self.tabs.setTabText(n, tr(key) if key else "")
        self.tabs.setTabIcon(0, QIcon(ICON))
        self.tabs.setTabToolTip(0, "CLAUDIA")

    def _retranslate(self, _code=None):
        self._titles()
        for w in self.pages:
            w.retranslate()

    def _after_images(self, folder):
        self.evergreen.set_folder(folder)
        self.deciduous.set_folder(folder)
        self.report.set_folder(folder)
        if self.images.chk_then.isChecked():
            self.tabs.setCurrentWidget(self.evergreen)
            self.evergreen.run()

    def tasks(self):
        out = [w.task for w in (self.images, self.evergreen,
                                self.deciduous) if w.task]
        if self.images.conn_task:
            out.append(self.images.conn_task)
        return out
