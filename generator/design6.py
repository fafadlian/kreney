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
# winding strait from the Inland Sea to the south coast: (x, y, width km)
STRAIT = [k(p[:2]) + (w * SC,) for p, w in zip(
    [(1442,418),(1478,462),(1518,506),(1556,556),(1586,612),(1604,668),(1616,726),(1632,780),(1640,800)],
    [70, 44, 58, 36, 52, 40, 48, 60, 80])]
STRAIT_ISLES = [k((1520,505)) + (16,), k((1604,680)) + (11,)]
# the Great Lakes (4): a chain of lakes in sags on the rift's western flank, at stepped levels, joined by straits and
# rivers, draining over a falls into the lowest lake and out to the sea.  (outline in sketch px, level offset m, name)
_L1 = [(1240,628),(1255,610),(1285,602),(1320,598),(1350,590),(1385,586),(1415,592),(1440,605),(1436,618),(1412,622),
       (1392,630),(1372,646),(1355,652),(1342,640),(1340,618),(1333,617),(1325,634),(1300,640),(1275,646),(1255,642)]
_L2 = [(1410,665),(1426,660),(1438,668),(1442,692),(1446,722),(1442,752),(1432,778),(1418,788),(1408,776),(1410,750),
       (1404,728),(1392,716),(1380,700),(1378,690),(1386,692),(1398,706),(1402,690),(1404,675)]
_STR23 = [(1432,670),(1446,658),(1460,662),(1456,674),(1442,676)]
_L3 = [(1452,662),(1470,648),(1495,642),(1520,646),(1535,660),(1538,682),(1528,704),(1512,722),(1494,730),(1480,722),
       (1474,700),(1462,686),(1455,676)]
_L3B = [(1526,646),(1548,630),(1566,640),(1568,662),(1556,676),(1542,670),(1534,662)]
_LSC = [(1478,742),(1492,734),(1504,742),(1498,754),(1484,756)]
_L4 = [(1445,800),(1462,788),(1490,775),(1518,760),(1538,748),(1548,752),(1540,764),(1515,780),(1488,795),(1462,808),(1448,810)]
_L5 = [(1440,838),(1465,828),(1500,826),(1528,832),(1540,842),(1525,852),(1495,856),(1465,856),(1445,850)]
LAKES = [(K(_L1), 15, "upper lake"), (K(_L2), 0, "long lake"), (K(_STR23), 0, "strait"), (K(_L3), 0, "middle lake"),
         (K(_L3B), 0, "bay lobe"), (K(_LSC), -3, "small lake"), (K(_L4), -6, "shallow lake"), (K(_L5), -85, "lower lake")]
LAKE = K(_L3)                       # kept for old references
LAKE_ISLE = k((1470,740)) + (0,)    # unused
# islands in the lakes: (px, py, length km, width km, bearing)
LAKE_ISLES = [k((1396,600)) + (36, 9, 62), k((1529,656)) + (34, 8, 128), k((1300,622)) + (14, 6, 80)]

# new coastal islands with a geological reason each: (px, py, length km, width km, bearing, peak m, kind)
NEW_ISLANDS = [
 (512,560, 170, 50, 172, 900, "forearc"), (520,405, 70, 22, 168, 450, "forearc"), (535,690, 55, 20, 155, 350, "forearc"),
 (700,150, 60, 18, 75, 300, "drowned ridge"), (765,160, 25, 10, 60, 150, "drowned ridge"),
 (900,300, 40, 15, 30, 220, "drowned ridge"), (1020,410, 30, 12, 150, 150, "drowned ridge"),
 (1180,168, 70, 7, 80, 25, "barrier"), (1265,160, 45, 6, 85, 20, "barrier"),
 (1580,130, 40, 16, 20, 250, "reef"), (1610,200, 22, 12, 0, 120, "reef"),
 (1745,420, 90, 22, 160, 600, "drowned ridge"), (1790,560, 35, 12, 165, 250, "drowned ridge"),
 (1480,1290, 50, 18, 100, 300, "drowned ridge"),
]
NEW_ISLANDS = [k(p[:2]) + (p[2] * SC, p[3] * SC, p[4], p[5], p[6]) for p in NEW_ISLANDS]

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
 (855,1032, 640,230,122,2600),    # big south-west island A
 (980,1000, 340,135,130,1500),    # island B
 (1078,1196,600,200,115,2400),    # island C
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
HOT_CHAIN = [(325,1165, 70, 2800, "active"), (420,1178, 24, 800, "extinct"), (442,1108, 40, 1900, "extinct"),
             (500,1058, 30, 1300, "extinct"), (560,1058, 24, 1000, "extinct"), (586,968, 20, 650, "extinct")]
HOT_CHAIN = [k(p[:2]) + (p[2] * SC, p[3], p[4]) for p in HOT_CHAIN]
HOT_SEAMOUNTS = KI([(612,930,2600,30), (372,1170,2200,26)])          # drowned: one at the trench, one between shields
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
# third rift arm: pull-apart basins from the Inland Sea down the eastern strait to the rift junction
# (fraction along the old strait path, length km, width km, sideways offset km)
STRAIT_BASINS = [(0.07, 130, 58, 8), (0.26, 150, 32, -11), (0.46, 175, 70, 14), (0.67, 160, 38, -9), (0.87, 160, 55, 8)]
STRAIT_NARROW = 13.0                      # km, the narrowest passage between basins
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
          KR([(680,600,4000,96),(760,612,4500,100),(850,632,4300,96),(940,650,3700,86),(1030,680,2700,70),(1085,700,1500,50)])]  # eastern arm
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
