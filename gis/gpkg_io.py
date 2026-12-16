"""Create and fill the Kreney GeoPackage with GDAL/OGR, following schema.py."""
from osgeo import ogr, osr, gdal
import schema as S

gdal.UseExceptions()
ogr.UseExceptions()

GEOM = {"Point": ogr.wkbPoint, "LineString": ogr.wkbLineString, "Polygon": ogr.wkbPolygon,
        "MultiPolygon": ogr.wkbMultiPolygon, "MultiLineString": ogr.wkbMultiLineString, "None": ogr.wkbNone}
FTYPE = {"str": ogr.OFTString, "int": ogr.OFTInteger64, "real": ogr.OFTReal, "datetime": ogr.OFTDateTime}
NOW = "strftime('%Y-%m-%dT%H:%M:%fZ','now')"


def open_gpkg(path, update=True):
    return gdal.OpenEx(str(path), gdal.OF_VECTOR | (gdal.OF_UPDATE if update else 0))


def create_gpkg(path):
    drv = ogr.GetDriverByName("GPKG")
    ds = drv.CreateDataSource(str(path))
    ds = None
    ds = open_gpkg(path)
    add_domains(ds)
    create_registry(ds)
    return ds


def add_domains(ds):
    have = set(ds.GetFieldDomainNames() or [])
    for name, (desc, values) in S.DOMAINS.items():
        if name in have:
            continue
        dom = ogr.CreateCodedFieldDomain(name, desc, ogr.OFTString, ogr.OFSTNone, dict(S.D(values)))
        ds.AddFieldDomain(dom)


def create_registry(ds):
    """kid_registry: one row per layer, holding its ID prefix and the next free number."""
    if ds.GetLayerByName("kid_registry") is None:
        lyr = ds.CreateLayer("kid_registry", geom_type=ogr.wkbNone,
                             options=["DESCRIPTION=ID prefix and next free number for every layer"])
        for n, t in [("layer_name", ogr.OFTString), ("prefix", ogr.OFTString), ("layer_group", ogr.OFTString),
                     ("description", ogr.OFTString), ("next_number", ogr.OFTInteger64)]:
            lyr.CreateField(ogr.FieldDefn(n, t))
        ds.ExecuteSQL('CREATE UNIQUE INDEX IF NOT EXISTS kid_registry_layer ON kid_registry(layer_name)')
        ds.ExecuteSQL('CREATE UNIQUE INDEX IF NOT EXISTS kid_registry_prefix ON kid_registry(prefix)')


def field_defn(name, typ, domain, alias, comment):
    fd = ogr.FieldDefn(name, FTYPE[typ])
    if domain:
        fd.SetDomainName(domain)
    fd.SetAlternativeName(alias)
    fd.SetComment(comment)
    return fd


def create_layer(ds, name):
    prefix, geom, group, desc, _, _ = S.LAYERS[name]
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(S.STORAGE_EPSG)
    srs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    lyr = ds.CreateLayer(name, srs=srs, geom_type=GEOM[geom],
                         options=["GEOMETRY_NAME=geom", "FID=fid", "DESCRIPTION=" + desc, "SPATIAL_INDEX=YES"])
    for f in S.fields_of(name):
        lyr.CreateField(field_defn(*f))
    reg = ds.GetLayerByName("kid_registry")
    feat = ogr.Feature(reg.GetLayerDefn())
    for k, v in [("layer_name", name), ("prefix", prefix), ("layer_group", group), ("description", desc), ("next_number", 1)]:
        feat.SetField(k, v)
    reg.CreateFeature(feat)
    return lyr


def install_rules(ds, name):
    """Database rules that keep IDs and timestamps right however the data is edited (QGIS, scripts, SQL)."""
    t = name
    for sql in [
        f'CREATE UNIQUE INDEX IF NOT EXISTS "{t}_kid_unique" ON "{t}"(kid)',
        # a new feature without an ID gets the next one from the registry, and a creation time
        f'''CREATE TRIGGER IF NOT EXISTS "{t}_kid_assign" AFTER INSERT ON "{t}" FOR EACH ROW
            WHEN NEW.kid IS NULL OR NEW.kid = '' BEGIN
              UPDATE "{t}" SET kid = (SELECT prefix || '-' || printf('%04d', next_number) FROM kid_registry WHERE layer_name = '{t}')
                WHERE fid = NEW.fid;
              UPDATE kid_registry SET next_number = next_number + 1 WHERE layer_name = '{t}';
            END''',
        # a feature inserted with an explicit ID keeps it, and the counter moves past it
        f'''CREATE TRIGGER IF NOT EXISTS "{t}_kid_counter" AFTER INSERT ON "{t}" FOR EACH ROW
            WHEN NEW.kid IS NOT NULL AND NEW.kid <> '' BEGIN
              UPDATE kid_registry SET next_number = max(next_number, CAST(substr(NEW.kid, instr(NEW.kid, '-') + 1) AS INTEGER) + 1)
                WHERE layer_name = '{t}' AND NEW.kid LIKE prefix || '-%';
            END''',
        f'''CREATE TRIGGER IF NOT EXISTS "{t}_created" AFTER INSERT ON "{t}" FOR EACH ROW
            WHEN NEW.created_at IS NULL BEGIN
              UPDATE "{t}" SET created_at = {NOW}, updated_at = {NOW} WHERE fid = NEW.fid;
            END''',
        # IDs are permanent
        f'''CREATE TRIGGER IF NOT EXISTS "{t}_kid_locked" BEFORE UPDATE OF kid ON "{t}" FOR EACH ROW
            WHEN OLD.kid IS NOT NULL AND OLD.kid <> '' AND NEW.kid IS NOT OLD.kid BEGIN
              SELECT RAISE(ABORT, 'kid is permanent and cannot be changed');
            END''',
        f'''CREATE TRIGGER IF NOT EXISTS "{t}_touch" AFTER UPDATE ON "{t}" FOR EACH ROW
            WHEN NEW.updated_at IS OLD.updated_at AND OLD.updated_at IS NOT {NOW} BEGIN
              UPDATE "{t}" SET updated_at = {NOW} WHERE fid = NEW.fid;
            END''',
        # name_status follows the name unless set on purpose
        f'''CREATE TRIGGER IF NOT EXISTS "{t}_status_default" AFTER INSERT ON "{t}" FOR EACH ROW
            WHEN NEW.name_status IS NULL BEGIN
              UPDATE "{t}" SET name_status = CASE WHEN coalesce(NEW.name, '') = '' THEN 'unnamed' ELSE 'working' END
                WHERE fid = NEW.fid;
            END''',
    ]:
        ds.ExecuteSQL(sql)


def add_features(lyr, records):
    """records: list of (shapely geometry, dict of fields)."""
    defn = lyr.GetLayerDefn()
    names = {defn.GetFieldDefn(i).GetName() for i in range(defn.GetFieldCount())}
    gtype = lyr.GetGeomType()
    lyr.StartTransaction()
    for geom, props in records:
        f = ogr.Feature(defn)
        for k, v in props.items():
            if k not in names:
                raise KeyError(f"{lyr.GetName()}: unknown field {k}")
            if v is None or (isinstance(v, float) and v != v):
                continue
            f.SetField(k, v)
        if geom is not None:
            g = ogr.CreateGeometryFromWkb(geom.wkb)
            if gtype == ogr.wkbMultiPolygon:
                g = ogr.ForceToMultiPolygon(g)
            elif gtype == ogr.wkbPolygon and g.GetGeometryType() == ogr.wkbMultiPolygon:
                raise ValueError("multipart geometry for a Polygon layer")
            f.SetGeometry(g)
        lyr.CreateFeature(f)
    lyr.CommitTransaction()
