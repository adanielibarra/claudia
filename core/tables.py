"""The report data as a workbook (.xlsx) and/or a GeoPackage, written with
the OGR drivers that come with QGIS (no extra Python packages).

Sheets / tables:
  escenas            every Sentinel-2 pass: window, date, clear %, status
  escenas_s1         Sentinel-1 scenes used
  superficies        ha and % of each class, per map
  superficies_grupo  ha of each class inside each group (long format)
  umbrales           threshold actually used, per step and variable
  parametros         every setting saved in parametros.json
"""

import os

from osgeo import gdal, ogr

from .report_data import _literal

gdal.UseExceptions()

SHEETS = ("escenas", "escenas_s1", "superficies", "superficies_grupo",
          "umbrales", "parametros")


def rows_of(d):
    """{sheet: (columns [(name, 'str'|'real'|'int')], rows [list])}."""
    out = {}
    cols = [("ventana", "str"), ("fecha", "str"), ("satelite", "str"),
            ("teselas", "str"), ("despejado_zona_pct", "real"),
            ("nubes_tesela_pct", "real"), ("estado", "str"),
            ("motivo", "str"), ("escenas", "str")]
    out["escenas"] = (cols, [[
        r.get("window", ""), r.get("date", ""), r.get("platform", ""),
        r.get("tiles", ""), _num(r.get("clear_aoi_pct")),
        _num(r.get("cloud_tile_pct")), r.get("status", ""),
        r.get("reason", ""), r.get("scene_ids", "")] for r in d["scenes"]])
    out["escenas_s1"] = ([("escena", "str"), ("fecha", "str"),
                          ("orbita", "str")],
                         [[r["item"], r["datetime"], r["orbit"]]
                          for r in d["s1"]])
    rows = []
    for key, m in d["maps"].items():
        for v, _, lab, ha, pct in m["rows"]:
            rows.append([os.path.basename(m["path"]), v, lab, round(ha, 2),
                         round(pct, 3)])
    out["superficies"] = ([("mapa", "str"), ("valor", "int"),
                           ("clase", "str"), ("ha", "real"),
                           ("pct_zona", "real")], rows)
    rows = []
    for key, (names, pal, matrix) in d["groups"].items():
        mname = os.path.basename(d["maps"][key]["path"])
        for g, vals in zip(names, matrix):
            tot = sum(vals)
            for (v, _, lab), ha in zip(pal, vals):
                rows.append([mname, g, v, lab, round(ha, 2),
                             round(100 * ha / tot, 3) if tot else 0.0])
    out["superficies_grupo"] = ([("mapa", "str"), ("grupo", "str"),
                                 ("valor", "int"), ("clase", "str"),
                                 ("ha", "real"), ("pct_grupo", "real")],
                                rows)
    rows = []
    for sec in ("perennes", "caducifolios"):
        p = d["params"].get(sec, {})
        thr = _literal(p.get("thresholds_used"), {}) or {}
        for k, v in thr.items():
            rows.append([sec, k, p.get("mode", ""), float(v)])
    out["umbrales"] = ([("paso", "str"), ("variable", "str"),
                        ("modo", "str"), ("valor", "real")], rows)
    rows = []
    for sec, vals in d["params"].items():
        if isinstance(vals, dict):
            for k, v in vals.items():
                rows.append([sec, k, str(v)])
    out["parametros"] = ([("paso", "str"), ("ajuste", "str"),
                          ("valor", "str")], rows)
    return out


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


TYPES = {"str": ogr.OFTString, "real": ogr.OFTReal, "int": ogr.OFTInteger}


def write(d, path):
    """Write .xlsx or .gpkg (by extension). Returns the path."""
    ext = os.path.splitext(path)[1].lower()
    drv = ogr.GetDriverByName("XLSX" if ext == ".xlsx" else "GPKG")
    if drv is None:
        raise RuntimeError("OGR driver for %s not available" % ext)
    if os.path.exists(path):
        drv.DeleteDataSource(path)
    ds = drv.CreateDataSource(path)
    for name, (cols, rows) in rows_of(d).items():
        lyr = ds.CreateLayer(name, None, ogr.wkbNone)
        for c, t in cols:
            fd = ogr.FieldDefn(c, TYPES[t])
            if t == "str":
                fd.SetWidth(0)
            lyr.CreateField(fd)
        for r in rows:
            f = ogr.Feature(lyr.GetLayerDefn())
            for (c, t), v in zip(cols, r):
                if v is None or v == "":
                    continue
                f.SetField(c, v)
            lyr.CreateFeature(f)
    ds = None
    return path
