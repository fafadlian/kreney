"""Kreney climate products: Koppen-Geiger zones, natural biomes, climate charts for key regions.

Run after render6 (main mode).  Reads climate_main.npz and terrain_main.npz, writes:
  climate_classes_main.npz          class grids and seasonal fields for export_kit
  climate_sites.json                monthly normals for the key regions
  ../atlas/kreney_climate.webp      Koppen map      ../atlas/kreney_biomes.webp   biome map
  ../atlas/kreney_climographs.webp  climate charts
"""
import json, math
import numpy as np
from PIL import Image
from scipy import ndimage
import climate6 as C
import design6 as D

Z = np.load("climate_main.npz")
Tm = Z["Tm"].astype(np.float32); Pm = Z["Pm"].astype(np.float32)
l3, e3, lake, ice3, X3, Y3, alat, bas3 = Z["l3"], Z["e3"], Z["lake"], Z["ice3"], Z["X3"], Z["Y3"], Z["alat"], Z["bas3"]
ny, nx = l3.shape; CS = 3.0
land = l3 & ~lake
MAP = Pm.sum(0)
kop = C.koppen(Tm, Pm, land)
coast_d = ndimage.distance_transform_edt(l3).astype(np.float32) * CS
salt = lake & bas3 & (MAP < 300)
bio = C.biomes(Tm, Pm, kop, land, e3, coast_d, alat, salt, ice3)
# lakes keep their own class (0 in both grids); a 3x3 majority pass removes single-cell speckle
def majority(a, mask):
    out = a.copy()
    n = int(a.max()) + 1
    cnt = np.stack([ndimage.uniform_filter((a == i).astype(np.float32), 3) for i in range(n)])
    best = cnt.argmax(0).astype(a.dtype)
    sole = cnt.max(0) < 0.34
    out = np.where(mask & ~sole & (best > 0), best, a)
    return out
kop = majority(kop, land); bio = majority(bio, land)
np.savez_compressed("climate_classes_main.npz", kop=kop, bio=bio, Tjan=Tm[0], Tjul=Tm[6], Tann=Tm.mean(0),
                    Psum=Pm[C.SUMMER].sum(0), Pwin=Pm[C.WINTER].sum(0), Pann=MAP, land=land, lake=lake)

# ------------------------------------------------------------------ maps (same frame as the density map)
H = np.load("terrain_main.npz")["H"]
Hs = np.asarray(Image.fromarray(H.astype(np.float32)).resize((nx * 3 // 2, ny * 3 // 2), Image.BILINEAR))
gy, gx = np.gradient(Hs, 2000.0)
hs = np.clip((-gx * 0.7 + gy * 0.7 + 1) / np.sqrt(gx * gx + gy * gy + 1), 0.3, 1.3)
def class_map(cls, pal, path):
    big = np.asarray(Image.fromarray(cls).resize((nx * 3 // 2, ny * 3 // 2), Image.NEAREST))
    lk = np.asarray(Image.fromarray(lake.astype(np.uint8) * 255).resize((nx * 3 // 2, ny * 3 // 2), Image.NEAREST)) > 127
    ld = np.asarray(Image.fromarray(l3.astype(np.uint8) * 255).resize((nx * 3 // 2, ny * 3 // 2), Image.NEAREST)) > 127
    lut = np.array([(14, 42, 62)] + [c for c in pal], np.float32)
    img = lut[big] * (0.62 + 0.38 * hs[..., None])
    img = np.where((lk & ld)[..., None], np.array([86, 150, 184], np.float32), img)
    img = np.where((~ld)[..., None], np.array([14, 42, 62], np.float32), img)
    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(path, quality=88)
class_map(kop, [c[2] for c in C.KOPPEN], "../atlas/kreney_climate.webp")
class_map(bio, [c[2] for c in C.BIOMES], "../atlas/kreney_biomes.webp")

# ------------------------------------------------------------------ key regions: monthly normals and climate charts
SITES = [  # (name, sketch px or (lon, lat), max height for the station, note)
    ("North Gulf", (62.4, -28.0), 300), ("Breadbasket plains", (61.27, -30.13), 900), ("Cradle lands", (68.23, -31.6), 900),
    ("Desert basin", D.BASIN_LOW, 900), ("Copper hills", ((760 - 1150) * D.KPX, (760 - 612) * D.KPX), 3000),
    ("Lake country", (70.86, -33.87), 900), ("Strait and eastern range", (75.6, -33.0), 600), ("East coast", (77.5, -30.5), 400),
    ("Tropical north-east", (74.9, -24.29), 300), ("Northern islands", D.BIG_ISLANDS[0][:2], 400),
    ("Channel islands", (67.5, -39.3), 400), ("Southern island, north", (70.0, -40.8), 500),
    ("Southern island, south", (72.5, -46.0), 500), ("Fjord islands", (D.FJORD_ISLANDS[1][0] - 45 * 0.53, D.FJORD_ISLANDS[1][1] - 45 * 0.848), 400),
    ("South-west microcontinent", D.BIG_ISLANDS[-2][:2], 400), ("Far-south plateau islands", (75.0, -48.5), 400),
]
from pyproj import Transformer
_inv = Transformer.from_crs("EPSG:4326", f"+proj=aeqd +lat_0={D.CENTER[1]} +lon_0={D.CENTER[0]} +R=6371000 +units=m", always_xy=True)
_fwd = Transformer.from_crs(f"+proj=aeqd +lat_0={D.CENTER[1]} +lon_0={D.CENTER[0]} +R=6371000 +units=m", "EPSG:4326", always_xy=True)
sites = []
for name, p, hmax in SITES:
    if abs(p[0]) < 180 and abs(p[1]) < 90 and isinstance(p[0], float) and abs(p[0]) > 40:    # lon/lat
        x, y = _inv.transform(p[0], p[1]); x /= 1000; y /= 1000
    else:
        x, y = p
    ok = land & (e3 < hmax) & (e3 > 0)
    d = np.where(ok, (X3 - x) ** 2 + (Y3 - y) ** 2, 1e18); i = np.unravel_index(d.argmin(), d.shape)
    lon, lat = _fwd.transform(float(X3[i]) * 1000, float(Y3[i]) * 1000)
    t = Tm[:, i[0], i[1]]; pr = Pm[:, i[0], i[1]]
    sites.append(dict(name=name, lon=round(lon, 2), lat=round(lat, 2), x_km=round(float(X3[i]), 1), y_km=round(float(Y3[i]), 1),
                      elev_m=int(round(float(e3[i]), -1)), koppen=C.KOPPEN[kop[i] - 1][0] if kop[i] else "",
                      biome=C.BIOMES[bio[i] - 1][0] if bio[i] else "", T=[round(float(v), 1) for v in t], P=[int(round(float(v))) for v in pr]))
json.dump(sites, open("climate_sites.json", "w"), indent=1)

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
fig, axs = plt.subplots(4, 4, figsize=(16, 13), facecolor="#0a2132")
order = [6, 7, 8, 9, 10, 11, 0, 1, 2, 3, 4, 5]                 # Jul..Jun, so summer sits in the middle
lbl = [C.MONTHS[m][0] for m in order]
for ax, s in zip(axs.ravel(), sites):
    ax.set_facecolor("#0f2c40")
    P = np.array(s["P"])[order]; T = np.array(s["T"])[order]
    ax.bar(range(12), P, color="#6fb3d8", width=0.75)
    ax.set_ylim(0, max(300, P.max() * 1.15)); ax.tick_params(colors="#a7bcc8", labelsize=8)
    ax.set_xticks(range(12)); ax.set_xticklabels(lbl)
    for sp in ax.spines.values(): sp.set_color("#ffffff22")
    a2 = ax.twinx(); a2.plot(range(12), T, color="#ffc94d", lw=2.2, marker="o", ms=3)
    a2.set_ylim(-15, 35); a2.tick_params(colors="#ffc94d", labelsize=8)
    for sp in a2.spines.values(): sp.set_color("#ffffff22")
    a2.axhline(0, color="#ffffff33", lw=0.8)
    ax.set_title(f"{s['name']}\n{s['koppen']} · {sum(s['P'])} mm · {np.mean(s['T']):.1f} °C · {s['elev_m']} m",
                 color="#eaf2f6", fontsize=9.5, loc="left")
for ax in axs.ravel()[len(sites):]:
    ax.axis("off")
fig.text(0.01, 0.005, "Bars: rain per month (mm, left axis). Line: mean temperature (°C, right axis). Months run July to June, so the southern summer sits in the middle.",
         color="#a7bcc8", fontsize=9)
fig.tight_layout(rect=(0, 0.02, 1, 1))
fig.savefig("climographs.png", dpi=90, facecolor=fig.get_facecolor())
Image.open("climographs.png").convert("RGB").save("../atlas/kreney_climographs.webp", quality=88)

A = CS * CS
stats = {"koppen": {}, "biomes": {}}
for i, (c, n, _) in enumerate(C.KOPPEN):
    s = float((kop == i + 1).sum() * A)
    if s: stats["koppen"][c] = round(s, -2)
for i, (n, _, _) in enumerate(C.BIOMES):
    s = float((bio == i + 1).sum() * A)
    if s: stats["biomes"][n] = round(s, -2)
json.dump(stats, open("climate_stats.json", "w"), indent=1)
print("koppen", len(stats["koppen"]), "biomes", len(stats["biomes"]), "sites", len(sites))
for s in sites:
    print(f"{s['name']:28s} {s['elev_m']:5d} m {s['koppen']:4s} {sum(s['P']):5d} mm Jan {s['T'][0]:5.1f} Jul {s['T'][6]:5.1f}  {s['biome']}")
