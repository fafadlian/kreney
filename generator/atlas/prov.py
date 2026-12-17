# Build site/data/provinces.json (2026 draft provinces) from the GIS.
import json, csv
import geopandas as gpd
from shapely import affinity
from shapely.ops import unary_union

CRS = '+proj=aeqd +lat_0=-35.8 +lon_0=67 +R=6371000 +units=km'
GP = 'gis/kreney.gpkg'
gl = gpd.read_file(GP, layer='lands').to_crs(CRS).set_index('kid')
gr = gpd.read_file(GP, layer='regions').to_crs(CRS)
gp = gpd.read_file(GP, layer='provinces').to_crs(CRS).set_index('kid')
INS = dict(s=0.36, x0=1800, y0=-1000)
fsb = gr[gr.name.str.startswith('Far-south')].geometry.iloc[0].bounds


def place(geom, far):
    if far:
        geom = affinity.scale(geom, INS['s'], INS['s'], origin=(fsb[0], fsb[3]))
        geom = affinity.translate(geom, INS['x0'] - fsb[0], INS['y0'] - fsb[3])
    return geom


def path(geom):
    out = []
    for poly in getattr(geom, 'geoms', [geom]):
        for ring in [poly.exterior, *poly.interiors]:
            c = list(ring.coords)
            if len(c) < 4:
                continue
            out.append('M' + 'L'.join(f'{x:.0f},{-y:.0f}' for x, y in c[:-1]) + 'Z')
    return ''.join(out)


TYPE = {  # feature_type -> (legend label, colour)
    'province': ('Province of the Republic', None),
    'independent province': ('Independent province (own charter)', '#c47fc6'),
    'kingdom': ('Kingdom, member of the Union', '#efb877'),
    'free city': ('Free city, member of the Union', '#55bba3'),
    'crown domain': ("The Sheltan's crown lands", '#7656ad'),
    'crown country': ('Country under the crown (Pulu-pulu)', '#d2a8e8'),
    'sworn reserve': ('Sworn reserve (the High Hima)', '#86bd70'),
    'union land': ('Union land (capital district, gate, ranges)', '#a7aaac'),
}
PAL = ['#9db3e0', '#a9d3d8', '#c8bfe6', '#d9d2bb', '#85b0d8', '#b7c9b9']
HIMA_C = '#86bd70'

units = list(gp.index)
# greedy colouring of Republic provinces so neighbours differ
prov = [k for k in units if gp.loc[k, 'feature_type'] == 'province']
geo = {k: gp.loc[k].geometry.buffer(2) for k in prov}
nb = {k: [j for j in prov if j != k and geo[k].intersects(geo[j])] for k in prov}
col = {}
for k in sorted(prov, key=lambda k: -len(nb[k])):
    used = {col[j] for j in nb[k] if j in col}
    col[k] = next(c for c in range(len(PAL)) if c not in used)

U = []
for k in units:
    r = gp.loc[k]
    t = r['feature_type']
    c = PAL[col[k]] if t == 'province' else TYPE[t][1]
    lands = gl[gl.province_kid == k]
    geoms = [place(g, reg.startswith('Far-south')) for g, reg in zip(lands.geometry, lands.region)]
    g = unary_union(geoms).buffer(0).simplify(2.5, preserve_topology=True)
    name = r['name']
    SHORT = {'Capital district (Sjahid)': 'Sjahid', 'Desert test range': 'Test range', 'Far-south naval base': 'Naval base',
             'Central Independent Kingdom': "Sheltan's island", 'Free City of Steefleit': 'Steefleit'}
    short = "Sheltan's Hima" if name.startswith('CIK:') else SHORT.get(name, name)
    U.append({'k': k, 'n': name, 's': short, 't': t, 'm': r['union_member'], 'c': c,
              'pop': round(float(r['population']) / 1e6, 2), 'a': round(float(r['area_km2'])),
              'lc': int(r['land_count']), 'h': r['hima'] if isinstance(r['hima'], str) else '', 'd': path(g)})
ix = {u['k']: i for i, u in enumerate(U)}
LAND = {kid: [ix[x.province_kid], x.hima if isinstance(x.hima, str) else ''] for kid, x in gl.iterrows() if isinstance(x.province_kid, str)}
out = {'units': U, 'land': LAND, 'types': {k: v[0] for k, v in TYPE.items()}, 'hima_c': HIMA_C,
       'title': 'Provinces (2026 draft)'}
json.dump(out, open('docs/map/data/provinces.json', 'w'), ensure_ascii=False, separators=(',', ':'), allow_nan=False)
print(len(U), 'units', len(LAND), 'lands', 'colours used', sorted(set(col.values())))
