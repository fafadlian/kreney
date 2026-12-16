"""Kreney v5 generator, terrain first: the coastline is simply where the relief meets the sea.
MODE=main (1 km cells, the populated core) or MODE=over (3 km cells, down to Antarctica)."""
import os, math, json, time, heapq
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree
from noise import Perlin, fbm, ridged
import importlib
D = importlib.import_module(os.environ.get('DESIGN', 'design6'))

MODE = os.environ.get("MODE", "main")
EXT = D.EXT_MAIN if MODE == "main" else D.EXT_OVER
RES = float(os.environ.get("RES", 1.5 if MODE == "main" else 4.5))
x0, x1, y0, y1 = EXT
NX, NY = int((x1 - x0) / RES), int((y1 - y0) / RES)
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
    c = math.acos(max(-1, min(1, cc)))
    k = c / math.sin(c) if c else 1
    return (R_E * k * math.cos(phi) * math.sin(lam - lon0),
            R_E * k * (math.cos(lat0) * math.sin(phi) - math.sin(lat0) * math.cos(phi) * math.cos(lam - lon0)))

def catmull(pts, closed=True, step=4.0):
    P = np.array(pts, float); n = len(P); out = []
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0 = P[i - 1] if (closed or i > 0) else P[0]
        p1, p2 = P[i], P[(i + 1) % n]
        p3 = P[(i + 2) % n] if (closed or i + 2 < n) else P[-1]
        m = max(2, int(np.linalg.norm(p2 - p1) / step))
        for t in np.linspace(0, 1, m, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    if not closed:
        out.append(P[-1])
    return np.array(out)

def to_px(pts):
    return [((x - x0) / RES, (y1 - y) / RES) for x, y in pts]

def raster(polys, smooth=True):
    im = Image.new("L", (NX, NY), 0); d = ImageDraw.Draw(im)
    for p in polys:
        q = catmull(p) if smooth else np.array(p)
        d.polygon(to_px(q), fill=255)
    return np.array(im) > 127

def octaves_for(wl):
    return max(1, int(math.log2(wl / (2.2 * RES))) + 1)

def ridge_env(chain, smooth=True):
    pts = chain
    if smooth and len(chain) > 2:
        arr = np.array(chain, float)
        xy = catmull([tuple(p[:2]) for p in chain], closed=False, step=8)
        # interpolate heights and widths along the smoothed line
        seg = np.r_[0, np.cumsum(np.hypot(*np.diff(arr[:, :2], axis=0).T))]
        sxy = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))] * seg[-1] / max(1e-6, np.hypot(*np.diff(xy, axis=0).T).sum())
        h = np.interp(sxy, seg, arr[:, 2]); w = np.interp(sxy, seg, arr[:, 3])
        pts = [(a, b, c, d) for (a, b), c, d in zip(xy, h, w)]
    env = np.zeros_like(X)
    for (ax, ay, ah, aw), (bx, by, bh, bw) in zip(pts, pts[1:]):
        m = 2.2 * max(aw, bw)
        c0 = max(0, int((min(ax, bx) - m - x0) / RES)); c1 = min(NX, int((max(ax, bx) + m - x0) / RES) + 1)
        r0 = max(0, int((y1 - max(ay, by) - m) / RES)); r1 = min(NY, int((y1 - min(ay, by) + m) / RES) + 1)
        if c0 >= c1 or r0 >= r1:
            continue
        Xs, Ys = X[r0:r1, c0:c1], Y[r0:r1, c0:c1]
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy + 1e-9
        t = np.clip(((Xs - ax) * dx + (Ys - ay) * dy) / L2, 0, 1)
        d = np.hypot(Xs - (ax + t * dx), Ys - (ay + t * dy))
        hh = ah + t * (bh - ah); ww = aw + t * (bw - aw)
        sub = env[r0:r1, c0:c1]
        np.maximum(sub, hh * np.exp(-(d / ww) ** 2 * 1.3), out=sub)
    return env

_cw = None
def cone(x, y, h, r, crater=True):
    """Returns a full-size array but only computes inside a window around the cone."""
    global _cw
    if _cw is None:
        _q = Perlin(77)
        _cw = (X + 0.32 * 30 * fbm(_q, X, Y, 30, 3), Y + 0.32 * 30 * fbm(_q, X, Y, 30, 3, offset=5.5))
    out = np.zeros_like(X)
    m = 2.2 * r + 12
    c0 = max(0, int((x - m - x0) / RES)); c1 = min(NX, int((x + m - x0) / RES) + 1)
    r0 = max(0, int((y1 - y - m) / RES)); r1 = min(NY, int((y1 - y + m) / RES) + 1)
    if c0 >= c1 or r0 >= r1:
        return out
    Xc, Yc = _cw[0][r0:r1, c0:c1], _cw[1][r0:r1, c0:c1]
    d = np.hypot(Xc - x, Yc - y)
    ang = np.arctan2(Yc - y, Xc - x)
    gul = 1 - 0.14 * np.clip(d / r, 0, 1) * (0.5 + 0.5 * np.sin(ang * 19 + 3 * np.sin(ang * 5)))
    c = h * np.clip(1 - d / r, 0, 1) * gul + h * 0.16 * np.exp(-(d / (r * 1.7)) ** 2)
    if crater:
        c -= 150 * np.exp(-(d / 1.8) ** 2)
    out[r0:r1, c0:c1] = c
    return out

# ---------------------------------------------------------------- 1. crust from the organic outlines
P = [Perlin(500 + k) for k in range(18)]
main = raster([D.MAIN]) & ~raster([D.INLAND_SEA])
# sinuous strait: a tube of varying width along a spline
cl = np.array(D.STRAIT, float)
sp = catmull([tuple(p[:2]) for p in D.STRAIT], closed=False, step=3)
seg = np.r_[0, np.cumsum(np.hypot(*np.diff(cl[:, :2], axis=0).T))]
ssp = np.r_[0, np.cumsum(np.hypot(*np.diff(sp, axis=0).T))]; ssp *= seg[-1] / ssp[-1]
wid = np.interp(ssp, seg, cl[:, 2])
im = Image.new("L", (NX, NY), 0); dr = ImageDraw.Draw(im)
for (px_, py_), w in zip(sp, wid):
    cx, cy = (px_ - x0) / RES, (y1 - py_) / RES; r = w / 2 / RES
    dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
strait = np.array(im) > 127
isl = np.zeros_like(main)
for (ix, iy, ir) in D.STRAIT_ISLES:
    isl |= np.hypot(X - ix, Y - iy) < ir
main = (main & ~strait) | isl | raster(D.SEA_ISLES)
second = raster([D.SECOND])
lake_m = raster([D.LAKE])
SCL = getattr(D, 'SC', 1.0)
basin_m = raster([D.BASIN])

def ell_poly(cx, cy, L, W, brg, seed):
    r = np.random.default_rng(seed); t = math.radians(brg)
    ux, uy = math.sin(t), math.cos(t); vx, vy = -uy, ux
    bump = r.uniform(-1, 1, 6); pts = []
    for i in range(36):
        a = 2 * math.pi * i / 36; ca, sa = math.cos(a), math.sin(a)
        al = L / 2 * np.sign(ca) * abs(ca) ** 0.8
        ac = W / 2 * np.sign(sa) * abs(sa) ** 0.7 * (0.55 + 0.45 * (1 - abs(ca)) ** 0.5)
        ac *= 1 + 0.42 * sum(bump[k] * math.sin((k + 2) * a + k) for k in range(5)) / 1.8
        pts.append((cx + al * ux + ac * vx, cy + al * uy + ac * vy))
    return pts
coast_isles = raster([ell_poly(*c[:5], seed=40 + i) for i, c in enumerate(D.ISLANDS + D.ARC_ISLANDS)], smooth=False)
base = main | second | coast_isles
sd = (ndimage.distance_transform_edt(base) - ndimage.distance_transform_edt(~base)).astype(np.float32) * RES
protect = np.ones_like(X)
for (sx_, sy_, _w) in D.STRAIT:
    protect *= 1 - 0.6 * np.exp(-((X - sx_) ** 2 + (Y - sy_) ** 2) / (2 * 90 ** 2))      # the strait keeps its course
wx = (75 * fbm(P[0], X, Y, 520, 3) + 26 * fbm(P[0], X, Y, 140, 3, offset=7.7)) * protect
wy = (75 * fbm(P[1], X, Y, 520, 3, offset=3.3) + 26 * fbm(P[1], X, Y, 140, 3, offset=1.9)) * protect
Xw, Yw = X + wx, Y + wy
sdw = ndimage.map_coordinates(sd, [(y1 - Yw) / RES - 0.5, (Xw - x0) / RES - 0.5], order=1, mode="nearest").astype(np.float32)
crust = 390 * np.tanh(sdw / 115)
deep = -(380 + 2700 * (1 - np.exp(-np.clip(-sdw - 120, 0, None) / 260)))
log("crust")

# ---------------------------------------------------------------- 2. tectonic features
rid = ridged(P[2], Xw, Yw, 95, octaves_for(95 / 2 ** 5) if RES > 1.5 else 6, gain=0.55)
spine = np.maximum.reduce([ridge_env(c) for c in D.SPINES]) * (0.12 + 1.05 * rid ** 1.4)
hills = np.maximum.reduce([ridge_env(D.EAST_HILLS), ridge_env(D.SOUTH_RANGE), ridge_env(D.SOUTH_RANGE_B), ridge_env(D.NE_RANGE)] + [ridge_env(c) for c in D.NORTH_HILLS + D.INTERIOR_HILLS + D.SOUTH_SPURS])
hills = hills * (0.35 + 0.8 * ridged(P[3], Xw, Yw, 70, 5))

# fold belt in (s, n) coordinates along its curved axis
ax = catmull(D.BELT_AXIS, closed=False, step=2.0)
tang = np.gradient(ax, axis=0); tang /= np.linalg.norm(tang, axis=1, keepdims=True)
nrm = np.stack([-tang[:, 1], tang[:, 0]], 1)            # left normal = north side for a west->east axis
sa = np.r_[0, np.cumsum(np.hypot(*np.diff(ax, axis=0).T))]
tree = cKDTree(ax)
dist, idx = tree.query(np.stack([X.ravel(), Y.ravel()], 1), workers=-1)
idx = idx.reshape(X.shape)
S_ = sa[idx].astype(np.float32)
N_ = ((X - ax[idx, 0]) * nrm[idx, 0] + (Y - ax[idx, 1]) * nrm[idx, 1]).astype(np.float32)
Ltot = sa[-1]
belt = np.zeros_like(X)
win_s = np.clip(S_ / 160, 0, 1) * np.clip((Ltot - S_) / 160, 0, 1)
for k, (n0, w, h, dA, dW, mW, ph) in enumerate(D.BELT_RIDGES):
    c = n0 + dA * np.sin(2 * np.pi * S_ / dW + ph) + 14 * fbm(P[4], S_ * 1.0, np.full_like(S_, k * 37.0), 160, 3)
    amp = np.clip(-0.05 + 1.0 * (0.5 + 0.5 * np.sin(2 * np.pi * S_ / mW + ph * 1.7)) + 0.55 * fbm(P[5], S_, np.full_like(S_, k * 11.0), 140, 4), 0, 1.25)
    side = np.where(N_ > c, w * 0.8, w * 1.25)              # steeper on the north (thrust) side
    belt = np.maximum(belt, h * amp * np.exp(-((N_ - c) / side) ** 2))
belt *= win_s * (0.45 + 0.75 * ridged(P[6], Xw, Yw, 40, 5))
belt_floor = 0.0

# volcanic arc: raised floor + cones
arc_floor = ridge_env([(x, y, 160, 48) for x, y in D.ARC_LINE]) * (0.75 + 0.6 * fbm(P[7], Xw, Yw, 160, 3, offset=9.1))
isl_relief = np.zeros_like(X)
for (cx, cy, L, W, b, h) in D.ISLANDS:
    t = math.radians(b); ux, uy = math.sin(t), math.cos(t)
    u = (X - cx) * ux + (Y - cy) * uy; v = -(X - cx) * uy + (Y - cy) * ux
    isl_relief = np.maximum(isl_relief, h * np.exp(-((u / (0.42 * L)) ** 2 + (v / (0.38 * W)) ** 2) ** 1.2))
isl_relief *= (0.3 + 0.9 * ridged(P[6], Xw, Yw, 45, 5))
volc = np.zeros_like(X)
for v in D.SPINE_VOLCANOES + D.ARC_VOLCANOES + [D.HOTSPOT]:
    volc = np.maximum(volc, cone(*v))
for v in D.OLD_CONES:
    volc = np.maximum(volc, cone(*v, crater=False) * 0.8)
_r = np.random.default_rng(9)
for (vx, vy, vh, vr) in D.ARC_VOLCANOES:
    for _ in range(_r.integers(1, 4)):
        a = _r.uniform(0, 2 * math.pi); dd = _r.uniform(0.6, 1.4) * vr
        volc = np.maximum(volc, cone(vx + dd * math.cos(a), vy + dd * math.sin(a), vh * _r.uniform(0.35, 0.65), vr * _r.uniform(0.5, 0.8), crater=False))

# chain toward Antarctica on the Kerguelen Plateau
chain_xy = [fwd(lo, la) for lo, la, *_ in D.SOUTH_CHAIN]
plateau = ridge_env([(x, y, 300, 110) for x, y in chain_xy])
chain = np.zeros_like(X)
for (lo, la, L, W, b, h, isv), (cx, cy) in zip(D.SOUTH_CHAIN, chain_xy):
    if isv:
        chain = np.maximum(chain, cone(cx, cy, h, W * 0.75) + 420 * np.exp(-((X - cx) ** 2 + (Y - cy) ** 2) / (W * 0.6) ** 2))
    else:
        t = math.radians(b); ux, uy = math.sin(t), math.cos(t)
        u = (X - cx) * ux + (Y - cy) * uy; v = -(X - cx) * uy + (Y - cy) * ux
        e = (u / (L * 0.55)) ** 2 + (v / (W * 0.55)) ** 2
        chain = np.maximum(chain, (420 + h * 0.75) * np.exp(-e ** 1.6))
chain *= (0.55 + 0.6 * ridged(P[7], Xw, Yw, 30, 5))

# drainage tilt toward the Inland Sea
d_is = ndimage.distance_transform_edt(~raster([D.INLAND_SEA])).astype(np.float32) * RES
d_lk = ndimage.distance_transform_edt(~lake_m).astype(np.float32) * RES
tilt = np.where(ndimage.binary_dilation(main, iterations=int(40 / RES)), 380 * np.clip((np.minimum(d_is, d_lk * 1.3) - 10) / 900, 0, 1) ** 0.9, 0)
log("features")

# ---------------------------------------------------------------- 3. combine; coast = where it crosses sea level
relief = np.maximum.reduce([spine, hills, volc, belt, chain, isl_relief])
# continental grain: low ridges, cuestas and old plateaus inland, so the plains are not a flat wash
inland = np.clip((sdw - 30) / 220, 0, 1)
grain = (170 * ridged(P[12], Xw, Yw, 160, 4) - 40) * inland
pl = fbm(P[13], Xw, Yw, 650, 3)
steps = (240 / (1 + np.exp(-(pl - 0.10) / 0.018)) + 160 / (1 + np.exp(-(pl - 0.32) / 0.02))) * inland
relief = relief + grain + steps
macro = 95 * fbm(P[8], Xw, Yw, 320, 3)
detail = fbm(P[9], Xw, Yw, 60, octaves_for(60 / 2 ** 6) if RES > 1.5 else 7, gain=0.55)
# sea floor: broad shelves on the quiet margins, narrow ones beside the trenches, deep ocean beyond, trenches deepest
im_t = Image.new("L", (NX, NY), 0); dr_t = ImageDraw.Draw(im_t)
for tl in (D.TRENCH_WEST, D.TRENCH_SW):
    sp_t = catmull([tuple(p) for p in tl], closed=False, step=5)
    dr_t.line([((x - x0) / RES, (y1 - y) / RES) for x, y in sp_t], fill=255, width=2)
d_tr = ndimage.distance_transform_edt(np.array(im_t) < 128).astype(np.float32) * RES
off = np.clip(-sdw, 0, None)
SWf = (185 - 145 * np.exp(-(d_tr / 260) ** 2)) * np.clip(0.95 + 1.1 * fbm(P[17], X, Y, 520, 3), 0.35, 1.7)
zsea = -12 - 150 * (1 - np.exp(-off / 45)) - 3750 * (1 - np.exp(-np.clip(off - SWf, 0, None) / 75))
zsea -= 3000 * np.exp(-(d_tr / 50) ** 2) * np.clip((off - 25) / 40, 0, 1)
zsea += 260 * fbm(P[17], Xw, Yw, 200, 4, offset=4.4) * np.clip((off - SWf) / 200, 0, 1)
if MODE == "over" or True:
    plat_env = ridge_env([(x, y, 1.0, 170) for x, y in chain_xy]) if len(chain_xy) else 0
    zsea = np.maximum(zsea, -6000 + 5730 * np.clip(plat_env, 0, 1) ** 0.35)     # the plateau under the southern chain
arc_env = ridge_env([(x, y, 1.0, 80) for x, y in D.ARC_LINE])
zsea = np.maximum(zsea, -6000 + 5800 * np.clip(arc_env, 0, 1) ** 0.35)          # the volcanic arc's own ridge
coastn = (110 * fbm(P[16], Xw, Yw, 130, 3) + 40 * fbm(P[16], Xw * 1.3, Yw * 1.3, 36, 3, offset=2.2)) * np.exp(-(sdw / 110) ** 2) * protect ** 2
H = np.where(sdw > 0, crust + tilt * np.clip(sdw / 60, 0, 1), zsea) + belt_floor + arc_floor \
    + relief + macro + detail * (70 + 0.25 * np.clip(relief, 0, 2000)) + coastn \
    + 40 * fbm(P[4], Xw * 1.3, Yw * 1.3, 44, octaves_for(44 / 2 ** 2) if RES > 1.5 else 3, gain=0.5) * np.exp(-(sdw / 70) ** 2)
H = H.astype(np.float32)
# closed desert basin: a raised floor ringed by ranges, sinking to a salt lake
bs = ndimage.gaussian_filter(basin_m.astype(np.float32), 40 / RES)
lowd = np.exp(-((X - D.BASIN_LOW[0]) ** 2 + (Y - D.BASIN_LOW[1]) ** 2) / (2 * 110 ** 2))
H = H + (700 * bs - 520 * lowd * bs) * (H > 0)
# the great lake: a broad basin carved into the land; it fills to its rim
sdl = (ndimage.distance_transform_edt(lake_m) - ndimage.distance_transform_edt(~lake_m)).astype(np.float32) * RES
sdl = ndimage.map_coordinates(sdl, [(y1 - Yw) / RES - 0.5, (Xw - x0) / RES - 0.5], order=1, mode="nearest")
sdl = sdl + 16 * fbm(P[15], Xw, Yw, 60, 4) + 7 * fbm(P[15], Xw, Yw, 18, 3, offset=3.1)
isle = np.hypot(X - D.LAKE_ISLE[0], Y - D.LAKE_ISLE[1]) - D.LAKE_ISLE[2] * SCL - 8 * fbm(P[15], Xw, Yw, 12, 3, offset=8.8)
ring = (sdl < -15) & (sdl > -45) & (H > 0)
Lv = float(np.percentile(H[ring], 25)) if ring.any() else 150.0     # the lake sits at the level of its plain
lk_level = Lv
near = np.clip(-sdl / 40, 0, 1) ** 0.8
H = np.where(sdl > 0, np.minimum(H, np.maximum(Lv - 6 - 3.5 * sdl, max(Lv - 190, 20.0))),
             np.where((sdl > -40) & (H > 0), Lv + 4 + (np.maximum(H, Lv + 4) - Lv - 4) * near, H))
H = np.where(isle < 0, np.maximum(H, 60 - 6 * isle), H)
# the strait to the Inland Sea stays open water all the way
st_w = ndimage.map_coordinates(strait.astype(np.float32), [(y1 - Yw) / RES - 0.5, (Xw - x0) / RES - 0.5], order=1, mode="nearest") > 0.5
st_w &= ~ndimage.map_coordinates(isl.astype(np.float32), [(y1 - Yw) / RES - 0.5, (Xw - x0) / RES - 0.5], order=1, mode="nearest").astype(bool)
H = np.where(st_w, np.minimum(H, -35 - 60 * ndimage.distance_transform_edt(st_w) * RES / 10), H)
# keep the Spine's summit near 5,100 m
spz = np.maximum.reduce([ridge_env(c) for c in D.SPINES]) > 1200
top = float(H[spz].max())
if top > 5300:
    k_ = (5300 - 600) / (top - 600)
    H = np.where(spz & (H > 600), 600 + (H - 600) * k_, H)

log("combined")

np.savez_compressed(f"stageA_{MODE}.npz", lk_level=lk_level, H=H, sdw=sdw, rid=rid, Xw=Xw, Yw=Yw, d_is=d_is, main=main)
if __name__ == "__main__":
    land = H > 0
    sea = np.clip(-H / 3000, 0, 1)
    img = np.where(land[..., None], np.array([226, 210, 160]) * (0.75 + 0.25 * np.clip(H / 2000, 0, 1))[..., None],
                   (np.array([60, 120, 160]) * (1 - sea[..., None]) + np.array([15, 45, 80]) * sea[..., None]))
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((NX // 2, NY // 2) if MODE == "main" else (NX, NY), Image.LANCZOS).save(f"prevA_{MODE}.png")
    log("land km2", int(land.sum() * RES * RES))
