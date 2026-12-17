"""Compose site/index.html for Kreney v6: continent-scale map from the numbered sketch, overview to Antarctica, sections, globe."""
import json, math
from html import escape as esc
import design6 as D

O = json.load(open("overlay6.json"))
S, L = O["stats"], O["labels"]
fmt = lambda n: f"{int(round(n)):,}"
SCALE = 1.0          # km per SVG unit; set per map below


def P(x, y):
    return f"{x / SCALE:.1f} {-y / SCALE:.1f}"


def text(x, y, s, cls, size=18, anchor="middle", rot=None, dy=0):
    X, Y = x / SCALE, -y / SCALE + dy
    tr = f' transform="rotate({rot} {X:.1f} {Y:.1f})"' if rot is not None else ""
    return f'<text x="{X:.1f}" y="{Y:.1f}" class="{cls}" font-size="{size}" text-anchor="{anchor}"{tr}>{esc(s)}</text>'


def badge(x, y, n, r=15):
    X, Y = x / SCALE, -y / SCALE
    return (f'<g class="badge"><circle cx="{X:.1f}" cy="{Y:.1f}" r="{r}"/>'
            f'<text x="{X:.1f}" y="{Y + r * 0.36:.1f}" font-size="{r * 1.15:.1f}" text-anchor="middle">{n}</text></g>')


def smooth(pts, n=3):
    for _ in range(n):
        out = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            out += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]), (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
        out.append(pts[-1]); pts = out
    return pts


def teeth(line, side, step=46, base=13, h=12):
    out, carry = [], step / 2
    for (ax, ay), (bx, by) in zip(line, line[1:]):
        seg = math.hypot(bx - ax, by - ay); ux, uy = (bx - ax) / seg, (by - ay) / seg
        nx_, ny_ = (-uy, ux) if side == "left" else (uy, -ux)
        t = carry
        while t < seg:
            cx, cy = ax + ux * t, ay + uy * t
            out.append(f"M{P(cx - ux * base / 2, cy - uy * base / 2)}L{P(cx + ux * base / 2, cy + uy * base / 2)}L{P(cx + nx_ * h, cy + ny_ * h)}Z")
            t += step
        carry = t - seg
    return "".join(out)


def graticule(g, ext, size, lonlabels=True):
    x0, x1, y0, y1 = ext
    m = 60 * SCALE
    out = ['<g class="grat">']
    for ln in g:
        pts = [p for p in ln["p"] if x0 - 80 < p[0] < x1 + 80 and y0 - 80 < p[1] < y1 + 80]
        if len(pts) >= 2:
            out.append('<path d="M' + "L".join(P(*p) for p in pts) + '"/>')
    out.append("</g>")
    for ln in g:
        if ln["k"] == "lat":
            c = [p for p in ln["p"] if x0 < p[0] < x0 + m]
            if c and y0 + m < c[0][1] < y1 - m:
                out.append(text(x0 + 12 * SCALE, c[0][1], ln["t"], "gl", size, "start", dy=-6))
        elif lonlabels:
            c = [p for p in ln["p"] if y0 < p[1] < y0 + m]
            if c and x0 + 2 * m < c[0][0] < x1 - 2 * m:
                out.append(text(c[0][0] + 7 * SCALE, y0 + 14 * SCALE, ln["t"], "gl", size, "start"))
    return out


def volcano(x, y, s=1.0):
    X, Y = x / SCALE, -y / SCALE
    return f'<path class="volc" d="M{X - 11 * s:.1f} {Y + 7 * s:.1f}l{7 * s:.1f} {-13 * s:.1f}h{8 * s:.1f}l{7 * s:.1f} {13 * s:.1f}z"/>'


def plates():
    g = []
    k = SCALE
    for line, side in ((O["trench_w"], "left"), (O["trench_sw"], "left")):
        g.append('<path class="trench" d="M' + "L".join(P(*p) for p in smooth(line, 2)) + '"/>')
        g.append(f'<path class="teeth" d="{teeth(smooth(line, 2), side, 46 * k, 13 * k, 12 * k)}"/>')
    for sg in O["rift"]:
        g.append('<path class="rift" d="M' + "L".join(P(*p) for p in sg) + '"/>')
    for tf in O["rift_tf"]:
        g.append('<path class="tf" d="M' + "L".join(P(*p) for p in tf) + '"/>')
    rx, ry = O["rift_junction"]
    g.append(f'<circle class="junc" cx="{rx / SCALE:.1f}" cy="{-ry / SCALE:.1f}" r="7"/>')
    jx, jy = O["junction"]
    g.append(f'<circle class="junc" cx="{jx / SCALE:.1f}" cy="{-jy / SCALE:.1f}" r="9"/>')
    return g


K = D.k
# ---------------------------------------------------------------- main map (1 SVG unit = 2.6 km so text reads at a normal size)
SCALE = 2.6
x0, x1, y0, y1 = O["ext_main"]
g = graticule(O["grat_main"], O["ext_main"], 17) + plates()
widths = [1.1, 1.8, 2.6, 3.5]
g.append(f'<g class="riv" transform="scale({1 / SCALE:.5f})">' + "".join(
    f'<path d="{d}" stroke-width="{w * SCALE:.2f}"/>' for d, w in zip(O["rivers"], widths)) + "</g>")
g.append('<path class="route" d="M' + "L".join(P(*p) for p in O["route"]) + '"/>')
px, py = L["peak"]
g.append(f'<path class="peak" d="M{px / SCALE:.1f} {-py / SCALE - 14:.1f}l12 21h-24z"/>')
for vx, vy in L["spv"] + L["arcs"] + O["rift_volc"] + O["hot_chain"][:1]:
    g.append(volcano(vx, vy, 0.95))
hx, hy = L["hotspot"]
g.append(volcano(hx, hy, 1.3))
g.append(f'<path class="smoke" d="M{hx / SCALE:.1f} {-hy / SCALE - 11:.1f}c-7 -8 7 -12 0 -21c-5 -7 5 -11 2 -17"/>')
mx, my = L["mouth"]
g.append(f'<circle class="city" cx="{mx / SCALE:.1f}" cy="{-my / SCALE:.1f}" r="6"/>')
for name, (gx, gy) in O["gates"].items():
    g.append(f'<circle class="gate" cx="{gx / SCALE:.1f}" cy="{-gy / SCALE:.1f}" r="8"/>')
wg, eg = O["gates"]["West gate"], O["gates"]["East gate"]
n = {k_: K(v) for k_, v in {"gulf": (925, 330), "alps": (575, 470), "arm": (880, 628), "sea": (1330, 425), "lake": (1300, 690),
                            "cradle": (1205, 540), "desert": (838, 712), "farm": (890, 470), "trop": (1478, 228), "strait": (1612, 640),
                            "south": (1330, 1010), "fjord": (905, 1175), "chan": (1250, 885), "afr": (330, 470), "aus": (1900, 250),
                            "ant": (560, 1395), "ocean": (1900, 1330), "arc": (345, 1065), "srange": (1560, 1172)}.items()}
T = [
    (*n["gulf"], "North Gulf", "sea", 30, "middle", None),
    (n["alps"][0], n["alps"][1], "NORTHERN KRENEYAN ALPS", "rng", 25, "middle", -80),
    (n["arm"][0], n["arm"][1] + 10, "Alps · eastern arm", "rngs", 15, "middle", -12),
    (px + 14 * SCALE, py - 3 * SCALE, f"Highest peak · {fmt(S['peak'])} m", "pt", 17, "start", None),
    (*n["sea"], "Inland Sea", "sea", 32, "middle", None),
    (n["sea"][0], n["sea"][1] - 17 * SCALE, f"{fmt(S['inland_sea'])} km²", "seas", 14, "middle", None),
    (n["lake"][0], n["lake"][1] + 10, "Lake country", "sea", 24, "middle", None),
    (n["lake"][0], n["lake"][1] - 15 * SCALE, f"{fmt(S['lake'])} km², fresh", "seas", 13, "middle", None),
    (*n["strait"], "The Strait", "seas", 17, "middle", -70),
    (n["cradle"][0], n["cradle"][1] + 8, "Cradle lands", "reg", 25, "middle", None),
    (n["cradle"][0], n["cradle"][1] - 17 * SCALE, "rivers into the Inland Sea", "regs", 14, "middle", None),
    (n["desert"][0], n["desert"][1] + 8, "Desert basin", "reg", 27, "middle", None),
    (n["desert"][0], n["desert"][1] - 17 * SCALE, "closed, ringed by mountains", "regs", 14, "middle", None),
    (n["farm"][0], n["farm"][1] + 8, "Breadbasket plains", "reg", 25, "middle", None),
    (n["farm"][0], n["farm"][1] - 17 * SCALE, "monsoon rain off the gulf", "regs", 14, "middle", None),
    (n["trop"][0], n["trop"][1], "Tropical north-east", "reg", 22, "middle", -62),
    (*n["south"], "SOUTHERN ISLAND", "part", 34, "middle", None),
    (n["fjord"][0], n["fjord"][1], "Fjord islands", "chain", 19, "middle", -33),
    (*n["chan"], "Main channel", "sea", 22, "middle", 4),
    (wg[0] + 12 * SCALE, wg[1] - 20 * SCALE, f"West gate · {fmt(S['gate_w']['West gate'])} km", "gt", 16, "start", None),
    (eg[0] + 4 * SCALE, eg[1] + 16 * SCALE, f"East gate · {fmt(S['gate_w']['East gate'])} km", "gt", 16, "middle", None),
    (hx + 16 * SCALE, hy - 3 * SCALE, f"Active volcano · {fmt(S['hotspot'])} m", "pt", 16, "start", None),
    (hx + 16 * SCALE, hy - 19 * SCALE, "hotspot, far from the sea road", "vsub", 14, "start", None),
    (n["arc"][0], n["arc"][1], "hotspot chain", "vlab", 17, "middle", 38),
    (*n["afr"], "African plate", "plate", 24, "middle", -90),
    (*n["aus"], "Australian plate", "plate", 24, "middle", None),
    (*n["ant"], "Antarctic plate", "plate", 24, "middle", None),
    (O["trench_w"][1][0] - 12 * SCALE, O["trench_w"][1][1] - 60, "trench", "tr", 14, "middle", -86),
    (O["trench_sw"][3][0] - 12 * SCALE, O["trench_sw"][3][1] - 10 * SCALE, "trench", "tr", 14, "middle", 42),
    (O["axis"][4][0], O["axis"][4][1] - 10 * SCALE, "young rift", "co", 14, "middle", 0),
    (O["junction"][0] - 10 * SCALE, O["junction"][1] - 6 * SCALE, "Triple junction", "tj", 14, "end", None),
    (*n["ocean"], "Southern Indian Ocean", "ocean", 30, "middle", None),
    (-1560, -110, "Sea road from the Cape", "rt", 14, "middle", -2),
    (x0 + 8 * SCALE, -60, f"← Cape Town {fmt(S['dist']['Cape Town'])} km", "edge", 14, "start", None),
    (x1 - 8 * SCALE, 380, f"Perth {fmt(S['dist']['Perth'])} km →", "edge", 14, "end", None),
    (O["labels"]["chain"][0][0] - 10, y0 + 12 * SCALE, "↓ plateau islands to Antarctica", "seas", 14, "end", None),
]
for t in T:
    g.append(text(*t))
# numbered badges that match the sketch
for num, (bx, by) in [(1, K((925, 268))), (2, K((610, 330))), (3, K((1330, 365))), (4, K((1440, 755))), (5, K((1205, 485))),
                      (6, K((838, 662))), (7, K((890, 418))), (8, K((1530, 170)))]:
    g.append(badge(bx, by, num, 13))
sx, sy = x0 + 60, y0 + 90
u = 250 / SCALE
g.append(f'<g class="scale"><rect x="{sx / SCALE:.1f}" y="{-sy / SCALE:.1f}" width="{u:.1f}" height="6"/><rect x="{sx / SCALE + u:.1f}" y="{-sy / SCALE:.1f}" width="{u:.1f}" height="6" class="w"/>'
         f'<text x="{sx / SCALE:.1f}" y="{-sy / SCALE - 10:.1f}" font-size="16">0</text><text x="{sx / SCALE + u:.1f}" y="{-sy / SCALE - 10:.1f}" font-size="16" text-anchor="middle">250</text>'
         f'<text x="{sx / SCALE + 2 * u:.1f}" y="{-sy / SCALE - 10:.1f}" font-size="16" text-anchor="middle">500 km</text></g>')
main_svg = "\n".join(g)
main_vb = f"{x0 / SCALE:.1f} {-y1 / SCALE:.1f} {(x1 - x0) / SCALE:.1f} {(y1 - y0) / SCALE:.1f}"
main_img = f'<image href="kreney_relief.webp" x="{x0 / SCALE:.1f}" y="{-y1 / SCALE:.1f}" width="{(x1 - x0) / SCALE:.1f}" height="{(y1 - y0) / SCALE:.1f}" preserveAspectRatio="none"/>'

# ---------------------------------------------------------------- overview map (1 SVG unit = 7.5 km)
SCALE = 7.5
X0, X1, Y0, Y1 = O["ext_over"]
g = graticule(O["grat_over"], O["ext_over"], 15, lonlabels=False)
g.append(f'<g class="riv" transform="scale({1 / SCALE:.5f})">' + "".join(
    f'<path d="{d}" stroke-width="{w * SCALE:.2f}"/>' for d, w in zip(O["rivers_over"], [1.0, 1.8])) + "</g>")
g.append('<path class="route" style="stroke-width:1.8;stroke-dasharray:7 5" d="M' + "L".join(P(*p) for p in O["route"]) + '"/>')
for line in O["territory"]:
    g.append('<path class="terr" style="stroke-width:1.8;stroke-dasharray:8 6" d="M' + "L".join(P(*p) for p in line) + '"/>')
ch = L["chain"]
volc_i = [i for i, c in enumerate(D.SOUTH_CHAIN) if c[6]][0]
g.append(volcano(*ch[volc_i], 0.7))
g.append(volcano(hx, hy, 0.7))
lx, ly = ch[-1]
T2 = [
    (-1350, 1380, "Kreney", "part", 30, "middle", None),
    (ch[volc_i][0] + 110, ch[volc_i][1] - 20, "active volcano", "pt", 13, "start", None),
    (ch[3][0] + 120, ch[3][1] + 40, "Plateau islands", "seas", 15, "start", None),
    (ch[3][0] + 120, ch[3][1] - 90, "on a raised sea floor", "seas", 12, "start", None),
    (lx - 70, ly - 120, f"Strait · about {fmt(S['gap'])} km", "gt", 14, "end", None),
    (950, -3870, "Kreney Antarctic Territory", "terrl", 14, "middle", None),
    (-350, -3900, "Antarctica", "ant", 18, "middle", None),
    (-1300, -2300, "Southern Indian Ocean", "ocean", 16, "middle", None),
]
for t in T2:
    g.append(text(*t))
sx, sy = X0 + 150, -2950
u = 500 / SCALE
g.append(f'<g class="scale"><rect x="{sx / SCALE:.1f}" y="{-sy / SCALE:.1f}" width="{u:.1f}" height="4"/><rect x="{sx / SCALE + u:.1f}" y="{-sy / SCALE:.1f}" width="{u:.1f}" height="4" class="w"/>'
         f'<text x="{sx / SCALE:.1f}" y="{-sy / SCALE - 8:.1f}" font-size="13">0</text><text x="{sx / SCALE + u:.1f}" y="{-sy / SCALE - 8:.1f}" font-size="13" text-anchor="middle">500</text>'
         f'<text x="{sx / SCALE + 2 * u:.1f}" y="{-sy / SCALE - 8:.1f}" font-size="13" text-anchor="middle">1,000 km</text></g>')
over_svg = "\n".join(g)
over_vb = f"{X0 / SCALE:.1f} {-Y1 / SCALE:.1f} {(X1 - X0) / SCALE:.1f} {(Y1 - Y0) / SCALE:.1f}"
over_img = f'<image href="kreney_overview.webp" x="{X0 / SCALE:.1f}" y="{-Y1 / SCALE:.1f}" width="{(X1 - X0) / SCALE:.1f}" height="{(Y1 - Y0) / SCALE:.1f}" preserveAspectRatio="none"/>'

regs = O["regions"]; mxp = max(r["pop"] for r in regs)
rows = "".join(f'<div class="row"><span class="nm">{esc(r["name"])}</span><i style="--w:{r["pop"] / mxp * 100:.0f}%"></i>'
               f'<span class="v"><b>{r["pop"]:.0f}M</b> · {fmt(r["dens"])}/km²</span></div>' for r in regs)
basin = next(r for r in regs if r["name"].startswith("Desert"))

import climate6 as CLM
CST = json.load(open("climate_stats.json"))
_kt = sum(CST["koppen"].values()); _bt = sum(CST["biomes"].values())
_hex = lambda c: "#%02x%02x%02x" % c
kop_key = "".join(f'<span><i style="background:{_hex(col)}"></i>{c} {esc(n.lower() if c not in ("ET", "EF") else n.lower())} · {CST["koppen"][c] / _kt * 100:.0f}%</span>'
                  for c, n, col in CLM.KOPPEN if CST["koppen"].get(c, 0) / _kt >= 0.003)
bio_key = "".join(f'<span title="{esc(d)}"><i style="background:{_hex(col)}"></i>{esc(n)} · {max(1, round(CST["biomes"][n] / _bt * 100))}%</span>'
                  for n, d, col in CLM.BIOMES if n in CST["biomes"])
_share = lambda keys: sum(CST["koppen"].get(k, 0) for k in keys) / _kt * 100
tpl = open("page_template6.html").read()
rep = {
    "{{MAIN_VB}}": main_vb, "{{MAIN_IMG}}": main_img, "{{MAIN_SVG}}": main_svg,
    "{{OVER_VB}}": over_vb, "{{OVER_IMG}}": over_img, "{{OVER_SVG}}": over_svg, "{{ROWS}}": rows,
    "{{LAND}}": f"{S['land'] / 1e6:.1f} million", "{{MAIN}}": f"{S['parts']['main'] / 1e6:.2f}M", "{{SECOND}}": f"{S['parts']['second'] / 1e6:.2f}M",
    "{{CHAIN}}": f"{(S['parts']['chain'] + S['far_south']) / 1e6:.2f}M", "{{PEAK}}": fmt(S["peak"]), "{{HOT}}": fmt(S["hotspot"]),
    "{{ARC}}": fmt(S["arc_max"]), "{{SEA}}": fmt(S["inland_sea"]), "{{DESERT}}": fmt(S["desert"]), "{{FARM}}": fmt(S["breadbasket"]),
    "{{BASIN}}": fmt(basin["area"]), "{{LAKE}}": fmt(S["lake"]),
    "{{DENS}}": fmt(S["density"]), "{{PEAKD}}": fmt(S["peak50"]), "{{SAFE}}": fmt(S["safe"]), "{{GAP}}": fmt(S["gap"]),
    "{{WG}}": fmt(S["gate_w"]["West gate"]), "{{EG}}": fmt(S["gate_w"]["East gate"]), "{{TERR}}": fmt(S["territory"]),
    "{{LAT0}}": f"{abs(S['lat_span'][0]):.0f}", "{{LAT1}}": f"{abs(S['lat_span'][1]):.0f}",
    "{{CAPE}}": fmt(S["dist"]["Cape Town"]), "{{PERTH}}": fmt(S["dist"]["Perth"]), "{{MADA}}": fmt(S["dist"]["Madagascar"]),
    "{{KERG}}": fmt(S["dist"]["Kerguelen"]),
    "{{DEEP}}": fmt(S["deep"]), "{{WE}}": fmt(S["span_we"]), "{{NS}}": fmt(S["span_main_ns"]),
    "{{LOWD}}": f"{S['dens_bins'][0]:.0f}", "{{HIGHD}}": f"{sum(S['dens_bins'][3:]):.0f}",
    "{{KOPKEY}}": kop_key, "{{BIOKEY}}": bio_key,
    "{{SH_C}}": f"{_share([k for k in CST['koppen'] if k.startswith('C')]):.0f}", "{{SH_B}}": f"{_share([k for k in CST['koppen'] if k.startswith('B')]):.0f}",
    "{{SH_A}}": f"{_share([k for k in CST['koppen'] if k.startswith('A')]):.0f}", "{{SH_E}}": f"{_share([k for k in CST['koppen'] if k[0] in 'DE']):.0f}",
}
for a, b in rep.items():
    tpl = tpl.replace(a, b)
assert "{{" not in tpl, tpl[tpl.index("{{"):tpl.index("{{") + 40]
open("../atlas/index.html", "w").write(tpl)
print("ok", len(tpl))
