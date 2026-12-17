"""Kreney v5 stage B: climate, drainage, valleys and the shaded-relief image (reads stageA_<MODE>.npz)."""
import os, math, json, time, heapq
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from noise import Perlin, fbm
import importlib
D = importlib.import_module(os.environ.get('DESIGN', 'design6'))

MODE = os.environ.get("MODE", "main")
EXT = D.EXT_MAIN if MODE == "main" else D.EXT_OVER
RES = float(os.environ.get("RES", 1.5 if MODE == "main" else 4.5))
x0, x1, y0, y1 = EXT
A = np.load(f"stageA_{MODE}.npz")
H, rid, Xw, Yw, d_is = A["H"], A["rid"], A["Xw"], A["Yw"], A["d_is"]
NY, NX = H.shape
xs = (x0 + (np.arange(NX) + 0.5) * RES).astype(np.float32)
ys = (y1 - (np.arange(NY) + 0.5) * RES).astype(np.float32)
X, Y = np.meshgrid(xs, ys)
T0 = time.time()
def log(*a):
    print(f"[{time.time() - T0:5.1f}s]", *a, flush=True)
R_E = 6371.0
lon0, lat0 = map(math.radians, D.CENTER)
def fwd(lon, lat):
    lam, phi = math.radians(lon), math.radians(lat)
    cc = math.sin(lat0) * math.sin(phi) + math.cos(lat0) * math.cos(phi) * math.cos(lam - lon0)
    c = math.acos(max(-1, min(1, cc))); k = c / math.sin(c) if c else 1
    return (R_E * k * math.cos(phi) * math.sin(lam - lon0),
            R_E * k * (math.cos(lat0) * math.sin(phi) - math.sin(lat0) * math.cos(phi) * math.cos(lam - lon0)))

# ---------------------------------------------------------------- Antarctica (overview only): real coast, ice sheet
ice = np.zeros(H.shape, bool)
if MODE == "over":
    rings = json.load(open("antarctica_rings.json"))
    im = Image.new("L", (NX, NY), 0); dr = ImageDraw.Draw(im)
    for r in rings:
        pts = [fwd(lo, max(la, -89.5)) for lo, la in r if la < -55]
        if len(pts) > 2:
            dr.polygon([((x - x0) / RES, (y1 - y) / RES) for x, y in pts], fill=255)
    ice = np.array(im) > 127
    ice &= Y < -3400
    di = ndimage.distance_transform_edt(ice) * RES
    H = np.where(ice, 200 + 2600 * (1 - np.exp(-di / 380)) + 60 * fbm(Perlin(3), X, Y, 80, 3), np.where((Y < -3420) & (H > 0), -300.0, H))

land = H > 0
lab, n = ndimage.label(land)
sz = ndimage.sum(land, lab, range(1, n + 1))
keep = np.zeros(n + 1, bool); keep[1:] = sz * RES * RES >= 3
land = keep[lab]
lab, n = ndimage.label(~land)
sz = ndimage.sum(~land, lab, range(1, n + 1))
big = np.zeros(n + 1, bool); big[1:] = sz * RES * RES >= 250
land = land | ~big[lab]
H = np.where(land, np.maximum(H, 2), np.minimum(H, -2)).astype(np.float32)
kland = land & ~ice
log("land", int(kland.sum() * RES * RES), "km2")

# ---------------------------------------------------------------- climate on a ~3 km grid
F = max(1, int(round(3.0 / RES)))
CS = F * RES
ny, nx = NY // F, NX // F
blk = lambda a: a[:ny * F, :nx * F].reshape(ny, F, nx, F).mean((1, 3))
e3 = blk(np.where(land, H, 0)); l3 = blk(land.astype(np.float32)) > 0.5
X3, Y3 = blk(X), blk(Y)
ice3 = blk(ice.astype(np.float32)) > 0.5
inl3 = blk(((d_is < 40) & ~land & (Y > 300)).astype(np.float32)) > 0.5
es = ndimage.gaussian_filter(np.where(l3, e3, 60), 2.5 * 3 / CS)
lat3 = D.CENTER[1] + Y3 / 111.2
alat = -lat3
M_w = 0.55 + 0.45 * np.clip((alat - 28) / 12, 0, 1)   # westerly air: cool and stable over a cold current in the north, wet in the storm belt
M_e = np.full_like(Y3, 1.0)                            # trades off a warm Indian Ocean
M_n = np.full_like(Y3, 1.05)                           # summer monsoon air from the tropics
step = CS / 3.0

def march(angle, Mf, a=0.0025, b=0.0028):
    rot = lambda q, o: ndimage.rotate(q, angle, reshape=True, order=o, mode="constant", cval=0)
    E = rot(es, 1); Lm = rot(l3.astype(np.float32), 0) > 0.5; Im = rot(inl3.astype(np.float32), 0) > 0.5
    M = rot(Mf, 1); M[M <= 0] = 0.8
    out = np.zeros_like(E); m = M[:, 0].copy()
    for i in range(E.shape[1]):
        upv = np.clip((E[:, i] - E[:, i - 1]) / CS, 0, None) if i else 0
        rain = np.where(Lm[:, i], m * (a + b * np.clip(upv - 5.0, 0, None) * np.clip(E[:, i] / 1400, 0.3, 1)) * step, 0)
        rain = np.minimum(rain, m * 0.6)
        m = m - rain
        m = m + (M[:, i] - m) * np.where(Lm[:, i], 0.0, np.where(Im[:, i], 0.05, 0.08)) * step
        out[:, i] = rain / step + np.where(Lm[:, i], 0.0009 * m, 0)
    back = ndimage.rotate(out, -angle, reshape=True, order=1)
    oy, ox = (back.shape[0] - ny) // 2, (back.shape[1] - nx) // 2
    return back[oy:oy + ny, ox:ox + nx]

ww = 0.14 + 0.86 * np.clip((alat - 30) / 9, 0, 1)      # westerlies: all year south of 39 S, winter storms only further north
we = 0.25 + 0.75 * np.clip((36 - alat) / 9, 0, 1)      # south-east trades, strongest near the tropic
wn = 0.12 + 0.88 * np.clip((36 - alat) / 8, 0, 1)      # summer monsoon from the north
nf = np.clip((36 - alat) / 6, 0, 1)
Pw = (march(-25, M_w) + march(0, M_w) + march(22, M_w)) / 3 * (1 - 0.4 * nf) + march(42, M_w) * 0.4 * nf
Pe = (march(158, M_e) + march(180, M_e) + march(202, M_e)) / 3
Pn = (march(90, M_n) + march(118, M_n) + march(140, M_n)) / 3
Pmm = ndimage.gaussian_filter(ww * Pw + we * Pe + wn * Pn, 4.0 * 3 / CS) * 240000
Pmm = np.where(l3, Pmm, 0).astype(np.float32)
T03 = 23.5 - 0.6 * (alat - 23)
log("climate")

# ---------------------------------------------------------------- drainage: priority flood + precipitation-weighted flow
Pn = Perlin(91)
Hh = np.where(l3 & ~ice3, e3 + 22 * fbm(Pn, X3, Y3, 18, 3) + 10 * fbm(Pn, X3, Y3, 7, 2, offset=4.4), -1.0)
filled = Hh.copy(); recv = -np.ones(ny * nx, np.int64); done = ~(l3 & ~ice3)
heap = []
for yy, xx in zip(*np.nonzero(done & ndimage.binary_dilation(l3 & ~ice3))):
    heap.append((float(Hh[yy, xx]), int(yy), int(xx)))
heapq.heapify(heap)
order = []
nbr = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
while heap:
    h, yy, xx = heapq.heappop(heap)
    for dy, dx in nbr:
        a, b = yy + dy, xx + dx
        if 0 <= a < ny and 0 <= b < nx and not done[a, b]:
            done[a, b] = True
            v = max(Hh[a, b], h + 0.01)
            filled[a, b] = v; recv[a * nx + b] = yy * nx + xx; order.append(a * nx + b)
            heapq.heappush(heap, (v, a, b))
acc = (np.clip(Pmm, 0, None) * CS * CS / 1000).ravel().astype(np.float64)
for c in reversed(order):
    r = recv[c]
    if r >= 0:
        acc[r] += acc[c]
acc = acc.reshape(ny, nx)
lake = l3 & ~ice3 & (filled - Hh > 12)
lab, n = ndimage.label(lake); idx_ = range(1, n + 1)
sz = ndimage.sum(lake, lab, idx_); wet = ndimage.mean(Pmm, lab, idx_)
kp = np.zeros(n + 1, bool); kp[1:] = (sz * CS * CS >= 45) & ((wet > 320) | (sz * CS * CS >= 400)); lake = kp[lab]
bas3 = blk(np.zeros_like(X)) > 1
try:
    from PIL import ImageDraw as _ID
    _im = Image.new('L', (nx, ny), 0); _ID.Draw(_im).polygon([((x - x0) / CS, (y1 - y) / CS) for x, y in D.BASIN], fill=255)
    bas3 = ndimage.binary_dilation(np.array(_im) > 127, iterations=int(60 / CS))
except Exception:
    pass
lake &= (Pmm > 300) | bas3                  # salt pans only in the closed basin
lab, n = ndimage.label(lake); idx_ = range(1, n + 1)
sz = ndimage.sum(lake, lab, idx_); hi = ndimage.maximum(e3, lab, idx_)
_cx = np.array(ndimage.mean(X3, lab, idx_)); _cy = np.array(ndimage.mean(Y3, lab, idx_))
_glac = (np.array(hi) > 900) & (sz * CS * CS >= 300) & (_cx < -900) & (_cy < 250)     # glacial lakes: only the cool south end of the range
_big = np.where((_cx < -500) & (_cy > 300), 3700, 2500)                                # v7.6: fewer lakes in the north-west lobe
kp = np.zeros(n + 1, bool); kp[1:] = (sz * CS * CS >= _big) | _glac; lake = kp[lab]
_pl = bas3 & l3 & ~ice3 & (filled - Hh > 12) & (Pmm < 300)          # the salt lake at the basin floor, and only the larger playas
_lp, _np_ = ndimage.label(_pl)
if _np_:
    _ps = ndimage.sum(_pl, _lp, range(1, _np_ + 1)); _kp = np.zeros(_np_ + 1, bool); _kp[1:] = _ps * CS * CS >= 60
    lake |= _kp[_lp]
log("drainage, max acc", int(acc.max()))

# ---------------------------------------------------------------- valleys: rivers cut into the land (gives natural drainage relief)
inc = np.where(l3 & ~ice3, 15 * np.log1p(acc / 3.0), 0) * np.clip(1 - (filled - Hh) / 6, 0, 1) * np.clip(Pmm / 550, 0.12, 1)
_cz = np.zeros_like(X3)
for (zx, zy, zr) in getattr(D, "CANYONS", []):                 # canyon country: rivers cut far deeper
    _cz = np.maximum(_cz, np.exp(-((X3 - zx) ** 2 + (Y3 - zy) ** 2) / (2 * (zr / 1.4) ** 2)))
inc = inc * (1 + 3.0 * _cz) + np.where(l3 & ~ice3, 9 * np.log1p(acc / 3.0), 0) * np.clip(1 - (filled - Hh) / 6, 0, 1)   # every river cuts a valley
inc = ndimage.gaussian_filter(inc, 0.8)
def up(a, order=1):
    z = ndimage.zoom(a.astype(np.float32), F, order=order) if F > 1 else a.astype(np.float32)
    out = np.empty(H.shape, np.float32); out[:] = z[-1:, -1:].mean()
    out[:min(NY, z.shape[0]), :min(NX, z.shape[1])] = z[:NY, :NX]
    return out
cd_l = ndimage.distance_transform_edt(land) * RES
drown = np.clip(1 - cd_l / 30, 0, 1)                      # near the coast, big valleys were drowned when the sea rose
for (dx_, dy_, db_, dR_) in getattr(D, "STRAIT_DELTAS", []):            # but not where a delta has built out
    drown *= np.clip((np.hypot(X - dx_, Y - dy_) - dR_ - 4) / 18, 0, 1)
bigv = up(ndimage.gaussian_filter(np.clip((np.log1p(acc) - np.log1p(40000)) / 1.2, 0, 1), 1.0))
Hn = H - up(inc) * (1 + 1.6 * drown * bigv)
# fjords: in the glaciated south-west the biggest valleys were scoured into U-shaped troughs and drowned
fz = np.zeros(H.shape, np.float32)
for (fx0, fx1, fy0, fy1, spc, Lmax) in D.FJORDS:
    fz = np.maximum(fz, ((X > fx0) & (X < fx1) & (Y > fy0) & (Y < fy1)).astype(np.float32))
fz = ndimage.gaussian_filter(fz, 20 / RES)
if fz.max() > 0.01:
    glac = np.clip((np.log1p(acc) - np.log1p(450)) / 2.0, 0, 1) ** 0.6 * l3
    glac = ndimage.grey_dilation(glac, size=(2, 2))
    trough = ndimage.gaussian_filter(glac, 0.75) * 1000 * (0.75 + 0.5 * fbm(Perlin(61), X3, Y3, 60, 2))
    mtn = ndimage.gaussian_filter(np.clip((ndimage.maximum_filter(np.where(land, H, 0)[::4, ::4], size=int(70 / RES / 4)) - 500) / 700, 0, 1), 3)
    mtn = ndimage.zoom(mtn, 4, order=1)[:NY, :NX]
    Hn = Hn - up(trough) * fz * mtn * np.clip(1 - cd_l / 150, 0, 1) ** 0.7
H = np.where(land & ~ice, np.where((drown * bigv > 0.05) | (fz > 0.05), Hn, np.maximum(Hn, 1.5)), H)
land = (H > 0) | ice

# major rivers as polylines (km)
RIVER_MIN = 3500.0
riv = l3 & (acc > RIVER_MIN)
upc = np.zeros(ny * nx, np.int32)
for c in np.flatnonzero(riv.ravel()):
    if recv[c] >= 0:
        upc[recv[c]] += 1
xy = lambda c: [round(float(X3.flat[c]), 1), round(float(Y3.flat[c]), 1)]
rivers, seen = [], set()
for s in [c for c in np.flatnonzero(riv.ravel()) if upc[c] == 0]:
    c = s; line = [xy(c)]; w = [float(acc.flat[c])]
    while recv[c] >= 0:
        r = recv[c]; line.append(xy(r)); w.append(float(acc.flat[r]))
        if not l3.flat[r] or r in seen:
            break
        seen.add(r); c = r
    if len(line) > 3:
        rivers.append({"p": line, "a": w})
log("rivers", len(rivers))

# ---------------------------------------------------------------- colour
Pf = up(Pmm); T0f = up(T03); lakef = up(lake.astype(np.float32)) > 0.5; accf = up(np.log1p(acc))
Tf = T0f - 6.5 * np.clip(H, 0, None) / 1000
stops = [(0, (226, 200, 156)), (170, (222, 196, 150)), (260, (212, 196, 148)), (340, (200, 192, 136)),
         (430, (188, 186, 122)), (560, (172, 176, 108)), (720, (148, 162, 96)), (950, (118, 146, 84)), (1400, (88, 128, 74)), (2200, (66, 110, 68)), (3500, (54, 96, 64))]
pv = np.clip(Pf, 0, 3500)
col = np.zeros(H.shape + (3,), np.float32)
for ch in range(3):
    col[..., ch] = np.interp(pv, [s[0] for s in stops], [s[1][ch] for s in stops])
dn = fbm(Perlin(55), Xw, Yw, 25, 3)
col *= (1 + 0.045 * fbm(Perlin(56), Xw, Yw, 14, 3))[..., None]
dry = np.clip((300 - pv) / 200, 0, 1)
col += (dry * dn * 18)[..., None] * np.array([1.0, 0.6, 0.3])
flood = np.clip((accf - np.log1p(9000)) / 1.0, 0, 1) * np.clip((520 - pv) / 180, 0, 1)
flood = ndimage.gaussian_filter(ndimage.maximum_filter(flood, max(3, int(4 / RES))), 2 / RES)
col = col * (1 - flood[..., None] * 0.7) + np.array([118, 160, 84]) * flood[..., None] * 0.7
hi_t = np.clip((H - 900) / 1600, 0, 1) * 0.35
col = col * (1 - hi_t[..., None]) + np.array([150, 136, 108]) * hi_t[..., None]
trop = np.clip((T0f - 19.5) / 2.0, 0, 1) * np.clip((pv - 1000) / 500, 0, 1)        # tropical forest
col = col * (1 - 0.6 * trop[..., None]) + np.array([46, 104, 56]) * 0.6 * trop[..., None]
cold = np.clip((4.0 - Tf) / 5.0, 0, 1)                       # tundra and bare rock
col = col * (1 - cold[..., None]) + np.array([150, 142, 128]) * cold[..., None]
snow = np.clip((-4.5 - Tf) / 1.4, 0, 1) * np.clip(-0.2 + 1.4 * rid, 0, 1)
for v in D.SPINE_VOLCANOES + D.ARC_VOLCANOES + [D.HOTSPOT]:
    vd = np.hypot(X - v[0], Y - v[1])
    if vd.min() > v[3] * 2:
        continue
    snow = np.maximum(snow, np.clip((-9.5 - Tf) / 1.2, 0, 1) * (vd < v[3]))
    lava = np.clip(1 - vd / (v[3] * 0.7), 0, 1) * 0.4 * (0.6 + 0.4 * np.sin(np.arctan2(Y - v[1], X - v[0]) * 9) ** 2)
    col = col * (1 - lava[..., None]) + np.array([72, 64, 60]) * lava[..., None]
glacier = np.clip((-1.5 - Tf) / 2.0, 0, 1) * np.clip(H / 400, 0, 1) * (Y < -1700)   # ice caps on the far-south islands
snow = np.clip(np.maximum(snow, glacier), 0, 1)
if RES > 1.5:
    snow = ndimage.gaussian_filter(snow, 0.8) * 0.85
col = col * (1 - snow[..., None]) + np.array([244, 247, 250]) * snow[..., None]
lake_col = np.where((pv < 300)[..., None], np.array([232, 222, 196]), np.array([86, 150, 184]))
col = np.where((lakef & land & ~ice)[..., None], lake_col, col)
col = np.where(ice[..., None], np.array([236, 242, 248]) - 18 * fbm(Perlin(8), X, Y, 60, 3)[..., None], col)

Hp = np.clip(np.where(land, H, 0), 0, None)
ez = (1800 * np.log1p(Hp / 1800)) * (7.0 if MODE == "main" else 4.5) / 1000
gy, gx = np.gradient(ez, RES)
az, alt = math.radians(315), math.radians(42)
lx, ly, lz = math.cos(alt) * math.sin(az), math.cos(alt) * math.cos(az), math.sin(alt)
shade = np.clip((-gx * lx + gy * ly + lz) / np.sqrt(gx * gx + gy * gy + 1), 0, 1) / lz
col = col * np.clip(0.36 + 0.64 * shade, 0.3, 1.35)[..., None]

dpt = np.clip(-H, 0, None)
dstops = [0, 60, 200, 700, 1800, 3200, 4600, 7000]
dcols = [(98, 164, 184), (82, 150, 174), (66, 134, 162), (46, 106, 140), (31, 80, 116), (21, 60, 94), (15, 46, 76), (8, 28, 52)]
sea_c = np.stack([np.interp(dpt, dstops, [c[ch] for c in dcols]) for ch in range(3)], -1).astype(np.float32)
bz = -ndimage.gaussian_filter(dpt, 2.0) * (0.9 if MODE == "main" else 0.6) / 1000
bgy, bgx = np.gradient(bz, RES)
bsh = np.clip((-bgx * lx + bgy * ly + lz) / np.sqrt(bgx * bgx + bgy * bgy + 1), 0, 1) / lz
sea_c = sea_c * np.clip(0.8 + 0.2 * bsh, 0.7, 1.15)[..., None]
inl = ndimage.gaussian_filter(((d_is < 50) & ~land & (Y > 300)).astype(np.float32), 3 / RES)
sea_c = sea_c * (1 - inl[..., None]) + np.array([70, 140, 166])[None, None] * inl[..., None]
cdist = ndimage.distance_transform_edt(~land) * RES
sea_c = sea_c + np.clip(1 - cdist / 2.5, 0, 1)[..., None] * 30
img = np.where(land[..., None], col, sea_c)
edge = land & ndimage.binary_dilation(~land)
img[edge] *= 0.62
img = np.clip(img, 0, 255).astype(np.uint8)
Image.fromarray(img).save(f"relief_{MODE}.webp", quality=84, method=5)
Image.fromarray(img).resize((NX // 2, NY // 2), Image.LANCZOS).save(f"relief_{MODE}_small.png")
np.savez_compressed(f"terrain_{MODE}.npz", H=H, land=land, ice=ice, P3=Pmm, acc=acc, X3=X3, Y3=Y3, T03=T03, recv=recv.astype(np.int32), lake=lake)
json.dump({"rivers": rivers}, open(f"hydro_{MODE}.json", "w"))
log("image", img.shape)
