"""Kreney v6: transcribed from the user's continent sketch (pixel coords of the photo), converted to km.
Frame: x east, y north, origin = sketch point (1150, 760) placed at 37.5S, 67E; 2.42 km per sketch pixel."""
KPX = 2.12
SC = KPX / 2.42           # sizes drawn for 2.42 km/px shrink with the map
CENTER = (67.0, -35.8)

def k(p):
    return ((p[0] - 1150) * KPX, (760 - p[1]) * KPX)
def K(pts):
    return [k(p) for p in pts]
def KR(chain):           # ridge chain: (px, py, height m, half-width km)
    return [k(p[:2]) + (p[2], p[3] * SC) for p in chain]
def KI(items):           # islands (px, py, L, W, bearing, peak) or cones (px, py, height, radius)
    out = []
    for p in items:
        if len(p) == 6:
            out.append(k(p[:2]) + (p[2] * SC, p[3] * SC, p[4], p[5]))
        else:
            out.append(k(p[:2]) + (p[2], p[3] * SC))
    return out

EXT_MAIN = (-1980, 2090, -1560, 1540)
EXT_OVER = (-2100, 2300, -4050, 1600)

MAIN = K([
 # north-west lobe
 (560,320),(575,270),(610,230),(650,200),(690,188),(740,186),(785,200),(800,235),(778,268),(762,300),(776,330),
 # North Gulf (1): west and south shores, head, east shore
 (806,322),(838,302),(872,318),(894,365),(922,416),(956,455),(988,472),(1012,452),(1030,395),(1048,338),(1062,290),
 (1072,240),(1080,222),
 # north coast
 (1125,225),(1175,242),(1220,262),(1262,242),(1302,212),(1360,192),(1412,172),
 # tropical north-east peninsula (8)
 (1440,150),(1480,122),(1520,105),(1552,102),(1540,125),(1505,148),(1472,178),(1450,215),(1440,262),
 # long east peninsula, outer coast down to its southern tip
 (1470,300),(1515,338),(1555,392),(1600,448),(1648,500),(1688,556),(1708,618),(1720,690),(1730,745),
 # south coast heading west
 (1690,770),(1650,776),(1610,782),(1575,792),(1555,822),(1550,870),(1520,900),(1460,906),(1400,900),(1345,882),
 (1322,842),(1300,792),(1260,770),(1200,740),(1150,712),(1085,698),(1060,705),(1040,782),(1012,850),(1000,830),
 (962,802),(920,790),(860,790),(800,775),(760,750),(745,740),
 # south-west lobe
 (742,800),(720,842),(660,852),(630,830),(610,750),(590,650),(575,580),
 # west coast (Alps), north to the lobe
 (570,520),(560,450),(548,390),
])
INLAND_SEA = K([(1262,332),(1300,312),(1345,302),(1382,300),(1405,330),(1436,342),(1462,365),(1452,402),(1440,425),
                (1418,468),(1388,500),(1358,522),(1330,560),(1300,540),(1272,498),(1250,460),(1232,420),(1246,378)])
SEA_ISLES = [K([(1352,305),(1372,300),(1380,325),(1368,360),(1352,350)]),
             K([(1268,445),(1285,438),(1292,462),(1276,480)]),
             K([(1350,432),(1372,428),(1388,452),(1380,482),(1360,475)]),
             K([(945,312),(962,306),(968,322),(952,328)])]          # island in the North Gulf
import math as _m
def _cm_open(P, step):
    """Catmull-Rom through tuples (x, y, ...) in km; every component is interpolated."""
    out, n = [], len(P)
    for i in range(n - 1):
        p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, n - 1)]
        m = max(2, int(_m.hypot(p2[0] - p1[0], p2[1] - p1[1]) / step))
        for j in range(m):
            t = j / m; t2 = t * t; t3 = t2 * t
            out.append(tuple(0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (-a + 3 * b - 3 * c + d) * t3)
                             for a, b, c, d in zip(p0, p1, p2, p3)))
    out.append(tuple(P[-1]))
    return out

def _wob(s, seed, scale):
    """Smooth deterministic wobble along arc length s (km), about -1..1, with waves of `scale` km and shorter."""
    import random as _r
    g = _r.Random(seed); out = 0.0
    for f, a in ((1.0, 0.55), (1.9, 0.3), (3.7, 0.15)):
        out += a * _m.sin(2 * _m.pi * s * f / scale + g.uniform(0, 6.3))
    return out

def ribbon(pts, caps=(False, True), step=2.5, wob=0.0, seed=0, scale=40.0, wob_km=0.0):
    """Water along a spine. pts: (px, py, width right of travel km, width left of travel km[, extra...]).
    wob: bays and headlands, as a fraction of the width (plus wob_km), varying along the spine on each side.
    Returns (quads, spine) in km: quads to fill (their union is the water), spine = (x, y, wr, wl, extra...)."""
    S = _cm_open([k(p[:2]) + tuple(p[2:]) for p in pts], step)
    quads, side, s_ = [], [], 0.0
    for i, p in enumerate(S):
        a, b = S[max(i - 1, 0)], S[min(i + 1, len(S) - 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]; L = _m.hypot(tx, ty) or 1.0; tx, ty = tx / L, ty / L
        rx, ry = ty, -tx                                          # right of travel
        if i:
            s_ += _m.hypot(p[0] - S[i - 1][0], p[1] - S[i - 1][1])
        wr = max(p[2] * (1 + wob * _wob(s_, seed, scale)) + wob_km * _wob(s_, seed + 7, scale * 0.6), 0.8)
        wl = max(p[3] * (1 + wob * _wob(s_, seed + 1, scale)) + wob_km * _wob(s_, seed + 9, scale * 0.6), 0.8)
        side.append(((p[0] + wr * rx, p[1] + wr * ry), (p[0] - wl * rx, p[1] - wl * ry)))
    for i in range(len(S) - 1):
        quads.append([side[i][0], side[i + 1][0], side[i + 1][1], side[i][1]])
    for end, on in ((0, caps[0]), (-1, caps[1])):
        if on:
            p = S[end]; r_ = (max(p[2], 0.8) + max(p[3], 0.8)) / 2
            (ax, ay), (bx, by) = side[end]; cx, cy = (ax + bx) / 2, (ay + by) / 2
            quads.append([(cx + r_ * _m.cos(2 * _m.pi * j / 16), cy + r_ * _m.sin(2 * _m.pi * j / 16)) for j in range(16)])
    return quads, S

def lake_arm(pts, seed):
    """A lake arm: (px, py, full width km) -> quads with rounded ends, its shores lobed independently."""
    return ribbon([(x, y, w / 2, w / 2) for x, y, w in pts], caps=(True, True), wob=0.3, seed=seed, scale=40.0, wob_km=1.5)[0]

# ---- the strait sea: the third rift arm, opened into a narrow young sea of basins, narrows, gulfs and islands
# spine from the Inland Sea south-east to the ocean: (px, py, width west km, width east km, depth m)
# (west is to the right of travel, east to the left)
STRAIT_SPINE = [
 (1424,398, 12,12,  60), (1446,414,  6, 6,  55), (1462,424,  5, 6,  50), (1473,440,  6, 5,  60),   # Inner Narrows
 (1484,455, 16,13, 300), (1500,466, 27,19, 650), (1516,476, 22,15, 600), (1526,492, 9, 8, 250),   # First Basin
 (1529,508,  5, 5,  90), (1537,524,  5, 6,  80), (1548,540,  6, 5, 100),                          # Middle Narrows
 (1558,557, 24,12, 700), (1562,578, 62,22,1300), (1566,602, 80,30,1600), (1575,628, 66,40,1500),  # Main Basin
 (1590,652, 34,30,1100), (1597,676, 12,18, 400),                                                  # the Waist
 (1595,700, 30,26,1700), (1605,722, 38,22,2100), (1618,744, 14,12, 900),                           # Southern Basin
 (1626,762,  8, 9, 280), (1634,782, 12,13, 350), (1642,806, 30,30,1200),                           # Outer Gate and sill
]
# side gulfs: (px, py, width right, width left, depth)
STRAIT_GULFS = [
 [(1556,592, 14,14, 900), (1534,582, 15,13, 700), (1512,572, 12,11, 450), (1494,563, 7, 7, 120)],    # West Gulf
 [(1614,726, 8, 8, 700), (1622,705, 8, 9, 500), (1627,680, 7, 7, 350), (1624,656, 5, 5, 150)],       # East Sound
 [(1508,470, 7, 7, 300), (1500,450, 6, 6, 200), (1492,436, 4, 4, 60)],                               # a bay off the First Basin
]
_sq, _ss = ribbon([p[:4] for p in STRAIT_SPINE], caps=(False, False), wob=0.32, seed=5, scale=55.0, wob_km=2.5)
STRAIT_POLYS = list(_sq)
STRAIT_SPINE_KM = ribbon([p for p in STRAIT_SPINE], caps=(False, False), step=3.0)[1]   # (x, y, ww, we, depth)
STRAIT_GULF_KM = []
for g in STRAIT_GULFS:
    q_, s_ = ribbon(g, caps=(False, True), wob=0.3, seed=11 + len(STRAIT_GULF_KM), scale=30.0, wob_km=1.5)
    STRAIT_POLYS += q_; STRAIT_GULF_KM.append(s_)
# the old interface: the spine with a total width
STRAIT = [(p[0], p[1], p[2] + p[3]) for p in STRAIT_SPINE_KM[::4]]
STRAIT_ISLES = []
# islands of the strait sea: (px, py, length km, width km, bearing, peak m, kind)
STRAIT_ISLANDS = [
 (1554,606, 62, 20, 158, 1400, "horst"),         # the long island: a tilted block in the Main Basin
 (1541,586, 15,  7, 150,  300, "horst"), (1548,632, 12,  6, 170, 250, "horst"),
 (1586,628, 14,  7, 140,  350, "horst"), (1578,642,  9,  5, 120, 200, "horst"), (1592,612,  8, 4, 160, 150, "horst"),
 (1501,469, 14,  7, 120,  250, "horst"),         # in the First Basin
 (1598,708, 18,  8, 150,  450, "horst"), (1612,718,  8,  4, 100, 150, "horst"),
]
STRAIT_ISLANDS = [k(p[:2]) + (p[2], p[3], p[4], p[5], p[6]) for p in STRAIT_ISLANDS]
# a rift volcano in the Waist: a ring island around a flooded caldera, breached to the south-west
# (px, py, outer radius km, rim height m, caldera radius km, breach bearing)
STRAIT_CALDERA = k((1585,662)) + (11.0, 650, 5.5, 225)
# deltas where the big rivers reach the strait sea: (px, py, bearing seaward, radius km)
STRAIT_DELTAS = [k((1496,566)) + (110, 16.0), k((1582,712)) + (90, 11.0)]
# a barrier lagoon on the west shore of the Main Basin: (px, py, shore bearing, length km, depth inland km)
STRAIT_LAGOON = k((1529,624)) + (168, 55.0, 16.0)

# ---- the lake country: lakes in fault sags on the rift's western flank, at different levels, some joined by
# narrows, others by rivers.  each lake: (arms [(px, py, width km)...], level offset m, label)
_LK_MAIN = [
 [(1198,612,12),(1216,616,36),(1240,622,54),(1262,634,66),(1286,644,84),(1310,656,90),(1332,668,72),(1348,682,44),
  (1356,698,18),(1358,708,7)],
 [(1330,664,40),(1352,654,46),(1374,644,34),(1394,630,40),(1412,616,22),(1424,602,8)],
 [(1258,632,22),(1252,612,16),(1244,598,8)], [(1306,650,26),(1312,630,16),(1305,616,8)],
 [(1280,652,34),(1276,670,26),(1282,682,10)],
]
_LK_FINGER = [[(1448,574,5),(1452,590,12),(1460,604,20),(1458,624,14),(1466,644,22),(1464,664,16),(1468,680,12),
               (1460,698,14),(1456,714,5)]]
_LK_TWIN = [[(1366,750,10),(1382,754,40),(1400,762,42),(1414,771,10)], [(1412,770,7),(1423,777,6),(1432,783,7)],
            [(1430,781,10),(1445,789,34),(1461,795,30),(1474,798,8)]]
_LK_LOW = [[(1474,838,14),(1492,842,26),(1510,838,22),(1524,846,12)], [(1498,846,14),(1503,862,10)]]
_LK_UP = [[(1152,646,12),(1170,652,34),(1190,660,32),(1206,674,12)], [(1178,656,16),(1186,636,12),(1182,624,6)]]
def _lk(arms, seed):
    return [q for i, a in enumerate(arms) for q in lake_arm(a, seed + 13 * i)]
LAKES = [(_lk(_LK_MAIN, 1), 0, "main lake", k((1318,662))), (_lk(_LK_FINGER, 2), 35, "finger lake", k((1463,628))),
         (_lk(_LK_TWIN, 3), -20, "twin lakes", k((1400,762))), (_lk(_LK_LOW, 4), -70, "low lake", k((1492,842))),
         (_lk(_LK_UP, 5), 60, "upland lake", k((1180,656)))]
LAKE = None                         # old references
LAKE_ISLE = k((1470,740)) + (0,)    # unused
# islands in the lakes: (px, py, length km, width km, bearing)
LAKE_ISLES = [k((1312,660)) + (40, 16, 120), k((1268,636)) + (16, 7, 70), k((1376,646)) + (14, 6, 50),
              k((1396,762)) + (12, 6, 100)]

# new coastal islands with a geological reason each: (px, py, length km, width km, bearing, peak m, kind)
NEW_ISLANDS = [
 (512,560, 170, 50, 172, 900, "forearc"), (520,405, 70, 22, 168, 450, "forearc"), (535,690, 55, 20, 155, 350, "forearc"),
  (900,300, 40, 15, 30, 220, "drowned ridge"), (1020,410, 30, 12, 150, 150, "drowned ridge"),
 (1580,130, 40, 16, 20, 250, "reef"),
  (1480,1290, 50, 18, 100, 300, "drowned ridge"),
]
NEW_ISLANDS = [k(p[:2]) + (p[2] * SC, p[3] * SC, p[4], p[5], p[6]) for p in NEW_ISLANDS]

# ---- v7.4: Kreney is an archipelago continent.  Big and medium islands stand on the drowned edges of the
# continental crust (the wide shelves of the passive north, east and south margins), like Tasmania or Sri Lanka:
# blocks of the same crust cut off by shallow straits when the sea rose.  Each has a crooked outline and a low
# backbone of hills.  (px, py, length km, width km, bearing, backbone m, kind)
BIG_ISLANDS = [
 (1110,150, 400,140,  80, 1500, "shelf"),        # North island, across a shallow strait from the north coast
 (1305,135, 150, 55,  95,  700, "shelf"),
 (720,128,  220, 70,  72, 1100, "shelf"),        # off the north-west lobe
 (1650,225, 230, 90, 150, 1200, "shelf"),        # off the tropical north-east
 (1800,470, 380,105, 165, 1600, "shelf"),        # East island, on the eastern shelf
 (1830,650, 130, 45, 170,  600, "shelf"),
 (1545,1362,300,110, 105, 1300, "shelf"),        # south of the southern island
 (1265,1330,140, 50, 120,  700, "shelf"),
 (2010,1010,170, 60, 150,  900, "shelf"),        # off the southern island's east coast
 # v7.6: a microcontinent on the African plate, beyond the south-west trench: a sliver of old continental crust torn
 # off long ago, now riding toward the trench.  An old worn range, a hooked south-east lobe; it will one day collide.
 (620,1205, 440,200, 128, 2100, "microcontinent", 1013),
 (730,1300, 230, 80, 105, 1300, "microcontinent", 1063),
]
BIG_ISLANDS = [k(p[:2]) + tuple(p[2:]) for p in BIG_ISLANDS]
# coasts are drowned unevenly: low ground near the sea floods into sounds and bays, high ground stays as capes and
# islands (the look of a continent with its ice removed).  amplitude m, noise wavelength km, reach inland km
DROWN = (700.0, 130.0, 140.0)
# sketch shapes the drowning must not break up: the tropical north-east peninsula (8).  (px, py, radius km)
DROWN_SPARE = [k(p) + (75.0,) for p in [(1480,122),(1520,105),(1505,148),(1472,178),(1450,215),(1440,262),(1420,190)]]
# sounds: long drowned valleys and fault troughs cutting deep into the coasts (spine from the sea inward:
# px, py, width right km, width left km)
SOUNDS = [
 [(660,190, 9, 9), (668,214, 8, 7), (658,240, 7, 6), (666,262, 5, 5), (660,284, 3, 3)],               # north-west lobe, between blocks
 [(1098,706, 9, 8), (1092,686, 8, 9), (1104,668, 6, 6), (1096,650, 5, 4), (1106,632, 3, 3)],          # south coast, west of the lakes
 [(1220,256, 10, 9), (1230,276, 9, 8), (1218,296, 7, 6), (1228,314, 5, 4), (1220,332, 3, 3)],         # north coast
 [(1330,1008, 11, 10), (1342,1030, 9, 10), (1332,1052, 7, 6), (1346,1072, 5, 4), (1338,1094, 3, 3)],  # southern island, north coast
 [(1700,978, 10, 10), (1690,1000, 8, 9), (1702,1022, 7, 6), (1688,1044, 5, 4), (1696,1066, 3, 3)],
 [(1528,1282, 10, 11), (1516,1262, 9, 8), (1528,1242, 7, 6), (1514,1222, 5, 4), (1522,1200, 3, 3)],   # southern island, south coast
 [(1918,1182, 10, 10), (1898,1192, 9, 9), (1878,1178, 7, 6), (1858,1190, 5, 4), (1838,1180, 3, 3)],   # southern island, east coast
]
SOUND_POLYS, SOUND_SPINES = [], []
for i, sd_ in enumerate(SOUNDS):
    q_, s_ = ribbon(sd_, caps=(False, True), wob=0.5, seed=60 + i, scale=25.0, wob_km=4.0)
    SOUND_POLYS += q_; SOUND_SPINES.append(s_)

SECOND = K([
 (1050,965),(1100,952),(1150,962),(1220,982),(1300,1000),(1360,1020),(1420,1035),(1480,1040),(1540,1030),(1600,1010),
 (1680,985),(1760,962),(1840,950),(1880,930),(1905,895),(1930,860),(1990,835),(2050,818),(2062,832),(2040,870),
 (2005,925),(1992,1000),(1962,1080),(1925,1160),(1885,1222),(1852,1272),(1842,1340),(1832,1415),(1800,1422),
 (1760,1400),(1700,1362),(1620,1322),(1560,1292),(1492,1262),(1442,1202),(1400,1210),(1350,1250),(1310,1282),
 (1268,1268),(1248,1200),(1228,1140),(1200,1110),(1150,1080),(1100,1042),(1062,1002),
])
# explicit islands: (px, py, length km, width km, bearing deg, peak m); the first nine are rift fault blocks
ISLANDS = KI([
 (742,915, 190,110,110,1700),     # west gate island
 (848,895, 150, 90, 80, 900),
 (1075,890, 165,100,100,1300),
 (1258,920, 190,120,120,1500),
 (1350,952,  45, 28, 90, 300),
 (1445,965, 150, 92,110,1200),
 (1675,905, 360,120,115,2100),
 (1855,832, 210, 90,100,1800),
 (1120,800,  80, 55,160, 400),    # small island in the southern bay
 (575,810,  170, 80,160, 800),    # off the south-west lobe
])
# v7.5: the fjord islands, the drowned end of the Alps, are a broken mountain chain: crooked islands split by
# channels, each with a jagged glaciated spine.  (px, py, length km, width km, bearing, spine height m)
FJORD_ISLANDS = KI([
 (790,995,  300,150,125,2600), (930,1080, 290,140,122,2300), (1000,1000,250,105,132,1500),
 (1035,1172,300,150,116,2400), (1168,1228,250,120,112,1900), (700,968, 90,45,128, 900),
])
# ---------------------------------------------------------------------------------------------------- v7 plate story
# Three plates.  The African plate (west and south-west ocean) is born at a spreading ridge to the south-west and moves
# north-east, diving under the mainland (west-coast trench) and under the southern block (south-west trench).
# The mainland and the southern block (Antarctic plate: southern island, south-west islands, far-south plateau)
# are pulling apart along a young rift: the channel, with a third rift arm running north through the eastern strait
# to the Inland Sea (like the Gulf of Aden, the Red Sea and the East African Rift meeting at Afar).

# hotspot chain on the African plate (it used to be drawn as a volcanic arc): the plate moves north-east over a
# fixed hotspot, so the active shield is at the south-west end and the islands get older, lower and more worn
# toward the trench.  (px, py, radius km, height m, status)
HOT_CHAIN = [(325,1165, 70, 2800, "active"), (420,1178, 30, 1500, "extinct"), (442,1108, 24, 900, "extinct"),
             (500,1058, 17, 420, "extinct")]
# further along the track the old shields have sunk: a coral atoll on the last one near sea level, then guyots
ATOLLS = [k((560,1058)) + (12.0,)]                                     # (x, y, ring radius km)
HOT_CHAIN = [k(p[:2]) + (p[2] * SC, p[3], p[4]) for p in HOT_CHAIN]
HOT_SEAMOUNTS = KI([(612,930,2600,30), (586,968,2500,26), (372,1170,2200,26)])   # drowned: two near the trench, one between shields
ARC_ISLANDS = []
ARC_LINE = K([(325,1165),(420,1178),(442,1108),(500,1058),(560,1058),(586,968),(612,930)])   # the hotspot track
# volcanic arc of the south-west trench, on the south-west islands (overriding plate), 200-280 km behind the trench
ARC_VOLCANOES = KI([(828,1002,2300,28),(1002,988,1700,22),(1092,1176,2400,30)])
OLD_CONES = []

# trenches: arcs bowed toward the plate that sinks, meeting in a cusp at the western triple junction
TRENCH_WEST = K([(482,100),(456,250),(441,400),(446,560),(470,700),(520,830),(596,918),(640,955)])
TRENCH_SW = K([(640,955),(650,1030),(690,1090),(770,1150),(870,1200),(975,1250),(1085,1305),(1200,1345),(1290,1368)])
JUNCTION = k((640,955))

# the channel rift: spreading segments offset by transform faults (segments across the pull, transforms along it)
RIFT = [K([(650,948),(830,940)]), K([(830,965),(1010,955)]), K([(1010,925),(1180,922)]), K([(1180,885),(1400,880)]),
        K([(1400,922),(1630,915)]), K([(1630,950),(1810,945)]), K([(1810,895),(1960,885)]), K([(1960,862),(2140,850)])]
RIFT_TRANSFORMS = [[RIFT[i][-1], RIFT[i + 1][0]] for i in range(len(RIFT) - 1)]
RIFT_JUNCTION = k((1632,905))
# (the third rift arm, the strait sea, is drawn above with the lakes)
# (fraction along the old strait path, length km, width km, sideways offset km)
RIFT_SHOULDER = (420, 900)               # uplift of the west and east flanks of the strait, m
# rift volcanoes on small islands along the axis (px, py, height, radius km, status)
RIFT_VOLCANOES = [(900,951, 900, 12, "dormant"), (1395,902, 1300, 16, "active"), (1640,925, 1100, 14, "active")]
# fault blocks: the channel islands are tilted blocks of crust, steep on the side facing the rift axis
BLOCK_SLIVERS = [(905,905, 55, 18, 300), (1185,905, 60, 22, 400), (1500,948, 45, 16, 250), (1725,925, 40, 14, 200),
                 (1290,945, 35, 14, 200), (775,960, 30, 12, 150)]
BLOCK_SLIVERS = [k(p[:2]) + (p[2] * SC, p[3] * SC, p[4]) for p in BLOCK_SLIVERS]

# the southern hotspot's trail: the southern block drifts south away from the mainland, carrying older cones south
HOTSPOT_TRAIL = KI([(1666,1316,1500,26),(1690,1376,700,22)])
TRAIL_SEAMOUNTS = KI([(1712,1446,2300,26),(1738,1520,1900,24),(1770,1600,1500,22)])

# spreading ridges in the open ocean (lon, lat), with the transform steps between them
def _stair(start, seg_brg, seg_len, tf_brg, tf_len, n):
    import math as _m
    pts, x, y, out = [], start[0], start[1], []
    for i in range(n):
        a = (x, y); x += tf_len * _m.sin(_m.radians(tf_brg)) * (0.7 + 0.6 * ((i * 37) % 10) / 10); y += tf_len * _m.cos(_m.radians(tf_brg)) * (0.7 + 0.6 * ((i * 37) % 10) / 10)
        out.append(("transform", [a, (x, y)]))
        a = (x, y); L = seg_len * (0.6 + 0.8 * ((i * 53) % 10) / 10)
        x += L * _m.sin(_m.radians(seg_brg)); y += L * _m.cos(_m.radians(seg_brg))
        out.append(("ridge", [a, (x, y)]))
    return out
SW_RIDGE = _stair(k((1290,1368)), 300, 170, 230, 210, 9)     # African-Antarctic ridge, from the end of the south-west trench
EAST_RIDGE = _stair(RIFT[-1][-1], 85, 160, 180, 60, 3)        # the rift opens into an ocean ridge to the east

BELT_AXIS = K([(640,955),(720,955),(800,948),(960,946),(1150,945),(1300,975),(1500,992),(1700,960),(1900,880),(2100,830)])   # channel centreline (old fold-belt axis, unused)
BELT_RIDGES = []

# mountains -------------------------------------------------------------------------------------------
SPINES = [KR([(598,300,1600,60),(605,360,2600,80),(615,430,3700,100),(628,520,4700,112),(650,610,5300,118),
              (668,700,4500,106),(688,780,3300,90),(702,835,2100,70)]),            # western Alps (2)
          KR([(690,603,1500,80),(760,612,2200,90),(850,632,2500,90),(940,650,2200,80),(1030,680,1600,64),(1085,700,900,46)])]  # eastern arm
# the eastern arm is NOT part of the volcanic range: it is an old collision belt (the desert-basin block was welded on
# long ago), worn down to rounded ridges.  gen6 builds it smooth and low, with the hills, not with the jagged spine.
# north-west lobe: the sinking plate runs flat beneath it, so there are no volcanoes; instead the crust has broken into
# blocks of old basement pushed up along faults, steep on the west face and gently tilted to the east, with flat
# basins between them.  (KR chains: crest from north to south end, height m, half-width km)
NW_BLOCKS = [KR([(592,240,2600,15),(606,318,2600,15)]), KR([(626,214,3400,20),(652,330,3400,20)]),
             KR([(672,250,2300,15),(688,318,2300,15)]), KR([(700,206,2000,13),(722,262,2000,13)]),
             KR([(742,238,1700,12),(756,300,1700,12)])]
SPINE_VOLCANOES = KI([(606,380,3600,30),(620,470,4200,32),(640,560,4700,34),(662,660,4300,32),(690,760,3500,28)])
EAST_HILLS = KR([(1468,205,1100,50),(1525,320,1500,58),(1592,430,1400,54),(1650,530,1250,48),(1698,630,1000,40),(1718,715,700,30)])
NORTH_HILLS = [KR([(690,225,1200,60),(760,215,900,50)]), KR([(1150,262,700,52),(1260,282,600,46)]),
               KR([(1480,135,900,30),(1530,112,700,22)])]
INTERIOR_HILLS = [KR([(745,772,1300,40),(800,790,2000,50),(870,800,2500,54),(945,802,2300,52),(1000,808,1800,44),(1045,765,1500,40),(1066,715,1100,34)]),     # desert's southern rim (a Kunlun in miniature) and eastern rim
                  KR([(1095,390,320,120),(1150,500,380,130),(1190,630,260,110)])]                  # broad low rises in the heartland
SOUTH_RANGE = KR([(1280,1172,1300,48),(1360,1150,2300,64),(1440,1134,2900,72),(1515,1128,2500,64),(1578,1142,1500,46)])
SOUTH_RANGE_B = KR([(1628,1160,1200,40),(1690,1122,2400,58),(1760,1104,2800,64),(1830,1110,2200,56),(1885,1136,1100,38)])
SOUTH_SPURS = [KR([(1440,1134,2200,50),(1462,1180,1400,40),(1470,1228,700,30)]), KR([(1760,1104,2000,46),(1795,1062,1200,36),(1815,1020,600,28)]),
               KR([(1360,1150,1500,40),(1335,1102,900,32)])]
NE_RANGE = KR([(1820,842,2300,54),(1900,816,2900,60),(1990,810,2600,56),(2050,826,1700,40)])
HOTSPOT = k((1650,1262)) + (2900, 36)

# ---- v7.5: more relief on the big plains
# southern island: its north edge, facing the rift, was lifted into a great escarpment (line inland of the coast,
# from west to east; height of the plateau behind it m)
SOUTH_ESCARP = (K([(1060,1000),(1150,994),(1220,1014),(1300,1032),(1420,1064),(1540,1060),(1620,1036),(1700,1012),
                   (1770,992),(1840,980),(1890,962)]), 1500.0)
# a basalt plateau of old lava sheets around the southern hotspot, cut by canyons (x, y, radius km, height m)
TRAPS = [k((1640,1250)) + (260.0, 900.0)]
# canyon zones: rivers cut much deeper here (x, y, radius km)
CANYONS = [k((1640,1250)) + (280.0,), k((1450,1080)) + (220.0,), k((1750,1040)) + (180.0,)]
# old shield country: rolling hills with steep rock domes (inselbergs) standing out of the plain
SHIELD_ZONES = [k((1150,1080)) + (170.0,), k((1480,1220)) + (150.0,), k((1860,1060)) + (140.0,)]
# plains that stay flat (farmland of the sketch): breadbasket (7) and cradle lands (5); (x, y, radius km)
FLAT_ZONES = [k((890,470)) + (260.0,), k((1205,540)) + (190.0,)]

# closed desert basin (6): a high basin floor with a salt lake at its lowest point
BASIN = K([(720,660),(800,655),(900,668),(990,695),(1030,740),(1000,795),(930,770),(860,770),(780,750),(735,720)])
BASIN_LOW = k((880,720))

# chain toward Antarctica (lon, lat, length km, width km, bearing, peak m, volcano?)
SOUTH_CHAIN = [            # an oceanic plateau (like Kerguelen): uneven islands, shoals, one active volcano
 (86.0,-48.6,161,84,150,1430,False),
 (86.9,-49.7,40,26,120,585,False),
 (87.6,-51.7,109,62,168,1170,False),
 (88.6,-53.0,34,24,140,494,False),
 (88.1,-55.2,71,53,158,910,False),
 (87.3,-56.1,28,19,100,416,False),
 (87.8,-58.3,52,46,0,2700,True),
 (86.6,-60.9,53,31,176,780,False),
 (85.0,-63.0,94,41,128,1040,False),
 (85.2,-64.6,72,36,120,950,False),
]
PLATEAU_WIDTH = [190, 230, 260, 210, 240, 200, 260, 220, 180, 150]
TERRITORY = (80.0, 92.0)

COAST_ISLES = []
# fjord zones: (xmin, xmax, ymin, ymax, spacing km, longest fjord km) - glacial troughs need ~37 S and colder
FJORDS = [(k((540,0))[0], k((770,0))[0], k((0,880))[1], k((0,700))[1], 30, 70),      # southern tip of the Alps (ice-age troughs)
          (k((630,0))[0], k((1045,0))[0], k((0,1310))[1], k((0,880))[1], 22, 95),    # south-west islands: the drowned end of the Alps
          (k((1190,0))[0], k((1560,0))[0], k((0,1460))[1], k((0,1165))[1], 24, 85)]  # southern island's south-west

# ---- the strait sea's parts, for the atlas and the GIS: (px, py, kind, label, note)
STRAIT_FEATURES = [
 (1452,420, "strait", "Inner Narrows", "Twisting 10-12 km channel from the Inland Sea; a shallow sill (about 50 m) keeps the Inland Sea brackish"),
 (1504,468, "basin", "First Basin", "Small pull-apart basin, about 650 m deep, with one island"),
 (1534,524, "strait", "Middle Narrows", "10 km wide and about 80 m deep at its sill; strong currents"),
 (1566,602, "basin", "Main Basin", "The widest part of the strait sea, about 110 km across and 1,600 m deep"),
 (1508,572, "gulf", "West Gulf", "A rift gulf along a transfer fault; a big river builds a delta at its head"),
 (1554,606, "island", "Long Island", "A tilted fault block, about 60 km long, steep on its east side"),
 (1572,630, "archipelago", "Block islands", "Small islands on the tops of drowned fault blocks"),
 (1585,662, "volcano", "Caldera island", "Rift volcano: a ring island around a flooded caldera, breached to the south-west"),
 (1597,676, "strait", "The Waist", "Constriction between a west-shore cape and the East peninsula; about 400 m deep"),
 (1612,676, "peninsula", "East peninsula", "A long block between the strait sea and the East Sound"),
 (1625,690, "gulf", "East Sound", "Narrow fjord-like sound behind the East peninsula, along a parallel fault"),
 (1605,722, "basin", "Southern Basin", "The deepest basin, about 2,100 m"),
 (1527,624, "lagoon", "Barrier lagoon", "A shallow lagoon closed off by a sand spit, with one inlet"),
 (1496,566, "delta", "West Gulf delta", "River delta at the head of the West Gulf"),
 (1582,712, "delta", "Southern delta", "Smaller delta on the west shore of the Southern Basin"),
 (1630,770, "strait", "Outer Gate", "The strait sea's 17 km mouth to the ocean, over a sill about 280 m deep"),
]
STRAIT_FEATURES = [k(p[:2]) + tuple(p[2:]) for p in STRAIT_FEATURES]
