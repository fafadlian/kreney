"""lands6: the base layer of small "lands" that regions, kingdoms, provinces and settlements are built from.

Each working region (regions6) is cut into lands of about TARGET km2. Borders follow natural lines: travel cost is high on
ridges and steep slopes and a little higher across the largest rivers, so lands meet along crests and big rivers.
Islands far from a big coast become lands of their own, or are grouped with nearby islands.

Writes lands_main.npz (lab: land id per 3 km cell, 0 = sea or lake) and lands.json (one record per land)."""
import json
import numpy as np
from scipy import ndimage
from scipy.cluster.vq import kmeans2
from skimage.graph import MCP_Geometric
import climate6 as C

TARGET = 11500.0          # km2, about the size of Montenegro or Jamaica: ~350 lands
CS = 3.0
A = CS * CS

Z = np.load("climate_main.npz"); T = np.load("terrain_main.npz"); K = np.load("climate_classes_main.npz")
RG = json.load(open("regions.json")); REG = np.load("regions_main.npz")["reg"]
X3, Y3, e3 = Z["X3"], Z["Y3"], Z["e3"]
land = Z["l3"] & ~Z["lake"]
ny, nx = land.shape
acc = T["acc"]

g = np.hypot(*np.gradient(ndimage.gaussian_filter(e3, 1.5), CS * 1000))
big_river = land & (acc > np.percentile(acc[land], 99.7))
cost = 1 + 3.0 * np.clip((e3 - 900) / 1800, 0, 1) + 40 * np.clip(g, 0, 0.08) + 5.0 * big_river


def assign(mask, seeds):
    """Give every cell of mask to the seed it can reach most cheaply. seeds: list of (r, c)."""
    rs, cs = np.where(mask)
    r0, r1, c0, c1 = rs.min(), rs.max() + 1, cs.min(), cs.max() + 1
    sub = mask[r0:r1, c0:c1]
    cst = np.where(sub, cost[r0:r1, c0:c1], -1).astype(np.float64)
    best = np.full(sub.shape, np.inf); who = np.zeros(sub.shape, np.int32)
    for k, (r, c) in enumerate(seeds):
        cc, _ = MCP_Geometric(cst).find_costs([(r - r0, c - c0)])
        upd = sub & (cc < best)
        best[upd] = cc[upd]; who[upd] = k + 1
    out = np.zeros(mask.shape, np.int32); out[r0:r1, c0:c1] = who
    return out


def nearest_cell(mask, r, c):
    rs, cs = np.where(mask)
    i = np.argmin((rs - r) ** 2 + (cs - c) ** 2)
    return rs[i], cs[i]


lab = np.zeros((ny, nx), np.int32)
nxt = 1
rng = np.random.default_rng(7)
for ri, reg in enumerate(RG["regions"]):
    rm = (REG == ri + 1) & land
    comp, n = ndimage.label(rm, structure=np.ones((3, 3)))
    if n == 0:
        continue
    sizes = ndimage.sum(rm, comp, range(1, n + 1)) * A
    big = [i + 1 for i in range(n) if sizes[i] >= 0.6 * TARGET]
    if not big:   # an island region: its largest piece counts as big
        big = [int(np.argmax(sizes)) + 1]
    for b in big:
        m = comp == b
        k = max(1, int(round(sizes[b - 1] / TARGET)))
        if k == 1:
            lab[m] = nxt; nxt += 1; continue
        rs, cs = np.where(m)
        pts = np.c_[rs, cs].astype(float)
        cen, _ = kmeans2(pts, k, minit="++", seed=rng)
        seeds = [nearest_cell(m, r, c) for r, c in cen]
        for _ in range(2):   # Lloyd steps in travel-cost space
            w = assign(m, seeds)
            seeds = []
            for j in range(1, k + 1):
                mm = w == j
                if mm.any():
                    r, c = ndimage.center_of_mass(mm)
                    seeds.append(nearest_cell(mm, r, c))
        w = assign(m, seeds)
        for j in range(1, len(seeds) + 1):
            mm = w == j
            if mm.any():
                lab[mm] = nxt; nxt += 1
    # small pieces: hug a big coast within 40 km, or group with nearby small islands
    small = [i + 1 for i in range(n) if i + 1 not in big]
    bigmask = np.isin(comp, big)
    groups = []   # [cy, cx, area, [comp ids]]
    for s in sorted(small, key=lambda s: -sizes[s - 1]):
        m = comp == s
        ring = ndimage.binary_dilation(m, iterations=int(40 / CS)) & bigmask
        if ring.any():
            lab[m] = np.bincount(lab[ring]).argmax(); continue
        r, c = ndimage.center_of_mass(m)
        for gp in groups:
            if np.hypot(gp[0] - r, gp[1] - c) * CS < 220 and gp[2] + sizes[s - 1] < 1.5 * TARGET:
                gp[3].append(s); gp[2] += sizes[s - 1]; break
        else:
            groups.append([r, c, sizes[s - 1], [s]])
    for gp in groups:
        lab[np.isin(comp, gp[3])] = nxt; nxt += 1

# merge slivers (< 25% of target) on the big land masses into the neighbour they share most border with
for _ in range(3):
    ids, cnt = np.unique(lab[lab > 0], return_counts=True)
    for i, c in zip(ids, cnt):
        if c * A >= 0.25 * TARGET:
            continue
        m = lab == i
        rg = REG[m][0]
        ring = ndimage.binary_dilation(m) & ~m & (lab > 0) & (REG == rg)
        if ring.any():
            lab[m] = np.bincount(lab[ring]).argmax()

# tiny island lands (under 15% of target) join the nearest bigger land of their region
for _ in range(2):
    ids, cnt = np.unique(lab[lab > 0], return_counts=True)
    area = dict(zip(ids, cnt * A))
    cen = {i: ndimage.center_of_mass(lab == i) for i in ids}
    rof = {i: int(np.bincount(REG[lab == i]).argmax()) for i in ids}
    for i in ids:
        if area[i] >= 0.15 * TARGET:
            continue
        cand = [j for j in ids if j != i and rof[j] == rof[i] and area[j] >= 0.15 * TARGET]
        if not cand:
            continue
        j = min(cand, key=lambda j: (cen[j][0] - cen[i][0]) ** 2 + (cen[j][1] - cen[i][1]) ** 2)
        lab[lab == i] = j; area[j] += area[i]

# renumber north to south, west to east within each region
ids = [i for i in np.unique(lab) if i > 0]
cent = {i: ndimage.center_of_mass(lab == i) for i in ids}
regof = {i: int(np.bincount(REG[lab == i]).argmax()) for i in ids}
order = sorted(ids, key=lambda i: (regof[i], round(cent[i][0] / 60), cent[i][1]))
new = np.zeros(nxt + 1, np.int32)
for k, i in enumerate(order, start=1):
    new[i] = k
lab = new[lab]
import os
if os.environ.get('KEEP_LANDS'):                      # refresh traits only, keep the land borders and ids
    lab = np.load('lands_main.npz')['lab'].astype(np.int32)

# traits of each land
sea = ~Z["l3"]
coast = land & ndimage.binary_dilation(sea, structure=np.ones((3, 3)))
comp_all, _ = ndimage.label(land, structure=np.ones((3, 3)))
csize = ndimage.sum(land, comp_all, range(1, comp_all.max() + 1)) * A
recs = []
for k in range(1, lab.max() + 1):
    m = lab == k
    e = e3[m]; a = m.sum() * A
    r, c = ndimage.center_of_mass(m)
    rr, cc = nearest_cell(m, r, c)
    kop = np.bincount(K["kop"][m], minlength=40); kop[0] = 0
    bio = np.bincount(K["bio"][m], minlength=20); bio[0] = 0
    on_big = csize[np.bincount(comp_all[m]).argmax() - 1] > 200000
    coast_share = coast[m].sum() / m.sum()
    rel = float(np.percentile(e, 95) - np.percentile(e, 5))
    em = float(e.mean())
    if em > 1500 or (np.percentile(e, 90) > 2500 and em > 900):
        relief = "mountains"
    elif em > 700 or rel > 1200:
        relief = "highlands" if em > 700 else "hills"
    elif rel > 450:
        relief = "hills"
    else:
        relief = "lowland" if em < 300 else "plateau"
    setting = "island" if not on_big else ("coast" if coast_share > 0.02 else "inland")
    b = C.BIOMES[int(bio.argmax()) - 1][0]; kp = C.KOPPEN[int(kop.argmax()) - 1][0]
    Pann = float(K["Pann"][m].mean()); Tann = float(K["Tann"][m].mean())
    desc = f"{'Island' if setting == 'island' else ('Coastal' if setting == 'coast' else 'Inland')} {relief}, {b.lower()}, {int(round(Pann, -1))} mm rain a year"
    recs.append(dict(id=k, region=RG["regions"][regof_k - 1]["name"] if (regof_k := int(np.bincount(REG[m]).argmax())) else "",
                     area_km2=int(round(a, -2)), x_km=round(float(X3[rr, cc]), 1), y_km=round(float(Y3[rr, cc]), 1),
                     elev_mean_m=int(round(em, -1)), elev_max_m=int(round(float(e.max()), -1)), relief=relief, setting=setting,
                     koppen=kp, biome=b, rain_mm=int(round(Pann, -1)), temp_mean_c=round(Tann, 1),
                     temp_jan_c=round(float(K["Tjan"][m].mean()), 1), temp_jul_c=round(float(K["Tjul"][m].mean()), 1),
                     description=desc))
np.savez_compressed("lands_main.npz", lab=lab.astype(np.int16))
json.dump({"target_km2": TARGET, "lands": recs}, open("lands.json", "w"), indent=1)
ar = np.array([r["area_km2"] for r in recs])
print("lands", len(recs), "median", int(np.median(ar)), "min", ar.min(), "max", ar.max())
from collections import Counter
print(Counter(r["region"] for r in recs))
print(Counter(r["relief"] for r in recs), Counter(r["setting"] for r in recs))
