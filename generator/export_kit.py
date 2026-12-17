"""Build the Kreney project kit: GeoTIFF rasters and GeoJSON layers in real coordinates, plus the generator source.

Run after gen6 / render6 (main and over) and export6. Writes ../kit/Kreney_project_kit/...
"""
import json, math, os, shutil
import numpy as np
import rasterio
from rasterio.transform import from_origin
from rasterio.crs import CRS
from pyproj import Transformer
from scipy import ndimage
from shapely.geometry import Polygon, LineString, Point, mapping, MultiPolygon, shape
from shapely.ops import unary_union
from skimage import measure
import design6 as D

OUT = os.path.abspath("../export")
if os.path.exists(OUT):
    shutil.rmtree(OUT)
for sub in ("data/rasters", "data/vectors", "generator", "atlas"):
    os.makedirs(os.path.join(OUT, sub))

PROJ4 = f"+proj=aeqd +lat_0={D.CENTER[1]} +lon_0={D.CENTER[0]} +x_0=0 +y_0=0 +R=6371000 +units=m +no_defs"
CRS_K = CRS.from_proj4(PROJ4)
to_ll = Transformer.from_crs(CRS_K.to_wkt(), "EPSG:4326", always_xy=True)
open(os.path.join(OUT, "data", "kreney_projection.prj"), "w").write(CRS_K.to_wkt())


def ll(x_km, y_km):
    lon, lat = to_ll.transform(np.asarray(x_km) * 1000.0, np.asarray(y_km) * 1000.0)
    return lon, lat


def geom_ll(g):
    """Shapely geometry in km -> same geometry in lon/lat."""
    from shapely.ops import transform
    return transform(lambda x, y, z=None: ll(x, y), g)


def write_geojson(name, feats, desc):
    fc = {"type": "FeatureCollection", "name": name, "description": desc,
          "features": [{"type": "Feature", "properties": p, "geometry": mapping(geom_ll(g))} for g, p in feats]}
    s = json.dumps(fc, separators=(",", ":"))
    # trim coordinate precision to ~10 m
    import re
    s = re.sub(r"(-?\d+\.\d{4})\d+", r"\1", s)
    open(os.path.join(OUT, "data", "vectors", name + ".geojson"), "w").write(s)
    return len(fc["features"])


def write_tif(name, arr, ext, res_km, dtype, nodata=None, desc=""):
    x0, x1, y0, y1 = ext
    tr = from_origin(x0 * 1000.0, y1 * 1000.0, res_km * 1000.0, res_km * 1000.0)
    with rasterio.open(os.path.join(OUT, "data", "rasters", name + ".tif"), "w", driver="GTiff", height=arr.shape[0], width=arr.shape[1],
                       count=1, dtype=dtype, crs=CRS_K, transform=tr, nodata=nodata, compress="deflate", predictor=2 if "int" in dtype else 3,
                       tiled=True, blockxsize=256, blockysize=256) as dst:
        dst.write(arr.astype(dtype), 1)
        dst.update_tags(1, DESCRIPTION=desc)


M = np.load("terrain_main.npz"); Ov = np.load("terrain_over.npz"); K = np.load("kit_arrays.npz")
O = json.load(open("overlay6.json")); HM = json.load(open("hydro_main.json"))
xm0, xm1, ym0, ym1 = D.EXT_MAIN; RM = 1.5
xo0, xo1, yo0, yo1 = D.EXT_OVER; RO = 4.5
H, landM = M["H"], M["land"]
P3, T03, X3, Y3, lake3, acc = M["P3"], M["T03"], M["X3"], M["Y3"], M["lake"], M["acc"]
ny, nx = P3.shape
EXT3 = (xm0, xm0 + nx * 3.0, ym1 - ny * 3.0, ym1)

# ---------------------------------------------------------------- rasters
write_tif("elevation_main_1500m", np.round(H), D.EXT_MAIN, RM, "int16", desc="Elevation and sea depth, metres; 1.5 km cells")
Ho = np.where(Ov["ice"], np.maximum(Ov["H"], 1), Ov["H"])
write_tif("elevation_overview_4500m", np.round(Ho), D.EXT_OVER, RO, "int16", desc="Elevation and sea depth incl. the Antarctic ice surface, metres; 4.5 km cells")
write_tif("rainfall_mm_per_year_3km", np.where(P3 > 0, np.round(P3), -1), EXT3, 3.0, "int16", nodata=-1, desc="Mean annual rainfall, mm; land only")
# ---------------------------------------------------------------- climate (climate6 / climate_maps6)
import climate6 as CLM
CC = np.load("climate_classes_main.npz")
_lm = P3 > 0
write_tif("temperature_mean_C_3km", np.where(_lm, CC["Tann"], -99), EXT3, 3.0, "float32", nodata=-99, desc="Mean annual air temperature at ground level, deg C; land only")
write_tif("temperature_jan_C_3km", np.where(_lm, CC["Tjan"], -99), EXT3, 3.0, "float32", nodata=-99, desc="January (midsummer) mean air temperature at ground level, deg C; land only")
write_tif("temperature_jul_C_3km", np.where(_lm, CC["Tjul"], -99), EXT3, 3.0, "float32", nodata=-99, desc="July (midwinter) mean air temperature at ground level, deg C; land only")
write_tif("rainfall_summer_mm_3km", np.where(_lm, np.round(CC["Psum"]), -1), EXT3, 3.0, "int16", nodata=-1, desc="Rain in the warm half-year, October to March, mm; land only")
write_tif("rainfall_winter_mm_3km", np.where(_lm, np.round(CC["Pwin"]), -1), EXT3, 3.0, "int16", nodata=-1, desc="Rain in the cool half-year, April to September, mm; land only")
write_tif("koppen_class_3km", CC["kop"], EXT3, 3.0, "uint8", nodata=0, desc="Koppen-Geiger climate class; see data/legends/koppen_classes.csv")
write_tif("biome_class_3km", CC["bio"], EXT3, 3.0, "uint8", nodata=0, desc="Natural biome (vegetation with no farms or towns); see data/legends/biome_classes.csv")
os.makedirs(os.path.join(OUT, "data", "legends"), exist_ok=True)
import csv
def _legend(path, rows, hdr):
    with open(path, "w", newline="") as f:
        w = csv.writer(f); w.writerow(hdr); w.writerows(rows)
_legend(os.path.join(OUT, "data", "legends", "koppen_classes.csv"),
        [(i + 1, c, n, "#%02x%02x%02x" % col) for i, (c, n, col) in enumerate(CLM.KOPPEN)], ["value", "code", "name", "colour"])
_legend(os.path.join(OUT, "data", "legends", "biome_classes.csv"),
        [(i + 1, n, d, "#%02x%02x%02x" % col) for i, (n, d, col) in enumerate(CLM.BIOMES)], ["value", "name", "description", "colour"])
def _qml(path, items):                                  # QGIS picks up a .qml beside a raster with the same name
    ents = "".join(f'<paletteEntry value="{v}" label="{l}" color="{c}" alpha="255"/>' for v, l, c in items)
    open(path, "w").write('<!DOCTYPE qgis><qgis version="3.28"><pipe><rasterrenderer type="paletted" band="1" opacity="1">'
                          f'<colorPalette>{ents}</colorPalette></rasterrenderer></pipe></qgis>')
_qml(os.path.join(OUT, "data", "rasters", "koppen_class_3km.qml"), [(i + 1, f"{c} {n}", "#%02x%02x%02x" % col) for i, (c, n, col) in enumerate(CLM.KOPPEN)])
_qml(os.path.join(OUT, "data", "rasters", "biome_class_3km.qml"), [(i + 1, n, "#%02x%02x%02x" % col) for i, (n, d, col) in enumerate(CLM.BIOMES)])
dens = K["dens"]
write_tif("population_density_3km", np.where(P3 > 0, dens, -1), EXT3, 3.0, "float32", nodata=-1, desc="Draft population model, people per km2; land only")

# ---------------------------------------------------------------- vectors
def polys_from_mask(mask, ext, res, min_area, simp):
    x0, x1, y0, y1 = ext
    m = np.pad(mask, 1)
    rings = []
    for c in measure.find_contours(m.astype(np.float32), 0.5):
        xy = [(x0 + (cc - 1 + 0.5) * res, y1 - (rr - 1 + 0.5) * res) for rr, cc in c]
        if len(xy) >= 4:
            pg = Polygon(xy).buffer(0)
            if pg.area >= min_area * 0.2:
                rings.append(pg)
    geom = None
    for pg in sorted(rings, key=lambda g: -g.area):
        geom = pg if geom is None else geom.symmetric_difference(pg)
    out = []
    for pc in (list(geom.geoms) if geom is not None and geom.geom_type == "MultiPolygon" else ([geom] if geom is not None else [])):
        pc = pc.simplify(simp, preserve_topology=True)
        if pc.area >= min_area:
            out.append(pc)
    return out

part = K["part"]
def part_at(pt):
    r, c = int((ym1 - pt.y) / 3.0), int((pt.x - xm0) / 3.0)
    if 0 <= r < ny and 0 <= c < nx:
        v = int(part[max(0, r - 1):r + 2, max(0, c - 1):c + 2].max())
        return {1: "mainland", 2: "southern island", 3: "island"}.get(v, "island")
    return "island"

land_feats = []
for pg in polys_from_mask(landM, D.EXT_MAIN, RM, 4.0, 0.6):
    rp = pg.representative_point()
    land_feats.append((pg, {"part": part_at(rp), "area_km2": round(pg.area, -1)}))
# far-south plateau islands from the overview grid (south of the main map)
kreO = Ov["land"] & ~Ov["ice"]
Yo = (yo1 - (np.arange(kreO.shape[0]) + 0.5) * RO)[:, None]
for pg in polys_from_mask(kreO & (Yo < ym0 - 20), D.EXT_OVER, RO, 20.0, 1.5):
    land_feats.append((pg, {"part": "plateau island", "area_km2": round(pg.area, -1)}))
n_land = write_geojson("land", land_feats, "Kreney land polygons (coastline). part = mainland / southern island / island / plateau island. Areas in km2 on the map projection.")

lab, nl = ndimage.label(lake3)
lake_feats = []
gl_ids = set()
gl_name = {}
import shapely as _shp
for _polys, _o, _nm, _rp in D.LAKES:                  # the lake that overlaps the drawn outline most
    _g = unary_union([Polygon(q).buffer(0) for q in _polys])
    _in = _shp.contains_xy(_g, X3, Y3) & (lab > 0)
    if _in.any():
        _id = int(np.bincount(lab[_in]).argmax()); gl_ids.add(_id); gl_name.setdefault(_id, _nm)
gl_ids.discard(0)
for i in range(1, nl + 1):
    m = lab == i
    wet = float(P3[m].mean())
    for pg in polys_from_mask(m, EXT3, 3.0, 20.0, 1.0):
        kind = "salt lake" if wet < 300 else "freshwater lake"
        nm = "Lake country (working name)" if i in gl_ids else ""
        lake_feats.append((pg, {"kind": kind, "name": nm, "area_km2": round(pg.area, -1), "note": gl_name.get(i, "") if i in gl_ids else ""}))
n_lake = write_geojson("lakes", lake_feats, "Lakes. kind = freshwater lake / salt lake.")

# rivers: every mapped stream with its flow; 'major' marks the ones shown on the atlas
def on_land(x, y):
    r_, c_ = int((ym1 - y) / RM), int((x - xm0) / RM)
    return 0 <= r_ < landM.shape[0] and 0 <= c_ < landM.shape[1] and bool(landM[r_, c_])
riv_feats = []
for rv in HM["rivers"]:
    p, a = rv["p"], rv["a"]
    cut = next((i for i, q in enumerate(p) if i > 0 and not on_land(*q)), None)
    if cut is not None:
        p, a = p[:cut + 1], a[:cut + 1]
    if len(p) < 3:
        continue
    flow = float(a[-1])
    ls = LineString(p).simplify(0.8)
    if ls.length < 15:
        continue
    cls = "major" if flow >= 12000 else "minor"
    riv_feats.append((ls, {"class": cls, "flow_index": round(flow), "length_km": round(ls.length)}))
n_riv = write_geojson("rivers", riv_feats, "Rivers from the drainage model. flow_index ~ yearly rain over the catchment (millions of m3); class 'major' (>= 12,000) is what the atlas shows.")

def smooth(pts, n=2):
    for _ in range(n):
        out = [pts[0]]
        for a_, b_ in zip(pts, pts[1:]):
            out += [(0.75 * a_[0] + 0.25 * b_[0], 0.75 * a_[1] + 0.25 * b_[1]), (0.25 * a_[0] + 0.75 * b_[0], 0.25 * a_[1] + 0.75 * b_[1])]
        out.append(pts[-1]); pts = out
    return pts
plate_feats = [
    (LineString(smooth(D.TRENCH_WEST)), {"kind": "trench", "name": "West-coast trench", "note": "African plate dives east under the mainland (Australian plate)"}),
    (LineString(smooth(D.TRENCH_SW)), {"kind": "trench", "name": "South-west trench", "note": "African plate dives south-east under the southern block (Antarctic plate)"}),
    (Point(*D.JUNCTION), {"kind": "triple junction", "name": "Western triple junction", "note": "Trench-trench-rift junction: African, Australian and Antarctic plates meet"}),
    (Point(*D.RIFT_JUNCTION), {"kind": "triple junction", "name": "Rift junction", "note": "The channel rift meets its northern arm, the strait"}),
]
for i, sg in enumerate(D.RIFT):
    plate_feats.append((LineString(sg), {"kind": "rift", "name": f"Channel rift segment {i + 1}", "note": "Mainland and southern block pull apart"}))
for i, tf in enumerate(D.RIFT_TRANSFORMS):
    plate_feats.append((LineString(tf), {"kind": "transform fault", "name": f"Channel transform {i + 1}", "note": "Offsets the rift segments; earthquakes"}))
plate_feats.append((LineString([p[:2] for p in D.STRAIT_SPINE_KM]), {"kind": "rift", "name": "Strait rift arm", "note": "Northern rift arm: the strait sea, basins and narrows from the channel to the Inland Sea"}))
for nm, stair in (("African-Antarctic ridge", D.SW_RIDGE), ("Eastern ridge", D.EAST_RIDGE)):
    for i, (kind, ln) in enumerate(stair):
        plate_feats.append((LineString(ln), {"kind": "spreading ridge" if kind == "ridge" else "transform fault",
                                            "name": f"{nm} {'segment' if kind == 'ridge' else 'transform'} {i // 2 + 1}", "note": "Ocean floor is made here"}))
n_pl = write_geojson("plate_boundaries", plate_feats, "Plate boundaries as designed for Kreney.")

route = O["route"]
sea_feats = [(LineString(route), {"kind": "sea road", "name": "Main sea road (Cape to Australia)", "length_km": round(LineString(route).length)})]
for nm, (gx, gy) in O["gates"].items():
    sea_feats.append((Point(gx, gy), {"kind": "gate", "name": nm, "width_km": O["stats"]["gate_w"][nm]}))
n_sea = write_geojson("sea_road", sea_feats, "Shipping corridor through the main channel and its two gates.")

L = O["labels"]
pts = [
    (D.k((925, 330)), 1, "North Gulf"), (D.k((610, 470)), 2, "Northern Kreneyan Alps"), (D.k((1330, 425)), 3, "Inland Sea"),
    (D.k((1318, 662)), 4, "Lake country"), (D.k((1205, 540)), 5, "Cradle lands"), (D.k((838, 712)), 6, "Desert basin"),
    (D.k((890, 470)), 7, "Breadbasket plains"), (D.k((1530, 170)), 8, "Tropical north-east"),
]
feat_feats = [(Point(*p), {"kind": "sketch feature", "number": n, "name": nm}) for p, n, nm in pts]
for (fx, fy, fk, fl, fn) in D.STRAIT_FEATURES:
    feat_feats.append((Point(fx, fy), {"kind": "strait " + fk, "name": fl + " (working name)", "note": fn}))
feat_feats.append((Point(*L["peak"]), {"kind": "summit", "name": "Highest peak (volcano)", "elevation_m": O["stats"]["peak"]}))
for v in L["spv"]:
    if tuple(v) != tuple(L["peak"]):
        feat_feats.append((Point(*v), {"kind": "active volcano", "name": "Alps volcano"}))
for v in L["arcs"]:
    feat_feats.append((Point(*v), {"kind": "active volcano", "name": "Arc volcano"}))
for (hx, hy, hr, hh, st) in D.HOT_CHAIN:
    feat_feats.append((Point(hx, hy), {"kind": ("active" if st == "active" else "extinct") + " volcano", "name": "Hotspot-chain volcano"}))
for (vx, vy, vh, vr, st) in D.RIFT_VOLCANOES:
    feat_feats.append((Point(*D.k((vx, vy))), {"kind": ("active" if st == "active" else "dormant") + " volcano", "name": "Rift volcano"}))
for v in D.HOTSPOT_TRAIL:
    feat_feats.append((Point(v[0], v[1]), {"kind": "extinct volcano", "name": "Hotspot-trail volcano"}))
feat_feats.append((Point(*L["hotspot"]), {"kind": "active volcano", "name": "Hotspot volcano", "elevation_m": O["stats"]["hotspot"]}))
for (ax, ay, ar) in getattr(D, "ATOLLS", []):
    feat_feats.append((Point(ax, ay), {"kind": "atoll", "name": "Hotspot atoll (working name)", "note": "Coral reef ring on a sunken hotspot shield, near sea level"}))
vi = [i for i, c in enumerate(D.SOUTH_CHAIN) if c[6]][0]
feat_feats.append((Point(*O["labels"]["chain"][vi]), {"kind": "active volcano", "name": "Plateau-island volcano"}))
feat_feats.append((Point(*L["mouth"]), {"kind": "river mouth", "name": "Cradle river mouth"}))
n_ft = write_geojson("features", feat_feats, "Point features: the eight numbered sketch features, summits, active volcanoes, the cradle river mouth.")

# Antarctic territory: wedge between two meridians from the coast to the pole (drawn in lon/lat directly)
lo0, lo1 = D.TERRITORY
wedge = {"type": "FeatureCollection", "name": "antarctic_territory",
         "description": "Kreney Antarctic Territory: between the two meridians, from the coast (about 66.5 S) to the South Pole.",
         "features": [{"type": "Feature", "properties": {"name": "Kreney Antarctic Territory", "west_lon": lo0, "east_lon": lo1,
                                                         "area_km2_approx": O["stats"]["territory"]},
                       "geometry": {"type": "Polygon", "coordinates": [[[lo0, -66.0]] + [[lo, -66.0] for lo in np.arange(lo0 + 1, lo1 + 0.1, 1.0).tolist()] +
                                                                       [[lo1, -89.9], [lo0, -89.9], [lo0, -66.0]]]}}]}
json.dump(wedge, open(os.path.join(OUT, "data", "vectors", "antarctic_territory.geojson"), "w"))

# draft population regions
reg_lab, names = K["reg_lab"], [str(s) for s in K["reg_names"]]
regs = {r["name"]: r for r in O["regions"]}
reg_feats = []
for i, nm in enumerate(names):
    m = reg_lab == i + 1
    pgs = polys_from_mask(m, EXT3, 3.0, 50.0, 2.0)
    if pgs:
        g = unary_union(pgs)
        r = regs[nm]
        reg_feats.append((g, {"name": nm, "population_millions": r["pop"], "density_per_km2": r["dens"], "area_km2": r["area"]}))
n_rg = write_geojson("population_regions_draft", reg_feats, "Draft analysis regions used for the population table (not provinces).")

# climate zones, biomes and the climate stations of the key regions
_kf = []
for i, (c, n, _) in enumerate(CLM.KOPPEN):
    for pg in polys_from_mask(CC["kop"] == i + 1, EXT3, 3.0, 30.0, 1.5):
        _kf.append((pg, {"code": c, "name": n, "area_km2": round(pg.area, -1)}))
n_kz = write_geojson("climate_zones", _kf, "Koppen-Geiger climate zones (southern-hemisphere seasons: summer is October to March). Pieces under 30 km2 left out.")
_bf = []
for i, (n, d, _) in enumerate(CLM.BIOMES):
    for pg in polys_from_mask(CC["bio"] == i + 1, EXT3, 3.0, 30.0, 1.5):
        _bf.append((pg, {"biome": n, "description": d, "area_km2": round(pg.area, -1)}))
n_bz = write_geojson("biomes", _bf, "Natural biomes: the vegetation the land would carry with no farms or towns. Pieces under 30 km2 left out.")
_sites = json.load(open("climate_sites.json"))
_sf = []
for s in _sites:
    pr = {"name": s["name"], "elev_m": s["elev_m"], "koppen": s["koppen"], "biome": s["biome"],
          "T_mean_C": round(float(np.mean(s["T"])), 1), "P_year_mm": int(sum(s["P"]))}
    pr.update({f"T_{m}": t for m, t in zip(CLM.MONTHS, s["T"])}); pr.update({f"P_{m}": p for m, p in zip(CLM.MONTHS, s["P"])})
    _sf.append((Point(s["x_km"], s["y_km"]), pr))
n_cs = write_geojson("climate_stations", _sf, "Climate normals for a lowland spot in each key region: monthly mean temperature (C) and rain (mm).")
with open(os.path.join(OUT, "data", "climate_normals.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["region", "lon", "lat", "elev_m", "koppen", "biome", "measure"] + CLM.MONTHS + ["year"])
    for s in _sites:
        w.writerow([s["name"], s["lon"], s["lat"], s["elev_m"], s["koppen"], s["biome"], "temperature_C"] + s["T"] + [round(float(np.mean(s["T"])), 1)])
        w.writerow([s["name"], s["lon"], s["lat"], s["elev_m"], s["koppen"], s["biome"], "rain_mm"] + s["P"] + [int(sum(s["P"]))])
print("climate zones", n_kz, "biomes", n_bz, "stations", n_cs)

# named working regions (regions6): one multipolygon per region, plus the far-south plateau islands
RG = json.load(open("regions.json")); RGM = np.load("regions_main.npz")["reg"]
_rf = []
for i, r in enumerate(RG["regions"]):
    pcs = polys_from_mask(RGM == i + 1, EXT3, 3.0, 4.0, 1.0)
    if pcs:
        g = unary_union(pcs)
        _rf.append((g, {"name": r["name"], "history_key": r["history_key"], "note": r["note"], "area_km2": round(g.area, -2)}))
_fs = [g for g, p in land_feats if p["part"] == "plateau island"]
if _fs:
    g = unary_union(_fs)
    _rf.append((g, {"name": "Far-south plateau islands", "history_key": "Far-south plateau islands",
                    "note": "The islands of the oceanic plateau south of the main map, toward Antarctica.", "area_km2": round(g.area, -2)}))
n_rgn = write_geojson("regions", _rf, "Named working regions used across the project (history, climate, population). history_key joins to history/09_regions_by_era.csv.")
print("regions", n_rgn)

# base lands (lands6): the small units that regions, kingdoms, provinces and settlements are built from.
# Labels are spread into the sea so the 3 km cells cover the 1.5 km coastline, polygonised with shared edges,
# smoothed as one coverage (neighbours keep identical borders) and cut to the coastline minus lakes.
import shapely
from rasterio import features as _rfeat
LBJ = json.load(open("lands.json")); LB = np.load("lands_main.npz")["lab"].astype(np.int32)
_ii = ndimage.distance_transform_edt(LB == 0, return_distances=False, return_indices=True)
LBF = LB[_ii[0], _ii[1]]
_tr = from_origin(EXT3[0], EXT3[3], 3.0, 3.0)
_pp = {}
for _g, _v in _rfeat.shapes(LBF, transform=_tr):
    _pp.setdefault(int(_v), []).append(shape(_g))
_ids = sorted(_pp)
_cov = shapely.coverage_simplify(np.array([unary_union(_pp[k]) for k in _ids]), 2.5)
_landU = unary_union([g for g, p in land_feats if p["part"] != "plateau island"]).difference(unary_union([g for g, p in lake_feats]))
_lf = []
for k, cg in zip(_ids, _cov):
    r = LBJ["lands"][k - 1]
    g = cg.intersection(_landU)
    _pl = [q for q in shapely.get_parts(g) if q.geom_type == "Polygon" and q.area > 0.05]
    if not _pl:
        continue
    g = MultiPolygon(_pl)
    _lf.append((g, dict(r, area_km2=round(g.area, -1))))
if _fs:
    g = unary_union(_fs)
    _lf.append((g, {"id": len(LBJ["lands"]) + 1, "region": "Far-south plateau islands", "area_km2": round(g.area, -1),
                    "relief": "highlands", "setting": "island", "description": "The far-south plateau islands toward Antarctica: cold, wet, windswept."}))
n_lands = write_geojson("lands", _lf, "Base lands: small units (about 11,500 km2) that regions, kingdoms, provinces and settlements are built from. region = the working region the land belongs to.")
print("lands", n_lands)

print("land", n_land, "lakes", n_lake, "rivers", n_riv, "plates", n_pl, "sea", n_sea, "features", n_ft, "regions", n_rg)

# ---------------------------------------------------------------- generator source and atlas files
for f in ["noise.py", "design6.py", "gen6.py", "render6.py", "export6.py", "build_page6.py", "page_template6.html", "export_kit.py", "antarctica_rings.json", "climate6.py", "climate_maps6.py", "regions6.py", "regions_map6.py", "lands6.py"]:
    shutil.copy(f, os.path.join(OUT, "generator", f))
for f in ["index.html", "kreney.json", "kreney_relief.webp", "kreney_overview.webp", "kreney_density.webp", "kreney_climate.webp", "kreney_biomes.webp", "kreney_climographs.webp", "kreney_regions.webp", "land-hi.json", "land-lo.json"]:
    shutil.copy(os.path.join("../atlas", f), os.path.join(OUT, "atlas", f))
json.dump(O["stats"], open(os.path.join(OUT, "data", "key_figures.json"), "w"), indent=1)
