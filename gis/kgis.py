"""Everyday tools for the Kreney GeoPackage.

    python kgis.py stats                       how much is drawn and named, per layer
    python kgis.py validate                    check IDs, names, links between layers and geometry
    python kgis.py refresh                     recompute areas, lengths, label points, river ends, heights
    python kgis.py gazetteer [-o FILE]         export every feature with its ID, name and coordinates (CSV)
    python kgis.py names FILE [--apply]        read names from a CSV by kid (dry run unless --apply)
    python kgis.py migrate                     add layers and fields that schema.py has and the file lacks
    python kgis.py docs                        rewrite DATA_DICTIONARY.md from schema.py

Run from this folder, in a Python that has GDAL, geopandas and rasterio (see environment.yml).
"""
import argparse, csv, sys, warnings
from pathlib import Path

warnings.filterwarnings("ignore", category=DeprecationWarning)
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np
import geopandas as gpd
import pyogrio
import rasterio
from osgeo import gdal, ogr
from pyproj import Transformer, Geod
from shapely.ops import transform as stransform

import schema as S
import gpkg_io as IO

GPKG = HERE / S.GPKG_NAME
RAS = HERE.parent / "data" / "rasters"
to_area = Transformer.from_crs("EPSG:4326", S.CRS_AREA, always_xy=True).transform
to_k = Transformer.from_crs("EPSG:4326", S.CRS_KRENEY, always_xy=True).transform
GEOD = Geod(a=6371000, b=6371000)
NAME_COLS = ["name", "name_local", "name_alt", "name_status", "name_note"]
# fields that hold another feature's kid, and the layers it may point to
LINKS = {
    "parent_kid": {"rivers": ["rivers"], "mountain_ranges": ["mountain_ranges"]},
    "drains_to_kid": {"rivers": ["rivers", "lakes"]},
    "river_kid": {"drainage_basins": ["rivers"]},
    "range_kid": {"peaks": ["mountain_ranges"]},
    "capital_kid": {"provinces": ["settlements"]},
    "province_kid": {"settlements": ["provinces"]},
    "from_kid": {"ferries": ["settlements"]},
    "to_kid": {"ferries": ["settlements"]},
}


def read(layer, path=GPKG):
    return gpd.read_file(path, layer=layer, engine="pyogrio", fid_as_index=True)


def sql_val(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "NULL"
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    if isinstance(v, (float, np.floating)):
        return repr(float(v))
    return "'" + str(v).replace("'", "''") + "'"


def update_rows(ds, layer, rows):
    """rows: {fid: {field: value}}"""
    ds.StartTransaction()
    for fid, vals in rows.items():
        if vals:
            sets = ", ".join(f'"{k}" = {sql_val(v)}' for k, v in vals.items())
            ds.ExecuteSQL(f'UPDATE "{layer}" SET {sets} WHERE fid = {int(fid)}')
    ds.CommitTransaction()


def label_point(g):
    if g is None or g.is_empty:
        return None
    if g.geom_type in ("LineString", "MultiLineString"):
        return g.interpolate(0.5, normalized=True)
    if g.geom_type == "Point":
        return g
    return g.representative_point()


# ----------------------------------------------------------------------------- stats
def cmd_stats(a):
    print(f"{'layer':20s} {'features':>8s} {'agreed':>7s} {'working':>8s} {'unnamed':>8s}")
    for layer in S.LAYERS:
        df = read(layer)
        st = df["name_status"].value_counts()
        print(f"{layer:20s} {len(df):8d} {st.get('agreed', 0):7d} {st.get('working', 0):8d} {st.get('unnamed', 0):8d}")


# ----------------------------------------------------------------------------- validate
def cmd_validate(a):
    problems, warns = [], []
    layers = {l: read(l) for l in S.LAYERS}
    allkids = {}
    for layer, df in layers.items():
        prefix = S.LAYERS[layer][0]
        for fid, r in df.iterrows():
            k = r["kid"]
            where = f"{layer} fid {fid}"
            if not isinstance(k, str) or not k.startswith(prefix + "-"):
                problems.append(f"{where}: kid {k!r} should start with {prefix}-")
            elif k in allkids:
                problems.append(f"{where}: kid {k} also used in {allkids[k]}")
            else:
                allkids[k] = layer
            name = r["name"] if isinstance(r["name"], str) and r["name"].strip() else None
            stt = r["name_status"]
            if stt not in ("unnamed", "working", "agreed"):
                problems.append(f"{k}: name_status {stt!r} is not allowed")
            elif name and stt == "unnamed":
                problems.append(f"{k}: has a name but status 'unnamed'")
            elif not name and stt != "unnamed":
                problems.append(f"{k}: status {stt!r} but no name")
            g = r.geometry
            if g is None or g.is_empty:
                problems.append(f"{k}: no geometry")
            elif not g.is_valid:
                problems.append(f"{k}: invalid geometry")
        # allowed values for every field with a list
        for f in S.fields_of(layer):
            if f[2] and f[0] in df:
                allowed = {c for c, _ in S.D(S.DOMAINS[f[2]][1])}
                bad = df[df[f[0]].notna() & ~df[f[0]].isin(allowed)]
                for _, r in bad.iterrows():
                    problems.append(f"{r['kid']}: {f[0]} = {r[f[0]]!r} is not in the {f[2]} list")
        # the same name twice in one layer and type
        named = df[df["name"].notna() & (df["name"].astype(str).str.strip() != "")]
        keys = ["name", "feature_type"] if "feature_type" in df else ["name"]
        for key, grp in named.groupby(keys):
            if len(grp) > 1:
                warns.append(f"{layer}: {key} used by {', '.join(grp['kid'])}")
    # links between layers
    for field, per_layer in LINKS.items():
        for layer, targets in per_layer.items():
            df = layers[layer]
            if field not in df:
                continue
            for _, r in df[df[field].notna()].iterrows():
                t = allkids.get(r[field])
                if t is None:
                    problems.append(f"{r['kid']}: {field} {r[field]} does not exist")
                elif t not in targets:
                    problems.append(f"{r['kid']}: {field} {r[field]} is a {t} feature, expected {'/'.join(targets)}")
    # registry ahead of every used number
    reg = pyogrio.read_dataframe(GPKG, layer="kid_registry")
    for _, r in reg.iterrows():
        df = layers.get(r["layer_name"])
        if df is None or df.empty:
            continue
        nums = df["kid"].dropna().str.extract(r"-(\d+)$")[0].dropna().astype(int)
        if len(nums) and nums.max() >= r["next_number"]:
            problems.append(f"kid_registry: {r['layer_name']} next_number {r['next_number']} <= {nums.max()}")
    # settlements on land
    land = layers["land_masses"].union_all()
    for _, r in layers["settlements"].iterrows():
        if r.geometry is not None and not land.buffer(0.02).contains(r.geometry):
            warns.append(f"{r['kid']} ({r['name']}): not on land")
    for p in problems:
        print("PROBLEM", p)
    for w in warns:
        print("warning", w)
    print(f"{len(problems)} problems, {len(warns)} warnings, {len(allkids)} features checked")
    return 1 if problems else 0


# ----------------------------------------------------------------------------- refresh
class Rasters:
    def __init__(self):
        self.r = [rasterio.open(RAS / "elevation_main_1500m.tif"), rasterio.open(RAS / "elevation_overview_4500m.tif")]

    def sample(self, lon, lat):
        x, y = to_k(lon, lat)
        for r in self.r:
            b = r.bounds
            if b.left <= x <= b.right and b.bottom <= y <= b.top:
                return float(next(r.sample([(x, y)]))[0])
        return None

    def max_in(self, g):
        from rasterio import features as rf
        gk = stransform(to_k, g)
        c = g.representative_point()
        x, y = to_k(c.x, c.y)
        for r in self.r:
            b = r.bounds
            if b.left <= x <= b.right and b.bottom <= y <= b.top:
                win = rasterio.windows.from_bounds(*gk.bounds, transform=r.transform).round_offsets().round_lengths()
                win = win.intersection(rasterio.windows.Window(0, 0, r.width, r.height))
                a = r.read(1, window=win)
                m = rf.geometry_mask([gk], a.shape, r.window_transform(win), invert=True, all_touched=True)
                return float(a[m].max()) if m.any() else None
        return None


def cmd_refresh(a):
    ras = Rasters()
    ds = IO.open_gpkg(GPKG)
    total = 0
    for layer, spec in S.LAYERS.items():
        names = {f[0] for f in S.fields_of(layer)}
        df = read(layer)
        rows = {}
        for fid, r in df.iterrows():
            g = r.geometry
            if g is None or g.is_empty:
                continue
            v = {}
            if "area_km2" in names:
                v["area_km2"] = round(stransform(to_area, g).area / 1e6, 1)
            if "length_km" in names:
                v["length_km"] = round(GEOD.geometry_length(g) / 1000, 1)
            if "label_lon" in names:
                p = label_point(g)
                v["label_lon"], v["label_lat"] = round(p.x, 5), round(p.y, 5)
            if layer == "rivers":
                c = list(g.coords) if g.geom_type == "LineString" else list(g.geoms[0].coords) + list(g.geoms[-1].coords)
                v.update(source_lon=round(c[0][0], 5), source_lat=round(c[0][1], 5),
                         mouth_lon=round(c[-1][0], 5), mouth_lat=round(c[-1][1], 5))
            if layer in ("settlements",) or (layer == "peaks" and (r.get("elevation_m") is None or np.isnan(r.get("elevation_m")))):
                e = ras.sample(g.x, g.y)
                if e is not None:
                    v["elevation_m"] = round(e)
            if layer in ("land_masses", "mountain_ranges") and a.heights:
                e = ras.max_in(g)
                if e is not None:
                    v["max_elev_m"] = round(e)
            changed = {k: x for k, x in v.items() if not (k in r and r[k] == x)}
            if changed:
                rows[fid] = changed
        if rows:
            update_rows(ds, layer, rows)
            print(f"{layer}: {len(rows)} features updated")
            total += len(rows)
    ds = None
    print(f"refresh done, {total} features updated")


# ----------------------------------------------------------------------------- gazetteer
def cmd_gazetteer(a):
    out = Path(a.output)
    cols = ["kid", "layer", "feature_type"] + NAME_COLS + ["lon", "lat", "size", "size_unit", "part_of", "notes"]
    n = 0
    with open(out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for layer in S.LAYERS:
            if layer == "analysis_regions" and not a.all:
                continue
            df = read(layer)
            for fid, r in df.sort_values("kid").iterrows():
                p = label_point(r.geometry)
                size, unit = None, None
                for f, u in (("area_km2", "km2"), ("length_km", "km"), ("elevation_m", "m")):
                    if f in df and r[f] == r[f] and r[f] is not None:
                        size, unit = r[f], u
                        break
                part = next((r[f] for f in ("parent_kid", "range_kid", "river_kid", "province_kid") if f in df and isinstance(r[f], str)), "")
                row = {"kid": r["kid"], "layer": layer, "feature_type": r.get("feature_type", ""),
                       "lon": round(p.x, 5) if p is not None else "", "lat": round(p.y, 5) if p is not None else "",
                       "size": size if size is not None else "", "size_unit": unit or "", "part_of": part,
                       "notes": r["notes"] if isinstance(r["notes"], str) else ""}
                for c in NAME_COLS:
                    row[c] = r[c] if isinstance(r[c], str) else ""
                w.writerow(row)
                n += 1
    print(f"wrote {n} features to {out}")


# ----------------------------------------------------------------------------- names
def cmd_names(a):
    with open(a.file, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    if not rows or "kid" not in rows[0]:
        sys.exit("the CSV needs a 'kid' column, plus any of: " + ", ".join(NAME_COLS))
    by_layer = {}
    prefix_layer = {spec[0]: l for l, spec in S.LAYERS.items()}
    for row in rows:
        k = (row.get("kid") or "").strip()
        layer = prefix_layer.get(k.split("-")[0])
        if not layer:
            print("skip, unknown kid:", k)
            continue
        by_layer.setdefault(layer, {})[k] = row
    ds = IO.open_gpkg(GPKG) if a.apply else None
    changes = 0
    for layer, wanted in by_layer.items():
        df = read(layer)
        idx = {r["kid"]: (fid, r) for fid, r in df.iterrows()}
        upd = {}
        for k, row in wanted.items():
            if k not in idx:
                print("skip, no such feature:", k)
                continue
            fid, cur = idx[k]
            v = {}
            for c in NAME_COLS:
                if c not in row or row[c] is None:
                    continue
                new = row[c].strip()
                old = cur[c] if isinstance(cur[c], str) else ""
                if new == "" and c != "name_status":
                    continue          # empty cell = leave as is
                if new == "-":
                    new = ""          # a single dash clears the field
                if new != old:
                    v[c] = new or None
            name_after = v.get("name", cur["name"] if isinstance(cur["name"], str) else None)
            if "name_status" not in v or not v.get("name_status"):
                v.pop("name_status", None)
                if name_after and cur["name_status"] == "unnamed":
                    v["name_status"] = "working"
                elif not name_after and cur["name_status"] != "unnamed":
                    v["name_status"] = "unnamed"
            if v:
                upd[fid] = v
                print(f"{k}: " + "; ".join(f"{c}: {cur[c] if isinstance(cur[c], str) else ''!r} -> {x!r}" for c, x in v.items()))
        if upd and ds is not None:
            update_rows(ds, layer, upd)
        changes += len(upd)
    print(f"{changes} features {'updated' if a.apply else 'would change (dry run, add --apply)'}")


# ----------------------------------------------------------------------------- docs
def cmd_docs(a):
    """Write DATA_DICTIONARY.md from schema.py, so the documentation never drifts from the database."""
    L = ["# Kreney GIS data dictionary", "",
         "Generated from `schema.py` by `python kgis.py docs`. Do not edit by hand.", "",
         "Every layer is stored in longitude/latitude (EPSG:4326) in `kreney.gpkg`. "
         "Every feature has the name fields and the record fields below, plus the fields of its layer.", "",
         "## Fields on every layer", "", "| Field | Shown as | Meaning |", "| --- | --- | --- |"]
    for f in S.NAME_FIELDS + S.TAIL_FIELDS:
        L.append(f"| `{f[0]}` | {f[3]} | {f[4]} |")
    groups = {}
    for layer, spec in S.LAYERS.items():
        groups.setdefault(spec[2], []).append(layer)
    L += ["", "## Layers", "", "| Layer | ID prefix | Geometry | Group | What it holds |", "| --- | --- | --- | --- | --- |"]
    for layer, (prefix, geom, group, desc, _, _) in S.LAYERS.items():
        L.append(f"| `{layer}` | `{prefix}-` | {geom} | {group} | {desc} |")
    for layer, (prefix, geom, group, desc, fields, _) in S.LAYERS.items():
        L += ["", f"### {layer}", "", f"{desc} IDs look like `{prefix}-0001`. Geometry: {geom}.", "",
              "| Field | Shown as | Allowed values | Meaning |", "| --- | --- | --- | --- |"]
        for f in fields:
            L.append(f"| `{f[0]}` | {f[3]} | {('`' + f[2] + '`') if f[2] else ''} | {f[4]} |")
    L += ["", "## Allowed values", ""]
    for name, (desc, values) in S.DOMAINS.items():
        L.append(f"- **`{name}`** ({desc}): " + ", ".join(c for c, _ in S.D(values)))
    out = HERE / "DATA_DICTIONARY.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("wrote", out)


# ----------------------------------------------------------------------------- migrate
def cmd_migrate(a):
    ds = IO.open_gpkg(GPKG)
    IO.add_domains(ds)
    IO.create_registry(ds)
    for layer in S.LAYERS:
        lyr = ds.GetLayerByName(layer)
        if lyr is None:
            IO.create_layer(ds, layer)
            print("added layer", layer)
        else:
            d = lyr.GetLayerDefn()
            have = {d.GetFieldDefn(i).GetName() for i in range(d.GetFieldCount())}
            for f in S.fields_of(layer):
                if f[0] not in have:
                    lyr.CreateField(IO.field_defn(*f))
                    print(f"added field {layer}.{f[0]}")
        IO.install_rules(ds, layer)
    ds = None
    print("migrate done")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("stats")
    sub.add_parser("validate")
    p = sub.add_parser("refresh")
    p.add_argument("--heights", action="store_true", help="also recompute highest points of land masses and ranges (slower)")
    p = sub.add_parser("gazetteer")
    p.add_argument("-o", "--output", default=str(HERE / "gazetteer.csv"))
    p.add_argument("--all", action="store_true", help="include the analysis regions")
    p = sub.add_parser("names")
    p.add_argument("file")
    p.add_argument("--apply", action="store_true")
    sub.add_parser("migrate")
    sub.add_parser("docs")
    a = ap.parse_args()
    gdal.UseExceptions()
    sys.exit({"stats": cmd_stats, "validate": cmd_validate, "refresh": cmd_refresh, "gazetteer": cmd_gazetteer,
              "names": cmd_names, "migrate": cmd_migrate, "docs": cmd_docs}[a.cmd](a) or 0)


if __name__ == "__main__":
    main()
