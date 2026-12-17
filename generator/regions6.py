"""Kreney named regions: the working regions everyone refers to (history, climate, population, provinces later).

Each region grows from a few seed points across the land; crossing high ground costs more, so borders tend to
follow mountain crests.  Whole islands join the nearest region seed.  Writes regions_main.npz (region index per
3 km cell) and regions.json (names, seeds, notes).  Edit the seeds to move a border.
"""
import json
import numpy as np
from scipy import ndimage
from skimage.graph import MCP_Geometric
import design6 as D

k = D.k
# name, history key (row of history/09_regions_by_era.csv, or "" if new), colour, seeds in km, note
REGIONS = [
    ("North Gulf", "North Gulf", (230, 160, 80), [(-1000, 900), (-900, 700), (-760, 860), (-700, 1000), (-300, 900), (-220, 1050)],
     "The green lowland and ports around the North Gulf, inside the hook of the Alps, with the north-west lobe."),
    ("Breadbasket plains", "Breadbasket plains", (235, 205, 90), [(-553, 630), (-750, 540), (-400, 520), (-620, 430), (-300, 640)],
     "The open loess plains south of the gulf: grain, herds and horses."),
    ("Copper hills", "Copper hills (Alps' eastern arm)", (190, 120, 90), [(-975, 333), (-827, 314), (-636, 271), (-445, 233), (-300, 185)],
     "The Alps' worn eastern arm between the plains and the desert: herders and copper mines."),
    ("Desert basin and rim", "Desert basin and rim", (240, 210, 160), [(-600, 60), (-800, 100), (-430, 40), (-700, -100), (-350, -60), (-900, -50)],
     "The closed basin, its salt pans and the oases of its rim."),
    ("Northern Kreneyan Alps", "", (200, 200, 215), [(-1170, 975), (-1155, 848), (-1140, 700), (-1120, 520), (-1110, 340), (-1080, 150), (-1060, -20), (-1040, -170), (-1260, 600), (-1220, 250)],
     "The high volcanic range and the narrow west coast below it. Not a row in the history table yet."),
    ("Cradle lands", "Cradle lands", (120, 190, 110), [(117, 466), (-60, 600), (-150, 760), (40, 760), (180, 380), (-150, 420)],
     "The river plains between the North Gulf and the Inland Sea, the Zidho heartland."),
    ("Lake country", "Lake country", (90, 170, 200), [(64, 220), (356, 208), (663, 278), (530, 0), (725, -174), (300, -200), (520, -280), (150, -40), (-100, 120)],
     "The lakes on the rift's western flank and the mainland's south coast."),
    ("Strait and eastern range", "Strait and eastern range", (150, 120, 190), [(780, 520), (860, 380), (900, 220), (700, 650), (600, 820), (950, 640)],
     "The shores of the strait sea and the eastern range above them."),
    ("East coast", "East coast", (110, 150, 210), [(1090, 400), (1060, 200), (1020, 40), (1120, 620), (1380, 610), (1400, 240)],
     "The ocean side of the eastern range, with the East island offshore."),
    ("Tropical north-east", "Tropical north-east", (80, 175, 120), [(800, 1277), (650, 1200), (500, 1120), (350, 1060), (700, 1000)],
     "The peninsula reaching into the tropics, first landfall of the Austronesians."),
    ("Northern islands", "Northern islands", (220, 130, 160), [k((1110, 150)), k((1305, 135)), k((720, 128)), k((1650, 225)), (1000, 1130)],
     "The islands off the north coast."),
    ("Channel islands", "Channel islands", (240, 140, 110), [(-380, -420), (250, -450), (550, -450), (1000, -440), (100, -330), (-150, -330)],
     "The islands of the rift channel between the mainland and the southern island."),
    ("Southern island, north", "Southern island, north", (160, 200, 120), [(200, -600), (600, -560), (1000, -560), (1400, -480), (1600, -400), (1700, -600), (-30, -700)],
     "The southern island north of its central ranges, facing the channel."),
    ("Southern island, south", "Southern island, south", (120, 160, 150), [(300, -1000), (700, -1000), (1050, -1050), (1350, -1000), (1500, -850), (1250, -1250), (1640, -1220)],
     "The cold south of the southern island, beyond the ranges."),
    ("Fjord islands", "Fjord islands", (140, 190, 220), [tuple(c[:2]) for c in D.FJORD_ISLANDS],
     "The broken chain of fjorded mountain islands above the south-west trench."),
    ("South-west microcontinent", "South-west microcontinent", (210, 120, 200), [tuple(c[:2]) for c in D.BIG_ISLANDS if c[6] == "microcontinent"],
     "The microcontinent beyond the trench: first Ishmaelite landfall, later the royal seat."),
    ("Hotspot islands", "Hotspot islands", (250, 110, 90), [tuple(c[:2]) for c in D.HOT_CHAIN] + [tuple(a[:2]) for a in D.ATOLLS],
     "The volcanic islands of the hotspot chain, home of the Pulu-pulu."),
]
LABEL_AT = {"Hotspot islands": (-1650, -560), "Channel islands": (330, -385), "Northern Kreneyan Alps": (-1165, 430, 84)}   # (x km, y km[, rotation deg])
NOT_DRAWN = [("Far-south plateau islands", "south of the main map; drawn from the overview map in the kit"),
             ("Sub-Antarctic islands (Kerguelen, Crozet, Heard)", "real islands outside the terrain model"),
             ("Rodrigues", "a real island in the Mascarenes, far to the north-west")]


def build(l3, e3, X3, Y3, CS=3.0):
    ny, nx = l3.shape
    x0 = float(X3[0, 0] - CS / 2); y1 = float(Y3[0, 0] + CS / 2)
    lab, n = ndimage.label(l3, structure=np.ones((3, 3)))
    sizes = ndimage.sum(l3, lab, range(1, n + 1))
    rc = lambda x, y: (int(np.clip((y1 - y) / CS, 0, ny - 1)), int(np.clip((x - x0) / CS, 0, nx - 1)))
    def comp_at(x, y):
        r, c = rc(x, y)
        if lab[r, c]:
            return lab[r, c]
        d = np.where(l3, (X3 - x) ** 2 + (Y3 - y) ** 2, 1e18); i = np.unravel_index(d.argmin(), d.shape)
        return lab[i]
    mainland = comp_at(0, 500); southern = comp_at(800, -800)
    # travel cost: plains are cheap, high ranges expensive, so borders follow crests
    g = np.hypot(*np.gradient(ndimage.gaussian_filter(e3, 1.5), CS * 1000))
    cost = 1 + 3.0 * np.clip((e3 - 900) / 1800, 0, 1) + 40 * np.clip(g, 0, 0.08)
    out = np.zeros((ny, nx), np.uint8)
    ISL = {"Northern islands", "Channel islands", "Fjord islands", "South-west microcontinent", "Hotspot islands"}
    for comp in (mainland, southern):
        m = lab == comp
        cst = np.where(m, cost, -1).astype(np.float64)      # negative = impassable
        best = np.full((ny, nx), np.inf); who = np.zeros((ny, nx), np.uint8)
        for ri, (nm, _, _, seeds, _) in enumerate(REGIONS):
            if nm in ISL:                                      # island groups never claim the big land masses
                continue
            starts = []
            for (x, y) in seeds:
                r, c = rc(x, y)
                if m[r, c]:
                    starts.append((r, c))
                else:                                          # snap to this land mass if it is close
                    d = np.where(m, (X3 - x) ** 2 + (Y3 - y) ** 2, 1e18); i = np.unravel_index(d.argmin(), d.shape)
                    if d[i] < 60 ** 2:
                        starts.append(i)
            if not starts:
                continue
            mcp = MCP_Geometric(cst)
            cc, _ = mcp.find_costs(starts)
            upd = m & (cc < best)
            best = np.where(upd, cc, best); who = np.where(upd, ri + 1, who)
        out = np.where(m, who, out)
    # every other island joins the region of the nearest seed (all seeds, so near-shore islets go with their coast)
    allseeds = [(x, y, ri + 1) for ri, (_, _, _, seeds, _) in enumerate(REGIONS) for (x, y) in seeds]
    S = np.array(allseeds, float)
    com = ndimage.center_of_mass(l3, lab, range(1, n + 1))
    for i, (r, c) in enumerate(com):
        cid = i + 1
        if cid in (mainland, southern):
            continue
        cx = x0 + (c + 0.5) * CS; cy = y1 - (r + 0.5) * CS
        # islets hugging a big coast take that coast's region
        m = lab == cid
        ring = ndimage.binary_dilation(m, iterations=int(12 / CS) + 1) & ~m & (out > 0) & ((lab == mainland) | (lab == southern))
        if ring.any():
            out[m] = np.bincount(out[ring]).argmax()
            continue
        d = (S[:, 0] - cx) ** 2 + (S[:, 1] - cy) ** 2
        out[m] = int(S[d.argmin(), 2])
    return out


if __name__ == "__main__":
    Z = np.load("climate_main.npz")
    reg = build(Z["l3"], Z["e3"], Z["X3"], Z["Y3"])
    np.savez_compressed("regions_main.npz", reg=reg)
    json.dump({"regions": [dict(name=n, history_key=h, colour=c, seeds=[list(map(float, s)) for s in sd], note=nt, label_at=LABEL_AT.get(n))
                           for (n, h, c, sd, nt) in REGIONS], "not_drawn": NOT_DRAWN}, open("regions.json", "w"), indent=1)
    for i, r in enumerate(REGIONS):
        print(f"{r[0]:28s} {int((reg == i + 1).sum() * 9):9d} km2")
