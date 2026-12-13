"""First tab, without a title: the credits as the cover, styled like the
titles of a film (as in CitriSat)."""

import html
import os

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QPixmap
from qgis.PyQt.QtWidgets import (QFrame, QHBoxLayout, QLabel, QScrollArea,
                                 QVBoxLayout, QWidget)

from ..core.i18n import tr
from .translatable import Translatable

PLUGIN_DIR = os.path.dirname(os.path.dirname(__file__))
PLUGINS_PAGE = "https://plugins.qgis.org/plugins/user/adanielibarra/admin"

CSS = """
p { color: #e8e8e8; }
.small { color: #9a9a9a; font-size: 9pt; letter-spacing: 3px; }
.acr { color: #9a9a9a; font-size: 11pt; letter-spacing: 1px; }
.ini { color: #4caf50; }
.role { color: #9a9a9a; font-size: 9pt; letter-spacing: 3px; }
.name { color: #ffffff; font-size: 16pt; font-weight: 600;
        letter-spacing: 2px; }
.syn { color: #9a9a9a; font-size: 9pt; font-style: italic; }
a { color: #ffd83a; text-decoration: none; }
"""
BACKGROUND = "#0a0a0a"
# the initials of the name, in colour (no bold)
ACRONYM = " ".join('<span class="ini">%s</span>%s' % (w[0], w[1:])
                   if w != "and" else w for w in
                   "Canopy Layer Analysis Using Dual-season Imagery and "
                   "Amplitude".split())


def _pic(name, height):
    lab = QLabel()
    lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
    pm = QPixmap(os.path.join(PLUGIN_DIR, *name.split("/")))
    if not pm.isNull():
        lab.setPixmap(pm.scaledToHeight(
            height, Qt.TransformationMode.SmoothTransformation))
    lab.setStyleSheet("background: transparent;")
    return lab


class CreditsTab(QWidget, Translatable):
    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.Shape.NoFrame)
        sc.setStyleSheet("QScrollArea, #creditsPage { background: %s; }"
                         % BACKGROUND)
        page = QWidget()
        page.setObjectName("creditsPage")
        v = QVBoxLayout(page)
        v.setContentsMargins(16, 18, 16, 18)
        logos = QHBoxLayout()
        logos.addStretch(1)
        logos.addWidget(_pic("logos/uat.png", 40))
        logos.addSpacing(18)
        logos.addWidget(_pic("logos/fic.png", 40))
        logos.addStretch(1)
        v.addLayout(logos)
        v.addSpacing(14)
        self.top = self._text()
        v.addWidget(self.top)
        v.addSpacing(14)
        v.addWidget(_pic("art/claudia_logo.png", 235))
        v.addSpacing(14)
        self.body = self._text()
        v.addWidget(self.body)
        v.addStretch(1)
        sc.setWidget(page)
        outer.addWidget(sc)
        self._t(lambda _: self.render(), "tab.credits")

    @staticmethod
    def _text():
        lab = QLabel()
        lab.setTextFormat(Qt.TextFormat.RichText)
        lab.setAlignment(Qt.AlignmentFlag.AlignHCenter
                         | Qt.AlignmentFlag.AlignTop)
        lab.setWordWrap(True)
        lab.setOpenExternalLinks(True)
        lab.setStyleSheet("background: transparent;")
        return lab

    def render(self):
        e = html.escape
        self.top.setText('<style>%s</style><p class="small">%s</p>'
                         % (CSS, e(tr("cr.present"))))
        self.body.setText("""<style>%(css)s</style>
<p class="acr">%(acr)s</p>
<p class="small">%(tagline)s</p>
<p>&nbsp;</p>
<p class="role">%(by)s</p>
<p class="name">DANIEL IBARRA MARINAS</p>
<p class="name">ALEJANDRO FENOLLAR RUEDA</p>
<p class="name">SAIDA LUCERO CONTRERAS MATA</p>
<p class="name">MARÍA CRISTINA NICOLÁS RODRÍGUEZ</p>
<p class="name">JAILENE MARLEN JARAMILLO PÉREZ</p>
<p>&nbsp;</p>
<p class="role">%(other)s</p>
<p><a href="%(page)s">%(all)s</a></p>
<p>&nbsp;</p>
<p class="syn">%(footer)s</p>""" % {
            "css": CSS, "acr": ACRONYM, "tagline": e(tr("cr.tagline")), "by": e(tr("cr.by")),
            "other": e(tr("cr.other")), "page": PLUGINS_PAGE,
            "all": e(tr("cr.all")), "footer": e(tr("cr.footer"))})
