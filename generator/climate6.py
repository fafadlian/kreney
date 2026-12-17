"""Kreney climate model: seasonal rain and temperature, Koppen-Geiger zones and natural biomes.

Called by render6 on its ~3 km climate grid.  Rain comes from three wind systems carried across the land
(westerlies, south-east trades, summer monsoon from the north), each dropping rain as it climbs and drying out
behind mountains.  Each wind has its own season: the westerlies swing north in winter, the monsoon only blows in
summer.  Temperature follows latitude, height (6 C per km), distance from the sea (bigger seasons inland) and the
two ocean currents: a cold current up the west coast and a warm one down the east coast.

Southern hemisphere: summer is October to March, January is the warmest month.
"""
import math
import numpy as np
from scipy import ndimage

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
SUMMER = [9, 10, 11, 0, 1, 2]          # Oct-Mar
WINTER = [3, 4, 5, 6, 7, 8]            # Apr-Sep

# Koppen-Geiger classes (Beck et al. 2018 order) and colours (the standard Koppen palette)
KOPPEN = [
    ("Af", "Tropical rainforest", (0, 0, 255)), ("Am", "Tropical monsoon", (0, 120, 255)),
    ("Aw", "Tropical savanna, dry winter", (70, 170, 250)), ("As", "Tropical savanna, dry summer", (100, 190, 250)),
    ("BWh", "Hot desert", (255, 0, 0)), ("BWk", "Cold desert", (255, 150, 150)),
    ("BSh", "Hot steppe", (245, 165, 0)), ("BSk", "Cold steppe", (255, 220, 100)),
    ("Csa", "Mediterranean, hot summer", (255, 255, 0)), ("Csb", "Mediterranean, warm summer", (200, 200, 0)),
    ("Csc", "Mediterranean, cold summer", (150, 150, 0)),
    ("Cwa", "Monsoon-influenced humid subtropical", (150, 255, 150)), ("Cwb", "Subtropical highland, dry winter", (100, 200, 100)),
    ("Cwc", "Cold subtropical highland", (50, 150, 50)),
    ("Cfa", "Humid subtropical", (200, 255, 80)), ("Cfb", "Oceanic", (100, 255, 80)), ("Cfc", "Subpolar oceanic", (50, 200, 0)),
    ("Dsa", "Continental, dry hot summer", (255, 0, 255)), ("Dsb", "Continental, dry warm summer", (200, 0, 200)),
    ("Dsc", "Subarctic, dry summer", (150, 50, 150)), ("Dsd", "Subarctic, dry summer, very cold winter", (150, 100, 150)),
    ("Dwa", "Continental, dry winter, hot summer", (170, 175, 255)), ("Dwb", "Continental, dry winter, warm summer", (90, 120, 220)),
    ("Dwc", "Subarctic, dry winter", (75, 80, 180)), ("Dwd", "Subarctic, very cold dry winter", (50, 0, 135)),
    ("Dfa", "Continental, hot summer", (0, 255, 255)), ("Dfb", "Continental, warm summer", (55, 200, 255)),
    ("Dfc", "Subarctic", (0, 125, 125)), ("Dfd", "Subarctic, very cold winter", (0, 70, 95)),
    ("ET", "Tundra", (178, 178, 178)), ("EF", "Ice cap", (102, 102, 102)),
]
K_IDX = {c: i + 1 for i, (c, _, _) in enumerate(KOPPEN)}        # 0 = sea / no data

# Natural (potential) vegetation: what would grow with no farms or towns
BIOMES = [
    ("Tropical moist forest", "Evergreen and semi-evergreen forest of the wet tropics", (24, 110, 40)),
    ("Mangrove and tidal wetland", "Mangrove forest, salt marsh and tidal flats on warm sheltered coasts", (40, 140, 130)),
    ("Tropical savanna and dry forest", "Tall grass with scattered trees, and dry forest that drops its leaves in the dry season", (175, 190, 70)),
    ("Subtropical moist forest", "Warm, wet broadleaf forest with laurels, palms and tree ferns", (60, 150, 60)),
    ("Open woodland", "Myrtle-family (eucalypt-like) woodland over grass, the classic dry-forest country", (150, 175, 90)),
    ("Mediterranean scrub and woodland", "Evergreen hard-leaved scrub, heath and open forest of dry summers and wet winters", (190, 160, 80)),
    ("Grassland and steppe", "Tall prairie on the moister plains, short-grass steppe on the dry ones, much of it on deep wind-blown loess; the herd and horse country", (215, 205, 120)),
    ("Dry savanna and thorn scrub", "Hot, dry grass and thorn bush on the desert fringe", (220, 185, 110)),
    ("Desert and semi-desert", "Sparse shrubs, bare rock, gravel plains and dunes", (238, 220, 175)),
    ("Salt pans and playas", "Flat salt crusts of closed basins, lakes only after rare floods", (250, 248, 240)),
    ("Temperate broadleaf and mixed forest", "Cool, moist forest of southern beech, myrtle and podocarp", (70, 135, 75)),
    ("Temperate rainforest", "Very wet, mossy Gondwanan forest of southern beech, podocarps and monkey-puzzle conifers", (30, 95, 70)),
    ("Montane forest and shrubland", "Cool forest and scrub of the mountain slopes below the tree line", (100, 130, 95)),
    ("Alpine tundra and fell", "Grass, cushion plants and bare rock above the tree line", (175, 170, 160)),
    ("Subantarctic tussock and peat", "Wind-swept tussock grass, peat bogs and megaherbs of the cold southern islands", (150, 160, 120)),
    ("Ice and permanent snow", "Glaciers and ice caps", (245, 250, 255)),
]
B_IDX = {n: i + 1 for i, (n, _, _) in enumerate(BIOMES)}


def _march(es, l3, inl3, angle, Mf, CS, a=0.0025, b=0.0028):
    """Carry moist air across the grid from one direction; rain where it rises, the air drying as it goes."""
    ny, nx = es.shape
    step = CS / 3.0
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


def _sea_air(l3, angle, L_km, CS):
    """How much of the air arriving from one direction has just come off the sea (1) or crossed L_km of land (~0)."""
    ny, nx = l3.shape
    Lm = ndimage.rotate(l3.astype(np.float32), angle, reshape=True, order=0, mode="constant", cval=0) > 0.5
    out = np.zeros(Lm.shape, np.float32); o = np.ones(Lm.shape[0], np.float32); k = math.exp(-CS / L_km)
    for i in range(Lm.shape[1]):
        o = np.where(Lm[:, i], o * k, 1.0)
        out[:, i] = o
    back = ndimage.rotate(out, -angle, reshape=True, order=1, mode="nearest")
    oy, ox = (back.shape[0] - ny) // 2, (back.shape[1] - nx) // 2
    return back[oy:oy + ny, ox:ox + nx]


def _zonal_t(alat):
    """Sea-level annual mean temperature over the southern Indian Ocean by latitude (deg C)."""
    return np.interp(alat, [10, 20, 25, 30, 35, 40, 45, 48, 50, 55, 60, 65, 70, 80, 90],
                     [27.0, 25.0, 22.8, 20.3, 17.4, 14.4, 11.4, 9.2, 7.2, 4.0, 0.5, -8.0, -15.0, -30.0, -45.0])


def polar_winter(Tm, l3, lake, alat, CS, Wmax=18.0, Ssum=3.0):
    """Cold winters in the heartland: in winter, polar air from the south sweeps up over the open southern plains and
    pools in the interior, far from the sea. Coasts stay mild, the tropical north is spared, and the big lakes take the
    edge off the cold on their shores (so rice still grows in the sheltered lake lowlands). Inland summers run a little
    hotter. Strongest in midwinter (July), fading through the shoulder months."""
    dist = ndimage.distance_transform_edt(l3 | lake).astype(np.float32) * CS
    dl = ndimage.distance_transform_edt(~lake).astype(np.float32) * CS if lake.any() else np.full(l3.shape, 1e4, np.float32)
    inl = np.clip(dist / 260, 0, 1) ** 0.8
    lf = np.clip((alat - 22) / 6, 0, 1)
    lakem = 1 - 0.4 * np.exp(-dl / 40)
    damp = np.clip((Tm[6] + 2) / 10, 0, 1)                # places that are already very cold get little extra
    W = np.where(l3, Wmax * inl * lf * lakem * damp, 0)
    S = np.where(l3, Ssum * inl * lf, 0)
    out = Tm.copy()
    for m in range(12):
        c = math.cos(2 * math.pi * (m - 0.55) / 12)
        out[m] = Tm[m] - W * max(0.0, -c) ** 0.8 + S * max(0.0, c)
    return out.astype(np.float32)


def compute(e3, l3, X3, Y3, ice3, inl3, CS, center_lat, log=print, water=None):
    """Returns a dict: Pmm (annual rain, mm), T03 (annual mean reduced to sea level, C), and the monthly fields."""
    ny, nx = e3.shape
    es = ndimage.gaussian_filter(np.where(l3, e3, 60), 2.5 * 3 / CS)
    lat3 = center_lat + Y3 / 111.2
    alat = -lat3
    # ------------------------------------------------------------------ rain: three wind systems
    M_w = 0.55 + 0.95 * np.clip((alat - 28) / 16, 0, 1)   # westerly air: stable over the cold current in the north, wet in the storm belt
    M_e = np.full_like(Y3, 1.0)                            # trades off a warm Indian Ocean
    M_n = np.full_like(Y3, 1.05)                           # summer monsoon air from the tropics
    nf = np.clip((36 - alat) / 6, 0, 1)
    mk = lambda ang, Mf: _march(es, l3, inl3, ang, Mf, CS)
    Pw = (mk(-25, M_w) + mk(0, M_w) + mk(22, M_w)) / 3 * (1 - 0.4 * nf) + mk(42, M_w) * 0.4 * nf
    Pe = (mk(158, M_e) + mk(180, M_e) + mk(202, M_e)) / 3
    Pn = (mk(90, M_n) + mk(118, M_n) + mk(140, M_n)) / 3
    # seasons: the westerly storm track swings north in winter (as far as ~30 S), south in summer; the trades and the
    # monsoon blow mostly in summer
    ww_s = 0.10 + 0.90 * np.clip((alat - 37) / 8, 0, 1)
    ww_w = 0.22 + 0.78 * np.clip((alat - 29) / 8, 0, 1)
    we_s = 0.08 + 1.12 * np.clip((38 - alat) / 10, 0, 1)
    we_w = 0.05 + 0.62 * np.clip((33 - alat) / 9, 0, 1)
    wn_s = 0.02 + 1.78 * np.clip((37 - alat) / 9, 0, 1)
    wn_w = 0.04 + 0.10 * np.clip((28 - alat) / 6, 0, 1)
    l3f = l3.astype(np.float32)
    def sm(a):                                            # smooth over land only, so coasts and small islands keep their rain
        s = 4.0 * 3 / CS
        return ndimage.gaussian_filter(a * l3f, s) / np.maximum(ndimage.gaussian_filter(l3f, s), 2e-3) * 240000
    Ps = sm(0.5 * (ww_s * Pw + we_s * Pe + wn_s * Pn))    # Oct-Mar total, mm
    Pw_ = sm(0.5 * (ww_w * Pw + we_w * Pe + wn_w * Pn))   # Apr-Sep total, mm
    # the subtropical high: sinking air dries the interior around 27-37 S, most of all far from the sea
    inland = 1 - _sea_air(l3, 0, 500, CS) * 0.5 - _sea_air(l3, 180, 500, CS) * 0.5
    sub = np.exp(-((alat - 32) / 4.5) ** 2) * np.clip(ndimage.distance_transform_edt(l3) * CS / 450, 0, 1) ** 1.2
    sub = sub * np.clip(0.5 - X3 / 1400, 0.15, 1)          # strongest on the west side, under the cold current's high
    Ps = Ps * (1 - 0.55 * sub); Pw_ = Pw_ * (1 - 0.72 * sub)
    # interior summer storms: heat over the land draws in some moisture
    heat = np.clip((30 - alat) / 8, 0, 1) * np.clip(inland, 0, 1) * 60
    Ps = Ps + np.where(l3, heat, 0)
    if water is not None and water.any():                 # big lakes: lake breezes set off summer storms around their shores
        _dl = ndimage.distance_transform_edt(~water).astype(np.float32) * CS
        lk = np.exp(-_dl / 70)
        Ps = Ps + np.where(l3, 330 * lk, 0); Pw_ = Pw_ + np.where(l3, 130 * lk, 0)
    A = Ps + Pw_
    capped = np.where(A > 2200, 2200 + 2800 * np.tanh((A - 2200) / 2800), A)   # no runaway orographic totals
    f = np.where(A > 0, capped / np.maximum(A, 1e-6), 1)
    Ps, Pw_ = np.where(l3, Ps * f, 0).astype(np.float32), np.where(l3, Pw_ * f, 0).astype(np.float32)
    Pmm = Ps + Pw_
    # monthly rain: a smooth yearly cycle that reproduces the two half-year totals
    r = np.clip(6 * (Ps - Pw_) / (3.864 * np.maximum(Pmm, 1e-3)), -0.97, 0.97)
    ang = [2 * math.pi * (m + 0.5) / 12 for m in range(12)]
    Pm = np.stack([Pmm / 12 * (1 + r * math.cos(a_)) for a_ in ang]).astype(np.float32)
    log("climate: rain")
    # ------------------------------------------------------------------ temperature
    sea_w = _sea_air(l3, 0, 220, CS)                       # air off the western sea
    sea_e = _sea_air(l3, 180, 220, CS)                     # air off the eastern sea
    sea_n = _sea_air(l3, 90, 220, CS)                      # air off the northern sea
    dist = ndimage.distance_transform_edt(l3).astype(np.float32) * CS
    near = np.exp(-dist / 260)
    wind_w = np.clip((alat - 30) / 10, 0.25, 1)            # how westerly the year is
    mar = np.clip(np.maximum.reduce([near, wind_w * sea_w, (1 - wind_w) * 0.8 * sea_e, 0.6 * sea_n]), 0, 1)
    cont = 1 - mar                                         # 0 on the coast, ~1 deep inland
    cold_cur = 2.6 * _sea_air(l3, 0, 90, CS) * np.clip((40 - alat) / 7, 0, 1) * np.clip((alat - 18) / 6, 0, 1)
    warm_cur = 1.4 * _sea_air(l3, 180, 120, CS) * np.clip((42 - alat) / 10, 0, 1)
    T_ann_sl = _zonal_t(alat) - cold_cur + warm_cur + 1.2 * cont * np.clip((36 - alat) / 8, 0, 1)
    amp = 2.9 + 0.05 * (alat - 20) + 5.6 * cont                 # half the summer-winter swing
    amp = np.where(l3, amp, 2.6 + 0.04 * (alat - 20)).astype(np.float32)
    elev = np.where(l3, e3, 0)
    T_ann = T_ann_sl - 6.0 * elev / 1000
    Tm = np.stack([T_ann + amp * math.cos(2 * math.pi * (m - 0.55) / 12) for m in range(12)]).astype(np.float32)
    Tm = polar_winter(Tm, l3, water if water is not None else np.zeros_like(l3), alat, CS)
    if ice3 is not None and ice3.any():
        Tm[:, ice3] = np.minimum(Tm[:, ice3], -12)
    log("climate: temperature")
    return dict(Pmm=Pmm.astype(np.float32), Ps=Ps, Pw=Pw_, Pm=Pm, Tm=Tm, T_ann=T_ann.astype(np.float32),
                T03=(T_ann + 6.5 * elev / 1000).astype(np.float32), cont=cont.astype(np.float32), alat=alat.astype(np.float32))


def koppen(Tm, Pm, land):
    """Koppen-Geiger class index per cell (see KOPPEN), southern-hemisphere seasons."""
    MAT = Tm.mean(0); MAP = Pm.sum(0)
    Tc = Tm.min(0); Th = Tm.max(0)
    Pdry = Pm.min(0)
    Ps = Pm[SUMMER]; Pw = Pm[WINTER]
    Psdry, Pswet, Pwdry, Pwwet = Ps.min(0), Ps.max(0), Pw.min(0), Pw.max(0)
    Psum = Ps.sum(0)
    Pth = np.where(Psum >= 0.7 * MAP, 2 * MAT + 28, np.where(MAP - Psum >= 0.7 * MAP, 2 * MAT, 2 * MAT + 14))   # mm; dry if MAP < 10 Pth
    Pth = np.maximum(Pth, 0)
    n10 = (Tm >= 10).sum(0)
    out = np.zeros(MAT.shape, np.uint8)
    s_ = (Psdry < 40) & (Psdry < Pwwet / 3)
    w_ = (Pwdry < Pswet / 10)
    sec = np.where(s_, "s", np.where(w_, "w", "f"))
    third = np.where(Th >= 22, "a", np.where(n10 >= 4, "b", np.where(Tc < -38, "d", "c")))
    code = np.full(MAT.shape, "", dtype=object)
    E = Th < 10
    B = ~E & (MAP < 10 * Pth)
    A = ~E & ~B & (Tc >= 18)
    C = ~E & ~B & ~A & (Tc > 0)
    Dm = ~E & ~B & ~A & ~C
    code[E] = np.where(Th[E] > 0, "ET", "EF")
    code[B] = np.where(MAP[B] < 5 * Pth[B], "BW", "BS").astype(object) + np.where(MAT[B] >= 18, "h", "k").astype(object)
    am = Pdry >= 100 - MAP / 25
    code[A] = np.where(Pdry[A] >= 60, "Af", np.where(am[A], "Am", np.where(s_[A], "As", "Aw")))
    third_c = np.where(third == "d", "c", third)
    code[C] = ("C" + sec[C].astype(object) + third_c[C].astype(object))
    code[Dm] = ("D" + sec[Dm].astype(object) + third[Dm].astype(object))
    for c, i in K_IDX.items():
        out[(code == c) & land] = i
    return out


def biomes(Tm, Pm, kop, land, elev, coast_d, alat, salt, ice):
    """Natural biome index per cell (see BIOMES)."""
    MAT = Tm.mean(0); MAP = Pm.sum(0); Tc = Tm.min(0); Th = Tm.max(0)
    code = np.array([""] + [c for c, _, _ in KOPPEN], dtype=object)[kop]
    first = np.array([c[:1] if c else "" for c in code.ravel()], dtype=object).reshape(code.shape)
    b = np.zeros(MAT.shape, np.uint8)
    put = lambda m, name: b.__setitem__(m & land & (b == 0), B_IDX[name])
    put(ice | (code == "EF"), "Ice and permanent snow")
    put(salt, "Salt pans and playas")
    sub = (alat > 46.5) & (Th < 13)
    put(sub & ((code == "ET") | (code == "Cfc") | (Th < 11)), "Subantarctic tussock and peat")
    put(code == "ET", "Alpine tundra and fell")
    tl = Th < 10.0                                                   # above the tree line
    put(tl, "Alpine tundra and fell")
    put((first == "A") & (coast_d < 4.5) & (elev < 12), "Mangrove and tidal wetland")
    put(((code == "Cfa") | (code == "Cwa")) & (Tc >= 13) & (coast_d < 4.5) & (elev < 10) & (alat < 29), "Mangrove and tidal wetland")
    put((code == "Af") | (code == "Am"), "Tropical moist forest")
    put((code == "Aw") | (code == "As"), "Tropical savanna and dry forest")
    put((code == "BWh") | (code == "BWk"), "Desert and semi-desert")
    put(code == "BSh", "Dry savanna and thorn scrub")
    put(code == "BSk", "Grassland and steppe")
    montane = (elev > 1100) & (Th < 17)
    put(montane & (MAP >= 700), "Montane forest and shrubland")
    put(np.isin(code, ["Csa", "Csb", "Csc"]), "Mediterranean scrub and woodland")
    warm = (Tc >= 10) | ((Th >= 22) & (Tc >= 5))
    put(warm & (MAP >= 1150), "Subtropical moist forest")
    put((MAP >= 1700) | ((MAP >= 1300) & (Th < 17)), "Temperate rainforest")
    put((MAP >= 900) & ~warm, "Temperate broadleaf and mixed forest")
    rel = ndimage.maximum_filter(elev, 5) - ndimage.minimum_filter(elev, 5)    # local relief over ~15 km
    put((MAP < 900) & (rel < 170) & (Tc > 2) & (alat < 38) & ~((code == "Cfa") & (MAP > 800)), "Grassland and steppe")   # open plains: prairie
    put(MAP >= 620, "Open woodland")
    put(MAP > 0, "Grassland and steppe")
    return b
