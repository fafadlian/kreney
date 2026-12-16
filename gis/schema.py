"""Kreney GIS schema: every layer, field, ID prefix and allowed value, in one place.

build_gis.py creates the GeoPackage from this, and kgis.py validates against it.
To add a layer or a field later, add it here first, then run `python kgis.py migrate`.
"""

GPKG_NAME = "kreney.gpkg"

# The Kreney projection (azimuthal equidistant on a sphere), used for the rasters and for measuring.
CRS_KRENEY = "+proj=aeqd +lat_0=-35.8 +lon_0=67 +x_0=0 +y_0=0 +R=6371000 +units=m +no_defs"
# Equal-area twin of it, used only to compute areas.
CRS_AREA = "+proj=laea +lat_0=-35.8 +lon_0=67 +x_0=0 +y_0=0 +R=6371000 +units=m +no_defs"
# Vectors are stored in plain longitude/latitude.
STORAGE_EPSG = 4326

# ----------------------------------------------------------------------------- allowed values
DOMAINS = {
    "name_status": ("How settled a name is", [
        ("unnamed", "No name yet"),
        ("working", "Placeholder or proposed name, may change"),
        ("agreed", "Canon: agreed in the world bible"),
    ]),
    "land_type": ("Kind of land mass", ["continent", "island", "islet"]),
    "lake_type": ("Kind of lake", ["freshwater lake", "salt lake", "reservoir", "lagoon"]),
    "river_type": ("Kind of watercourse", ["river", "stream", "canal"]),
    "drains_to": ("Where a watercourse ends", ["sea", "lake", "river", "basin"]),
    "peak_type": ("Kind of summit", ["summit", "volcano"]),
    "volcano_status": ("Volcanic activity", ["active", "dormant", "extinct", "not volcanic"]),
    "range_type": ("Kind of upland", ["mountain range", "hills", "volcanic arc", "plateau", "escarpment"]),
    "landform_type": ("Kind of landform region", ["basin", "desert", "plain", "plateau", "valley", "delta",
                                                  "wetland", "peninsula", "region"]),
    "marine_type": ("Kind of sea area", ["ocean", "sea", "gulf", "bay", "strait", "channel", "fjord", "sound",
                                         "lagoon", "bank"]),
    "point_type": ("Kind of named point", ["region", "gulf", "bay", "cape", "peninsula", "strait", "sea gate",
                                           "pass", "river mouth", "triple junction", "sea basin", "island", "archipelago", "volcano", "delta", "lagoon", "spring", "waterfall",
                                           "cave", "landmark", "other"]),
    "tectonic_type": ("Kind of plate boundary", ["trench", "collision zone", "rift", "spreading ridge", "transform fault"]),
    "route_type": ("Kind of sea route", ["sea road", "shipping lane", "ferry route", "historic route"]),
    "territory_type": ("Kind of territory", ["national territory", "territorial claim", "dependency",
                                             "maritime zone"]),
    "settlement_rank": ("Rank of a settlement", ["national capital", "regional capital", "city", "town",
                                                 "village", "outpost", "ruin"]),
    "province_type": ("Kind of subdivision", ["province", "state", "territory", "district"]),
    "road_class": ("Road class", ["motorway", "trunk", "regional", "local", "historic route"]),
    "rail_class": ("Rail class", ["high-speed", "main line", "regional", "freight", "metro", "historic"]),
    "ferry_kind": ("Ferry kind", ["passenger", "vehicle", "rail", "freight"]),
    "map_class": ("Map importance", ["major", "minor"]),
}


def D(values):
    """Normalise a domain value list to (code, description) pairs."""
    return [v if isinstance(v, tuple) else (v, v) for v in values]


# ----------------------------------------------------------------------------- fields
# (name, type, domain or None, alias shown in QGIS, comment)
# types: str, int, real, datetime
NAME_FIELDS = [
    ("kid", "str", None, "Kreney ID", "Permanent ID, assigned automatically on insert. Never reused or changed."),
    ("name", "str", None, "Name", "Main name in English, as used in the atlas."),
    ("name_local", "str", None, "Local name", "Name in a Kreneyan language, once those exist."),
    ("name_alt", "str", None, "Other names", "Historic or alternative names, separated by ';'."),
    ("name_status", "str", "name_status", "Name status", "unnamed / working / agreed."),
    ("name_note", "str", None, "Name origin", "Etymology or the story behind the name."),
]
TAIL_FIELDS = [
    ("notes", "str", None, "Notes", "Free notes."),
    ("source", "str", None, "Source", "Where the geometry came from: generator v6.1, design6, manual, ..."),
    ("created_at", "datetime", None, "Created", "Set automatically."),
    ("updated_at", "datetime", None, "Updated", "Set automatically on every edit."),
]
LABEL_FIELDS = [
    ("label_lon", "real", None, "Label longitude", "Derived: a point inside the feature. Refreshed by kgis.py refresh."),
    ("label_lat", "real", None, "Label latitude", "Derived: a point inside the feature. Refreshed by kgis.py refresh."),
]
AREA = [("area_km2", "real", None, "Area (km2)", "Derived, equal-area. Refreshed by kgis.py refresh.")]
LENGTH = [("length_km", "real", None, "Length (km)", "Derived, on the sphere. Refreshed by kgis.py refresh.")]


def ftype(domain, alias="Type"):
    return [("feature_type", "str", domain, alias, "Allowed values: see the " + domain + " list.")]


# ----------------------------------------------------------------------------- layers
# name: (prefix, geometry, group, description, specific fields, derived kinds)
LAYERS = {
    # --- physical
    "land_masses": ("LND", "Polygon", "physical",
                    "The continent and every island, one feature per land mass.",
                    ftype("land_type") + [
                        ("island_group", "str", None, "Island group", "mainland / southern island / island / plateau island, or a named group."),
                        ("max_elev_m", "real", None, "Highest point (m)", "Derived from the elevation raster."),
                    ] + AREA + LABEL_FIELDS, {"area", "label"}),
    "lakes": ("LAK", "Polygon", "physical", "Lakes, freshwater and salt.",
              ftype("lake_type") + [
                  ("surface_elev_m", "real", None, "Surface height (m)", "Lake surface above sea level."),
              ] + AREA + LABEL_FIELDS, {"area", "label"}),
    "rivers": ("RIV", "LineString", "physical",
               "One feature per river, drawn from source to mouth. Tributaries point to the river they join.",
               ftype("river_type") + [
                   ("map_class", "str", "map_class", "Map class", "major = shown on the atlas (flow index >= 12,000)."),
                   ("parent_kid", "str", None, "Flows into (river)", "kid of the river it joins, if a tributary."),
                   ("drains_to", "str", "drains_to", "Drains to", "sea / lake / river / basin."),
                   ("drains_to_kid", "str", None, "Drains to (ID)", "kid of the lake or river it ends in."),
                   ("strahler", "int", None, "Stream order", "Strahler order at the mouth."),
                   ("flow_index", "real", None, "Flow index", "Yearly rain over the catchment (model units, ~million m3)."),
                   ("catchment_km2", "real", None, "Catchment (km2)", "Area draining through the mouth."),
                   ("source_lon", "real", None, "Source longitude", "Derived: first vertex."),
                   ("source_lat", "real", None, "Source latitude", "Derived: first vertex."),
                   ("mouth_lon", "real", None, "Mouth longitude", "Derived: last vertex."),
                   ("mouth_lat", "real", None, "Mouth latitude", "Derived: last vertex."),
               ] + LENGTH, {"length", "ends"}),
    "drainage_basins": ("BAS", "MultiPolygon", "physical",
                        "Catchments of the river systems that reach the sea or end inland.",
                        [("river_kid", "str", None, "Main river", "kid of the river that drains it."),
                         ("drains_to", "str", "drains_to", "Drains to", "sea / lake / basin.")]
                        + AREA + LABEL_FIELDS, {"area", "label"}),
    "peaks": ("PEK", "Point", "physical", "Summits and volcanoes with their height and prominence.",
              ftype("peak_type") + [
                  ("elevation_m", "real", None, "Height (m)", "Height above sea level."),
                  ("prominence_m", "real", None, "Prominence (m)", "Height above the lowest contour enclosing no higher summit."),
                  ("volcano_status", "str", "volcano_status", "Volcanic activity", "active / dormant / extinct / not volcanic."),
                  ("range_kid", "str", None, "Range", "kid of the mountain range it belongs to."),
              ], set()),
    "mountain_ranges": ("RNG", "MultiPolygon", "physical", "Mountain ranges, hill country and volcanic arcs.",
                        ftype("range_type") + [
                            ("parent_kid", "str", None, "Part of", "kid of the larger range it belongs to."),
                            ("max_elev_m", "real", None, "Highest point (m)", "Derived from the elevation raster."),
                        ] + AREA + LABEL_FIELDS, {"area", "label"}),
    "landform_regions": ("LFR", "MultiPolygon", "physical", "Basins, plains, plateaus, deserts and other natural regions.",
                         ftype("landform_type") + [
                             ("sketch_number", "int", None, "Sketch number", "Number on the original continent sketch."),
                         ] + AREA + LABEL_FIELDS, {"area", "label"}),
    "marine_regions": ("SEA", "MultiPolygon", "physical", "Named sea areas: seas, gulfs, bays, straits, channels.",
                       ftype("marine_type") + [
                           ("sketch_number", "int", None, "Sketch number", "Number on the original continent sketch."),
                       ] + AREA + LABEL_FIELDS, {"area", "label"}),
    "named_points": ("PNT", "Point", "physical",
                     "Named places not yet drawn as areas: regions, capes, bays, passes, gates, landmarks.",
                     ftype("point_type") + [
                         ("sketch_number", "int", None, "Sketch number", "Number on the original continent sketch."),
                         ("measure", "real", None, "Measure", "One key number, e.g. a strait's width."),
                         ("measure_unit", "str", None, "Measure unit", "Unit of the measure, e.g. km."),
                     ], set()),
    "tectonic_lines": ("TEC", "LineString", "physical", "Plate boundaries: trenches, collision zones, rifts.",
                       ftype("tectonic_type") + [
                           ("plates", "str", None, "Plates", "Which plates meet here."),
                       ] + LENGTH, {"length"}),
    # --- maritime and political
    "sea_routes": ("RTE", "LineString", "maritime", "Sea routes and shipping lanes.",
                   ftype("route_type") + LENGTH, {"length"}),
    "territories": ("TER", "MultiPolygon", "political", "Territories and claims outside the provinces.",
                    ftype("territory_type") + AREA + LABEL_FIELDS, {"area", "label"}),
    "provinces": ("PRV", "MultiPolygon", "political", "First-level subdivisions of Kreney (to be drawn).",
                  ftype("province_type") + [
                      ("capital_kid", "str", None, "Capital", "kid of the capital settlement."),
                      ("population", "int", None, "Population", "People."),
                      ("established", "int", None, "Established (year)", "Year in the Kreney calendar."),
                  ] + AREA + LABEL_FIELDS, {"area", "label"}),
    # --- human
    "settlements": ("SET", "Point", "human", "Cities, towns and villages (to be placed).",
                    ftype("settlement_rank", "Rank") + [
                        ("population", "int", None, "Population", "People in the urban area."),
                        ("founded", "int", None, "Founded (year)", "Year in the Kreney calendar."),
                        ("role", "str", None, "Role", "port, gate, river crossing, pass, mining, ... separated by ';'."),
                        ("province_kid", "str", None, "Province", "kid of the province it lies in."),
                        ("elevation_m", "real", None, "Height (m)", "Derived from the elevation raster."),
                    ], set()),
    "roads": ("ROD", "LineString", "human", "Roads (to be drawn).",
              ftype("road_class", "Class") + [
                  ("ref", "str", None, "Route number", "e.g. K1."),
                  ("opened", "int", None, "Opened (year)", "Year in the Kreney calendar."),
              ] + LENGTH, {"length"}),
    "railways": ("RLY", "LineString", "human", "Railways (to be drawn).",
                 ftype("rail_class", "Class") + [
                     ("gauge_mm", "int", None, "Gauge (mm)", "Track gauge."),
                     ("electrified", "int", None, "Electrified", "1 = yes, 0 = no."),
                     ("opened", "int", None, "Opened (year)", "Year in the Kreney calendar."),
                 ] + LENGTH, {"length"}),
    "ferries": ("FRY", "LineString", "human", "Ferry lines (to be drawn).",
                ftype("ferry_kind", "Kind") + [
                    ("from_kid", "str", None, "From", "kid of the settlement at the start."),
                    ("to_kid", "str", None, "To", "kid of the settlement at the end."),
                ] + LENGTH, {"length"}),
    # --- analysis
    "analysis_regions": ("ARG", "MultiPolygon", "analysis",
                         "Draft regions behind the population table. Not provinces.",
                         [("population_millions", "real", None, "Population (millions)", "Draft model."),
                          ("density_per_km2", "real", None, "Density (per km2)", "Draft model.")]
                         + AREA + LABEL_FIELDS, {"area", "label"}),
}


def fields_of(layer):
    return NAME_FIELDS + LAYERS[layer][4] + TAIL_FIELDS
