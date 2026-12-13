"""Everything the report and the tables need, read from a CLAUDIA working
folder (no QGIS needed, so it can be tested in plain Python).

Nothing is estimated here: areas are pixel counts x 100 m2 on the 10 m
grid, thresholds and settings come from parametros.json, scenes from
escenas.csv and the S1 files, and the class names and colours from the
.qml written next to each map.
"""

import ast
import csv
import glob
import os
import re
from collections import OrderedDict

import numpy as np
from osgeo import gdal, ogr, osr

from . import blocks, composite, params
from .grid import Grid

gdal.UseExceptions()
PIXEL_HA = 0.01          # 10 m x 10 m
HIST_SAMPLE = 200000
OUT_VALUES = (255,)


class ReportError(Exception):
    pass


def _literal(v, default=None):
    if isinstance(v, (dict, list)):
        return v
    try:
        return ast.literal_eval(v)
    except (ValueError, SyntaxError, TypeError):
        return default


def read_qml_palette(raster_path):
    """[(value, colour, label)] from the sidecar .qml of a class map."""
    p = os.path.splitext(raster_path)[0] + ".qml"
    if not os.path.exists(p):
        return []
    txt = open(p, encoding="utf-8").read()
    out = []
    for m in re.finditer(r'<paletteEntry value="(\d+)" color="(#[0-9a-fA-F]{6})"'
                         r' label="([^"]*)"', txt):
        import html
        out.append((int(m.group(1)), m.group(2), html.unescape(m.group(3))))
    return out


def latest(folder, pattern):
    files = glob.glob(os.path.join(folder, "resultados", pattern))
    return max(files, key=os.path.getmtime) if files else None


def class_table(raster_path, grid):
    """Rows (value, colour, label, ha, % of the valid area), counted
    strip by strip."""
    r = blocks.Reader(raster_path, raw=True)
    cnt = blocks.Counter()
    for row0, n in blocks.blocks(grid):
        cnt.add(r.read(row0, n))
    r.close()
    total = float(cnt.c.sum() - sum(cnt.c[v] for v in OUT_VALUES)) \
        * PIXEL_HA
    rows = []
    for v, c, lab in read_qml_palette(raster_path):
        ha = cnt.ha(v, PIXEL_HA)
        rows.append((v, c, lab, ha, 100.0 * ha / total if total else 0.0))
    return rows, total


def groups_table(raster_path, vector_path, field, grid):
    """Area of each class inside each value of `field` of a polygon file.
    Returns (group names, class rows, matrix ha[group][class])."""
    src = ogr.Open(vector_path)
    if src is None:
        raise ReportError("cannot open %s" % vector_path)
    lyr = src.GetLayer(0)
    names = OrderedDict()
    mem = ogr.GetDriverByName("Memory").CreateDataSource("g")
    srs = lyr.GetSpatialRef()
    out = mem.CreateLayer("g", srs, ogr.wkbMultiPolygon)
    out.CreateField(ogr.FieldDefn("gid", ogr.OFTInteger))
    for f in lyr:
        g = f.GetGeometryRef()
        if g is None:
            continue
        val = f.GetField(field)
        key = "" if val is None else str(val)
        gid = names.setdefault(key, len(names) + 1)
        nf = ogr.Feature(out.GetLayerDefn())
        nf.SetField("gid", gid)
        nf.SetGeometry(g.Clone())
        out.CreateFeature(nf)
    gpath = os.path.splitext(vector_path)[0] + "_gid.tif"
    ds = grid.create(gpath, 1, gdal.GDT_Int32, None)
    if srs is not None:
        srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    gdal.RasterizeLayer(ds, [1], out, options=["ATTRIBUTE=gid"])
    ds.FlushCache()
    ds = None
    pal = read_qml_palette(raster_path)
    ng = len(names) + 1
    acc = np.zeros((ng, 256), np.int64)
    rg = blocks.Reader(gpath, raw=True)
    rc = blocks.Reader(raster_path, raw=True)
    for row0, n in blocks.blocks(grid, 2):
        g = rg.read(row0, n).astype(np.int64).ravel()
        c = rc.read(row0, n).astype(np.int64).ravel()
        acc += np.bincount(g * 256 + c, minlength=ng * 256)[:ng * 256] \
            .reshape(ng, 256)
    rg.close()
    rc.close()
    os.remove(gpath)
    matrix = [[float(acc[gid, v]) * PIXEL_HA for v, _, _ in pal]
              for name, gid in names.items()]
    return list(names.keys()), pal, matrix


def scenes(folder):
    path = os.path.join(folder, composite.MANIFEST)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def s1_scenes(folder):
    out = []
    for p in sorted(glob.glob(os.path.join(folder, "s1", "S1_*.tif"))):
        ds = gdal.Open(p)
        md = ds.GetMetadata()
        ds = None
        out.append({"item": md.get("item", os.path.basename(p)),
                    "datetime": md.get("datetime", "")[:19],
                    "orbit": md.get("orbit_state", "")})
    return out


def raster_meta(path, key):
    if not path or not os.path.exists(path):
        return ""
    ds = gdal.Open(path)
    v = ds.GetMetadata().get(key, "")
    ds = None
    return v


def sample(path, grid, class_path=None, classes=None, n=HIST_SAMPLE):
    """Random sample of a raster (optionally only where a class map has
    one of `classes`), strip by strip."""
    r = blocks.Reader(path)
    rc = blocks.Reader(class_path, raw=True) if class_path else None
    smp = blocks.Sampler(grid.width * grid.height, n)
    for row0, k in blocks.blocks(grid, 2):
        where = np.isin(rc.read(row0, k), classes) if rc else None
        smp.add(r.read(row0, k), where)
    r.close()
    return smp.values()


def nobs_summary(folder, grid):
    out = {}
    for win in ("seca", "lluvias"):
        p = composite.nobs_path(folder, win)
        if not os.path.exists(p):
            continue
        r = blocks.Reader(p, raw=True)
        cnt = np.zeros(1000, np.int64)
        for row0, n in blocks.blocks(grid):
            a = r.read(row0, n).astype(np.int64)
            a = np.clip(a[a >= 0], 0, 999)
            cnt += np.bincount(a, minlength=1000)
        r.close()
        tot = cnt.sum()
        median = float(np.searchsorted(np.cumsum(cnt), tot / 2.0)) \
            if tot else 0.0
        out[win] = {"hist": {i: int(c) for i, c in enumerate(cnt) if c},
                    "median": median, "path": p}
    return out


def gather(folder, vector_path=None, field=None):
    grid = Grid.load(folder)
    if grid is None:
        raise ReportError("no CLAUDIA data in %s" % folder)
    pr = params.load(folder)
    ev_map = latest(folder, "perennes_*.tif")
    all_map = latest(folder, "arbolado_*.tif")
    if ev_map is None and all_map is None:
        raise ReportError("no class map in %s/resultados" % folder)
    d = {"folder": folder, "grid": grid, "params": pr,
         "area_km2": grid.area_km2,
         "aoi_ha": blocks.Mask(grid, folder).count(grid) * PIXEL_HA,
         "scenes": scenes(folder), "s1": s1_scenes(folder),
         "maps": {}, "groups": {}, "hists": [], "warnings": [],
         "nobs": nobs_summary(folder, grid)}
    for key, path in (("perennes", ev_map), ("arbolado", all_map)):
        if path:
            rows, total = class_table(path, grid)
            d["maps"][key] = {"path": path, "rows": rows, "total_ha": total}
            if vector_path and field:
                d["groups"][key] = groups_table(path, vector_path, field,
                                                grid)
    for sec in ("perennes", "caducifolios"):
        w = _literal(pr.get(sec, {}).get("warnings"), []) or []
        d["warnings"] += [str(x) for x in w]
    d["chm_tiles"] = raster_meta(os.path.join(
        folder, "compuestos", "altura_dosel_m.tif"), "tiles")
    d["dem_tiles"] = raster_meta(os.path.join(
        folder, "compuestos", "dem_m.tif"), "tiles")
    d["hists"] = histograms(folder, pr, grid)
    return d


def histograms(folder, pr, grid):
    """Key variables with the thresholds that were used:
    [(title key, unit, values, [(threshold, label)], (xmin, xmax))]."""
    out = []
    ev = pr.get("perennes", {})
    de = pr.get("caducifolios", {})
    thr_ev = _literal(ev.get("thresholds_used"), {}) or {}
    thr_de = _literal(de.get("thresholds_used"), {}) or {}
    gi = ev.get("green_index", "OSAVI")
    res = os.path.join(folder, "resultados")
    comp = os.path.join(folder, "compuestos")
    p = os.path.join(res, "%s_minimo_estacional.tif" % gi)
    if os.path.exists(p):
        out.append(("hist.green", gi, sample(p, grid),
                    [(thr_ev.get("green"), "")], (-0.2, 0.9)))
    p = composite.comp_path(folder, "NIR", "seca")
    evm = latest(folder, "perennes_*.tif")
    if ev.get("conifers") and os.path.exists(p) and evm:
        out.append(("hist.nir", "NIR", sample(p, grid, evm, (1, 8, 9)),
                    [(thr_ev.get("nir"), "")], (0.0, 0.6)))
    p = os.path.join(res, "%s_lluvias_menos_seca.tif" % gi)
    if os.path.exists(p):
        out.append(("hist.diff", gi, sample(p, grid),
                    [(thr_de.get("diff"), "")], (-0.4, 0.8)))
    p = os.path.join(comp, "VH_dB_seca.tif")
    if de.get("use_s1") in (True, "True") and os.path.exists(p):
        out.append(("hist.vh", "VH", sample(p, grid),
                    [(thr_de.get("vh"), "")], (-30, -5)))
    p = os.path.join(comp, "altura_dosel_m.tif")
    if de.get("use_height") in (True, "True") and os.path.exists(p):
        out.append(("hist.h", "m", sample(p, grid),
                    [(thr_de.get("height"), "min"),
                     (thr_de.get("tall"), "tall")], (0, 30)))
    return out


def ev_map_exists(folder):
    return latest(folder, "perennes_*.tif") is not None
