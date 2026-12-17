"""Kreney v7 generator (v6 terrain with the rift plate story), terrain first: the coastline is simply where the relief meets the sea.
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
P = [Perlin(500 + k) for k in range(26)]
main = raster([D.MAIN]) & ~raster([D.INLAND_SEA])
# the strait sea is the third arm of the rift: basins, narrows and side gulfs, drawn as ribbons along a spine
sp = np.array([p[:2] for p in D.STRAIT_SPINE_KM], float)
ssp = np.r_[0, np.cumsum(np.hypot(*np.diff(sp, axis=0).T))]
s_tan = np.gradient(sp, axis=0); s_tan /= np.linalg.norm(s_tan, axis=1, keepdims=True)
s_nrm = np.stack([s_tan[:, 1], -s_tan[:, 0]], 1)
s_nrm *= np.sign(s_nrm[:, :1] + 1e-9)                   # normals point east
strait = raster(D.STRAIT_POLYS, smooth=False)
im = Image.new("L", (NX, NY), 0); dr = ImageDraw.Draw(im)
for line in [D.STRAIT_SPINE_KM] + D.STRAIT_GULF_KM:
    for p in line:                                      # a channel along every spine keeps the narrows open
        cx, cy = (p[0] - x0) / RES, (y1 - p[1]) / RES; r = max(2.2, 0.35 * min(p[2], p[3])) / RES
        dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
thalweg = np.array(im) > 127
strait |= thalweg
strait_in = ndimage.distance_transform_edt(strait).astype(np.float32) * RES      # km inside the sea
# the depth the floor reaches along each spine (sills in the narrows, deep basins), by nearest spine point
_st_pts = np.array([p[:2] for p in D.STRAIT_SPINE_KM] + [p[:2] for g in D.STRAIT_GULF_KM for p in g], float)
_st_dep = np.array([p[4] for p in D.STRAIT_SPINE_KM] + [p[4] for g in D.STRAIT_GULF_KM for p in g], float)
isl = np.zeros_like(main)
main = (main & ~strait) | isl | raster(D.SEA_ISLES)
second = raster([D.SECOND])
lake_m = raster([q for l in D.LAKES for q in l[0]], smooth=False)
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
# the rift axis (spreading segments) as one dense polyline, for local directions and distances
rift_pts, rift_tan = [], []
for sg in D.RIFT:
    a_, b_ = np.array(sg[0], float), np.array(sg[1], float)
    m_ = max(2, int(np.linalg.norm(b_ - a_) / 3))
    for t_ in np.linspace(0, 1, m_):
        rift_pts.append(a_ + t_ * (b_ - a_)); rift_tan.append((b_ - a_) / np.linalg.norm(b_ - a_))
rift_pts, rift_tan = np.array(rift_pts), np.array(rift_tan)
rift_tree = cKDTree(rift_pts)

def block_frame(cx, cy, brg_fallback):
    """Local frame of a fault block: along the rift, and toward the rift axis."""
    d_, i_ = rift_tree.query([cx, cy])
    t_ = rift_tan[i_]
    to_ax = rift_pts[i_] - np.array([cx, cy])
    n_ = np.array([-t_[1], t_[0]])
    if np.dot(n_, to_ax) < 0:
        n_ = -n_
    return t_, n_, d_

def block_poly(cx, cy, L, W, seed):
    """A tilted fault block: long and straight-sided along the rift, pointed ends, ragged in detail."""
    r = np.random.default_rng(seed)
    t_, n_, _ = block_frame(cx, cy, 0)
    rot = math.radians(r.uniform(-9, 9)); c_, s_ = math.cos(rot), math.sin(rot)
    t_ = np.array([c_ * t_[0] - s_ * t_[1], s_ * t_[0] + c_ * t_[1]]); n_ = np.array([-t_[1], t_[0]]) * np.sign(np.dot(np.array([-t_[1], t_[0]]), n_))
    pts = []
    nexp = r.uniform(1.15, 1.5)                          # between a rhomb (1) and an ellipse (2): pointed ends
    shear = r.uniform(-0.35, 0.35)                       # blocks are often lozenges, cut by oblique faults
    bump = r.uniform(-1, 1, 7)
    for i in range(72):
        a = 2 * math.pi * i / 72; ca, sa = math.cos(a), math.sin(a)
        u = L / 2 * np.sign(ca) * abs(ca) ** (2 / nexp)
        v = W / 2 * np.sign(sa) * abs(sa) ** (2 / nexp)
        v *= 1 + 0.30 * sum(bump[k] * math.sin((k + 2) * a + 1.3 * k) for k in range(7)) / 2.2
        u += shear * v
        if v < 0:
            v *= 0.85
        pts.append((cx + u * t_[0] + v * n_[0], cy + u * t_[1] + v * n_[1]))
    return pts, t_, n_

block_shapes = []
for i, c in enumerate(D.ISLANDS[:9]):
    r_ = np.random.default_rng(300 + i)
    L, W = c[2] * r_.uniform(0.6, 1.45), c[3] * r_.uniform(0.6, 0.95)
    _t, _n, _ = block_frame(c[0], c[1], 0)
    jx, jy = c[0] + r_.uniform(-18, 18) * _n[0] + r_.uniform(-25, 25) * _t[0], c[1] + r_.uniform(-18, 18) * _n[1] + r_.uniform(-25, 25) * _t[1]
    if i == 0:
        jx, jy = c[0], c[1]                              # the West gate island stays put
    pts, t_, n_ = block_poly(jx, jy, L, W, 300 + i)
    block_shapes.append((pts, jx, jy, L, W, c[5], t_, n_))
for i, c in enumerate(D.BLOCK_SLIVERS):
    pts, t_, n_ = block_poly(c[0], c[1], c[2], c[3], 400 + i)
    block_shapes.append((pts, c[0], c[1], c[2], c[3], c[4], t_, n_))
shield_polys = []
for i, (hx, hy, hr, hh, st) in enumerate(D.HOT_CHAIN):
    f_ = (1.6, 1.4) if st == "active" else (1.25, 1.1)       # the land base hugs the cone: no stray shallow banks
    shield_polys.append(ell_poly(hx, hy, f_[0] * hr, f_[1] * hr, 37 * i, seed=60 + i))
for i, (vx, vy, vh, vr, st) in enumerate(D.RIFT_VOLCANOES):
    vx, vy = D.k((vx, vy))
    shield_polys.append(ell_poly(vx, vy, 1.5 * vr, 1.3 * vr, 50 * i, seed=80 + i))
hot_m = raster(shield_polys[:len(D.HOT_CHAIN)], smooth=False)
def crooked_poly(cx, cy, L, W, brg, seed):
    """A crooked island outline: an elongated core with lobes, capes and bays at several scales, slightly bent."""
    r = np.random.default_rng(seed); t = math.radians(brg)
    ux, uy = math.sin(t), math.cos(t); vx, vy = -uy, ux
    amp = r.uniform(-1, 1, 12); ph = r.uniform(0, 2 * math.pi, 12)
    caps = [(r.uniform(0, 2 * math.pi), r.uniform(0.25, 0.55), r.uniform(0.12, 0.22)) for _ in range(r.integers(2, 5))]
    bend = r.uniform(-0.25, 0.25); pts = []
    for i in range(240):
        a = 2 * math.pi * i / 240
        m = 1 + sum(0.42 * amp[j] / (j + 1) ** 0.85 * math.sin((j + 2) * a + ph[j]) for j in range(12))
        for (ca, ch, cw) in caps:                       # a few long capes and peninsulas
            d_ = math.atan2(math.sin(a - ca), math.cos(a - ca))
            m += ch * math.exp(-(d_ / cw) ** 2)
        m = max(m, 0.25)
        u = L / 2 * math.cos(a) * m; v = W / 2 * math.sin(a) * m
        v += bend * W * (u / (L / 2)) ** 2
        pts.append((cx + u * ux + v * vx, cy + u * uy + v * vy))
    return pts
big_polys = [crooked_poly(c[0], c[1], c[2], c[3], c[4], c[7] if len(c) > 7 else 900 + i) for i, c in enumerate(getattr(D, "BIG_ISLANDS", []))]
micro_polys = [p for p, c in zip(big_polys, getattr(D, "BIG_ISLANDS", [])) if c[6] == "microcontinent"]
fjord_polys = [crooked_poly(c[0], c[1], c[2], c[3], c[4], 700 + i) for i, c in enumerate(getattr(D, "FJORD_ISLANDS", []))]
coast_isles = raster([crooked_poly(c[0], c[1], c[2], c[3], c[4], 40 + i) for i, c in enumerate(D.ISLANDS[9:])] + [b[0] for b in block_shapes] + shield_polys + big_polys + fjord_polys, smooth=False)
# natural islands: an elongated core broken up by noise, so no two look alike and none is an oval
_n1 = fbm(P[12], X, Y, 22, 4, offset=3.3); _n2 = fbm(P[13], X, Y, 7, 3, offset=1.1)
nat_isles = np.zeros_like(main); nat_relief = np.zeros_like(X)
st_isl = np.zeros_like(main)
for i, (cx, cy, L, W, b, h, kind) in enumerate(D.NEW_ISLANDS + D.STRAIT_ISLANDS):
    t = math.radians(b); ux, uy = math.sin(t), math.cos(t)
    m_ = 1.6 * L / 2 + 20
    c0 = max(0, int((cx - m_ - x0) / RES)); c1 = min(NX, int((cx + m_ - x0) / RES) + 1)
    r0 = max(0, int((y1 - cy - m_) / RES)); r1 = min(NY, int((y1 - cy + m_) / RES) + 1)
    if c0 >= c1 or r0 >= r1:
        continue
    Xs, Ys = X[r0:r1, c0:c1], Y[r0:r1, c0:c1]
    u = (Xs - cx) * ux + (Ys - cy) * uy; v = -(Xs - cx) * uy + (Ys - cy) * ux
    if kind != "barrier":                                          # warp the island's own frame: lobes, bays, capes
        u = u + 0.22 * L * _n1[r0:r1, c0:c1]; v = v + 0.45 * W * _n2[r0:r1, c0:c1] + 0.25 * W * _n1[r0:r1, c0:c1]
    bend = 0.18 * W * np.sin(u / L * 3.0 + i)                     # a slight curve along its length
    rr = np.sqrt((u / (L / 2)) ** 2 + ((v - bend) / (W / 2)) ** 2)
    amp = min(1.0, W / 28)
    f = 1 - rr ** 1.4 + amp * (0.55 * _n1[r0:r1, c0:c1] + 0.3 * _n2[r0:r1, c0:c1])
    if kind == "barrier":
        f = 1 - rr ** 3 + 0.15 * _n2[r0:r1, c0:c1]
    sub = f > 0
    nat_isles[r0:r1, c0:c1] |= sub
    if i >= len(D.NEW_ISLANDS):
        st_isl[r0:r1, c0:c1] |= sub
    hh = h * np.clip(f, 0, 1) ** (0.6 if kind != "barrier" else 2.0)
    nat_relief[r0:r1, c0:c1] = np.maximum(nat_relief[r0:r1, c0:c1], hh)
base = main | second | coast_isles
sd = (ndimage.distance_transform_edt(base) - ndimage.distance_transform_edt(~base)).astype(np.float32) * RES
_dsp = cKDTree(sp).query(np.stack([X.ravel(), Y.ravel()], 1), workers=-1)[0].reshape(X.shape).astype(np.float32)
protect = 1 - 0.85 * np.exp(-(_dsp / 110) ** 2)          # the strait sea keeps its course
cprot = 1 - 0.45 * np.exp(-(_dsp / 80) ** 2)            # but its shores still get bays and capes
_dhot = cKDTree(np.array([h[:2] for h in D.HOT_CHAIN])).query(np.stack([X.ravel(), Y.ravel()], 1), workers=-1)[0].reshape(X.shape)
hprot = (1 - 0.95 * np.exp(-(_dhot / 120) ** 2)).astype(np.float32)   # hotspot islands: no warp, so their base stays under the cones
protect = protect * hprot
rough = 1 - 0.25 * np.exp(-(_dsp / 90) ** 2)
wx = (75 * fbm(P[0], X, Y, 520, 3) + 26 * fbm(P[0], X, Y, 140, 3, offset=7.7)) * protect
wy = (75 * fbm(P[1], X, Y, 520, 3, offset=3.3) + 26 * fbm(P[1], X, Y, 140, 3, offset=1.9)) * protect
Xw, Yw = X + wx, Y + wy
ctype = np.clip(0.55 + 1.3 * fbm(P[11], X, Y, 420, 2, offset=2.9), 0.12, 1.35)          # indented here, smooth beach coast there
cwx = (55 * fbm(P[12], X, Y, 150, 3, offset=3.4) + 38 * fbm(P[12], X, Y, 60, 3, offset=8.1) + 10 * fbm(P[12], X, Y, 17, 3, offset=4.4)) * ctype * np.maximum(protect, cprot) * hprot
cwy = (55 * fbm(P[13], X, Y, 150, 3, offset=7.7) + 38 * fbm(P[13], X, Y, 60, 3, offset=2.6) + 10 * fbm(P[13], X, Y, 17, 3, offset=9.2)) * ctype * np.maximum(protect, cprot) * hprot
sdw = ndimage.map_coordinates(sd, [(y1 - Yw - cwy) / RES - 0.5, (Xw + cwx - x0) / RES - 0.5], order=1, mode="nearest").astype(np.float32)
crust = 390 * np.tanh(sdw / 115)
deep = -(380 + 2700 * (1 - np.exp(-np.clip(-sdw - 120, 0, None) / 260)))
log("crust")

# ---------------------------------------------------------------- 2. tectonic features
rid = ridged(P[2], Xw, Yw, 95, octaves_for(95 / 2 ** 5) if RES > 1.5 else 6, gain=0.55)
fjord_spines = []
for (cx, cy, L, W, b, h) in getattr(D, "FJORD_ISLANDS", []):      # jagged glaciated spines, a little off-centre
    t = math.radians(b); ux, uy = math.sin(t), math.cos(t); vx, vy = -uy, ux
    fjord_spines.append([(cx - 0.4 * L * ux + 0.08 * W * vx, cy - 0.4 * L * uy + 0.08 * W * vy, h * 0.55, W * 0.3),
                         (cx - 0.12 * L * ux - 0.06 * W * vx, cy - 0.12 * L * uy - 0.06 * W * vy, h, W * 0.38),
                         (cx + 0.18 * L * ux + 0.05 * W * vx, cy + 0.18 * L * uy + 0.05 * W * vy, h * 0.85, W * 0.36),
                         (cx + 0.42 * L * ux, cy + 0.42 * L * uy, h * 0.5, W * 0.28)])
spine = ridge_env(D.SPINES[0]) * (0.12 + 1.05 * rid ** 1.4)
if fjord_spines:                                                  # the fjord ranges stay high: glaciers carved them, they did not wear them down
    spine = np.maximum(spine, np.maximum.reduce([ridge_env(c) for c in fjord_spines]) * (0.4 + 0.85 * rid ** 1.2))
old_arm = ridge_env(D.SPINES[1]) * (0.55 + 0.6 * fbm(P[9], Xw, Yw, 40, 4, offset=3.7))      # old belt: rounded, worn
blocks = np.zeros_like(X)
for ch in D.NW_BLOCKS:                                  # tilted basement blocks: steep west face, gentle east slope
    (ax_, ay_, h_, w_), (bx_, by_) = ch[0], ch[1][:2]
    L_ = math.hypot(bx_ - ax_, by_ - ay_); tx_, ty_ = (bx_ - ax_) / L_, (by_ - ay_) / L_
    nx_, ny_ = -ty_, tx_
    if nx_ < 0:
        nx_, ny_ = -nx_, -ny_                           # across the block, pointing east
    W_ = 2 * w_
    u_ = (Xw - ax_) * tx_ + (Yw - ay_) * ty_; v_ = (Xw - ax_) * nx_ + (Yw - ay_) * ny_
    along = np.clip(np.minimum(u_, L_ - u_) / (0.3 * L_), 0, 1) ** 0.7
    across = np.where(v_ < 0, np.exp(-(np.clip(-v_, 0, None) / (0.16 * W_)) ** 2), np.clip(1 - v_ / W_, 0, 1) ** 1.3)
    blocks = np.maximum(blocks, h_ * along * across * (0.6 + 0.5 * ridged(P[6], Xw, Yw, 18, 4)))
big_backbones = []
for (cx, cy, L, W, b, h, kd) in [c[:7] for c in getattr(D, "BIG_ISLANDS", [])]:   # a low backbone of hills along each big island
    t = math.radians(b); ux, uy = math.sin(t), math.cos(t)
    big_backbones.append([(cx - 0.36 * L * ux, cy - 0.36 * L * uy, h * 0.6, W * 0.22), (cx, cy, h, W * 0.3),
                          (cx + 0.36 * L * ux, cy + 0.36 * L * uy, h * 0.7, W * 0.22)])
hills = np.maximum.reduce([ridge_env(c) for c in big_backbones] + [ridge_env(D.EAST_HILLS), ridge_env(D.SOUTH_RANGE), ridge_env(D.SOUTH_RANGE_B), ridge_env(D.NE_RANGE), old_arm, blocks] + [ridge_env(c) for c in D.NORTH_HILLS[1:] + D.INTERIOR_HILLS + D.SOUTH_SPURS])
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
arc_floor = 0.0
isl_relief = np.zeros_like(X)
blk_rel = np.zeros_like(X)
for (pts, cx, cy, L, W, h, t_, n_) in block_shapes:      # tilted blocks: high scarp facing the rift, long gentle back slope
    u = (Xw - cx) * t_[0] + (Yw - cy) * t_[1]; v = (Xw - cx) * n_[0] + (Yw - cy) * n_[1]
    u = (X - cx) * t_[0] + (Y - cy) * t_[1]; v = (X - cx) * n_[0] + (Y - cy) * n_[1]
    q = np.clip((v + 0.5 * W) / W, 0, 1.15)
    tilt_ = np.where(q <= 1, q ** 1.4, np.clip(1 - (q - 1) / 0.15, 0, 1))
    along = np.exp(-(u / (0.48 * L)) ** 6)
    blk_rel = np.maximum(blk_rel, h * tilt_ * (np.abs(u) < 0.6 * L))
blk_in = ndimage.distance_transform_edt(raster([b[0] for b in block_shapes], smooth=False)).astype(np.float32) * RES
isl_relief = np.maximum(isl_relief, blk_rel * np.clip(blk_in / 9, 0, 1) ** 0.7)     # relief stays inside each block's outline
for (cx, cy, L, W, b, h) in D.ISLANDS[9:]:
    t = math.radians(b); ux, uy = math.sin(t), math.cos(t)
    u = (X - cx) * ux + (Y - cy) * uy; v = -(X - cx) * uy + (Y - cy) * ux
    isl_relief = np.maximum(isl_relief, h * np.exp(-((u / (0.42 * L)) ** 2 + (v / (0.38 * W)) ** 2) ** 1.2))
isl_relief *= (0.3 + 0.9 * ridged(P[6], Xw, Yw, 45, 5))
volc = np.zeros_like(X)
for v in D.SPINE_VOLCANOES + D.ARC_VOLCANOES + [D.HOTSPOT]:
    volc = np.maximum(volc, cone(*v))
for (hx, hy, hr, hh, st) in D.HOT_CHAIN:                # shields: broad and low-angled, the old ones worn down
    sh = cone(hx, hy, hh, hr * (1.25 if st == "active" else 1.05), crater=(st == "active"))
    volc = np.maximum(volc, sh if st == "active" else sh * (0.7 + 0.3 * ridged(P[11], Xw, Yw, 18, 4)))
for (vx, vy, vh, vr, st) in D.RIFT_VOLCANOES:
    vx, vy = D.k((vx, vy))
    volc = np.maximum(volc, cone(vx, vy, vh, vr, crater=(st == "active")))
for v in D.HOTSPOT_TRAIL:
    volc = np.maximum(volc, cone(*v, crater=False) * (0.65 + 0.35 * ridged(P[11], Xw, Yw, 14, 4)))
_r = np.random.default_rng(9)
for (vx, vy, vh, vr) in D.ARC_VOLCANOES:
    for _ in range(_r.integers(1, 4)):
        a = _r.uniform(0, 2 * math.pi); dd = _r.uniform(0.6, 1.4) * vr
        volc = np.maximum(volc, cone(vx + dd * math.cos(a), vy + dd * math.sin(a), vh * _r.uniform(0.35, 0.65), vr * _r.uniform(0.5, 0.8), crater=False))

# chain toward Antarctica on the Kerguelen Plateau
chain_xy = [fwd(lo, la) for lo, la, *_ in D.SOUTH_CHAIN]
plateau = ridge_env([(x, y, 300, 110) for x, y in chain_xy])
Xc = X + 12 * fbm(P[10], X, Y, 30, 3); Yc = Y + 12 * fbm(P[10], X, Y, 30, 3, offset=6.6)
chain = np.zeros_like(X)
for (lo, la, L, W, b, h, isv), (cx, cy) in zip(D.SOUTH_CHAIN, chain_xy):
    if isv:
        chain = np.maximum(chain, cone(cx, cy, h, W * 0.75) + 420 * np.exp(-((X - cx) ** 2 + (Y - cy) ** 2) / (W * 0.6) ** 2))
    else:
        t = math.radians(b); ux, uy = math.sin(t), math.cos(t)
        u = (Xc - cx) * ux + (Yc - cy) * uy; v = -(Xc - cx) * uy + (Yc - cy) * ux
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
# v7.5: more relief on the big plains -------------------------------------------------------------------------
def _zone(lst, fall=1.0):
    z = np.zeros_like(X)
    for (zx, zy, zr) in lst:
        z = np.maximum(z, np.exp(-((X - zx) ** 2 + (Y - zy) ** 2) / (2 * (zr / 1.4) ** 2)))
    return z
flat_z = _zone(getattr(D, "FLAT_ZONES", []))
landin = np.clip(sdw / 25, 0, 1)
# rolling hill country almost everywhere: some regions hilly, others plain, never one flat sheet
hilly = np.clip(0.45 + 1.3 * fbm(P[14], Xw, Yw, 480, 2, offset=8.4), 0, 1.3)
roll = (330 * (ridged(P[15], Xw, Yw, 75, 5) - 0.38) + 120 * fbm(P[15], Xw, Yw, 22, 3, offset=1.4)) * hilly * landin * (1 - 0.8 * flat_z)
relief = relief + roll
# southern island: the rift escarpment, its plateau sloping gently away to the south
if hasattr(D, "SOUTH_ESCARP"):
    _el, _eh = D.SOUTH_ESCARP
    _ep = catmull([tuple(p) for p in _el], closed=False, step=3)
    _et = cKDTree(_ep); _ed, _ei = _et.query(np.stack([Xw.ravel(), Yw.ravel()], 1), workers=-1)
    _ed = _ed.reshape(X.shape); _ei = _ei.reshape(X.shape)
    _tg = np.gradient(_ep, axis=0); _tg /= np.linalg.norm(_tg, axis=1, keepdims=True)
    _side = (Xw - _ep[_ei, 0]) * _tg[_ei, 1] - (Yw - _ep[_ei, 1]) * _tg[_ei, 0]     # > 0 south of the line (right of travel)
    _behind = np.where(_side > 0, _ed, -_ed)
    _behind = _behind + 28 * fbm(P[18], Xw, Yw, 70, 3, offset=2.2) + 9 * fbm(P[18], Xw, Yw, 16, 2, offset=7.1)   # embayed, ragged edge
    _eh_v = _eh * np.clip(0.55 + 0.9 * fbm(P[19], Xw, Yw, 260, 2, offset=4.4), 0.3, 1.2)
    esc = _eh_v * (1 / (1 + np.exp(-(_behind - 4) / 6))) * np.exp(-np.clip(_behind, 0, None) / 190)
    _gul = np.clip(1 - np.abs(fbm(P[20], Xw * 0.45, Yw, 18, 3, offset=1.7)) / 0.07, 0, 1)                   # gorges cut back into the edge
    esc *= (0.7 + 0.45 * ridged(P[16], Xw, Yw, 35, 4)) * (1 - 0.75 * _gul * np.exp(-np.clip(_behind, 0, None) / 45)) * raster([D.SECOND]) * landin
    relief = relief + esc
# basalt plateau: stacked lava sheets give a stepped landscape
for (tx, ty, tr, th) in getattr(D, "TRAPS", []):
    _r = np.hypot(Xw - tx, Yw - ty) / tr * (1 + 0.3 * fbm(P[25], Xw, Yw, 80, 3, offset=0.9)) + 0.12 * fbm(P[25], Xw, Yw, 22, 2, offset=5.2)   # ragged lava-sheet edges
    tr_h = th * np.clip(1 - np.clip(_r, 0, None) ** 2.5, 0, 1) * (0.8 + 0.3 * fbm(P[17], Xw, Yw, 90, 2, offset=3.3))
    tr_h = np.floor(tr_h / 140) * 140 + 0.35 * (tr_h % 140)                   # the traps' steps
    relief = relief + tr_h * landin
# old shield country: inselbergs, steep domes of hard rock standing out of the rolling plain
_rng_i = np.random.default_rng(55)
for (zx, zy, zr) in getattr(D, "SHIELD_ZONES", []):
    for _ in range(26):
        a_ = _rng_i.uniform(0, 2 * math.pi); d_ = zr * math.sqrt(_rng_i.uniform(0, 1))
        ix, iy = zx + d_ * math.cos(a_), zy + d_ * math.sin(a_)
        rr = _rng_i.uniform(3, 9); hh = _rng_i.uniform(250, 700)
        relief = np.maximum(relief, relief + cone(ix, iy, hh, rr, crater=False) * landin)
macro = 95 * fbm(P[8], Xw, Yw, 320, 3)
detail = fbm(P[9], Xw, Yw, 60, octaves_for(60 / 2 ** 6) if RES > 1.5 else 7, gain=0.55)
# sea floor: broad shelves on the quiet margins, narrow ones beside the trenches, deep ocean beyond, trenches deepest
im_t = Image.new("L", (NX, NY), 0); dr_t = ImageDraw.Draw(im_t)
for tl in (D.TRENCH_WEST, D.TRENCH_SW):
    sp_t = catmull([tuple(p) for p in tl], closed=False, step=5)
    dr_t.line([((x - x0) / RES, (y1 - y) / RES) for x, y in sp_t], fill=255, width=2)
d_tr = ndimage.distance_transform_edt(np.array(im_t) < 128).astype(np.float32) * RES
off = np.clip(-sdw, 0, None)
r_pts, r_tan, fz_lines = [list(rift_pts)], [list(rift_tan)], []
for kind, (a_, b_) in D.SW_RIDGE + D.EAST_RIDGE:
    a_, b_ = np.array(a_, float), np.array(b_, float); tt = (b_ - a_) / np.linalg.norm(b_ - a_)
    if kind == "ridge":
        for t_ in np.linspace(0, 1, max(2, int(np.linalg.norm(b_ - a_) / 4))):
            r_pts[0].append(a_ + t_ * (b_ - a_)); r_tan[0].append(tt)
    else:
        fz_lines.append((a_ - 1400 * tt, b_ + 1400 * tt))          # the transform's dead trace runs on as a fracture zone
r_pts, r_tan = np.array(r_pts[0]), np.array(r_tan[0])
d_rg, i_rg = cKDTree(r_pts).query(np.stack([X.ravel(), Y.ravel()], 1), workers=-1)
d_rg = d_rg.reshape(X.shape).astype(np.float32); i_rg = i_rg.reshape(X.shape)
abyss = np.clip(2600 + 350 * np.sqrt(d_rg / 22.0), 2600, 5700)               # older floor sits deeper
tx_, ty_ = r_tan[i_rg, 0], r_tan[i_rg, 1]
ua, va = X * tx_ + Y * ty_, -X * ty_ + Y * tx_
hills = fbm(P[10], ua * 0.22, va, 22, 3, offset=1.7)                         # abyssal hills run along the ridges
im_f = Image.new("L", (NX, NY), 0); dr_f = ImageDraw.Draw(im_f)
for a_, b_ in fz_lines:
    dr_f.line([((a_[0] - x0) / RES, (y1 - a_[1]) / RES), ((b_[0] - x0) / RES, (y1 - b_[1]) / RES)], fill=255, width=1)
d_fz = ndimage.distance_transform_edt(np.array(im_f) < 128).astype(np.float32) * RES
rift_d = rift_tree.query(np.stack([(X + 0.25 * wx).ravel(), (Y + 0.25 * wy).ravel()], 1), workers=-1)[0].reshape(X.shape).astype(np.float32)
_n = len(D.ARC_LINE)
swell = np.clip(ridge_env([(x, y, 1.0 - 0.55 * i / max(1, _n - 1), 150) for i, (x, y) in enumerate(D.ARC_LINE)]), 0, 1)
SWf = (185 - 145 * np.exp(-(d_tr / 260) ** 2)) * np.clip(0.95 + 1.1 * fbm(P[17], X, Y, 520, 3), 0.35, 1.7)
SWf = SWf * (1 - 0.8 * np.clip(swell * 1.5, 0, 1))                         # volcanic islands have narrow shelves
_nh = ndimage.binary_dilation(main | second | coast_isles, iterations=1) & ~ndimage.binary_dilation(hot_m, iterations=int(25 / RES) + 1)
_d_nh = ndimage.distance_transform_edt(~_nh).astype(np.float32) * RES
_d_nh = ndimage.map_coordinates(_d_nh, [(y1 - Yw - cwy) / RES - 0.5, (Xw + cwx - x0) / RES - 0.5], order=1, mode="nearest").astype(np.float32)   # warped like the coast
SWf = SWf * (0.06 + 0.94 * np.exp(-(np.clip(_d_nh - off, 0, None) / 30) ** 2))   # oceanic (hotspot) islands get no continental shelf
if micro_polys:                                                   # the microcontinent: a narrow shelf of its own, then deep ocean
    _dm = ndimage.distance_transform_edt(~raster(micro_polys, smooth=False)).astype(np.float32) * RES
    _dm = ndimage.map_coordinates(_dm, [(y1 - Yw - cwy) / RES - 0.5, (Xw + cwx - x0) / RES - 0.5], order=1, mode="nearest").astype(np.float32)
    SWf = np.where(_dm <= _d_nh + 2 * RES + 3, np.minimum(SWf, np.clip(50 + 40 * fbm(P[21], X, Y, 120, 2, offset=8.8), 20, 90)), SWf)
zsea = -12 - 150 * (1 - np.exp(-off / 45)) - (abyss - 162) * (1 - np.exp(-np.clip(off - SWf, 0, None) / 75))
zsea -= 3000 * np.exp(-(d_tr / 50) ** 2) * np.clip((off - 25) / 40, 0, 1)
deepw = np.clip((off - SWf) / 200, 0, 1)
zsea += (110 * fbm(P[17], Xw, Yw, 200, 3, offset=4.4) + 180 * hills) * deepw
zsea -= 260 * np.exp(-(d_fz / 9) ** 2) * deepw * np.clip(d_rg / 60, 0, 1) * (0.7 + 0.5 * fbm(P[14], X, Y, 120, 2))   # fracture zones
zsea -= 240 * np.exp(-(rift_d / 18) ** 2) * np.clip((off - 8) / 25, 0, 1) * (0.6 + 0.6 * fbm(P[14], X, Y, 90, 3, offset=2.2))  # axial valleys
for v in D.HOT_SEAMOUNTS + D.TRAIL_SEAMOUNTS:                                     # drowned volcanoes
    zsea = zsea + cone(v[0], v[1], v[2], v[3] * 1.6, crater=False)
if MODE == "over" or True:
    plat_env = ridge_env([(x, y, 1.0, w) for (x, y), w in zip(chain_xy, D.PLATEAU_WIDTH)]) if len(chain_xy) else 0
    plat_env = plat_env * np.clip(0.8 + 0.45 * fbm(P[14], Xw, Yw, 220, 3), 0.4, 1.2)
    zsea = np.maximum(zsea, -6000 + 5730 * np.clip(plat_env, 0, 1) ** 0.35)     # the plateau under the southern chain
zsea = zsea + 750 * swell * np.clip((off - SWf - 20) / 120, 0, 1)                 # the hotspot swell, in deep water only                                         # the hotspot swell, highest at the active end
coastn = (110 * fbm(P[16], Xw, Yw, 130, 3) + 40 * fbm(P[16], Xw * 1.3, Yw * 1.3, 36, 3, offset=2.2)) * np.exp(-(sdw / 110) ** 2) * rough
H = np.where(sdw > 0, crust + tilt * np.clip(sdw / 60, 0, 1), zsea) + belt_floor + arc_floor \
    + relief + macro + detail * (70 + 0.25 * np.clip(relief, 0, 2000)) + coastn \
    + 40 * fbm(P[4], Xw * 1.3, Yw * 1.3, 44, octaves_for(44 / 2 ** 2) if RES > 1.5 else 3, gain=0.5) * np.exp(-(sdw / 70) ** 2)
H = H.astype(np.float32)
# drowned coasts: near the sea, low ground floods into sounds and bays and high ground stays as capes and islands;
# on the shelf, the highest swells break the surface as offshore islets.  the strait sea and the lakes are left alone.
_dA, _dWl, _dR = getattr(D, "DROWN", (0.0, 75.0, 70.0))
if _dA > 0:
    _sp_d = np.clip((_dsp - 70) / 80, 0, 1)                                  # not along the strait sea
    _lk_d = np.clip((d_lk - 25) / 40, 0, 1)                                  # nor round the lakes
    _keep = _sp_d * _lk_d * hprot * np.clip((d_is - 40) / 60, 0, 1)        # and the Inland Sea keeps its shores
    for (sx_, sy_, sr_) in getattr(D, "DROWN_SPARE", []):
        _keep = _keep * (1 - np.exp(-((X - sx_) ** 2 + (Y - sy_) ** 2) / (2 * (sr_ / 1.6) ** 2)))
    _keep = np.clip(_keep, 0, 1)
    _n = 0.12 + fbm(P[2], Xw, Yw, _dWl, 4, offset=9.9) + 0.45 * fbm(P[3], Xw, Yw, _dWl * 0.35, 2, offset=4.2)
    _low = np.clip((1300 - H) / 800, 0, 1)
    _band = np.exp(-(np.clip(sdw, 0, None) / _dR) ** 2) * (sdw > -5)
    H = H - _dA * np.clip(_n + 0.05, 0, None) * _band * _low * _keep
    _shelf = (H < 0) & (H > -260) & (sdw < 0)
    _rise = 650 * np.clip(_n - 0.36, 0, None) * np.exp(-(np.clip(-sdw, 0, None) / 80) ** 2) * _keep
    H = np.where(_shelf, H + _rise, H)
    log("drowned coasts")
if getattr(D, "SOUND_POLYS", None):                       # sounds: drowned valleys reaching deep inland
    _sm = raster(D.SOUND_POLYS, smooth=False)
    _s_in = ndimage.map_coordinates((ndimage.distance_transform_edt(_sm) - ndimage.distance_transform_edt(~_sm)).astype(np.float32) * RES,
                                    [(y1 - Yw) / RES - 0.5, (Xw - x0) / RES - 0.5], order=1, mode="nearest")
    _s_in = _s_in + 2.5 * fbm(P[16], Xw, Yw, 10, 3, offset=3.9)
    H = np.where(_s_in > 0, np.minimum(H, -8 - 220 * np.tanh(_s_in / 7)), H)
# v7.5: fjord country.  Glaciers cut a lattice of deep channels across and along the drowned chain, breaking it
# into crooked islands; skerries fringe the outer coast.
if fjord_polys:
    _fm = raster(fjord_polys, smooth=False)
    _fd = ndimage.distance_transform_edt(~_fm).astype(np.float32) * RES
    _fz = np.clip(1 - (_fd - 6) / 14, 0, 1) * np.clip((H + 120) / 80, 0, 1)
    _t = math.radians(122); _u = Xw * math.sin(_t) + Yw * math.cos(_t); _v = -Xw * math.cos(_t) + Yw * math.sin(_t)
    _wu = _u + 14 * fbm(P[21], Xw, Yw, 40, 3, offset=0.6); _wv = _v + 14 * fbm(P[21], Xw, Yw, 40, 3, offset=3.1)
    _c1 = np.abs(fbm(P[22], _wu * 2.0, _wv * 0.5, 140, 3, offset=1.1))     # fjords running across the chain
    _c2 = np.abs(fbm(P[23], _wu * 0.35, _wv * 2.0, 240, 2, offset=2.9))     # sounds running along it
    _fin = ndimage.distance_transform_edt(_fm).astype(np.float32) * RES       # depth inside the island
    _t1 = 0.12 * np.clip(1 - _fin / 45, 0.2, 1)                                # fjords wide at the mouth, narrowing inland
    _cut = np.maximum(np.clip(1 - _c1 / _t1, 0, 1), np.clip(1 - _c2 / 0.03, 0, 1) * np.clip((1100 - H) / 600, 0, 1)) ** 0.7     # along-channels keep off the crest
    H = np.where((_cut > 0.05) & (_fz > 0), np.minimum(H, H * (1 - _fz * _cut) + _fz * _cut * (-30 - 380 * _cut)), H)
    _sk = (fbm(P[24], Xw, Yw, 5, 2, offset=6.6) > 0.32) & (H < 0) & (H > -120) & (_fd < 22) & (_fd > 1)
    H = np.where(_sk, 3 + 25 * np.clip(fbm(P[24], Xw, Yw, 2, 2), 0, None), H)
    log("fjords")
# the natural islands are stamped in place (unwarped), with a shallow skirt around them
nat_d = ndimage.distance_transform_edt(~nat_isles).astype(np.float32) * RES
H = np.where(nat_isles, np.maximum(H, 4 + nat_relief * (0.55 + 0.6 * ridged(P[6], Xw, Yw, 25, 4))),
             np.where((nat_d < 12) & (H < 0), np.maximum(H, -6 - 22 * nat_d), H))
# atolls: a reef ring around a lagoon, on a sunken shield whose flanks drop steeply to the deep floor
for (ax_, ay_, aR_) in getattr(D, "ATOLLS", []):
    _r = np.hypot(X - ax_, Y - ay_) * (1 + 0.08 * fbm(P[14], X, Y, 8, 2, offset=5.5))
    _a = np.arctan2(X - ax_, Y - ay_)
    H = np.where(_r < aR_ + 14, np.maximum(H, -35 - 2800 * np.clip((_r - aR_ - 1) / 14, 0, 1) ** 0.6), H)
    gap = (np.abs(np.sin(_a - 0.6)) < 0.12) | (np.abs(np.sin(_a + 1.9)) < 0.08)
    H = np.where((_r < aR_ - 1.6), np.minimum(H, -20 - 25 * (1 - _r / aR_)), H)
    H = np.where((np.abs(_r - aR_) <= 1.6) & ~gap, 2.5 + 1.5 * fbm(P[14], X, Y, 2, 2, offset=6.6), H)
# closed desert basin: a raised floor ringed by ranges, sinking to a salt lake
bs = ndimage.gaussian_filter(basin_m.astype(np.float32), 40 / RES)
lowd = np.exp(-((X - D.BASIN_LOW[0]) ** 2 + (Y - D.BASIN_LOW[1]) ** 2) / (2 * 110 ** 2))
H = H + (700 * bs - 520 * lowd * bs) * (H > 0)
# the lake country: each lake sits at its own level, stepping down toward the sea
def lake_sd(mask):
    s_ = (ndimage.distance_transform_edt(mask) - ndimage.distance_transform_edt(~mask)).astype(np.float32) * RES
    s_ = ndimage.map_coordinates(s_, [(y1 - Yw) / RES - 0.5, (Xw - x0) / RES - 0.5], order=1, mode="nearest")
    return s_ + 7 * fbm(P[15], Xw, Yw, 30, 3) + 4 * fbm(P[15], Xw, Yw, 9, 3, offset=3.1) + 1.5 * fbm(P[15], Xw, Yw, 3, 2, offset=7.3)
sdl_all = lake_sd(lake_m)
ring = (sdl_all < -15) & (sdl_all > -45) & (H > 0)
Lv = float(np.percentile(H[ring], 25)) if ring.any() else 150.0     # the main lakes sit at the level of their plain
lk_level = Lv
groups = {}
for polys, off_, nm, _rp in D.LAKES:
    groups.setdefault(off_, []).extend(polys)
carved = np.zeros_like(main); lev_of = {}
for off_ in sorted(groups, reverse=True):                          # highest first; lower lakes cut in afterwards
    lev = max(Lv + off_, 25.0 if off_ < -50 else Lv * 0.5 + off_)
    gm_ = raster(groups[off_], smooth=False); sdl = lake_sd(gm_)
    lev_of[off_] = (lev, gm_)
    near = np.clip(-sdl / 40, 0, 1) ** 0.8
    rim = (sdl > -40) & (sdl <= 0) & (H > 0) & ~carved
    H = np.where(rim, lev + 4 + (np.maximum(H, lev + 4) - lev - 4) * near, H)
    H = np.where(sdl > 0, np.minimum(H, np.maximum(lev - 6 - 4.0 * sdl, max(lev - 220, 8.0))), H)
    carved |= sdl > 0
for (ix, iy, L, W, b) in D.LAKE_ISLES:
    t = math.radians(b); ux, uy = math.sin(t), math.cos(t)
    u = (X - ix) * ux + (Y - iy) * uy; v = -(X - ix) * uy + (Y - iy) * ux
    f = 1 - np.sqrt((u / (L / 2)) ** 2 + (v / (W / 2)) ** 2) ** 1.4 + 0.35 * fbm(P[15], X, Y, 6, 2, offset=8.8)
    ci_, ri_ = int((ix - x0) / RES), int((y1 - iy) / RES)
    lv_ = next((lv for lv, gm_ in lev_of.values() if 0 <= ri_ < NY and 0 <= ci_ < NX and gm_[ri_, ci_]), Lv)
    H = np.where(f > 0, np.maximum(H, lv_ + 20 + 120 * np.clip(f, 0, 1)), H)
# the strait sea: open along its spines, deep in the basins and shallow over the sills between them
wrp = lambda a: ndimage.map_coordinates(a.astype(np.float32), [(y1 - Yw) / RES - 0.5, (Xw - x0) / RES - 0.5], order=1, mode="nearest")
st_in = wrp(strait_in) - wrp(ndimage.distance_transform_edt(~strait).astype(np.float32) * RES)
st_sd = st_in + 3.5 * fbm(P[16], Xw, Yw, 14, 3, offset=5.1) + 2.0 * fbm(P[16], Xw, Yw, 4, 2, offset=1.1)
st_core = (st_sd > 0) | (wrp(thalweg) > 0.5)
st_core &= ~ndimage.binary_dilation(st_isl, iterations=1)
_dd, _di = cKDTree(_st_pts).query(np.stack([X.ravel(), Y.ravel()], 1), k=4, workers=-1)
_wt = 1 / (_dd + 3) ** 2
st_dep = ((_st_dep[_di] * _wt).sum(1) / _wt.sum(1)).reshape(X.shape).astype(np.float32)
st_dep = ndimage.gaussian_filter(st_dep, 10 / RES)
st_floor = -12 - (st_dep - 12) * np.tanh(np.clip(st_sd, 0, None) / 9) * (0.85 + 0.15 * fbm(P[16], Xw, Yw, 20, 2, offset=6.6))
H = np.where(st_core, np.minimum(H, st_floor), H)
# a rift volcano in the Waist: a ring island around a flooded caldera, breached on one side
_cx, _cy, _R, _rh, _rc, _bb = D.STRAIT_CALDERA
_r = np.hypot(X - _cx, Y - _cy); _a = np.degrees(np.arctan2(X - _cx, Y - _cy)) % 360
_br = np.exp(-((((_a - _bb + 180) % 360) - 180) / 22) ** 2)                       # the breach
_ring = _rh * np.exp(-((_r - _rc * 1.35) / (0.3 * _R)) ** 2) * (1 - 0.97 * _br) * (1 + 0.2 * fbm(P[15], X, Y, 3, 2, offset=2.2))
_cone = np.where(_r < _rc, -240 * (1 - (_r / _rc) ** 2) - 20, -60 + _ring - 1900 * np.clip((_r - 0.8 * _R) / 16, 0, 1) ** 0.8)
H = np.where(_r < _R + 12, np.where(_r < _rc * 1.0, np.minimum(H, _cone), np.maximum(H, _cone)), H)
H = np.where((_r >= _rc) & (_r < _R) & (_ring > 30), np.maximum(H, _ring - 20), H)
# rift shoulders: the strait's flanks were lifted as it opened, steeply on the east side
_tree_s = cKDTree(sp)
_d, _i = _tree_s.query(np.stack([X.ravel(), Y.ravel()], 1), workers=-1)
_d = _d.reshape(X.shape); _i = _i.reshape(X.shape)
east = ((X - sp[_i, 0]) * s_nrm[_i, 0] + (Y - sp[_i, 1]) * s_nrm[_i, 1]) > 0
d_edge = ndimage.distance_transform_edt(H > 0).astype(np.float32) * RES
endfade = np.clip(ssp[_i] / 60, 0, 1) * np.clip((ssp[-1] - ssp[_i]) / 40, 0, 1)
hs = np.where(east, D.RIFT_SHOULDER[1], D.RIFT_SHOULDER[0])
ws = np.where(east, 16.0, 26.0)
shoulder = hs * (d_edge / ws) * np.exp(1 - d_edge / ws) * np.exp(-(np.clip(_d - 25, 0, None) / 90) ** 2) * endfade
H = np.where(H > 0, H + shoulder * (0.75 + 0.4 * ridged(P[3], Xw, Yw, 30, 4)), H)
# around the strait sea and the lake country, only the drawn lakes hold water: other hollows (left between the rift
# shoulders and the ranges) are filled with a gentle slope down to their outlet
if MODE == "main":
    wc0, wc1 = int((550 - x0) / RES), int((1250 - x0) / RES); wr0, wr1 = int((y1 - 700) / RES), int((y1 + 250) / RES)
    Hw = H[wr0:wr1, wc0:wc1]; keep = (sdl_all[wr0:wr1, wc0:wc1] > -25) | (Hw <= 0)
    ny_, nx_ = Hw.shape; done_ = keep.copy(); done_[0, :] = done_[-1, :] = True; done_[:, 0] = done_[:, -1] = True
    fil = Hw.copy(); hp = [(float(Hw[r_, c_]), r_, c_) for r_, c_ in zip(*np.nonzero(done_))]
    heapq.heapify(hp)
    while hp:
        h_, r_, c_ = heapq.heappop(hp)
        for dr_, dc_ in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            a_, b_ = r_ + dr_, c_ + dc_
            if 0 <= a_ < ny_ and 0 <= b_ < nx_ and not done_[a_, b_]:
                done_[a_, b_] = True
                v_ = max(float(Hw[a_, b_]), h_ + 0.6)
                fil[a_, b_] = v_; heapq.heappush(hp, (v_, a_, b_))
    H[wr0:wr1, wc0:wc1] = np.where(keep, Hw, fil)
    log("hollows filled", int(((fil - Hw) > 12).sum() * RES * RES), "km2")
# deltas: lobed fans of silt pushed out where the big rivers reach the strait sea
def coast_snap(px_, py_, rad=30.0):
    """Nearest shore cell to a design point, and the bearing (deg) from it out to sea."""
    c0_, c1_ = int((px_ - rad - x0) / RES), int((px_ + rad - x0) / RES); r0_, r1_ = int((y1 - py_ - rad) / RES), int((y1 - py_ + rad) / RES)
    Hs_ = H[r0_:r1_, c0_:c1_]; ld_ = Hs_ > 0
    co_ = ld_ & ndimage.binary_dilation(~ld_)
    Xs_, Ys_ = X[r0_:r1_, c0_:c1_], Y[r0_:r1_, c0_:c1_]
    d_ = np.where(co_, np.hypot(Xs_ - px_, Ys_ - py_), 1e9); i_ = np.unravel_index(np.argmin(d_), d_.shape)
    ax_, ay_ = float(Xs_[i_]), float(Ys_[i_])
    w_ = (~ld_) & (np.hypot(Xs_ - ax_, Ys_ - ay_) < 18)
    vx_, vy_ = float((Xs_[w_] - ax_).mean()), float((Ys_[w_] - ay_).mean())
    return ax_, ay_, math.degrees(math.atan2(vx_, vy_)) % 360
delta_at = []
for (dx_, dy_, db_, dR_) in D.STRAIT_DELTAS:
    dx_, dy_, db_ = coast_snap(dx_, dy_); delta_at.append((dx_, dy_, db_, dR_))
    _r = np.hypot(X - dx_, Y - dy_); _a = np.radians(((np.degrees(np.arctan2(X - dx_, Y - dy_)) - db_ + 180) % 360) - 180)
    _lob = dR_ * (0.72 + 0.28 * np.cos(3.2 * _a + 0.6)) * np.clip(np.cos(_a * 0.8), 0, None) ** 0.4 * (1 + 0.12 * fbm(P[14], X, Y, 3, 2, offset=4.4))
    fan = (_r < _lob) & (np.abs(_a) < 1.7)
    H = np.where(fan, np.maximum(H, 1.5 + 6 * (1 - _r / np.maximum(_lob, 0.1))), H)
    H = np.where((~fan) & (_r < _lob + 8) & (np.abs(_a) < 1.9) & (H < 0), np.maximum(H, -3 - 9 * (_r - _lob)), H)
# a barrier lagoon: a long sand spit closes off a shallow bay, with one inlet
_lx, _ly, _lb, _lL, _lD = D.STRAIT_LAGOON
_lx, _ly, _sb = coast_snap(_lx, _ly); _lb = (_sb + 90) % 360
_t = math.radians(_lb); _ux, _uy = math.sin(_t), math.cos(_t)
_u = (X - _lx) * _ux + (Y - _ly) * _uy; _v = -(X - _lx) * _uy + (Y - _ly) * _ux
_e = (_u / (_lL / 2)) ** 2 + ((_v + _lD * 0.35) / (_lD / 2)) ** 2 + 0.25 * fbm(P[14], X, Y, 4, 2, offset=7.7)
_spit = (_e >= 1.0) & (_e < 1.6) & (_v > -_lD * 0.2) & (np.abs(_u - 0.3 * _lL) > 2.2)
H = np.where(_e < 1.0, np.where(H > -1, -2.5 - 3 * (1 - _e), H), H)
H = np.where(_spit, np.maximum(H, 2.0 + 2 * fbm(P[14], X, Y, 2, 2, offset=1.3)), H)
# keep the Spine's summit near 5,100 m
spz = ridge_env(D.SPINES[0]) > 1200
top = float(H[spz].max())
if top > 5300:
    k_ = (5300 - 600) / (top - 600)
    H = np.where(spz & (H > 600), 600 + (H - 600) * k_, H)

log("combined")

np.savez_compressed(f"stageA_{MODE}.npz", delta_at=np.array(delta_at), lagoon_at=np.array([_lx, _ly, _lb]), lk_level=lk_level, H=H, sdw=sdw, rid=rid, Xw=Xw, Yw=Yw, d_is=d_is, main=main)
if __name__ == "__main__":
    land = H > 0
    sea = np.clip(-H / 3000, 0, 1)
    img = np.where(land[..., None], np.array([226, 210, 160]) * (0.75 + 0.25 * np.clip(H / 2000, 0, 1))[..., None],
                   (np.array([60, 120, 160]) * (1 - sea[..., None]) + np.array([15, 45, 80]) * sea[..., None]))
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((NX // 2, NY // 2) if MODE == "main" else (NX, NY), Image.LANCZOS).save(f"prevA_{MODE}.png")
    log("land km2", int(land.sum() * RES * RES))
