"""Kreney v6 exports: rivers, sea road and gates, population, labels, stats, globe geometry, overview overlay."""
import json, math
import numpy as np
from PIL import Image
from scipy import ndimage
from shapely.geometry import Polygon, LineString, Point
from shapely.geometry.polygon import orient
from skimage import measure
from skimage.graph import route_through_array
import design6 as D

R = 6371.0
lon0, lat0 = map(math.radians, D.CENTER)
def fwd(lon, lat):
    lam, phi = math.radians(lon), math.radians(lat)
    cc = math.sin(lat0) * math.sin(phi) + math.cos(lat0) * math.cos(phi) * math.cos(lam - lon0)
    c = math.acos(max(-1, min(1, cc))); k = c / math.sin(c) if c else 1
    return (R * k * math.cos(phi) * math.sin(lam - lon0), R * k * (math.cos(lat0) * math.sin(phi) - math.sin(lat0) * math.cos(phi) * math.cos(lam - lon0)))
def inv(x, y):
    rho = math.hypot(x, y); c = rho / R
    lat = math.asin(math.cos(c) * math.sin(lat0) + y * math.sin(c) * math.cos(lat0) / rho)
    lon = lon0 + math.atan2(x * math.sin(c), rho * math.cos(lat0) * math.cos(c) - y * math.sin(lat0) * math.sin(c))
    return math.degrees(lon), math.degrees(lat)
def gc_km(a, b):
    (l1, p1), (l2, p2) = [(math.radians(u), math.radians(v)) for u, v in (a, b)]
    return R * math.acos(math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(l2 - l1))
def chaikin(pts, n=2):
    for _ in range(n):
        out = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            out += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]), (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
        out.append(pts[-1]); pts = out
    return pts

M = np.load("terrain_main.npz"); Ov = np.load("terrain_over.npz")
HM = json.load(open("hydro_main.json")); HO = json.load(open("hydro_over.json"))
landM, HMm, P3, acc, X3, Y3, T03, recv = M["land"], M["H"], M["P3"], M["acc"], M["X3"], M["Y3"], M["T03"], M["recv"]
xm0, xm1, ym0, ym1 = D.EXT_MAIN; RM = 1.5
ny, nx = P3.shape; F = 2; CS = 3.0
landF = landM[:ny * F, :nx * F].reshape(ny, F, nx, F).mean((1, 3)) > 0.5
eF = np.clip(HMm, 0, None)[:ny * F, :nx * F].reshape(ny, F, nx, F).mean((1, 3))

# ---------------------------------------------------------------- major rivers (main map)
CLASSES = [(12000, 30000), (30000, 60000), (60000, 100000), (100000, 1e9)]
def on_land(x, y):
    r_, c_ = int((ym1 - y) / RM), int((x - xm0) / RM)
    return 0 <= r_ < landM.shape[0] and 0 <= c_ < landM.shape[1] and bool(landM[r_, c_])
def river_paths(rivers, classes, flip=True, simp=1.0, minlen=0, clip=True):
    paths = [[] for _ in classes]
    for rv in rivers:
        p, a = rv["p"], rv["a"]
        if clip:
            cut = next((i for i, q in enumerate(p) if i > 0 and not on_land(*q)), None)
            if cut is not None:
                p, a = p[:cut + 1], a[:cut + 1]
        if max(a) < classes[0][0]:
            continue
        for k, (lo, hi) in enumerate(classes):
            run = []
            for i, (pt, v) in enumerate(zip(p, a)):
                if lo <= v < hi or (run and v >= hi):
                    run.append(pt)
                    if v >= hi:
                        break
                elif run:
                    break
            if len(run) >= 2 and LineString(run).length >= minlen:
                sm = LineString(chaikin([tuple(q) for q in run])).simplify(simp)
                paths[k].append("M" + "L".join("%.1f %.1f" % (x, -y) for x, y in sm.coords))
    return ["".join(pp) for pp in paths]
river_main = river_paths(HM["rivers"], CLASSES, minlen=6)
river_over = river_paths(HO["rivers"], [(30000, 70000), (70000, 1e9)], simp=3.0, minlen=20, clip=False)

# ---------------------------------------------------------------- sea road through open water, gates at the narrows
water = ~landF
dland = ndimage.distance_transform_edt(water) * CS
cost = np.where(water, 1 + 12 * np.exp(-dland / 10), 1e6)
def rc(x, y):
    return int(np.clip((ym1 - y) / CS, 0, ny - 1)), int(np.clip((x - xm0) / CS, 0, nx - 1))
WAY = [(-1750, -160), (-930, -225), (-480, -250), (-120, -110), (480, -330), (860, -200), (1240, -60), (2040, -20)]
def snap(x, y, r=70):
    r0, c0 = rc(x, y); k = int(r / CS)
    sub = dland[max(0, r0 - k):r0 + k + 1, max(0, c0 - k):c0 + k + 1]
    yy_, xx_ = np.mgrid[max(0, r0 - k):r0 + k + 1, max(0, c0 - k):c0 + k + 1]
    sc_ = sub - 0.25 * np.hypot(yy_ - r0, xx_ - c0) * CS
    i, j = np.unravel_index(np.argmax(sc_), sc_.shape)
    return float(X3[yy_[i, j], xx_[i, j]]), float(Y3[yy_[i, j], xx_[i, j]])
WAY = [WAY[0]] + [snap(*w) for w in WAY[1:-1]] + [WAY[-1]]
print('waypoints', [(round(a), round(b)) for a, b in WAY])
route = []
for a_, b_ in zip(WAY, WAY[1:]):
    pth, _ = route_through_array(cost, rc(*a_), rc(*b_), fully_connected=True, geometric=True)
    route += [(float(X3[r, c]), float(Y3[r, c])) for r, c in pth][(1 if route else 0):]
route = list(LineString(chaikin(route, 3)).simplify(1.5).coords)
widths = [(float(dland[rc(x, y)]) * 2, (x, y)) for x, y in LineString(route).interpolate(np.linspace(0, 1, 400), normalized=True).coords if False] if False else []
pts = [LineString(route).interpolate(t, normalized=True) for t in np.linspace(0, 1, 500)]
wd = [(float(dland[rc(p.x, p.y)]) * 2, (p.x, p.y)) for p in pts]
west = min((w for w in wd if -1150 < w[1][0] < -700), key=lambda w: w[0])
east = min((w for w in wd if 950 < w[1][0] < 1500), key=lambda w: w[0])
gates = {"West gate": [round(west[1][0], 1), round(west[1][1], 1)], "East gate": [round(east[1][0], 1), round(east[1][1], 1)]}
gate_w = {"West gate": round(west[0], -1), "East gate": round(east[0], -1)}
print("gates", gates, gate_w)

# ---------------------------------------------------------------- parts and population (main map)
lab, n = ndimage.label(landF)
def comp_at(x, y):
    return lab[rc(x, y)]
main_c = {comp_at(*D.k((900, 400))), comp_at(*D.k((1300, 600))), comp_at(*D.k((700, 500)))} - {0}
south_c = {comp_at(*D.k((1500, 1100))), comp_at(*D.k((1300, 1000)))} - {0}
part = np.where(np.isin(lab, list(main_c)), 1, np.where(np.isin(lab, list(south_c)), 2, np.where(lab > 0, 3, 0)))
coastF = ndimage.distance_transform_edt(landF) * CS
TF = T03 - 6.5 * eF / 1000
fP = np.clip((P3 - 140) / 520, 0, 1) * (1 - 0.35 * np.clip((P3 - 2200) / 1500, 0, 1))
fE = np.exp(-np.clip(eF - 350, 0, None) / 1400); fT = np.clip((TF - 2) / 7, 0, 1)
rough = ndimage.generic_filter(eF, np.std, size=5) if False else np.sqrt(np.clip(ndimage.uniform_filter(eF ** 2, 5) - ndimage.uniform_filter(eF, 5) ** 2, 0, None))
fE = fE * np.exp(-rough / 350)                     # steep, broken ground holds fewer people
river = ndimage.maximum_filter(np.clip((np.log1p(acc) - np.log1p(2500)) / 1.6, 0, 1), 3)
irrig = river * np.clip((650 - P3) / 300, 0, 1)
S = fP * fE * fT + 1.3 * irrig * fE + 0.3 * np.exp(-coastF / 20) * fE * fT
S = ndimage.gaussian_filter(np.where(landF, S, 0), 1.2) * landF
w = (S + 0.07 * fT * fE * landF) ** 0.95
dens = w / w.sum() * 300e6 / CS ** 2
peak50 = float(ndimage.uniform_filter(dens, 17)[landF].max())
SPX, SPY = X3 / D.KPX + 1150, 760 - Y3 / D.KPX          # back to sketch pixels for region rules
m1 = part == 1
r_basin = m1 & (SPX > 700) & (SPX < 1080) & (SPY > 640) & (SPY < 880)
r_alps = m1 & ~r_basin & (SPX < 700)
r_farm = m1 & ~r_basin & ~r_alps & (SPX < 1100)
r_trop = m1 & (SPX >= 1420) & (SPY < 430)
r_cradle = m1 & ~r_basin & (SPX >= 1100) & (SPX < 1400) & (SPY < 640) & ~r_trop
r_lake = m1 & ~(r_basin | r_alps | r_farm | r_trop | r_cradle)
regions = [
    ("Breadbasket plains and North Gulf", r_farm),
    ("Cradle lands and Inland Sea shore", r_cradle),
    ("Lake country and the east", r_lake),
    ("Tropical north-east", r_trop),
    ("Northern Kreneyan Alps and west coast", r_alps),
    ("Desert basin and its rim", r_basin),
    ("Southern island", part == 2),
    ("Islands (fjords, channel, arc)", part == 3),
]
reg_lab = np.zeros(landF.shape, np.int16)
for i_, (name_, m_) in enumerate(regions):
    reg_lab[m_ & landF & (reg_lab == 0)] = i_ + 1
reg = []
for name, m in regions:
    a = float(m.sum()) * CS * CS; p = float(dens[m].sum()) * CS * CS
    reg.append({"name": name, "area": round(a, -3), "pop": round(p / 1e6, 1), "dens": round(p / a) if a else 0})
cls = [0, 25, 60, 120, 200, 320, 1e9]
cols = np.array([[246, 236, 214], [244, 214, 166], [238, 177, 112], [222, 126, 76], [190, 74, 60], [128, 30, 52]], np.float32)
img = np.where(landF[..., None], cols[np.digitize(dens, cls[1:-1])], np.array([24, 62, 92], np.float32))
img[landF & ndimage.binary_dilation(~landF)] *= 0.75
Image.fromarray(img.astype(np.uint8)).resize((nx * 3 // 2, ny * 3 // 2), Image.BILINEAR).save("../atlas/kreney_density.webp", quality=88)
np.savez_compressed('kit_arrays.npz', dens=dens.astype(np.float32), part=part.astype(np.int8), reg_lab=reg_lab, reg_names=np.array([r[0] for r in regions]), TF=TF.astype(np.float32))
dens_bins = [round(float(((dens >= lo) & (dens < hi) & landF).sum()) / landF.sum() * 100, 1) for lo, hi in zip(cls, cls[1:])]

# ---------------------------------------------------------------- stats and label anchors
landO, iceO = Ov["land"], Ov["ice"]
xo0, xo1, yo0, yo1 = D.EXT_OVER; RO = 4.5
kreO = landO & ~iceO
total = float(kreO.sum()) * RO * RO
far_south = float((kreO & (np.linspace(yo1, yo0, kreO.shape[0])[:, None] < ym0)).sum()) * RO * RO
def top_near(x, y, r):
    yy, xx = np.mgrid[0:HMm.shape[0], 0:HMm.shape[1]]
    r0, c0 = int((ym1 - y) / RM), int((x - xm0) / RM); k = int(r / RM)
    sub = HMm[max(0, r0 - k):r0 + k, max(0, c0 - k):c0 + k]
    i, j = np.unravel_index(np.argmax(sub), sub.shape)
    return xm0 + (max(0, c0 - k) + j + 0.5) * RM, ym1 - (max(0, r0 - k) + i + 0.5) * RM, float(sub[i, j])
peak = top_near(*D.k((650, 610)), 120)
hot = top_near(D.HOTSPOT[0], D.HOTSPOT[1], 14)
arcs = [top_near(v[0], v[1], 14) for v in D.ARC_VOLCANOES if v[1] > ym0 and v[0] > xm0]
spv = [top_near(v[0], v[1], 12) for v in D.SPINE_VOLCANOES]
rl = LineString(route)
safe = min(rl.distance(Point(v[0], v[1])) for v in arcs + spv + [hot])
# the plateau chain and the gap to Antarctica (overview grid)
chain_xy = [fwd(lo, la) for lo, la, *_ in D.SOUTH_CHAIN]
heard = fwd(73.5, -53.1)
lastxy = chain_xy[-1]
di = ndimage.distance_transform_edt(~iceO) * RO
r_, c_ = int((yo1 - lastxy[1]) / RO), int((lastxy[0] - xo0) / RO)
sub = kreO[r_ - 20:r_ + 20, c_ - 20:c_ + 20]
gap = float(di[r_ - 20:r_ + 20, c_ - 20:c_ + 20][sub].min()) if sub.any() else None
core = landF & (P3 < 240) & (part == 1)
l2, n2 = ndimage.label(core)
bigc = np.argmax(ndimage.sum(core, l2, range(1, n2 + 1))) + 1
yy, xx = np.nonzero(l2 == bigc)
desert = [round(float(X3[yy, xx].mean()), 1), round(float(Y3[yy, xx].mean()), 1)]
farm = landF & r_farm & (P3 > 550) & (P3 < 1300) & (eF < 700)
yy, xx = np.nonzero(farm)
farm_xy = [round(float(X3[yy, xx].mean()), 1), round(float(Y3[yy, xx].mean()), 1)]
# cradle: the biggest river that crosses dry plains and reaches the Inland Sea
best = None
for rv in HM["rivers"]:
    mx, my = rv["p"][-1]
    if math.hypot(mx - D.k((1250, 470))[0], my - D.k((1250, 470))[1]) < 330 and rv["a"][-1] > 8000:
        dry = sum(1 for (x, y) in rv["p"] if P3[rc(x, y)] < 750)
        sc = rv["a"][-1] * (1 + dry / 20)
        if best is None or sc > best[0]:
            best = (sc, rv)
mouth = best[1]["p"][-1]
_lk = M["lake"]; _ll, _ln = ndimage.label(_lk)
_ids = set()
import shapely as _shp
from shapely.ops import unary_union as _uu
for _polys, _o, _nm, _rp in D.LAKES:                  # the lake that overlaps the drawn outline most
    _g = _uu([Polygon(q).buffer(0) for q in _polys])
    _in = _shp.contains_xy(_g, X3, Y3) & (_ll > 0)
    if _in.any():
        _ids.add(int(np.bincount(_ll[_in]).argmax()))
_ids.discard(0)
great_lake = round(float(np.isin(_ll, list(_ids)).sum()) * CS * CS, -3) if _ids else 0
_A = np.load("stageA_main.npz"); inland_sea = float(((~landM) & (_A["d_is"] < 50) & (np.linspace(ym1, ym0, landM.shape[0])[:, None] > 300)).sum()) * RM * RM
stats = {
    "land": round(total, -3), "core": round(float(landF.sum()) * CS * CS, -3), "far_south": round(far_south, -3),
    "parts": {k: round(float((part == v).sum()) * CS * CS, -3) for k, v in (("main", 1), ("second", 2), ("chain", 3))},
    "inland_sea": round(inland_sea, -3), "desert": round(float((landF & (P3 < 200)).sum()) * CS * CS, -3),
    "breadbasket": round(float(farm.sum()) * CS * CS, -3), "peak": round(peak[2], -1), "hotspot": round(hot[2], -1),
    "arc_max": round(max(a[2] for a in arcs + spv), -1), "safe": round(safe, -1), "gap": round(gap, -1) if gap else None,
    "density": round(300e6 / total), "peak50": round(peak50, -1), "dens_bins": dens_bins, "gate_w": gate_w,
    "territory": round(R * R * math.radians(D.TERRITORY[1] - D.TERRITORY[0]) * (1 - math.sin(math.radians(66.5))), -4),
    "span_main_ns": round(float(Y3[landF].max() - Y3[landF].min()), -1),
    "deep": round(-float(HMm.min()), -2),
    "lat_span": [round(inv(float(X3[landF][np.argmax(Y3[landF])]), float(Y3[landF].max()))[1], 1), round(inv(*lastxy)[1], 1)],
    "lake": great_lake,
    "span_we": round(float(X3[landF].max() - X3[landF].min()), -1), "span_ns": round(float(Y3[landF].max()) - lastxy[1], -1),
    "dist": {k: round(gc_km(D.CENTER, v), -2) for k, v in {"Cape Town": (18.42, -33.92), "Perth": (115.86, -31.95), "Madagascar": (46.6, -25.6), "Kerguelen": (69.5, -49.3)}.items()},
}
print(json.dumps(stats, indent=1)); print(json.dumps(reg, indent=1)); print("peak", peak, "spv", spv)

# ---------------------------------------------------------------- graticules
def grat(lats, lons, lonr, latr):
    g = []
    for lat in lats:
        g.append({"t": f"{abs(lat)}°S", "k": "lat", "p": [[round(a, 1), round(b, 1)] for a, b in (fwd(lo, lat) for lo in np.arange(*lonr, 0.5))]})
    for lon in lons:
        g.append({"t": f"{lon}°E", "k": "lon", "p": [[round(a, 1), round(b, 1)] for a, b in (fwd(lon, la) for la in np.arange(*latr, 0.25))]})
    return g

# ---------------------------------------------------------------- globe: Kreney land from the overview grid
lm = np.pad(kreO, 1)
polys = []
for c in measure.find_contours(lm.astype(np.float32), 0.5):
    xy = [(xo0 + (cc - 1 + 0.5) * RO, yo1 - (rr - 1 + 0.5) * RO) for rr, cc in c]
    if len(xy) >= 4:
        pg = Polygon(xy).buffer(0)
        if pg.area >= 30:
            polys.append(pg)
geom = None
for pg in sorted(polys, key=lambda g: -g.area):
    geom = pg if geom is None else geom.symmetric_difference(pg)
out = []
for pc in (list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]):
    pc = orient(pc.simplify(2.0, preserve_topology=True), sign=-1.0)
    if not pc.is_empty and pc.area >= 30:
        out.append({"rings": [[[round(x, 1), round(y, 1)] for x, y in r.coords[:-1]] for r in [pc.exterior, *pc.interiors]]})
json.dump({"polys": out, "center": list(D.CENTER), "gates": gates, "route_main": [[round(x, 1), round(y, 1)] for x, y in route],
           "territory": list(D.TERRITORY)}, open("../atlas/kreney.json", "w"), separators=(",", ":"))

labels = {"peak": peak[:2], "hotspot": hot[:2], "arcs": [a[:2] for a in arcs], "spv": [a[:2] for a in spv],
          "desert": desert, "farm": farm_xy, "mouth": mouth, "chain": chain_xy, "heard": heard}
json.dump({"rivers": river_main, "rivers_over": river_over, "stats": stats, "labels": labels, "regions": reg,
           "route": route, "gates": gates,
           "grat_main": grat(range(-48, -21, 2), range(44, 92, 4), (36, 98), (-52, -18)),
           "grat_over": grat(range(-70, -19, 5), range(40, 110, 10), (30, 115), (-75, -18)),
           "trench_w": D.TRENCH_WEST, "trench_sw": D.TRENCH_SW, "axis": D.BELT_AXIS, "junction": D.JUNCTION,
           "rift": D.RIFT, "rift_tf": D.RIFT_TRANSFORMS, "rift_junction": D.RIFT_JUNCTION,
           "hot_chain": [list(h[:2]) for h in D.HOT_CHAIN], "rift_volc": [list(D.k(v[:2])) for v in D.RIFT_VOLCANOES if v[4] == "active"],
           "ext_main": D.EXT_MAIN, "ext_over": D.EXT_OVER,
           "territory": [[fwd(lo, la) for la in np.arange(-66.0, -80.1, -0.5)] for lo in D.TERRITORY]},
          open("overlay6.json", "w"), separators=(",", ":"))
print("globe polys", len(out), "rivers", [len(p) for p in river_main], "route pts", len(route))
