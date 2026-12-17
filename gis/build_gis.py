"""Seed the Kreney GeoPackage from the generated kit (terrain v6.1).

Run once. After that, kreney.gpkg is the master copy: names, IDs and hand edits live there,
and this script refuses to overwrite it unless given --force.

    python build_gis.py --gen ../generator           # needs terrain_main.npz and hydro_main.json there
    python build_gis.py --gen ../generator --force   # rebuild from scratch (loses hand edits)

The generator files come from:  cd generator && MODE=main python3 gen6.py && MODE=main python3 render6.py
"""
import argparse, json, math, os, sys, importlib, warnings
from collections import defaultdict
from pathlib import Path

import numpy as np
import geopandas as gpd
import rasterio
from rasterio import features as rfeatures
from rasterio.transform import from_origin
from shapely.geometry import LineString, Point, Polygon, shape, MultiPolygon
from shapely.ops import unary_union, transform as stransform
from pyproj import Transformer, Geod

warnings.filterwarnings("ignore", category=DeprecationWarning)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import schema as S
import gpkg_io as IO

VEC = ROOT / "data" / "vectors"
RAS = ROOT / "data" / "rasters"
SOURCE = "generator v6.1"

to_ll = Transformer.from_crs(S.CRS_KRENEY, "EPSG:4326", always_xy=True).transform
to_k = Transformer.from_crs("EPSG:4326", S.CRS_KRENEY, always_xy=True).transform
to_area = Transformer.from_crs("EPSG:4326", S.CRS_AREA, always_xy=True).transform
GEOD = Geod(a=6371000, b=6371000)


def km_to_ll(geom):
    """Design / generator coordinates (km in the Kreney projection) to lon/lat."""
    return stransform(lambda x, y, z=None: to_ll(np.asarray(x) * 1000, np.asarray(y) * 1000), geom)


def area_km2(g_ll):
    return round(stransform(to_area, g_ll).area / 1e6, 1)


def length_km(g_ll):
    return round(GEOD.geometry_length(g_ll) / 1000, 1)


def label(g_ll):
    p = g_ll.representative_point()
    return {"label_lon": round(p.x, 5), "label_lat": round(p.y, 5)}


def kid(prefix, i):
    return f"{prefix}-{i:04d}"


def base(name="", status=None, note=None, source=SOURCE, notes=None):
    return {"name": name or None, "name_status": status or ("working" if name else "unnamed"),
            "name_note": note, "source": source, "notes": notes}


# ----------------------------------------------------------------------------- elevation
class Elev:
    def __init__(self, path):
        with rasterio.open(path) as r:
            self.a = r.read(1).astype(np.float32)
            self.t = r.transform
            self.shape = self.a.shape
            self.bounds = r.bounds

    def max_in(self, g_ll):
        g = stransform(to_k, g_ll)
        m = rfeatures.geometry_mask([g], self.shape, self.t, invert=True, all_touched=True)
        return float(self.a[m].max()) if m.any() else None

    def median_in(self, g_ll):
        g = stransform(to_k, g_ll)
        m = rfeatures.geometry_mask([g], self.shape, self.t, invert=True, all_touched=False)
        return float(np.median(self.a[m])) if m.any() else None

    def contains(self, x, y):
        b = self.bounds
        return b.left <= x <= b.right and b.bottom <= y <= b.top


# ----------------------------------------------------------------------------- prominence
def prominence(E, land):
    """Union-find over cells from high to low. Returns {cell: (prominence, key col elevation)}."""
    ny, nx = E.shape
    flat = E.ravel()
    idx = np.flatnonzero(land.ravel())
    order = idx[np.argsort(-flat[idx], kind="stable")]
    parent = np.full(flat.size, -1, np.int64)
    peak = {}

    def find(a):
        r = a
        while parent[r] != r:
            r = parent[r]
        while parent[a] != r:
            parent[a], a = r, parent[a]
        return r

    out = {}
    for c in order:
        cy, cx = divmod(int(c), nx)
        roots = set()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy == 0 and dx == 0:
                    continue
                yy, xx = cy + dy, cx + dx
                if 0 <= yy < ny and 0 <= xx < nx:
                    n = yy * nx + xx
                    if parent[n] >= 0:
                        roots.add(find(n))
        parent[c] = c
        if not roots:
            peak[c] = c
            continue
        roots = sorted(roots, key=lambda r: -flat[peak[r]])
        win = roots[0]
        for r in roots[1:]:
            p = peak[r]
            out[p] = (float(flat[p] - flat[c]), float(flat[c]))
            parent[r] = win
        parent[c] = win
    for r in {find(int(c)) for c in order}:
        p = peak[r]
        out[p] = (float(flat[p]), 0.0)
    return out


def find_peaks(path, min_prom, keep=lambda x, y: True, pool=1):
    with rasterio.open(path) as r:
        a = r.read(1).astype(np.float32)
        t = r.transform
    ny, nx = a.shape[0] // pool, a.shape[1] // pool
    E = a[:ny * pool, :nx * pool].reshape(ny, pool, nx, pool).max((1, 3))
    prom = prominence(E, E > 0)
    res = []
    for c, (p, col) in prom.items():
        if p < min_prom:
            continue
        cy, cx = divmod(c, nx)
        blk = a[cy * pool:(cy + 1) * pool, cx * pool:(cx + 1) * pool]
        by, bx = np.unravel_index(np.argmax(blk), blk.shape)
        row, colx = cy * pool + by, cx * pool + bx
        x, y = t * (colx + 0.5, row + 0.5)
        if keep(x, y):
            res.append({"x": x, "y": y, "elev": float(a[row, colx]), "prom": p})
    return res


# ----------------------------------------------------------------------------- design helpers
def catmull(pts, step=3.0):
    P = np.array(pts, float)
    n = len(P)
    out = []
    for i in range(n - 1):
        p0 = P[i - 1] if i > 0 else P[0]
        p1, p2 = P[i], P[i + 1]
        p3 = P[i + 2] if i + 2 < n else P[-1]
        m = max(2, int(np.linalg.norm(p2[:2] - p1[:2]) / step))
        for t in np.linspace(0, 1, m, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-1])
    return np.array(out)


def chain_poly(chain, widen=1.3):
    """A ridge chain [(x, y, height, half-width)] in km to a polygon in km."""
    pts = catmull([(c[0], c[1], c[3]) for c in chain])
    return unary_union([Point(x, y).buffer(max(hw, 8) * widen, 16) for x, y, hw in pts]).simplify(1.0)


# ============================================================================= build
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", default=str(ROOT / "generator"), help="folder with terrain_main.npz and hydro_main.json")
    ap.add_argument("--out", default=str(HERE / S.GPKG_NAME))
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    out = Path(a.out)
    if out.exists() and not a.force:
        sys.exit(f"{out} exists and is the master copy. Use --force to rebuild it from scratch.")
    gen = Path(a.gen)
    sys.path.insert(0, str(gen))
    D = importlib.import_module("design6")

    E_main = Elev(RAS / "elevation_main_1500m.tif")
    E_over = Elev(RAS / "elevation_overview_4500m.tif")

    def emax(g):
        c = g.representative_point()
        x, y = to_k(c.x, c.y)
        e = E_main if E_main.contains(x, y) else E_over
        v = e.max_in(g)
        return round(v) if v is not None else None

    R = {}  # layer -> records

    # ------------------------------------------------------------------ land masses
    land = gpd.read_file(VEC / "land.geojson")
    land["a"] = [area_km2(g) for g in land.geometry]
    land = land.sort_values("a", ascending=False).reset_index(drop=True)
    recs = []
    for i, r in land.iterrows():
        g = r.geometry
        is_main = r.part == "mainland" and i == 0
        typ = "continent" if is_main else ("island" if r.a >= 100 else "islet")
        p = base(notes=None)
        if is_main:
            p.update(name="Kreney", name_status="agreed", name_note="Name of the continent.")
            p["name_status"] = "agreed"
        p.update(kid=kid("LND", i + 1), feature_type=typ, island_group=r.part, max_elev_m=emax(g),
                 area_km2=r.a, **label(g))
        recs.append((g, p))
    R["land_masses"] = recs
    land_k = unary_union([stransform(to_k, g) for g in land.geometry])  # metres
    print("land masses", len(recs))

    # ------------------------------------------------------------------ lakes
    lakes = gpd.read_file(VEC / "lakes.geojson")
    lakes["a"] = [area_km2(g) for g in lakes.geometry]
    lakes = lakes.sort_values("a", ascending=False).reset_index(drop=True)
    recs = []
    for i, r in lakes.iterrows():
        g = r.geometry
        gl = "Lake country" in (r["name"] or "")
        p = base(notes=f"Lake country (sketch feature 4): the {r['note']}." if gl and r.get("note") else
                 "Lake country (sketch feature 4)." if gl else None)
        se = E_main.median_in(g)
        p.update(kid=kid("LAK", i + 1), feature_type=r.kind, surface_elev_m=round(se) if se is not None else None,
                 area_km2=r.a, **label(g))
        recs.append((g, p))
    R["lakes"] = recs
    lake_geoms = [(rec[1]["kid"], rec[0]) for rec in recs]
    print("lakes", len(recs))

    # ------------------------------------------------------------------ rivers from the drainage model
    T = np.load(gen / "terrain_main.npz")
    hydro = json.load(open(gen / "hydro_main.json"))["rivers"]
    landM = T["land"]
    recv = T["recv"].astype(np.int64)
    X3, Y3 = T["X3"], T["Y3"]
    ny3, nx3 = X3.shape
    xm0, ym1, RM = -1980.0, 1540.0, 1.5

    def on_land(x, y):
        r_, c_ = int((ym1 - y) / RM), int((x - xm0) / RM)
        return 0 <= r_ < landM.shape[0] and 0 <= c_ < landM.shape[1] and bool(landM[r_, c_])

    def cell3(x, y):
        return int((ym1 - y) // 3) * nx3 + int((x - xm0) // 3)

    nxt, acc = {}, {}
    for rv in hydro:
        p, w = [tuple(q) for q in rv["p"]], rv["a"]
        cut = next((i for i, q in enumerate(p) if i > 0 and not on_land(*q)), None)
        if cut is not None:
            p, w = p[:cut + 1], w[:cut + 1]
        for i, q in enumerate(p):
            acc[q] = max(acc.get(q, 0), w[i])
            if i + 1 < len(p):
                nxt.setdefault(q, p[i + 1])
    ups = defaultdict(list)
    for q, n in nxt.items():
        ups[n].append(q)

    # upstream area on the 3 km grid
    N = ny3 * nx3
    indeg = np.zeros(N, np.int64)
    valid = recv >= 0
    np.add.at(indeg, recv[valid], 1)
    cnt = np.ones(N, np.float64)
    stack = list(np.flatnonzero(indeg == 0))
    topo = []
    while stack:
        c = stack.pop()
        topo.append(c)
        r_ = recv[c]
        if r_ >= 0:
            cnt[r_] += cnt[c]
            indeg[r_] -= 1
            if indeg[r_] == 0:
                stack.append(r_)

    # Strahler order, upstream first
    strahler = {}
    for q in sorted(acc, key=lambda q: acc[q]):
        u = [strahler[m] for m in ups.get(q, []) if m in strahler]
        if not u:
            strahler[q] = 1
        else:
            mx = max(u)
            strahler[q] = mx + 1 if u.count(mx) > 1 else mx

    outlets = [q for q in acc if q not in nxt]
    ents = []  # dicts: nodes (source->end), parent index, junction
    queue = [(o, None) for o in sorted(outlets, key=lambda q: -acc[q])]
    while queue:
        start, parent = queue.pop(0)
        nodes, cur, side = [start], start, []
        while ups.get(cur):
            u = sorted(ups[cur], key=lambda m: -acc[m])
            side += [(m, cur) for m in u[1:]]
            cur = u[0]
            nodes.append(cur)
        line_nodes = nodes[::-1]
        end = start
        if parent is not None:
            line_nodes = line_nodes + [parent[1]]
        ls = LineString(line_nodes).simplify(0.8) if len(line_nodes) > 1 else None
        if ls is None or ls.length < 15:
            continue
        me = len(ents)
        ents.append({"nodes": line_nodes, "end": end, "parent": parent[0] if parent else None,
                     "flow": acc[end], "ls": ls, "order": strahler[end]})
        queue += [(m, (me, j)) for m, j in side]
    print("river entities", len(ents))

    order = sorted(range(len(ents)), key=lambda i: -ents[i]["flow"])
    rk = {i: kid("RIV", n + 1) for n, i in enumerate(order)}
    lake_sindex = gpd.GeoSeries([g for _, g in lake_geoms], crs=4326)
    recs = []
    top_outlets = {}
    for i in order:
        e = ents[i]
        g = km_to_ll(e["ls"])
        last = e["nodes"][-1]
        if e["parent"] is not None:
            dt, dtk = "river", rk[e["parent"]]
        else:
            mouth_ll = Point(to_ll(last[0] * 1000, last[1] * 1000))
            hit = lake_sindex[lake_sindex.intersects(mouth_ll.buffer(0.02))]
            if not on_land(*last):
                dt, dtk = "sea", None
            elif len(hit):
                dt, dtk = "lake", lake_geoms[hit.index[0]][0]
            else:
                dt, dtk = "basin", None
            top_outlets[rk[i]] = (cell3(*last), dt)
        c3 = cell3(*e["end"])
        flow = e["flow"]
        p = base()
        p.update(kid=rk[i], feature_type="river" if flow >= 3500 else "stream",
                 map_class="major" if flow >= 12000 else "minor",
                 parent_kid=rk[e["parent"]] if e["parent"] is not None else None,
                 drains_to=dt, drains_to_kid=dtk, strahler=int(e["order"]), flow_index=round(flow),
                 catchment_km2=round(float(cnt[c3]) * 9.0),
                 source_lon=round(g.coords[0][0], 5), source_lat=round(g.coords[0][1], 5),
                 mouth_lon=round(g.coords[-1][0], 5), mouth_lat=round(g.coords[-1][1], 5),
                 length_km=length_km(g))
        recs.append((g, p))
    # the cradle river: the main river whose mouth is nearest the cradle river mouth feature
    feats = gpd.read_file(VEC / "features.geojson")
    cm = feats[feats.kind == "river mouth"].geometry.iloc[0]
    best = min((r for r in recs if r[1]["parent_kid"] is None),
               key=lambda r: Point(r[1]["mouth_lon"], r[1]["mouth_lat"]).distance(cm))
    best[1].update(name="Cradle river", name_status="working",
                   name_note="Placeholder: the river at the cradle lands' river mouth (sketch feature 5).")
    R["rivers"] = recs
    print("rivers", len(recs), "major", sum(r[1]["map_class"] == "major" for r in recs))

    # ------------------------------------------------------------------ drainage basins
    basin_ids = {}
    for n_, (rkid, (oc, dt)) in enumerate(top_outlets.items(), start=1):
        basin_ids[n_] = (rkid, dt)
    oc_to_n = {oc: n_ for n_, (rkid, (oc, dt)) in enumerate(top_outlets.items(), start=1)}
    lut = np.zeros(N, np.int32)
    for oc, n_ in oc_to_n.items():
        lut[oc] = n_
    lab = np.zeros(N, np.int32)
    for c in reversed(topo):  # downstream first: a cell takes the label of the first outlet below it
        lab[c] = lut[c] if lut[c] else (lab[recv[c]] if recv[c] >= 0 else 0)
    lab = lab.reshape(ny3, nx3)
    tr3 = from_origin(xm0 * 1000, ym1 * 1000, 3000, 3000)
    polys = defaultdict(list)
    for geom, v in rfeatures.shapes(lab, mask=lab > 0, transform=tr3):
        polys[int(v)].append(shape(geom))
    recs = []
    for n_, ps in polys.items():
        rkid, dt = basin_ids[n_]
        gk = unary_union(ps).intersection(land_k).simplify(1500)
        if gk.is_empty:
            continue
        g = stransform(to_ll, gk)
        if not g.is_valid:
            g = g.buffer(0)
        if area_km2(g) < 500:
            continue
        p = base()
        p.update(river_kid=rkid, drains_to=dt, area_km2=area_km2(g), **label(g))
        recs.append((g, p))
    recs.sort(key=lambda r: -r[1]["area_km2"])
    for i, r in enumerate(recs):
        r[1]["kid"] = kid("BAS", i + 1)
    R["drainage_basins"] = recs
    print("basins", len(recs))

    # ------------------------------------------------------------------ mountain ranges from the design
    def kpoly(km_geom):
        g = km_to_ll(km_geom.intersection(stransform(lambda x, y, z=None: (np.asarray(x) / 1000, np.asarray(y) / 1000), land_k)))
        return g

    RANGES = [
        ("Northern Kreneyan Alps", "agreed", "mountain range", [D.SPINES[0], D.SPINES[1]], None, 2,
         "The western spine and its eastern arm."),
        ("", None, "mountain range", [D.SPINES[1][1:]], 0, None, "Eastern arm of the Alps along the desert basin: an old, worn-down collision belt, not volcanic."),
        ("", None, "hills", [D.EAST_HILLS], None, None, "Eastern hills along the Inland Sea side."),
        ("", None, "mountain range", D.NW_BLOCKS, None, None, "North-west basement ranges: blocks pushed up above a flat-lying slab, steep west faces, no volcanoes."),
        ("", None, "hills", [D.NORTH_HILLS[1]], None, None, "Hills south of the North Gulf."),
        ("", None, "hills", [D.NORTH_HILLS[2]], None, None, "Northern coastal hills."),
        ("", None, "mountain range", [D.INTERIOR_HILLS[0]], None, None, "Southern and eastern rim of the desert basin."),
        ("", None, "hills", [D.INTERIOR_HILLS[1]], None, None, "Broad low rises in the heartland."),
        ("", None, "mountain range", [D.SOUTH_RANGE] + D.SOUTH_SPURS[0:1] + D.SOUTH_SPURS[2:3], None, None,
         "Western range of the southern island."),
        ("", None, "mountain range", [D.SOUTH_RANGE_B] + D.SOUTH_SPURS[1:2], None, None,
         "Eastern range of the southern island."),
        ("", None, "mountain range", [D.NE_RANGE], None, None, "Range of the tropical north-east."),
    ]
    recs = []
    for i, (nm, st, typ, chains, parent_i, sk, note) in enumerate(RANGES):
        gk = unary_union([chain_poly(c) for c in chains])
        g = kpoly(gk)
        p = base(nm, st, note="Sketch feature 2." if sk else None, source="design6", notes=note)
        p.update(kid=kid("RNG", i + 1), feature_type=typ,
                 parent_kid=kid("RNG", parent_i + 1) if parent_i is not None else None,
                 max_elev_m=emax(g), area_km2=area_km2(g), **label(g))
        recs.append((g, p))
    R["mountain_ranges"] = recs
    print("ranges", len(recs))

    # ------------------------------------------------------------------ peaks with prominence
    pk = find_peaks(RAS / "elevation_main_1500m.tif", 500, pool=2)
    pk += find_peaks(RAS / "elevation_overview_4500m.tif", 500,
                     keep=lambda x, y: (not E_main.contains(x, y)) and y > -3_350_000)
    pk.sort(key=lambda d: -d["elev"])
    # volcanoes from the kit and the design
    volc = []
    for _, r in feats.iterrows():
        if r.kind == "summit" or r.kind.endswith(" volcano"):
            x, y = to_k(r.geometry.x, r.geometry.y)
            st = "active" if r.kind in ("summit", "strait volcano") else r.kind.split()[0]
            volc.append((x, y, st, r["name"], r.kind == "summit"))
    for d in pk:
        d.update(vs="not volcanic", vnote=None)
    for x, y, st, nm, is_top in volc:
        near = min(pk, key=lambda d: (d["x"] - x) ** 2 + (d["y"] - y) ** 2)
        dist = math.hypot(near["x"] - x, near["y"] - y)
        if dist < 15_000 and near["vs"] == "not volcanic":
            near.update(vs=st, vnote=nm, x=near["x"], y=near["y"])
        elif dist >= 15_000:
            pk.append({"x": x, "y": y, "elev": None, "prom": None, "vs": st, "vnote": nm})
    rng_geoms = [(r[1]["kid"], r[0]) for r in R["mountain_ranges"] if r[1].get("parent_kid") is None]
    recs = []
    pk.sort(key=lambda d: -(d["elev"] or 0))
    for i, d in enumerate(pk):
        g = Point(*to_ll(d["x"], d["y"]))
        if d["elev"] is None:
            e = E_main if E_main.contains(d["x"], d["y"]) else E_over
            v = e.max_in(g.buffer(0.1))
            d["elev"] = v
        rkid = next((k for k, rg in rng_geoms if rg.contains(g)), None)
        notes = d["vnote"]
        if i == 0:
            notes = "Highest point of Kreney." + (f" {notes}." if notes else "")
        p = base(notes=notes)
        p.update(kid=kid("PEK", i + 1), feature_type="volcano" if d["vs"] != "not volcanic" else "summit",
                 elevation_m=round(d["elev"]) if d["elev"] is not None else None,
                 prominence_m=round(d["prom"]) if d["prom"] is not None else None,
                 volcano_status=d["vs"], range_kid=rkid)
        recs.append((g, p))
    R["peaks"] = recs
    print("peaks", len(recs), "volcanoes", sum(r[1]["feature_type"] == "volcano" for r in recs))

    # ------------------------------------------------------------------ landform and marine regions
    km_land = stransform(lambda x, y, z=None: (np.asarray(x) / 1000, np.asarray(y) / 1000), land_k)
    basin = km_to_ll(Polygon(catmull(D.BASIN + D.BASIN[:1], 4)[:, :2]).intersection(km_land))
    p = base("Desert basin", "agreed", note="Sketch feature 6.", source="design6",
             notes="Closed high basin with a salt lake at its lowest point.")
    p.update(kid="LFR-0001", feature_type="basin", sketch_number=6, area_km2=area_km2(basin), **label(basin))
    R["landform_regions"] = [(basin, p)]

    inland = Polygon(D.INLAND_SEA).buffer(25).difference(km_land)
    inland = max(inland.geoms, key=lambda g: g.area) if inland.geom_type == "MultiPolygon" else inland
    inland_ll = km_to_ll(inland).buffer(0)
    strait = unary_union([Polygon(q).buffer(0) for q in D.STRAIT_POLYS]).buffer(12).difference(km_land).difference(inland)
    if strait.geom_type == "MultiPolygon":
        strait = unary_union([g for g in strait.geoms if g.area > 30])
    strait_ll = km_to_ll(strait).buffer(0)
    recs = []
    p = base("Inland Sea", "agreed", note="Sketch feature 3.", source="design6")
    p.update(kid="SEA-0001", feature_type="sea", sketch_number=3, area_km2=area_km2(inland_ll), **label(inland_ll))
    recs.append((inland_ll, p))
    p = base(source=SOURCE, notes="The strait sea: the northern arm of the rift, a chain of basins, narrows and gulfs joining the Inland Sea to the ocean.")
    p.update(kid="SEA-0002", feature_type="strait", area_km2=area_km2(strait_ll), **label(strait_ll))
    recs.append((strait_ll, p))
    R["marine_regions"] = recs

    # ------------------------------------------------------------------ named points
    recs = []
    sketch_type = {1: "gulf", 4: "region", 5: "region", 7: "region", 8: "region"}
    for _, r in feats[feats.kind == "sketch feature"].sort_values("number").iterrows():
        n = int(r.number)
        if n not in sketch_type:
            continue  # 2, 3, 4 and 6 are drawn as areas
        nm_, st_ = (("Lake country", "working") if n == 4 else (r["name"], "agreed"))
        p = base(nm_, st_, note=f"Sketch feature {n}." + (" The lake system as a whole; each lake has its own entry in lakes." if n == 4 else ""), source="sketch")
        p.update(feature_type=sketch_type[n], sketch_number=n)
        recs.append((r.geometry, p))
    sr = gpd.read_file(VEC / "sea_road.geojson")
    for _, r in sr[sr.kind == "gate"].iterrows():
        p = base(r["name"], "working", source=SOURCE, notes="Narrowest point of the sea road.")
        p.update(feature_type="sea gate", measure=r.width_km, measure_unit="km wide")
        recs.append((r.geometry, p))
    st_type = {"strait": "strait", "basin": "sea basin", "gulf": "gulf", "island": "island", "archipelago": "archipelago",
               "volcano": "volcano", "peninsula": "peninsula", "lagoon": "lagoon", "delta": "delta"}
    for _, r in feats[feats.kind.str.startswith("strait ")].iterrows():
        p = base(source="design6", notes=r["name"].replace(" (working name)", "") + " (descriptive label, not a name). " + r.note)
        p.update(feature_type=st_type[r.kind.split(" ", 1)[1]])
        recs.append((r.geometry, p))
    for _, r in feats[feats.kind == "atoll"].iterrows():
        p = base(source="design6", notes="Atoll (descriptive label, not a name). " + r.note)
        p.update(feature_type="island")
        recs.append((r.geometry, p))
    pb = gpd.read_file(VEC / "plate_boundaries.geojson")
    for _, r in pb[pb.geometry.geom_type == "Point"].iterrows():
        p = base(r["name"], "working", source="design6", notes=r.note)
        p.update(feature_type="triple junction")
        recs.append((r.geometry, p))
    p = base("Cradle river mouth", "working", source=SOURCE, notes="Mouth of the cradle river (sketch feature 5).")
    p.update(feature_type="river mouth", sketch_number=5)
    recs.append((cm, p))
    for i, r in enumerate(recs):
        r[1]["kid"] = kid("PNT", i + 1)
    R["named_points"] = recs

    # ------------------------------------------------------------------ tectonics, routes, territories, analysis
    recs = []
    plates = {"West-coast trench": "African / Australian", "South-west trench": "African / Antarctic"}
    for _, r in pb[pb.geometry.geom_type == "LineString"].iterrows():
        nm = r["name"]
        pl = plates.get(nm) or ("Australian / Antarctic" if nm.startswith(("Channel", "Strait")) else
                                "African / Antarctic" if nm.startswith("African") else "Australian / Antarctic")
        generic = nm.startswith(("Channel rift segment", "Channel transform", "African-Antarctic ridge", "Eastern ridge"))
        p = base("" if generic else nm, None if generic else "working", source="design6", notes=(nm + ". " if generic else "") + r.note)
        p.update(feature_type=r.kind, plates=pl, length_km=length_km(r.geometry))
        recs.append((r.geometry, p))
    for i, r in enumerate(recs):
        r[1]["kid"] = kid("TEC", i + 1)
    R["tectonic_lines"] = recs

    road = sr[sr.kind == "sea road"].iloc[0]
    p = base("Sea road", "working", source=SOURCE, notes="Cape-to-Australia corridor past Kreney (" + road["name"] + ").")
    p.update(kid="RTE-0001", feature_type="sea road", length_km=length_km(road.geometry))
    R["sea_routes"] = [(road.geometry, p)]

    ter = gpd.read_file(VEC / "antarctic_territory.geojson").iloc[0]
    p = base(ter["name"], "working", source="design6", notes=f"Claim wedge {ter.west_lon:.0f}E to {ter.east_lon:.0f}E.")
    p.update(kid="TER-0001", feature_type="territorial claim", area_km2=area_km2(ter.geometry), **label(ter.geometry))
    R["territories"] = [(ter.geometry, p)]

    ar = gpd.read_file(VEC / "population_regions_draft.geojson")
    recs = []
    for i, r in ar.iterrows():
        p = base(r["name"], "working", source="export6 population model")
        p.update(kid=kid("ARG", i + 1), population_millions=r.population_millions, density_per_km2=r.density_per_km2,
                 area_km2=area_km2(r.geometry), **label(r.geometry))
        recs.append((r.geometry, p))
    R["analysis_regions"] = recs

    # ------------------------------------------------------------------ named working regions (regions6 via export_kit)
    rg = gpd.read_file(VEC / "regions.geojson")
    recs = []
    for i, (_, r) in enumerate(rg.iterrows()):
        g = r.geometry if r.geometry.geom_type == "MultiPolygon" else MultiPolygon([r.geometry])
        if not g.is_valid:
            g = g.buffer(0)
            g = g if g.geom_type == "MultiPolygon" else MultiPolygon([g])
        p = base(r["name"], "working", source="regions6", notes=r["note"])
        p.update(kid=kid("REG", i + 1), feature_type="working region", history_key=r["history_key"] or None,
                 area_km2=area_km2(g), **label(g))
        recs.append((g, p))
    R["regions"] = recs
    reg_kid = {p["name"]: p["kid"] for _, p in recs}

    # ------------------------------------------------------------------ base lands (lands6 via export_kit)
    lg = gpd.read_file(VEC / "lands.geojson")
    recs = []
    for i, (_, r) in enumerate(lg.sort_values("id").iterrows()):
        g = r.geometry if r.geometry.geom_type == "MultiPolygon" else MultiPolygon([r.geometry])
        if not g.is_valid:
            g = g.buffer(0)
            g = g if g.geom_type == "MultiPolygon" else MultiPolygon([g])
        p = base("", None, source="lands6")
        p.update(kid=kid("LDS", i + 1), feature_type=r["relief"], land_no=int(r["id"]), region=r["region"],
                 region_kid=reg_kid.get(r["region"]), setting=r["setting"], description=r["description"],
                 area_km2=area_km2(g), **label(g))
        for f in ("elev_mean_m", "elev_max_m", "koppen", "biome", "rain_mm", "temp_jan_c", "temp_jul_c"):
            v = r.get(f)
            p[f] = None if v is None or (isinstance(v, float) and np.isnan(v)) else v
        recs.append((g, p))
    R["lands"] = recs
    print("lands", len(recs))

    # ------------------------------------------------------------------ provinces (2026 draft, built from whole base lands)
    pv_path = ROOT / "data" / "tables" / "provinces_draft_v1.csv"
    if pv_path.exists():
        import csv
        PT = {"Province": "province", "Independent Province": "independent province",
              "Kingdom (Union member)": "kingdom", "Free city (Union member)": "free city",
              "Crown domain": "crown domain", "Independent Country (crown)": "crown country",
              "Union land": "union land", "Sworn reserve": "sworn reserve"}
        rows = list(csv.DictReader(open(pv_path, encoding="utf-8")))
        by_land = {r["land_kid"]: r for r in rows}
        units = {}
        for r in rows:
            units.setdefault(r["unit"], []).append(r)
        land_geom = {p["kid"]: g for g, p in R["lands"]}
        order = sorted(units, key=lambda u: (min(x["land_kid"] for x in units[u])))
        prv, unit_kid = [], {}
        for i, u in enumerate(order):
            rs = units[u]
            g = unary_union([land_geom[x["land_kid"]] for x in rs if x["land_kid"] in land_geom]).buffer(0)
            g = g if g.geom_type == "MultiPolygon" else MultiPolygon([g])
            name = u[0].upper() + u[1:]
            hima = sorted({x["hima"] for x in rs if x["hima"]})
            pop = sum(float(x["pop_est_millions"] or 0) for x in rs)
            p = base(name, "working", source="provinces_draft_v1",
                     notes=f"2026 draft. {rs[0]['unit_type']}. About {pop:.1f} million people (draft estimate).")
            p.update(kid=kid("PRV", i + 1), feature_type=PT[rs[0]["unit_type"]], union_member=rs[0]["union_member"],
                     hima="; ".join(hima) or None, land_count=len(rs), population=int(round(pop * 1e6)),
                     area_km2=area_km2(g), **label(g))
            unit_kid[u] = (p["kid"], name)
            prv.append((g, p))
        R["provinces"] = prv
        for g, p in R["lands"]:
            r = by_land.get(p["kid"])
            if r:
                p.update(province_kid=unit_kid[r["unit"]][0], province=unit_kid[r["unit"]][1],
                         union_member=r["union_member"], hima=r["hima"] or None)
        print("provinces", len(prv))

    # ------------------------------------------------------------------ climate (climate6 / climate_maps6 via export_kit)
    cz = gpd.read_file(VEC / "climate_zones.geojson")
    recs = []
    for i, (code, grp) in enumerate(sorted(cz.groupby("code"), key=lambda t: list(S.D(S.DOMAINS["koppen_class"][1])).index(
            next(v for v in S.D(S.DOMAINS["koppen_class"][1]) if v[0] == t[0])))):
        g = unary_union(list(grp.geometry))
        if g.geom_type == "Polygon":
            g = MultiPolygon([g])
        p = base(grp.iloc[0]["name"], "working", source="climate6 model")
        p.update(kid=kid("CLZ", i + 1), feature_type=code, area_km2=area_km2(g), **label(g))
        recs.append((g, p))
    R["climate_zones"] = recs
    bz = gpd.read_file(VEC / "biomes.geojson")
    bz = bz[bz.geometry.apply(area_km2) >= 300].copy()
    bz["_a"] = bz.geometry.apply(area_km2)
    bz = bz.sort_values("_a", ascending=False)
    recs = []
    for i, (_, r) in enumerate(bz.iterrows()):
        g = r.geometry if r.geometry.geom_type == "MultiPolygon" else MultiPolygon([r.geometry])
        p = base("", None, source="climate6 model", notes=r["description"])
        p.update(kid=kid("BIO", i + 1), feature_type=r["biome"], area_km2=r["_a"], **label(g))
        recs.append((g, p))
    R["biomes"] = recs
    st = gpd.read_file(VEC / "climate_stations.geojson")
    recs = []
    for i, (_, r) in enumerate(st.iterrows()):
        p = base(r["name"] + " station", "working", source="climate6 model",
                 notes=f"Representative lowland spot for the {r['name']} region.")
        p.update(kid=kid("CLS", i + 1), elevation_m=float(r["elev_m"]), koppen=r["koppen"], biome=r["biome"],
                 T_mean_C=float(r["T_mean_C"]), P_year_mm=float(r["P_year_mm"]))
        for m in ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]:
            p[f"T_{m}"] = float(r[f"T_{m}"]); p[f"P_{m}"] = float(r[f"P_{m}"])
        recs.append((r.geometry, p))
    R["climate_stations"] = recs

    # ------------------------------------------------------------------ write
    if out.exists():
        out.unlink()
    ds = IO.create_gpkg(out)
    for name in S.LAYERS:
        lyr = IO.create_layer(ds, name)
        IO.install_rules(ds, name)
        if R.get(name):
            for g, p in R[name]:
                for k in list(p):
                    if isinstance(p[k], (np.floating,)):
                        p[k] = float(p[k])
                    elif isinstance(p[k], (np.integer,)):
                        p[k] = int(p[k])
            IO.add_features(lyr, R[name])
        print(f"  {name:18s} {len(R.get(name, [])):5d}")
    ds.ExecuteSQL("VACUUM")
    ds = None
    print("wrote", out)


if __name__ == "__main__":
    main()
