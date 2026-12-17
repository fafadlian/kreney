# Kreney GIS data dictionary

Generated from `schema.py` by `python kgis.py docs`. Do not edit by hand.

Every layer is stored in longitude/latitude (EPSG:4326) in `kreney.gpkg`. Every feature has the name fields and the record fields below, plus the fields of its layer.

## Fields on every layer

| Field | Shown as | Meaning |
| --- | --- | --- |
| `kid` | Kreney ID | Permanent ID, assigned automatically on insert. Never reused or changed. |
| `name` | Name | Main name in English, as used in the atlas. |
| `name_local` | Local name | Name in a Kreneyan language, once those exist. |
| `name_alt` | Other names | Historic or alternative names, separated by ';'. |
| `name_status` | Name status | unnamed / working / agreed. |
| `name_note` | Name origin | Etymology or the story behind the name. |
| `notes` | Notes | Free notes. |
| `source` | Source | Where the geometry came from: generator v6.1, design6, manual, ... |
| `created_at` | Created | Set automatically. |
| `updated_at` | Updated | Set automatically on every edit. |

## Layers

| Layer | ID prefix | Geometry | Group | What it holds |
| --- | --- | --- | --- | --- |
| `land_masses` | `LND-` | Polygon | physical | The continent and every island, one feature per land mass. |
| `lakes` | `LAK-` | Polygon | physical | Lakes, freshwater and salt. |
| `rivers` | `RIV-` | LineString | physical | One feature per river, drawn from source to mouth. Tributaries point to the river they join. |
| `drainage_basins` | `BAS-` | MultiPolygon | physical | Catchments of the river systems that reach the sea or end inland. |
| `peaks` | `PEK-` | Point | physical | Summits and volcanoes with their height and prominence. |
| `mountain_ranges` | `RNG-` | MultiPolygon | physical | Mountain ranges, hill country and volcanic arcs. |
| `landform_regions` | `LFR-` | MultiPolygon | physical | Basins, plains, plateaus, deserts and other natural regions. |
| `marine_regions` | `SEA-` | MultiPolygon | physical | Named sea areas: seas, gulfs, bays, straits, channels. |
| `named_points` | `PNT-` | Point | physical | Named places not yet drawn as areas: regions, capes, bays, passes, gates, landmarks. |
| `tectonic_lines` | `TEC-` | LineString | physical | Plate boundaries: trenches, collision zones, rifts. |
| `regions` | `REG-` | MultiPolygon | reference | Named working regions used across the project: the history, the climate notes and the population model. Not provinces. |
| `lands` | `LDS-` | MultiPolygon | reference | Base lands: small units of about 11,500 km2 cut along ridges, big rivers and coasts. Regions, kingdoms, provinces and settlements are built from them. Most stay unnamed; name only those that matter. |
| `climate_zones` | `CLZ-` | MultiPolygon | climate | Koppen-Geiger climate zones from the climate model, one feature per class. Southern-hemisphere seasons: summer is October to March. |
| `biomes` | `BIO-` | MultiPolygon | climate | Natural biomes: the vegetation the land would carry with no farms or towns. One feature per connected area of 300 km2 or more, so each can be named. |
| `climate_stations` | `CLS-` | Point | climate | Climate normals for a lowland spot in each key region: monthly temperature and rain. |
| `sea_routes` | `RTE-` | LineString | maritime | Sea routes and shipping lanes. |
| `territories` | `TER-` | MultiPolygon | political | Territories and claims outside the provinces. |
| `provinces` | `PRV-` | MultiPolygon | political | First-level subdivisions of Kreney. Seeded from the 2026 draft (data/tables/provinces_draft_v1.csv), one feature per unit, built from whole base lands. |
| `settlements` | `SET-` | Point | human | Cities, towns and villages (to be placed). |
| `roads` | `ROD-` | LineString | human | Roads (to be drawn). |
| `railways` | `RLY-` | LineString | human | Railways (to be drawn). |
| `ferries` | `FRY-` | LineString | human | Ferry lines (to be drawn). |
| `analysis_regions` | `ARG-` | MultiPolygon | analysis | Draft regions behind the population table. Not provinces. |

### land_masses

The continent and every island, one feature per land mass. IDs look like `LND-0001`. Geometry: Polygon.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Type | `land_type` | Allowed values: see the land_type list. |
| `island_group` | Island group |  | mainland / southern island / island / plateau island, or a named group. |
| `max_elev_m` | Highest point (m) |  | Derived from the elevation raster. |
| `area_km2` | Area (km2) |  | Derived, equal-area. Refreshed by kgis.py refresh. |
| `label_lon` | Label longitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |
| `label_lat` | Label latitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |

### lakes

Lakes, freshwater and salt. IDs look like `LAK-0001`. Geometry: Polygon.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Type | `lake_type` | Allowed values: see the lake_type list. |
| `surface_elev_m` | Surface height (m) |  | Lake surface above sea level. |
| `area_km2` | Area (km2) |  | Derived, equal-area. Refreshed by kgis.py refresh. |
| `label_lon` | Label longitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |
| `label_lat` | Label latitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |

### rivers

One feature per river, drawn from source to mouth. Tributaries point to the river they join. IDs look like `RIV-0001`. Geometry: LineString.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Type | `river_type` | Allowed values: see the river_type list. |
| `map_class` | Map class | `map_class` | major = shown on the atlas (flow index >= 12,000). |
| `parent_kid` | Flows into (river) |  | kid of the river it joins, if a tributary. |
| `drains_to` | Drains to | `drains_to` | sea / lake / river / basin. |
| `drains_to_kid` | Drains to (ID) |  | kid of the lake or river it ends in. |
| `strahler` | Stream order |  | Strahler order at the mouth. |
| `flow_index` | Flow index |  | Yearly rain over the catchment (model units, ~million m3). |
| `catchment_km2` | Catchment (km2) |  | Area draining through the mouth. |
| `source_lon` | Source longitude |  | Derived: first vertex. |
| `source_lat` | Source latitude |  | Derived: first vertex. |
| `mouth_lon` | Mouth longitude |  | Derived: last vertex. |
| `mouth_lat` | Mouth latitude |  | Derived: last vertex. |
| `length_km` | Length (km) |  | Derived, on the sphere. Refreshed by kgis.py refresh. |

### drainage_basins

Catchments of the river systems that reach the sea or end inland. IDs look like `BAS-0001`. Geometry: MultiPolygon.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `river_kid` | Main river |  | kid of the river that drains it. |
| `drains_to` | Drains to | `drains_to` | sea / lake / basin. |
| `area_km2` | Area (km2) |  | Derived, equal-area. Refreshed by kgis.py refresh. |
| `label_lon` | Label longitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |
| `label_lat` | Label latitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |

### peaks

Summits and volcanoes with their height and prominence. IDs look like `PEK-0001`. Geometry: Point.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Type | `peak_type` | Allowed values: see the peak_type list. |
| `elevation_m` | Height (m) |  | Height above sea level. |
| `prominence_m` | Prominence (m) |  | Height above the lowest contour enclosing no higher summit. |
| `volcano_status` | Volcanic activity | `volcano_status` | active / dormant / extinct / not volcanic. |
| `range_kid` | Range |  | kid of the mountain range it belongs to. |

### mountain_ranges

Mountain ranges, hill country and volcanic arcs. IDs look like `RNG-0001`. Geometry: MultiPolygon.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Type | `range_type` | Allowed values: see the range_type list. |
| `parent_kid` | Part of |  | kid of the larger range it belongs to. |
| `max_elev_m` | Highest point (m) |  | Derived from the elevation raster. |
| `area_km2` | Area (km2) |  | Derived, equal-area. Refreshed by kgis.py refresh. |
| `label_lon` | Label longitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |
| `label_lat` | Label latitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |

### landform_regions

Basins, plains, plateaus, deserts and other natural regions. IDs look like `LFR-0001`. Geometry: MultiPolygon.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Type | `landform_type` | Allowed values: see the landform_type list. |
| `sketch_number` | Sketch number |  | Number on the original continent sketch. |
| `area_km2` | Area (km2) |  | Derived, equal-area. Refreshed by kgis.py refresh. |
| `label_lon` | Label longitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |
| `label_lat` | Label latitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |

### marine_regions

Named sea areas: seas, gulfs, bays, straits, channels. IDs look like `SEA-0001`. Geometry: MultiPolygon.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Type | `marine_type` | Allowed values: see the marine_type list. |
| `sketch_number` | Sketch number |  | Number on the original continent sketch. |
| `area_km2` | Area (km2) |  | Derived, equal-area. Refreshed by kgis.py refresh. |
| `label_lon` | Label longitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |
| `label_lat` | Label latitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |

### named_points

Named places not yet drawn as areas: regions, capes, bays, passes, gates, landmarks. IDs look like `PNT-0001`. Geometry: Point.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Type | `point_type` | Allowed values: see the point_type list. |
| `sketch_number` | Sketch number |  | Number on the original continent sketch. |
| `measure` | Measure |  | One key number, e.g. a strait's width. |
| `measure_unit` | Measure unit |  | Unit of the measure, e.g. km. |

### tectonic_lines

Plate boundaries: trenches, collision zones, rifts. IDs look like `TEC-0001`. Geometry: LineString.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Type | `tectonic_type` | Allowed values: see the tectonic_type list. |
| `plates` | Plates |  | Which plates meet here. |
| `length_km` | Length (km) |  | Derived, on the sphere. Refreshed by kgis.py refresh. |

### regions

Named working regions used across the project: the history, the climate notes and the population model. Not provinces. IDs look like `REG-0001`. Geometry: MultiPolygon.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Type | `region_type` | Allowed values: see the region_type list. |
| `history_key` | History table row |  | The region's row in history/09_regions_by_era.csv; empty if the table has none yet. |
| `area_km2` | Area (km2) |  | Derived, equal-area. Refreshed by kgis.py refresh. |
| `label_lon` | Label longitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |
| `label_lat` | Label latitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |

### lands

Base lands: small units of about 11,500 km2 cut along ridges, big rivers and coasts. Regions, kingdoms, provinces and settlements are built from them. Most stay unnamed; name only those that matter. IDs look like `LDS-0001`. Geometry: MultiPolygon.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Relief | `land_relief` | Allowed values: see the land_relief list. |
| `land_no` | Land number |  | Number from the generator (lands6), north to south within each region. |
| `region_kid` | Region (ID) |  | kid of the working region the land belongs to. |
| `region` | Region |  | Name of the working region. |
| `setting` | Setting |  | coast, inland or island. |
| `elev_mean_m` | Mean height (m) |  | Mean ground height. |
| `elev_max_m` | Highest point (m) |  | Highest ground height. |
| `koppen` | Main climate | `koppen_class` | Most common Koppen class. |
| `biome` | Main biome | `biome_type` | Most common natural biome. |
| `rain_mm` | Rain (mm a year) |  | Mean yearly rain. |
| `temp_jan_c` | January (C) |  | Mean January temperature: midsummer. |
| `temp_jul_c` | July (C) |  | Mean July temperature: midwinter. |
| `province_kid` | Province (ID) |  | kid of the province or other first-level unit (2026 draft). |
| `province` | Province |  | Name of the province or other first-level unit (2026 draft). |
| `union_member` | Union member |  | Republic, Rührenzeug, the Free City of Steefleit, ... (2026 draft). |
| `hima` | Hima |  | The hima reserve the land is part of, if any (2026 draft). |
| `description` | Description |  | Short generated summary of the land's traits. |
| `area_km2` | Area (km2) |  | Derived, equal-area. Refreshed by kgis.py refresh. |
| `label_lon` | Label longitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |
| `label_lat` | Label latitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |

### climate_zones

Koppen-Geiger climate zones from the climate model, one feature per class. Southern-hemisphere seasons: summer is October to March. IDs look like `CLZ-0001`. Geometry: MultiPolygon.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Class | `koppen_class` | Allowed values: see the koppen_class list. |
| `area_km2` | Area (km2) |  | Derived, equal-area. Refreshed by kgis.py refresh. |
| `label_lon` | Label longitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |
| `label_lat` | Label latitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |

### biomes

Natural biomes: the vegetation the land would carry with no farms or towns. One feature per connected area of 300 km2 or more, so each can be named. IDs look like `BIO-0001`. Geometry: MultiPolygon.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Biome | `biome_type` | Allowed values: see the biome_type list. |
| `area_km2` | Area (km2) |  | Derived, equal-area. Refreshed by kgis.py refresh. |
| `label_lon` | Label longitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |
| `label_lat` | Label latitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |

### climate_stations

Climate normals for a lowland spot in each key region: monthly temperature and rain. IDs look like `CLS-0001`. Geometry: Point.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `elevation_m` | Height (m) |  | Height of the station. |
| `koppen` | Koppen class | `koppen_class` | Climate class at the station. |
| `biome` | Biome | `biome_type` | Natural biome at the station. |
| `T_mean_C` | Mean temperature (C) |  | Yearly mean. |
| `P_year_mm` | Yearly rain (mm) |  | Yearly total. |
| `T_Jan` | Temperature Jan (C) |  | Monthly mean air temperature. |
| `T_Feb` | Temperature Feb (C) |  | Monthly mean air temperature. |
| `T_Mar` | Temperature Mar (C) |  | Monthly mean air temperature. |
| `T_Apr` | Temperature Apr (C) |  | Monthly mean air temperature. |
| `T_May` | Temperature May (C) |  | Monthly mean air temperature. |
| `T_Jun` | Temperature Jun (C) |  | Monthly mean air temperature. |
| `T_Jul` | Temperature Jul (C) |  | Monthly mean air temperature. |
| `T_Aug` | Temperature Aug (C) |  | Monthly mean air temperature. |
| `T_Sep` | Temperature Sep (C) |  | Monthly mean air temperature. |
| `T_Oct` | Temperature Oct (C) |  | Monthly mean air temperature. |
| `T_Nov` | Temperature Nov (C) |  | Monthly mean air temperature. |
| `T_Dec` | Temperature Dec (C) |  | Monthly mean air temperature. |
| `P_Jan` | Rain Jan (mm) |  | Monthly rain. |
| `P_Feb` | Rain Feb (mm) |  | Monthly rain. |
| `P_Mar` | Rain Mar (mm) |  | Monthly rain. |
| `P_Apr` | Rain Apr (mm) |  | Monthly rain. |
| `P_May` | Rain May (mm) |  | Monthly rain. |
| `P_Jun` | Rain Jun (mm) |  | Monthly rain. |
| `P_Jul` | Rain Jul (mm) |  | Monthly rain. |
| `P_Aug` | Rain Aug (mm) |  | Monthly rain. |
| `P_Sep` | Rain Sep (mm) |  | Monthly rain. |
| `P_Oct` | Rain Oct (mm) |  | Monthly rain. |
| `P_Nov` | Rain Nov (mm) |  | Monthly rain. |
| `P_Dec` | Rain Dec (mm) |  | Monthly rain. |

### sea_routes

Sea routes and shipping lanes. IDs look like `RTE-0001`. Geometry: LineString.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Type | `route_type` | Allowed values: see the route_type list. |
| `length_km` | Length (km) |  | Derived, on the sphere. Refreshed by kgis.py refresh. |

### territories

Territories and claims outside the provinces. IDs look like `TER-0001`. Geometry: MultiPolygon.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Type | `territory_type` | Allowed values: see the territory_type list. |
| `area_km2` | Area (km2) |  | Derived, equal-area. Refreshed by kgis.py refresh. |
| `label_lon` | Label longitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |
| `label_lat` | Label latitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |

### provinces

First-level subdivisions of Kreney. Seeded from the 2026 draft (data/tables/provinces_draft_v1.csv), one feature per unit, built from whole base lands. IDs look like `PRV-0001`. Geometry: MultiPolygon.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Type | `province_type` | Allowed values: see the province_type list. |
| `union_member` | Union member |  | The member of the Union the unit belongs to: Republic, Rührenzeug, the Free City of Steefleit, ... |
| `hima` | Hima |  | Smaller hima reserves inside the unit, separated by ';'. |
| `land_count` | Base lands |  | Number of base lands in the unit. |
| `capital_kid` | Capital |  | kid of the capital settlement. |
| `population` | Population |  | People. |
| `established` | Established (year) |  | Year in the Kreney calendar. |
| `area_km2` | Area (km2) |  | Derived, equal-area. Refreshed by kgis.py refresh. |
| `label_lon` | Label longitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |
| `label_lat` | Label latitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |

### settlements

Cities, towns and villages (to be placed). IDs look like `SET-0001`. Geometry: Point.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Rank | `settlement_rank` | Allowed values: see the settlement_rank list. |
| `population` | Population |  | People in the urban area. |
| `founded` | Founded (year) |  | Year in the Kreney calendar. |
| `role` | Role |  | port, gate, river crossing, pass, mining, ... separated by ';'. |
| `province_kid` | Province |  | kid of the province it lies in. |
| `elevation_m` | Height (m) |  | Derived from the elevation raster. |

### roads

Roads (to be drawn). IDs look like `ROD-0001`. Geometry: LineString.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Class | `road_class` | Allowed values: see the road_class list. |
| `ref` | Route number |  | e.g. K1. |
| `opened` | Opened (year) |  | Year in the Kreney calendar. |
| `length_km` | Length (km) |  | Derived, on the sphere. Refreshed by kgis.py refresh. |

### railways

Railways (to be drawn). IDs look like `RLY-0001`. Geometry: LineString.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Class | `rail_class` | Allowed values: see the rail_class list. |
| `gauge_mm` | Gauge (mm) |  | Track gauge. |
| `electrified` | Electrified |  | 1 = yes, 0 = no. |
| `opened` | Opened (year) |  | Year in the Kreney calendar. |
| `length_km` | Length (km) |  | Derived, on the sphere. Refreshed by kgis.py refresh. |

### ferries

Ferry lines (to be drawn). IDs look like `FRY-0001`. Geometry: LineString.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `feature_type` | Kind | `ferry_kind` | Allowed values: see the ferry_kind list. |
| `from_kid` | From |  | kid of the settlement at the start. |
| `to_kid` | To |  | kid of the settlement at the end. |
| `length_km` | Length (km) |  | Derived, on the sphere. Refreshed by kgis.py refresh. |

### analysis_regions

Draft regions behind the population table. Not provinces. IDs look like `ARG-0001`. Geometry: MultiPolygon.

| Field | Shown as | Allowed values | Meaning |
| --- | --- | --- | --- |
| `population_millions` | Population (millions) |  | Draft model. |
| `density_per_km2` | Density (per km2) |  | Draft model. |
| `area_km2` | Area (km2) |  | Derived, equal-area. Refreshed by kgis.py refresh. |
| `label_lon` | Label longitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |
| `label_lat` | Label latitude |  | Derived: a point inside the feature. Refreshed by kgis.py refresh. |

## Allowed values

- **`name_status`** (How settled a name is): unnamed, working, agreed
- **`land_type`** (Kind of land mass): continent, island, islet
- **`lake_type`** (Kind of lake): freshwater lake, salt lake, reservoir, lagoon
- **`river_type`** (Kind of watercourse): river, stream, canal
- **`drains_to`** (Where a watercourse ends): sea, lake, river, basin
- **`peak_type`** (Kind of summit): summit, volcano
- **`volcano_status`** (Volcanic activity): active, dormant, extinct, not volcanic
- **`range_type`** (Kind of upland): mountain range, hills, volcanic arc, plateau, escarpment
- **`landform_type`** (Kind of landform region): basin, desert, plain, plateau, valley, delta, wetland, peninsula, region
- **`marine_type`** (Kind of sea area): ocean, sea, gulf, bay, strait, channel, fjord, sound, lagoon, bank
- **`point_type`** (Kind of named point): region, gulf, bay, cape, peninsula, strait, sea gate, pass, river mouth, triple junction, sea basin, island, archipelago, volcano, delta, lagoon, spring, waterfall, cave, landmark, other
- **`tectonic_type`** (Kind of plate boundary): trench, collision zone, rift, spreading ridge, transform fault
- **`route_type`** (Kind of sea route): sea road, shipping lane, ferry route, historic route
- **`territory_type`** (Kind of territory): national territory, territorial claim, dependency, maritime zone
- **`settlement_rank`** (Rank of a settlement): national capital, regional capital, city, town, village, outpost, ruin
- **`province_type`** (Kind of subdivision): province, independent province, kingdom, free city, crown domain, crown country, union land, sworn reserve, state, territory, district
- **`road_class`** (Road class): motorway, trunk, regional, local, historic route
- **`rail_class`** (Rail class): high-speed, main line, regional, freight, metro, historic
- **`ferry_kind`** (Ferry kind): passenger, vehicle, rail, freight
- **`map_class`** (Map importance): major, minor
- **`region_type`** (Kind of region): working region
- **`land_relief`** (Relief of a base land): lowland, plateau, hills, highlands, mountains
- **`koppen_class`** (Koppen-Geiger climate class): Af, Am, Aw, As, BWh, BWk, BSh, BSk, Csa, Csb, Csc, Cwa, Cwb, Cwc, Cfa, Cfb, Cfc, Dsa, Dsb, Dsc, Dsd, Dwa, Dwb, Dwc, Dwd, Dfa, Dfb, Dfc, Dfd, ET, EF
- **`biome_type`** (Natural biome): Tropical moist forest, Mangrove and tidal wetland, Tropical savanna and dry forest, Subtropical moist forest, Open woodland, Mediterranean scrub and woodland, Grassland and steppe, Dry savanna and thorn scrub, Desert and semi-desert, Salt pans and playas, Temperate broadleaf and mixed forest, Temperate rainforest, Montane forest and shrubland, Alpine tundra and fell, Subantarctic tussock and peat, Ice and permanent snow
