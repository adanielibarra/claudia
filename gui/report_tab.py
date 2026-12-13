"""Tab 4: report (PDF with contents) and tables (.xlsx / GeoPackage)."""

import os

from qgis.core import (QgsMapLayerProxyModel, QgsProject, QgsVectorFileWriter)
from qgis.gui import QgsFieldComboBox, QgsFileWidget, QgsMapLayerComboBox
from qgis.PyQt.QtCore import Qt, QUrl
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import (QApplication, QCheckBox, QComboBox,
                                 QFormLayout, QGroupBox, QLineEdit,
                                 QMessageBox, QVBoxLayout, QWidget)

from ..core import i18n
from ..core.compat import qenum
from ..core.i18n import tr
from .home_tab import plugin_version
from .translatable import Translatable
from .ui import RunBar, Sections, go_to, hint, req_label


class ReportTab(QWidget, Translatable):
    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.iface = iface
        self.task = None
        self._build()

    def _lbl(self, key):
        from qgis.PyQt.QtWidgets import QLabel
        lab = QLabel()
        self._t(lab.setText, key)
        return lab

    def _build(self):
        lay = QVBoxLayout(self)
        self.sections = Sections(self)
        lay.addWidget(self.sections, 1)

        # ---- 1 · data
        v = self.sections.page("rt.sec.data", "rt.sec.data.hint",
                               required=True)
        g = QGroupBox()
        f = QFormLayout(g)
        self.fw_in = QgsFileWidget()
        self.fw_in.setStorageMode(qenum(QgsFileWidget, "StorageMode",
                                        "GetDirectory"))
        self.le_title = QLineEdit()
        self._t(self.le_title.setPlaceholderText, "rp.title")
        f.addRow(req_label(self, "ev.folder"), self.fw_in)
        f.addRow(self._lbl("rt.title"), self.le_title)
        v.addWidget(g)
        g = QGroupBox()
        self._t(g.setTitle, "rt.groups")
        f = QFormLayout(g)
        self.cb_layer = QgsMapLayerComboBox()
        self.cb_layer.setFilters(qenum(QgsMapLayerProxyModel, "Filter",
                                       "PolygonLayer"))
        self.cb_layer.setAllowEmptyLayer(True)
        self.cb_layer.setLayer(None)
        self.cb_field = QgsFieldComboBox()
        self.cb_layer.layerChanged.connect(self.cb_field.setLayer)
        f.addRow(self._lbl("rt.layer"), self.cb_layer)
        f.addRow(self._lbl("rt.field"), self.cb_field)
        v.addWidget(g)
        v.addWidget(hint(self, "rt.groups.hint"))
        v.addStretch(1)

        # ---- 2 · output
        v = self.sections.page("rt.sec.out", "rt.sec.out.hint",
                               required=True)
        g = QGroupBox()
        f = QFormLayout(g)
        self.cb_lang = QComboBox()
        for code, name in i18n.LANGS.items():
            self.cb_lang.addItem(name, code)
        self.cb_lang.setCurrentIndex(self.cb_lang.findData(i18n.lang()))
        self.chk_pdf = QCheckBox("PDF")
        self.chk_pdf.setChecked(True)
        self.chk_xlsx = QCheckBox("Excel (.xlsx)")
        self.chk_xlsx.setChecked(True)
        self.chk_gpkg = QCheckBox("GeoPackage (.gpkg)")
        self.chk_osm = QCheckBox()
        self._t(self.chk_osm.setText, "rt.osm")
        self._t(self.chk_osm.setToolTip, "rt.osm.tip")
        self.chk_osm.setChecked(True)
        self.chk_open = QCheckBox()
        self._t(self.chk_open.setText, "rt.open")
        self.chk_open.setChecked(True)
        f.addRow(self._lbl("rt.lang"), self.cb_lang)
        f.addRow(req_label(self, "rt.formats"), self.chk_pdf)
        f.addRow("", self.chk_xlsx)
        f.addRow("", self.chk_gpkg)
        f.addRow("", self.chk_osm)
        f.addRow("", self.chk_open)
        v.addWidget(g)
        v.addStretch(1)

        self.bar = RunBar(self, lay, "rt.run", self.run, lambda: None)

    def _retranslate_extra(self):
        self.sections.retranslate()

    def set_folder(self, folder):
        self.fw_in.setFilePath(folder)

    def _groups_file(self, out_dir):
        """The grouping layer saved as a GeoPackage the core can read."""
        lyr = self.cb_layer.currentLayer()
        field = self.cb_field.currentField()
        if lyr is None or not field:
            return None, None
        path = os.path.join(out_dir, "_grupos.gpkg")
        opts = QgsVectorFileWriter.SaveVectorOptions()
        opts.driverName = "GPKG"
        opts.attributes = [lyr.fields().indexOf(field)]
        ctx = QgsProject.instance().transformContext()
        if hasattr(QgsVectorFileWriter, "writeAsVectorFormatV3"):
            res = QgsVectorFileWriter.writeAsVectorFormatV3(lyr, path, ctx,
                                                            opts)
        else:
            res = QgsVectorFileWriter.writeAsVectorFormatV2(lyr, path, ctx,
                                                            opts)
        if res[0] != qenum(QgsVectorFileWriter, "WriterError", "NoError"):
            raise RuntimeError(str(res[1]) if len(res) > 1 else str(res))
        return path, field

    def run(self):
        folder = self.fw_in.filePath().strip()
        if not folder or not os.path.isdir(folder):
            go_to(self.sections, 0, self.fw_in)
            QMessageBox.warning(self, "CLAUDIA", tr("err.nofolder"))
            return
        if not (self.chk_pdf.isChecked() or self.chk_xlsx.isChecked()
                or self.chk_gpkg.isChecked()):
            go_to(self.sections, 1, self.chk_pdf)
            QMessageBox.warning(self, "CLAUDIA", tr("rt.err.noformat"))
            return
        from ..core import report, report_data, tables
        out_dir = os.path.join(folder, "informe")
        os.makedirs(out_dir, exist_ok=True)
        lang = self.cb_lang.currentData()
        self.bar.busy(True)
        self.bar.btn_cancel.setEnabled(False)
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        done = []
        try:
            gpath, field = self._groups_file(out_dir)
            self.bar.msg(tr("rt.gather"))
            QApplication.processEvents()
            d = report_data.gather(folder, gpath, field)
            stem = "informe_claudia" if lang == "es" else "claudia_report"
            if self.chk_xlsx.isChecked():
                done.append(tables.write(d, os.path.join(
                    out_dir, stem + ".xlsx")))
            if self.chk_gpkg.isChecked():
                done.append(tables.write(d, os.path.join(
                    out_dir, stem + "_tablas.gpkg")))
            if self.chk_pdf.isChecked():
                self.bar.msg(tr("rt.pdf"))
                QApplication.processEvents()
                done.append(report.write_pdf(
                    d, os.path.join(out_dir, stem + ".pdf"), lang,
                    plugin_version(), self.le_title.text().strip(),
                    self.chk_osm.isChecked()))
        except Exception as e:
            import traceback
            from qgis.core import QgsMessageLog
            QgsMessageLog.logMessage(traceback.format_exc(), "CLAUDIA")
            self.bar.msg(tr("err.run", e))
            QMessageBox.critical(self, "CLAUDIA", str(e))
        finally:
            QApplication.restoreOverrideCursor()
            self.bar.busy(False)
        for p in done:
            self.bar.msg(tr("rt.done", p))
        if done and self.chk_open.isChecked():
            pdf = [p for p in done if p.endswith(".pdf")]
            QDesktopServices.openUrl(QUrl.fromLocalFile(
                pdf[0] if pdf else out_dir))
