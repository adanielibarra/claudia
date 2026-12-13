"""PDF report of a CLAUDIA working folder.

A4, Qt only (QTextDocument laid out page by page, QGIS print layouts for
the maps, QPainter for the charts): no extra dependencies. The table of
contents carries page numbers: the document is laid out once, the page of
every heading is read from the layout, and the contents table (always the
same number of lines) is filled in before printing.

Every number comes from report_data.gather(); the limitations section is
fixed text plus the warnings saved by each step.
"""

import html
import os
import textwrap
from datetime import date

import numpy as np
from qgis.PyQt.QtCore import QMarginsF, QPointF, QRectF, QSize, QSizeF, Qt, QUrl
from qgis.PyQt.QtGui import (QColor, QFont, QImage, QPageLayout, QPageSize,
                             QPainter, QPdfWriter, QPen, QTextDocument)

from . import classify, i18n
from .compat import qenum
from .report_data import _literal

PLUGIN_DIR = os.path.dirname(os.path.dirname(__file__))
RES = 150                     # dpi of the PDF
# HTML sizes are in screen pixels (96 dpi): the text width of the A4 page
# (180 mm) is about 680 of them; images are sized against that.
FOOTER_PX = 40
OSM_URL = ("type=xyz&url=https://tile.openstreetmap.org/{z}/{x}/{y}.png"
           "&zmax=19&zmin=0")

CSS = """
body { font-family: 'Helvetica'; font-size: 10pt; color: #222; }
h1 { font-size: 22pt; color: #1b5e20; margin-bottom: 2px; }
h2 { font-size: 15pt; color: #1b5e20; margin-top: 18px; }
h3 { font-size: 11.5pt; color: #2e7d32; margin-top: 10px; }
p { text-align: justify; margin-top: 3px; margin-bottom: 5px; }
.small { font-size: 8.5pt; color: #555; }
.acr { font-size: 11pt; color: #666; }
.ini { color: #2e7d32; }
table.t { border-collapse: collapse; margin-top: 4px; margin-bottom: 8px; }
table.t th { background: #e8f0e8; font-size: 8.5pt; padding: 3px; }
table.t td { font-size: 8.5pt; padding: 3px; border-bottom: 1px solid #ddd; }
table.toc td { font-size: 11pt; padding: 3px; }
.cap { font-size: 8.5pt; color: #555; font-style: italic; }
.warn { color: #b71c1c; }
"""


class ReportError(Exception):
    pass


def _e(v):
    return html.escape(str(v))


def _ha(v):
    return i18n.num(v, 1)


# ------------------------------------------------------------ charts
def _canvas(w, h):
    img = QImage(w, h, qenum(QImage, "Format", "Format_ARGB32"))
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    f = QFont("Helvetica")
    f.setPixelSize(22)
    p.setFont(f)
    return img, p


def histogram(values, thresholds, xlim, xlabel, w=1400, h=520, bins=60):
    """Histogram of a variable with the thresholds as red vertical lines."""
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    if v.size == 0:
        return None
    lo, hi = xlim
    lo = min(lo, float(np.percentile(v, 0.5)))
    hi = max(hi, float(np.percentile(v, 99.5)))
    hist, edges = np.histogram(np.clip(v, lo, hi), bins=bins, range=(lo, hi))
    img, p = _canvas(w, h)
    r = QRectF(110, 30, w - 150, h - 120)
    top = max(1, hist.max())

    def X(x):
        return r.left() + (x - lo) / (hi - lo) * r.width()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#81c784"))
    bw = r.width() / bins
    for i, c in enumerate(hist):
        bh = c / top * r.height()
        p.drawRect(QRectF(r.left() + i * bw + 1, r.bottom() - bh, bw - 2,
                          bh))
    p.setPen(QPen(QColor("#000000"), 2))
    p.drawLine(r.bottomLeft(), r.bottomRight())
    p.drawLine(r.bottomLeft(), r.topLeft())
    for k in range(6):
        x = lo + k * (hi - lo) / 5
        p.drawLine(QPointF(X(x), r.bottom()), QPointF(X(x), r.bottom() + 8))
        p.drawText(QRectF(X(x) - 60, r.bottom() + 10, 120, 30),
                   Qt.AlignmentFlag.AlignCenter, i18n.num(x, 2))
    p.drawText(QRectF(r.left(), r.bottom() + 46, r.width(), 30),
               Qt.AlignmentFlag.AlignCenter, xlabel)
    p.save()
    p.translate(30, r.center().y())
    p.rotate(-90)
    p.drawText(QRectF(-r.height() / 2, -14, r.height(), 30),
               Qt.AlignmentFlag.AlignCenter, i18n.tr("rp.pixels"))
    p.restore()
    p.setPen(QPen(QColor("#d32f2f"), 4))
    for t, lab in thresholds:
        if t is None:
            continue
        t = float(t)
        if lo <= t <= hi:
            p.drawLine(QPointF(X(t), r.top()), QPointF(X(t), r.bottom()))
            p.drawText(QRectF(X(t) + 6, r.top(), 300, 30),
                       Qt.AlignmentFlag.AlignLeft,
                       "%s %s" % (i18n.tr("rp.thr." + (lab or "x")),
                                  i18n.num(t, 3)))
    p.end()
    return img


def bars(rows, w=1400, h=60):
    """Horizontal bars of the area of each class (rows from class_table)."""
    rows = [r for r in rows if r[3] > 0 and r[0] != 0]
    if not rows:
        return None
    hh = h * len(rows) + 40
    img, p = _canvas(w, hh)
    top = max(r[3] for r in rows)
    lab_w = 620
    for i, (v, col, lab, ha, pct) in enumerate(rows):
        y = 20 + i * h
        p.setPen(QColor("#222222"))
        p.drawText(QRectF(10, y, lab_w - 20, h - 10),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                   textwrap.shorten(lab, 52, placeholder="..."))
        bw = (w - lab_w - 230) * ha / top
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(col))
        p.drawRect(QRectF(lab_w, y + 8, max(bw, 2), h - 26))
        p.setPen(QColor("#222222"))
        p.drawText(QRectF(lab_w + bw + 10, y, 220, h - 10),
                   Qt.AlignmentFlag.AlignVCenter,
                   "%s ha (%s %%)" % (_ha(ha), i18n.num(pct, 1)))
    p.end()
    return img


# -------------------------------------------------------------- maps
def _aoi_layer(grid):
    from qgis.core import (QgsFeature, QgsGeometry, QgsVectorLayer,
                           QgsFillSymbol)
    lyr = QgsVectorLayer("Polygon?crs=EPSG:4326", "aoi", "memory")
    f = QgsFeature()
    f.setGeometry(QgsGeometry.fromWkt(grid.aoi_wkt_4326))
    lyr.dataProvider().addFeatures([f])
    lyr.updateExtents()
    sym = QgsFillSymbol.createSimple({"color": "0,0,0,0",
                                      "outline_color": "#d32f2f",
                                      "outline_width": "0.6"})
    lyr.renderer().setSymbol(sym)
    return lyr


def _osm():
    from qgis.core import QgsRasterLayer
    lyr = QgsRasterLayer(OSM_URL, "OpenStreetMap", "wms")
    return lyr if lyr.isValid() else None


def layout_map(layers, legend_layer, extent, crs, legend_title="",
               w_mm=180.0, h_mm=130.0, attribution="", dpi=170):
    """Map, legend, scale bar, north arrow. Returns a QImage."""
    from qgis.core import (QgsLayerTreeLayer, QgsLayoutExporter,
                           QgsLayoutItemLabel, QgsLayoutItemLegend,
                           QgsLayoutItemMap, QgsLayoutItemPicture,
                           QgsLayoutItemScaleBar, QgsLayoutPoint,
                           QgsLayoutSize, QgsPrintLayout, QgsProject,
                           QgsTextFormat, QgsUnitTypes)
    mm = qenum(QgsUnitTypes, "LayoutUnit", "LayoutMillimeters")
    lay = QgsPrintLayout(QgsProject.instance())
    lay.initializeDefaults()
    lay.pageCollection().page(0).setPageSize(QgsLayoutSize(w_mm, h_mm, mm))
    legend_w = 66.0 if legend_layer is not None else 0.0
    m = QgsLayoutItemMap(lay)
    m.attemptMove(QgsLayoutPoint(2, 2, mm))
    m.attemptResize(QgsLayoutSize(w_mm - legend_w - 4, h_mm - 4, mm))
    m.setLayers(layers)
    m.setKeepLayerSet(True)
    m.setCrs(crs)
    m.setFrameEnabled(True)
    lay.addLayoutItem(m)
    m.zoomToExtent(extent)
    x0 = w_mm - legend_w
    if legend_layer is not None:
        leg = QgsLayoutItemLegend(lay)
        leg.setTitle("")
        leg.setLinkedMap(m)
        leg.setAutoUpdateModel(False)
        root = leg.model().rootGroup()
        root.removeAllChildren()
        node = QgsLayerTreeLayer(legend_layer)
        node.setCustomProperty("legend/title-label",
                               "~".join(textwrap.wrap(legend_title, 24)))
        root.addChildNode(node)
        leg.setWrapString("~")
        leg.attemptMove(QgsLayoutPoint(x0, 3, mm))
        lay.addLayoutItem(leg)
    sb = QgsLayoutItemScaleBar(lay)
    sb.setStyle("Single Box")
    sb.setLinkedMap(m)
    sb.applyDefaultSize()
    sb.setNumberOfSegmentsLeft(0)
    sb.setNumberOfSegments(2)
    sb.setMinimumBarWidth(24)
    sb.setMaximumBarWidth(44)
    tf = QgsTextFormat()
    tf.setSize(7)
    sb.setTextFormat(tf)
    sb.update()
    sb.attemptMove(QgsLayoutPoint(max(x0, 6) if legend_layer is not None
                                  else 6, h_mm - 22, mm))
    lay.addLayoutItem(sb)
    arrow = QgsLayoutItemPicture(lay)
    arrow.setPicturePath(":/images/north_arrows/layout_default_north_arrow"
                         ".svg")
    arrow.attemptResize(QgsLayoutSize(9, 12, mm))
    arrow.attemptMove(QgsLayoutPoint(5, 5, mm))
    lay.addLayoutItem(arrow)
    lab = QgsLayoutItemLabel(lay)
    lab.setText(attribution + ("\n" if attribution else "") + crs.authid())
    f = QFont("Helvetica")
    f.setPointSizeF(6.5)
    lab.setFont(f)
    lab.attemptMove(QgsLayoutPoint(x0 if legend_layer is not None else 40,
                                   h_mm - 9, mm))
    lab.attemptResize(QgsLayoutSize(max(legend_w, 120) - 2, 8, mm))
    lay.addLayoutItem(lab)
    exp = QgsLayoutExporter(lay)
    px = QSize(int(w_mm / 25.4 * dpi), int(h_mm / 25.4 * dpi))
    return exp.renderPageToImage(0, px)


def make_maps(d, basemap=True):
    from qgis.core import (QgsCoordinateReferenceSystem,
                           QgsCoordinateTransform, QgsProject,
                           QgsRasterLayer)
    tr = i18n.tr
    grid = d["grid"]
    crs = QgsCoordinateReferenceSystem("EPSG:%d" % grid.epsg)
    aoi = _aoi_layer(grid)
    osm = _osm() if basemap else None
    xf = QgsCoordinateTransform(aoi.crs(), crs, QgsProject.instance())
    ext = xf.transformBoundingBox(aoi.extent())
    ext = ext.buffered(max(ext.width(), ext.height()) * 0.05 or 50)
    attr = tr("rp.osm") if osm else ""
    out = {}
    if osm is not None:
        wide = ext.buffered(max(ext.width(), ext.height()) * 3)
        out["situacion"] = layout_map([aoi, osm], None, wide, crs,
                                      attribution=attr, h_mm=110)
    keep = []
    for key, title in (("perennes", "rp.map.ev"), ("arbolado", "rp.map.all")):
        if key not in d["maps"]:
            continue
        lyr = QgsRasterLayer(d["maps"][key]["path"], tr(title))
        lyr.loadDefaultStyle()
        keep.append(lyr)
        layers = [aoi, lyr] + ([osm] if osm else [])
        out[key] = layout_map(layers, None, ext, crs, attribution=attr)
    nobs = d["nobs"].get("seca")
    if nobs:
        classify.write_ramp_qml(nobs["path"], 0, 10, ("#b2182b", "#fddbc7",
                                                      "#2166ac"))
        lyr = QgsRasterLayer(nobs["path"], tr("rp.map.nobs"))
        lyr.loadDefaultStyle()
        keep.append(lyr)
        out["nobs"] = layout_map([aoi, lyr], None, ext, crs, h_mm=110)
    return out


# -------------------------------------------------------------- html
def _numeric(c):
    if isinstance(c, (int, float)):
        return True
    t = str(c).replace("\u2009", "").replace(",", ".").strip()
    try:
        float(t)
        return True
    except ValueError:
        return False


def _table(head, rows, widths=None):
    h = "".join("<th>%s</th>" % _e(x) for x in head)
    body = "".join("<tr>%s</tr>" % "".join(
        "<td%s>%s</td>" % (' align="right"' if _numeric(c) else "", c if isinstance(c, str) and
                           c.startswith("<") else _e(c)) for c in r)
        for r in rows)
    return ('<table class="t" width="100%%" cellspacing="0">'
            '<tr>%s</tr>%s</table>' % (h, body))


def _swatch(col):
    return '<span style="background:%s; color:%s;">&#9632;&#9632;</span>' % (
        col, col)


SECTIONS = ("rp.s.summary", "rp.s.area", "rp.s.data", "rp.s.method",
            "rp.s.results", "rp.s.quality", "rp.s.limits", "rp.s.cite",
            "rp.s.annex")


def build_html(d, imgs, version, title, pages=None):
    tr = i18n.tr
    pr = d["params"]
    im = pr.get("imagenes", {})
    de = pr.get("caducifolios", {})
    H = []
    a = H.append
    a("<html><head><style>%s</style></head><body>" % CSS)
    # ---- cover
    a('<p align="center"><img src="img://uat" height="40">&nbsp;&nbsp;&nbsp;'
      '<img src="img://fic" height="40"></p>')
    a('<p align="center"><img src="img://logo" width="210"></p>')
    acr = " ".join('<span class="ini">%s</span>%s' % (w[0], w[1:])
                   if w != "and" else w for w in
                   "Canopy Layer Analysis Using Dual-season Imagery and "
                   "Amplitude".split())
    a('<p align="center" class="acr">%s</p>' % acr)
    a('<h1 align="center">%s</h1>' % _e(title or tr("rp.title")))
    a('<p align="center">%s · %s</p>' % (
        _e(tr("rp.date", date.today().isoformat())),
        _e(tr("rp.version", version))))
    # ---- contents (fixed number of lines: page numbers filled later)
    a('<h2>%s</h2>' % _e(tr("rp.toc")))
    a('<table class="toc" width="100%">')
    for i, key in enumerate(SECTIONS, 1):
        pg = (pages or {}).get(key, "")
        a('<tr><td>%d. %s</td><td align="right">%s</td></tr>'
          % (i, _e(tr(key)), pg))
    a("</table>")

    def h2(key):
        i = SECTIONS.index(key) + 1
        a('<h2 style="page-break-before: always;">%d. %s</h2>'
          % (i, _e(tr(key))))

    # ---- 1 summary
    h2("rp.s.summary")
    a("<p>%s</p>" % _e(tr("rp.sum.intro", i18n.num(d["area_km2"], 1),
                          im.get("seca", "?"), im.get("lluvias", "?"))))
    main = d["maps"].get("arbolado") or d["maps"].get("perennes")
    if main:
        rows = [(_swatch(c), lab, _ha(ha), i18n.num(pct, 1))
                for v, c, lab, ha, pct in main["rows"] if ha > 0]
        a(_table(["", tr("rp.col.class"), "ha", "%"], rows))
    if "situacion" in imgs:
        a('<p align="center"><img src="img://situacion" width="460"></p>')
    # ---- 2 area
    h2("rp.s.area")
    g = d["grid"]
    a(_table([tr("rp.col.item"), tr("rp.col.value")], [
        (tr("rp.area.ha"), _ha(d["aoi_ha"])),
        (tr("rp.area.crs"), "EPSG:%d" % g.epsg),
        (tr("rp.area.grid"), "%d × %d (10 m)" % (g.width, g.height)),
        (tr("rp.area.bbox"), ", ".join(i18n.num(x, 4)
                                       for x in g.bbox_4326()))]))
    # ---- 3 data
    h2("rp.s.data")
    a("<h3>%s</h3>" % _e(tr("rp.d.s2")))
    for win in ("seca", "lluvias"):
        rs = [r for r in d["scenes"] if r.get("window") == win]
        ok = [r for r in rs if r.get("status") == "ok"]
        a("<p>%s</p>" % _e(tr("rp.d.win", tr("win." + win),
                              im.get(win, "?"), len(rs), len(ok))))
    a("<p>%s</p>" % _e(tr("rp.d.s2.src", im.get("collection", "?"),
                          im.get("max_cloud_tile_pct", "?"),
                          im.get("min_clear_aoi_pct", "?"))))
    if d["s1"]:
        a("<h3>%s</h3>" % _e(tr("rp.d.s1")))
        orb = sorted(set(r["orbit"] for r in d["s1"]))
        sd = _literal(de.get("s1_dates"), None)
        sd = "/".join(sd) if isinstance(sd, (list, tuple)) else str(
            de.get("s1_dates", "?"))
        a("<p>%s</p>" % _e(tr("rp.d.s1.txt", len(d["s1"]), ", ".join(orb),
                              sd)))
    if d["chm_tiles"] or d["dem_tiles"]:
        a("<h3>%s</h3>" % _e(tr("rp.d.aux")))
        if d["chm_tiles"]:
            a("<p>%s</p>" % _e(tr("rp.d.chm", d["chm_tiles"])))
        if d["dem_tiles"]:
            a("<p>%s</p>" % _e(tr("rp.d.dem", d["dem_tiles"])))
    # ---- 4 method
    h2("rp.s.method")
    a("<h3>%s</h3>" % _e(tr("rp.m.ix")))
    a("<p>%s</p>" % _e(tr("rp.m.ix.txt", ", ".join(
        _literal(im.get("indices"), []) or [str(im.get("indices", ""))]))))
    a("<h3>%s</h3>" % _e(tr("rp.m.rules")))
    for k in ("rp.m.r.ev", "rp.m.r.con", "rp.m.r.seas", "rp.m.r.woody",
              "rp.m.r.tall", "rp.m.r.dub"):
        a("<p>%s</p>" % _e(tr(k)))
    a("<h3>%s</h3>" % _e(tr("rp.m.thr")))
    rows = []
    for sec, step in (("perennes", "tab.evergreen"),
                      ("caducifolios", "tab.deciduous")):
        p = pr.get(sec, {})
        for k, v in (_literal(p.get("thresholds_used"), {}) or {}).items():
            rows.append((tr(step), k, tr("mode." + p.get("mode", "manual")),
                         i18n.num(v, 3)))
    a(_table([tr("rp.col.step"), tr("rp.col.var"), tr("rp.col.mode"),
              tr("rp.col.value")], rows) if rows else
      "<p>%s</p>" % _e(tr("rp.m.nothr")))
    # ---- 5 results
    h2("rp.s.results")
    first = True
    for key, title in (("perennes", "rp.map.ev"), ("arbolado", "rp.map.all")):
        if key not in d["maps"]:
            continue
        m = d["maps"][key]
        # every map starts its own page (no heading left alone at the
        # bottom of a page)
        a('<h3%s>%s</h3>' % ("" if first else
                              ' style="page-break-before: always;"',
                              _e(tr(title))))
        first = False
        if key in imgs:
            a('<p align="center"><img src="img://%s" width="660"></p>' % key)
        a('<p class="cap">%s</p>' % _e(tr("rp.cap.map", os.path.basename(
            m["path"]))))
        a('<p class="small">%s</p>' % _e(tr("rp.legend.below")))
        rows = [(_swatch(c), lab, _ha(ha), i18n.num(pct, 1))
                for v, c, lab, ha, pct in m["rows"] if ha > 0]
        a(_table(["", tr("rp.col.class"), "ha", "%"], rows))
        if "bars_" + key in imgs:
            a('<p align="center"><img src="img://bars_%s" width="600"></p>'
              % key)
        if key in d["groups"]:
            names, pal, mat = d["groups"][key]
            used = [i for i, (v, _, _) in enumerate(pal)
                    if v != 0 and any(r[i] > 0 for r in mat)]
            head = [tr("rp.col.group")] + [pal[i][2] for i in used] + [
                tr("rp.col.total")]
            rows = [[nm] + [_ha(r[i]) for i in used] + [_ha(sum(r))]
                    for nm, r in zip(names, mat)]
            a("<p>%s</p>" % _e(tr("rp.groups")))
            a(_table(head, rows))
    if d["hists"]:
        a('<h3 style="page-break-before: always;">%s</h3>'
          % _e(tr("rp.hists")))
        a("<p>%s</p>" % _e(tr("rp.hists.txt")))
        for i, h in enumerate(d["hists"]):
            if "hist%d" % i in imgs:
                a('<p align="center"><img src="img://hist%d" width="540"></p>'
                  % i)
                a('<p class="cap">%s</p>' % _e(tr(h[0], h[1])))
    # ---- 6 quality
    h2("rp.s.quality")
    for win, info in d["nobs"].items():
        a("<p>%s</p>" % _e(tr("rp.q.nobs", tr("win." + win),
                              i18n.num(info["median"], 0))))
    if "nobs" in imgs:
        a('<p align="center"><img src="img://nobs" width="600"></p>')
        a('<p class="cap">%s</p>' % _e(tr("rp.cap.nobs")))
    for m in d["maps"].values():
        dub = [r for r in m["rows"] if r[0] == classify.DUBIOUS]
        if dub and dub[0][3] > 0:
            a("<p>%s</p>" % _e(tr("rp.q.dub", os.path.basename(m["path"]),
                                  _ha(dub[0][3]), i18n.num(dub[0][4], 1))))
    # ---- 7 limitations
    h2("rp.s.limits")
    for k in ("rp.l.1", "rp.l.2", "rp.l.3", "rp.l.4", "rp.l.5", "rp.l.6"):
        a("<p>• %s</p>" % _e(tr(k)))
    if d["warnings"]:
        a("<h3>%s</h3>" % _e(tr("rp.l.warn")))
        for w in d["warnings"]:
            a('<p class="warn">• %s</p>' % _e(w))
    # ---- 8 cite
    h2("rp.s.cite")
    a("<p>%s</p>" % _e(tr("rp.cite", version)))
    a("<p>%s</p>" % _e(tr("rp.credits.data")))
    # ---- 9 annex
    h2("rp.s.annex")
    a("<h3>%s</h3>" % _e(tr("rp.a.scenes")))
    a(_table([tr("win.seca") + " / " + tr("win.lluvias"), tr("rp.col.date"),
              tr("rp.col.sat"), tr("rp.col.clear"), tr("rp.col.status")],
             [(tr("win." + r.get("window", "seca")), r.get("date", ""),
               r.get("platform", ""), r.get("clear_aoi_pct", ""),
               r.get("status", "") + (" (%s)" % r["reason"]
                                      if r.get("reason") else ""))
              for r in d["scenes"]]))
    if d["s1"]:
        a(_table([tr("rp.col.scene"), tr("rp.col.date"), tr("de.orbit")],
                 [(r["item"], r["datetime"], r["orbit"]) for r in d["s1"]]))
    a("<h3>%s</h3>" % _e(tr("rp.a.params")))
    rows = []
    for sec, vals in pr.items():
        if isinstance(vals, dict):
            for k, v in vals.items():
                if k in ("warnings", "thresholds_used", "evergreen_settings"):
                    continue
                rows.append((sec, k, textwrap.shorten(str(v), 90)))
    a(_table([tr("rp.col.step"), tr("rp.col.item"), tr("rp.col.value")],
             rows))
    a("<h3>%s</h3>" % _e(tr("rp.a.gloss")))
    for k in ("rp.g.1", "rp.g.2", "rp.g.3", "rp.g.4", "rp.g.5", "rp.g.6"):
        a("<p>%s</p>" % _e(tr(k)))
    a("</body></html>")
    return "".join(H)


# -------------------------------------------------------------- pdf
def _heading_pages(doc, page_h):
    """{section key: page number} from the laid-out document."""
    tr = i18n.tr
    titles = {"%d. %s" % (i, tr(k)): k for i, k in enumerate(SECTIONS, 1)}
    out = {}
    lay = doc.documentLayout()
    b = doc.begin()
    while b.isValid():
        if b.blockFormat().headingLevel() == 2 and b.text() in titles:
            y = lay.blockBoundingRect(b).top()
            out[titles[b.text()]] = int(y // page_h) + 1
        b = b.next()
    return out


def write_pdf(d, out_pdf, lang="es", version="", title="", basemap=True):
    old = i18n.lang()
    i18n.set_lang(lang)
    tr = i18n.tr
    try:
        pw = QPdfWriter(out_pdf)
        pw.setPageLayout(QPageLayout(
            QPageSize(QPageSize.PageSizeId.A4),
            QPageLayout.Orientation.Portrait,
            QMarginsF(15, 15, 15, 15), QPageLayout.Unit.Millimeter))
        pw.setResolution(RES)
        pw.setTitle(title or tr("rp.title"))
        pw.setCreator("CLAUDIA " + version)
        rect = pw.pageLayout().paintRectPixels(RES)
        page_w, page_h = rect.width(), rect.height() - FOOTER_PX
        doc = QTextDocument()
        doc.documentLayout().setPaintDevice(pw)
        doc.setPageSize(QSizeF(page_w, page_h))
        res = QTextDocument.ResourceType.ImageResource
        imgs = set()

        def add(key, img):
            if img is not None and not img.isNull():
                doc.addResource(res, QUrl("img://" + key), img)
                imgs.add(key)
        for name in ("uat", "fic"):
            add(name, QImage(os.path.join(PLUGIN_DIR, "logos",
                                          name + ".png")))
        add("logo", QImage(os.path.join(PLUGIN_DIR, "art",
                                        "claudia_logo.png")))
        for k, img in make_maps(d, basemap).items():
            add(k, img)
        for key, m in d["maps"].items():
            add("bars_" + key, bars(m["rows"]))
        for i, (tkey, unit, vals, thr, xlim) in enumerate(d["hists"]):
            add("hist%d" % i, histogram(vals, thr, xlim, tr(tkey, unit)))
        doc.setHtml(build_html(d, imgs, version, title))
        pages = _heading_pages(doc, page_h)
        doc.setHtml(build_html(d, imgs, version, title, pages))
        n = doc.pageCount()
        p = QPainter(pw)
        f = QFont("Helvetica")
        f.setPointSizeF(8)
        for i in range(n):
            if i:
                pw.newPage()
            p.save()
            p.translate(0, -i * page_h)
            doc.drawContents(p, QRectF(0, i * page_h, page_w, page_h))
            p.restore()
            if i:
                p.setFont(f)
                p.setPen(QColor("#777777"))
                p.drawText(QRectF(0, page_h + 8, page_w, FOOTER_PX - 8),
                           Qt.AlignmentFlag.AlignRight,
                           "CLAUDIA · %d / %d" % (i + 1, n))
        p.end()
    finally:
        i18n.set_lang(old)
    if not os.path.exists(out_pdf) or os.path.getsize(out_pdf) == 0:
        raise ReportError(i18n.tr("rp.err.write", out_pdf))
    return out_pdf

