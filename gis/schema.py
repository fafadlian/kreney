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
    "province_type": ("Kind of subdivision", [
        ("province", "An ordinary province of the Republic"),
        ("independent province", "A province of the Republic with its own charter and wider self-rule"),
        ("kingdom", "A protected kingdom that is a member of the Union in its own right"),
        ("free city", "A self-governing city that is a member of the Union"),
        ("crown domain", "Land ruled directly by the Sheltan"),
        ("crown country", "A country under the Sheltan's crown, outside the Republic"),
        ("union land", "Land held by the Union itself: the capital district, the channel gate and the military ranges"),
        ("sworn reserve", "A sacred reserve held under oath, closed to settlement"),
        "state", "territory", "district"]),
    "road_class": ("Road class", ["motorway", "trunk", "regional", "local", "historic route"]),
    "rail_class": ("Rail class", ["high-speed", "main line", "regional", "freight", "metro", "historic"]),
    "ferry_kind": ("Ferry kind", ["passenger", "vehicle", "rail", "freight"]),
    "map_class": ("Map importance", ["major", "minor"]),
    "region_type": ("Kind of region", [("working region", "A named region used across the project; not a province")]),
    "land_relief": ("Relief of a base land", [("lowland", "Mostly below 300 m and flat"), ("plateau", "Raised but fairly flat"),
                                              ("hills", "Rolling or broken ground"), ("highlands", "High ground, mostly above 700 m"),
                                              ("mountains", "High ranges")]),
    "koppen_class": ("Koppen-Geiger climate class", [
        ("Af", "Tropical rainforest"),
        ("Am", "Tropical monsoon"),
        ("Aw", "Tropical savanna, dry winter"),
        ("As", "Tropical savanna, dry summer"),
        ("BWh", "Hot desert"),
        ("BWk", "Cold desert"),
        ("BSh", "Hot steppe"),
        ("BSk", "Cold steppe"),
        ("Csa", "Mediterranean, hot summer"),
        ("Csb", "Mediterranean, warm summer"),
        ("Csc", "Mediterranean, cold summer"),
        ("Cwa", "Monsoon-influenced humid subtropical"),
        ("Cwb", "Subtropical highland, dry winter"),
        ("Cwc", "Cold subtropical highland"),
        ("Cfa", "Humid subtropical"),
        ("Cfb", "Oceanic"),
        ("Cfc", "Subpolar oceanic"),
        ("Dsa", "Continental, dry hot summer"),
        ("Dsb", "Continental, dry warm summer"),
        ("Dsc", "Subarctic, dry summer"),
        ("Dsd", "Subarctic, dry summer, very cold winter"),
        ("Dwa", "Continental, dry winter, hot summer"),
        ("Dwb", "Continental, dry winter, warm summer"),
        ("Dwc", "Subarctic, dry winter"),
        ("Dwd", "Subarctic, very cold dry winter"),
        ("Dfa", "Continental, hot summer"),
        ("Dfb", "Continental, warm summer"),
        ("Dfc", "Subarctic"),
        ("Dfd", "Subarctic, very cold winter"),
        ("ET", "Tundra"),
        ("EF", "Ice cap"),
    ]),
    "biome_type": ("Natural biome", [
        ("Tropical moist forest", "Evergreen and semi-evergreen forest of the wet tropics"),
        ("Mangrove and tidal wetland", "Mangrove forest, salt marsh and tidal flats on warm sheltered coasts"),
        ("Tropical savanna and dry forest", "Tall grass with scattered trees, and dry forest that drops its leaves in the dry season"),
        ("Subtropical moist forest", "Warm, wet broadleaf forest with laurels, palms and tree ferns"),
        ("Open woodland", "Myrtle-family (eucalypt-like) woodland over grass, the classic dry-forest country"),
        ("Mediterranean scrub and woodland", "Evergreen hard-leaved scrub, heath and open forest of dry summers and wet winters"),
        ("Grassland and steppe", "Tall prairie on the moister plains, short-grass steppe on the dry ones, much of it on deep wind-blown loess; the herd and horse country"),
        ("Dry savanna and thorn scrub", "Hot, dry grass and thorn bush on the desert fringe"),
        ("Desert and semi-desert", "Sparse shrubs, bare rock, gravel plains and dunes"),
        ("Salt pans and playas", "Flat salt crusts of closed basins, lakes only after rare floods"),
        ("Temperate broadleaf and mixed forest", "Cool, moist forest of southern beech, myrtle and podocarp"),
        ("Temperate rainforest", "Very wet, mossy Gondwanan forest of southern beech, podocarps and monkey-puzzle conifers"),
        ("Montane forest and shrubland", "Cool forest and scrub of the mountain slopes below the tree line"),
        ("Alpine tundra and fell", "Grass, cushion plants and bare rock above the tree line"),
        ("Subantarctic tussock and peat", "Wind-swept tussock grass, peat bogs and megaherbs of the cold southern islands"),
        ("Ice and permanent snow", "Glaciers and ice caps"),
    ]),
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
    # --- reference
    "regions": ("REG", "MultiPolygon", "reference",
                "Named working regions used across the project: the history, the climate notes and the population model. Not provinces.",
                ftype("region_type") + [
                    ("history_key", "str", None, "History table row", "The region's row in history/09_regions_by_era.csv; empty if the table has none yet."),
                ] + AREA + LABEL_FIELDS, {"area", "label"}),
    "lands": ("LDS", "MultiPolygon", "reference",
              "Base lands: small units of about 11,500 km2 cut along ridges, big rivers and coasts. Regions, kingdoms, provinces and settlements are built from them. Most stay unnamed; name only those that matter.",
              ftype("land_relief", "Relief") + [
                  ("land_no", "int", None, "Land number", "Number from the generator (lands6), north to south within each region."),
                  ("region_kid", "str", None, "Region (ID)", "kid of the working region the land belongs to."),
                  ("region", "str", None, "Region", "Name of the working region."),
                  ("setting", "str", None, "Setting", "coast, inland or island."),
                  ("elev_mean_m", "real", None, "Mean height (m)", "Mean ground height."),
                  ("elev_max_m", "real", None, "Highest point (m)", "Highest ground height."),
                  ("koppen", "str", "koppen_class", "Main climate", "Most common Koppen class."),
                  ("biome", "str", "biome_type", "Main biome", "Most common natural biome."),
                  ("rain_mm", "real", None, "Rain (mm a year)", "Mean yearly rain."),
                  ("temp_jan_c", "real", None, "January (C)", "Mean January temperature: midsummer."),
                  ("temp_jul_c", "real", None, "July (C)", "Mean July temperature: midwinter."),
                  ("province_kid", "str", None, "Province (ID)", "kid of the province or other first-level unit (2026 draft)."),
                  ("province", "str", None, "Province", "Name of the province or other first-level unit (2026 draft)."),
                  ("union_member", "str", None, "Union member", "Republic, Rührenzeug, the Free City of Steefleit, ... (2026 draft)."),
                  ("hima", "str", None, "Hima", "The hima reserve the land is part of, if any (2026 draft)."),
                  ("description", "str", None, "Description", "Short generated summary of the land's traits."),
              ] + AREA + LABEL_FIELDS, {"area", "label"}),
    # --- climate
    "climate_zones": ("CLZ", "MultiPolygon", "climate",
                      "Koppen-Geiger climate zones from the climate model, one feature per class. Southern-hemisphere seasons: summer is October to March.",
                      ftype("koppen_class", "Class") + AREA + LABEL_FIELDS, {"area", "label"}),
    "biomes": ("BIO", "MultiPolygon", "climate",
               "Natural biomes: the vegetation the land would carry with no farms or towns. One feature per connected area of 300 km2 or more, so each can be named.",
               ftype("biome_type", "Biome") + AREA + LABEL_FIELDS, {"area", "label"}),
    "climate_stations": ("CLS", "Point", "climate",
                         "Climate normals for a lowland spot in each key region: monthly temperature and rain.",
                         [("elevation_m", "real", None, "Height (m)", "Height of the station."),
                          ("koppen", "str", "koppen_class", "Koppen class", "Climate class at the station."),
                          ("biome", "str", "biome_type", "Biome", "Natural biome at the station."),
                          ("T_mean_C", "real", None, "Mean temperature (C)", "Yearly mean."),
                          ("P_year_mm", "real", None, "Yearly rain (mm)", "Yearly total."),
                         ("T_Jan", "real", None, "Temperature Jan (C)", "Monthly mean air temperature."),
                         ("T_Feb", "real", None, "Temperature Feb (C)", "Monthly mean air temperature."),
                         ("T_Mar", "real", None, "Temperature Mar (C)", "Monthly mean air temperature."),
                         ("T_Apr", "real", None, "Temperature Apr (C)", "Monthly mean air temperature."),
                         ("T_May", "real", None, "Temperature May (C)", "Monthly mean air temperature."),
                         ("T_Jun", "real", None, "Temperature Jun (C)", "Monthly mean air temperature."),
                         ("T_Jul", "real", None, "Temperature Jul (C)", "Monthly mean air temperature."),
                         ("T_Aug", "real", None, "Temperature Aug (C)", "Monthly mean air temperature."),
                         ("T_Sep", "real", None, "Temperature Sep (C)", "Monthly mean air temperature."),
                         ("T_Oct", "real", None, "Temperature Oct (C)", "Monthly mean air temperature."),
                         ("T_Nov", "real", None, "Temperature Nov (C)", "Monthly mean air temperature."),
                         ("T_Dec", "real", None, "Temperature Dec (C)", "Monthly mean air temperature."),
                         ("P_Jan", "real", None, "Rain Jan (mm)", "Monthly rain."),
                         ("P_Feb", "real", None, "Rain Feb (mm)", "Monthly rain."),
                         ("P_Mar", "real", None, "Rain Mar (mm)", "Monthly rain."),
                         ("P_Apr", "real", None, "Rain Apr (mm)", "Monthly rain."),
                         ("P_May", "real", None, "Rain May (mm)", "Monthly rain."),
                         ("P_Jun", "real", None, "Rain Jun (mm)", "Monthly rain."),
                         ("P_Jul", "real", None, "Rain Jul (mm)", "Monthly rain."),
                         ("P_Aug", "real", None, "Rain Aug (mm)", "Monthly rain."),
                         ("P_Sep", "real", None, "Rain Sep (mm)", "Monthly rain."),
                         ("P_Oct", "real", None, "Rain Oct (mm)", "Monthly rain."),
                         ("P_Nov", "real", None, "Rain Nov (mm)", "Monthly rain."),
                         ("P_Dec", "real", None, "Rain Dec (mm)", "Monthly rain.")], set()),
    # --- maritime and political
    "sea_routes": ("RTE", "LineString", "maritime", "Sea routes and shipping lanes.",
                   ftype("route_type") + LENGTH, {"length"}),
    "territories": ("TER", "MultiPolygon", "political", "Territories and claims outside the provinces.",
                    ftype("territory_type") + AREA + LABEL_FIELDS, {"area", "label"}),
    "provinces": ("PRV", "MultiPolygon", "political", "First-level subdivisions of Kreney. Seeded from the 2026 draft (data/tables/provinces_draft_v1.csv), one feature per unit, built from whole base lands.",
                  ftype("province_type") + [
                      ("union_member", "str", None, "Union member", "The member of the Union the unit belongs to: Republic, Rührenzeug, the Free City of Steefleit, ..."),
                      ("hima", "str", None, "Hima", "Smaller hima reserves inside the unit, separated by ';'."),
                      ("land_count", "int", None, "Base lands", "Number of base lands in the unit."),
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
