"""Tab 3: deciduous trees (green only in the rains), with Sentinel-1 VH
and canopy height to tell woody plants from grass and crops."""

from qgis.core import QgsApplication, QgsSettings
from qgis.gui import QgsFileWidget
from qgis.PyQt.QtWidgets import (QCheckBox, QComboBox, QDateEdit,
                                 QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                                 QLineEdit, QMessageBox, QVBoxLayout,
                                 QWidget)

from ..core import classify, network, s1
from ..core.compat import qenum
from ..core.i18n import tr
from ..core.task import DeciduousTask
from .evergreen_tab import mode_combo, retr_mode_combo, spin
from .maplayers import add_rasters
from .translatable import Translatable
from .ui import RunBar, Sections, go_to, hint, req_label

ORBITS = ("", "descending", "ascending")
KEY_SETTING = "CLAUDIA/pc_key_saved"


class DeciduousTab(QWidget, Translatable):
    def __init__(self, iface, evergreen_tab, parent=None):
        super().__init__(parent)
        self.iface = iface
        self.ev = evergreen_tab
        self.task = None
        self._build()

    def _lbl(self, key):
        lab = QLabel()
        self._t(lab.setText, key)
        return lab

    def _build(self):
        lay = QVBoxLayout(self)
        self.sections = Sections(self)
        lay.addWidget(self.sections, 1)

        # ---- 1 · data
        v = self.sections.page("de.sec.data", "de.sec.data.hint",
                               required=True)
        g = QGroupBox()
        f = QFormLayout(g)
        self.fw_in = QgsFileWidget()
        self.fw_in.setStorageMode(qenum(QgsFileWidget, "StorageMode",
                                        "GetDirectory"))
        f.addRow(req_label(self, "ev.folder"), self.fw_in)
        v.addWidget(g)
        v.addWidget(hint(self, "de.uses.ev"))
        v.addStretch(1)

        # ---- 2 · Sentinel-1
        v = self.sections.page("de.sec.s1", "de.sec.s1.hint")
        self.g_s1 = QGroupBox()
        self.g_s1.setCheckable(True)
        self.g_s1.setChecked(True)
        self._t(self.g_s1.setTitle, "de.s1.use")
        f = QFormLayout(self.g_s1)
        kw = QWidget()
        hk = QHBoxLayout(kw)
        hk.setContentsMargins(0, 0, 0, 0)
        self.le_pc = QLineEdit()
        self.le_pc.setEchoMode(QLineEdit.EchoMode.Password)
        self._t(self.le_pc.setPlaceholderText, "de.pc.key")
        lk = QLabel()
        lk.setOpenExternalLinks(True)
        self._t(lk.setText, "de.pc.link", s1.PC_ACCOUNT_PAGE)
        hk.addWidget(self.le_pc, 1)
        hk.addWidget(lk)
        self.chk_save_key = QCheckBox()
        self._t(self.chk_save_key.setText, "de.pc.save")
        self._t(self.chk_save_key.setToolTip, "de.pc.save.tip")
        self.cb_orbit = QComboBox()
        for o in ORBITS:
            self.cb_orbit.addItem(tr("orbit." + (o or "both")), o)
        self.d_s1a, self.d_s1b = QDateEdit(), QDateEdit()
        for d in (self.d_s1a, self.d_s1b):
            d.setCalendarPopup(True)
            d.setDisplayFormat("yyyy-MM-dd")
        hd = QHBoxLayout()
        hd.addWidget(self.d_s1a)
        hd.addWidget(self._lbl("im.to"))
        hd.addWidget(self.d_s1b)
        hd.addStretch(1)
        self.sp_vh = spin(-40, 0, classify.VH_DEFAULT, 0.5, 1, " dB")
        self._t(self.sp_vh.setToolTip, "de.vh.tip")
        f.addRow(req_label(self, "de.pc"), kw)
        f.addRow("", self.chk_save_key)
        f.addRow(self._lbl("de.orbit"), self.cb_orbit)
        f.addRow(req_label(self, "de.s1.dates"), hd)
        f.addRow(self._lbl("de.vh"), self.sp_vh)
        v.addWidget(self.g_s1)
        v.addWidget(hint(self, "de.s1.note"))
        v.addStretch(1)
        s = QgsSettings()
        saved = s.value(KEY_SETTING, "")
        if saved:
            self.le_pc.setText(saved)
            self.chk_save_key.setChecked(True)

        # ---- 3 · canopy height
        v = self.sections.page("de.sec.h", "de.sec.h.hint")
        self.g_h = QGroupBox()
        self.g_h.setCheckable(True)
        self.g_h.setChecked(True)
        self._t(self.g_h.setTitle, "de.h.use")
        f = QFormLayout(self.g_h)
        self.sp_h = spin(0, 40, classify.HEIGHT_DEFAULT, 0.5, 1, " m")
        self._t(self.sp_h.setToolTip, "de.h.tip")
        f.addRow(self._lbl("de.h.min"), self.sp_h)
        self.chk_split = QCheckBox()
        self._t(self.chk_split.setText, "de.h.split")
        self._t(self.chk_split.setToolTip, "de.h.split.tip")
        self.chk_split.setChecked(True)
        self.sp_tall = spin(0, 60, classify.TALL_DEFAULT, 0.5, 1, " m")
        self._t(self.sp_tall.setToolTip, "de.h.split.tip")
        self.chk_split.toggled.connect(self.sp_tall.setEnabled)
        hs = QHBoxLayout()
        hs.addWidget(self.chk_split)
        hs.addWidget(self.sp_tall)
        f.addRow(hs)
        v.addWidget(self.g_h)
        v.addWidget(hint(self, "de.h.note"))
        v.addStretch(1)

        # ---- 4 · rule
        v = self.sections.page("de.sec.rule", "de.sec.rule.hint")
        g = QGroupBox()
        f = QFormLayout(g)
        self.cb_mode = mode_combo(self)
        self._t(self.cb_mode.setToolTip, "mode.tip")
        self.sp_wet = spin(-1, 1, 0.30)
        self._t(self.sp_wet.setToolTip, "de.wet.tip")
        self.sp_diff = spin(-1, 1, classify.DIFF_DEFAULT)
        self._t(self.sp_diff.setToolTip, "de.diff.tip")
        f.addRow(self._lbl("mode"), self.cb_mode)
        f.addRow(self._lbl("de.wet"), self.sp_wet)
        f.addRow(self._lbl("de.diff"), self.sp_diff)
        v.addWidget(g)
        v.addWidget(hint(self, "thr.note"))
        v.addStretch(1)
        self.cb_mode.currentIndexChanged.connect(self._mode_changed)
        self._mode_changed()

        self.bar = RunBar(self, lay, "de.run", self.run, self.cancel)

    def _mode_changed(self, *_):
        manual = self.cb_mode.currentData() == "manual"
        for w in (self.sp_wet, self.sp_diff, self.sp_vh):
            w.setEnabled(manual)

    def _retranslate_extra(self):
        self.sections.retranslate()
        retr_mode_combo(self.cb_mode)
        for i in range(self.cb_orbit.count()):
            self.cb_orbit.setItemText(i, tr(
                "orbit." + (self.cb_orbit.itemData(i) or "both")))

    def set_folder(self, folder):
        self.fw_in.setFilePath(folder)

    def set_s1_dates(self, d0, d1):
        """Radar window = the dry window of tab 1 (leafless trees)."""
        self.d_s1a.setDate(d0)
        self.d_s1b.setDate(d1)

    def config(self):
        f = "yyyy-MM-dd"
        return {"mode": self.cb_mode.currentData(),
                "t_wet": self.sp_wet.value(),
                "t_diff": self.sp_diff.value(),
                "use_s1": self.g_s1.isChecked(),
                "pc_key": self.le_pc.text().strip(),
                "orbit": self.cb_orbit.currentData(),
                "s1_window": "seca",
                "s1_dates": (self.d_s1a.date().toString(f),
                             self.d_s1b.date().toString(f)),
                "t_vh": self.sp_vh.value(),
                "use_height": self.g_h.isChecked(),
                "h_min": self.sp_h.value(),
                "split_height": self.chk_split.isChecked(),
                "h_tall": self.sp_tall.value()}

    def run(self):
        folder = self.fw_in.filePath().strip()
        cfg = self.config()
        ev_cfg = self.ev.config()
        bad = self.ev.check(ev_cfg, folder)
        if bad:
            go_to(self.sections, 0, self.fw_in)
            QMessageBox.warning(self, "CLAUDIA", bad[2] + "\n\n" +
                                tr("de.see.ev"))
            return
        if cfg["use_s1"] and not cfg["pc_key"]:
            go_to(self.sections, 1, self.le_pc)
            QMessageBox.warning(self, "CLAUDIA", tr("s1.nokey"))
            return
        if cfg["use_s1"] and self.d_s1a.date() > self.d_s1b.date():
            go_to(self.sections, 1, self.d_s1a)
            QMessageBox.warning(self, "CLAUDIA", tr("err.dates"))
            return
        s = QgsSettings()
        if self.chk_save_key.isChecked():
            s.setValue(KEY_SETTING, cfg["pc_key"])
        else:
            s.remove(KEY_SETTING)
        opts = network.gdal_options("earth-search")
        self.task = DeciduousTask(folder, cfg, ev_cfg, opts)
        self.task.message.connect(self.bar.msg)
        self.task.progressChanged.connect(
            lambda p: self.bar.progress.setValue(int(p)))
        self.task.taskCompleted.connect(self._done)
        self.task.taskTerminated.connect(self._done)
        self.bar.busy(True)
        QgsApplication.taskManager().addTask(self.task)

    def cancel(self):
        if self.task:
            self.task.cancel()

    def _done(self):
        self.bar.busy(False)
        t, self.task = self.task, None
        if t is None:
            return
        if t.error:
            self.bar.msg(tr("err.run", t.error))
            QMessageBox.critical(self, "CLAUDIA", t.error)
            return
        if t.result is None:
            self.bar.msg(tr("cancelled"))
            return
        for k, v in t.result["thresholds"].items():
            self.bar.msg(tr("thr.used", k, v))
        n = add_rasters(t.result["files"])
        self.bar.msg(tr("done.files", len(t.result["files"]), n))

