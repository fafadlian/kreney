# Kreney project kit

Everything needed to keep building Kreney: the map as real geographic data, the scripts that generate it, and the current atlas page. The agreed facts live in the separate **Kreney world bible** document; this kit is the geography behind it.

Version: 17 December 2026 (terrain v7.6: the rift plate story, the strait sea, the lake country, a corrected west, an archipelago coast, hillier land with fjord islands, and a microcontinent beyond the south-west trench; climate v1: seasons, Koppen zones and biomes, see below).

## What is inside

```
data/
  vectors/                    GeoJSON, longitude/latitude (WGS84)
    land.geojson              coastline polygons; part = mainland / southern island / island / plateau island
    lakes.geojson             freshwater and salt lakes (the lake country's lakes are marked)
    rivers.geojson            drainage model; class = major (shown on the atlas) or minor; flow_index
    plate_boundaries.geojson  trenches, collision zone, triple junction
    sea_road.geojson          the Cape-to-Australia corridor and the West and East gates (with widths)
    features.geojson          the eight numbered sketch features, summits, active volcanoes, the cradle river mouth
    antarctic_territory.geojson  the claim wedge, 80E to 92E
    population_regions_draft.geojson  the eight analysis regions behind the population table (not provinces)
    climate_zones.geojson     Koppen-Geiger climate zones
    biomes.geojson            natural biomes (vegetation with no farms or towns)
    climate_stations.geojson  monthly temperature and rain for 16 key regions
    regions.geojson           named working regions (Lake country, Cradle lands, ...); history_key joins to the history table
  rasters/                    GeoTIFF in the Kreney projection (below)
    elevation_main_1500m.tif      elevation and sea depth, metres, 1.5 km cells
    elevation_overview_4500m.tif  same, down to Antarctica, 4.5 km cells
    rainfall_mm_per_year_3km.tif  mean annual rain, land only
    temperature_mean_C_3km.tif    mean annual temperature at ground level, land only
    temperature_jan_C_3km.tif     January (midsummer) and July (midwinter) mean temperature
    temperature_jul_C_3km.tif
    rainfall_summer_mm_3km.tif    rain October to March, and April to September
    rainfall_winter_mm_3km.tif
    koppen_class_3km.tif          Koppen-Geiger class (QGIS colours load from the .qml beside it)
    biome_class_3km.tif           natural biome class (same)
    population_density_3km.tif    draft population model, people per km2 (sums to 300 million)
  kreney_projection.prj       the projection as WKT
  key_figures.json            areas, heights, widths and distances used in the atlas
  climate_normals.csv         monthly temperature and rain for the 16 key regions
  legends/                    class tables for the Koppen and biome rasters
gis/                          the Kreney GIS: kreney.gpkg (master map with IDs and names), tools and data dictionary
generator/                    Python scripts that build the terrain, climate, rivers, population and atlas
atlas/                        the atlas web page and its images, as on the Kreney atlas artifact
```

## Plate story (v7)

The African plate is born at a spreading ridge in the south-west ocean and moves north-east. It dives under the mainland at the west-coast trench (which built the volcanic Northern Kreneyan Alps) and under the southern block at the south-west trench (arc volcanoes on the fjord islands). A hotspot on the African plate has left a chain of shield volcanoes, active at the south-west end and older toward the trench. Along the west coast the plate dives steeply under the Alps, which carry the volcanoes; under the north-west lobe it runs flat, so there are no volcanoes there, only blocky basement ranges with steep west faces and flat basins between them. The Alps' eastern arm along the desert basin is older: a collision belt from when the basin's block was welded on, worn down to rounded ridges of 1,500 to 2,500 m. Glacial lakes are confined to the cooler south end of the range. The hotspot chain's islands shrink toward the trench and end in a coral atoll and drowned seamounts. The mainland and the southern block (southern island, south-west islands, far-south plateau) are pulling apart along a young rift: the channel, split into segments by transform faults and dotted with tilted fault-block islands and a few rift volcanoes. A third rift arm runs north to the Inland Sea and has opened into a narrow young sea, the strait sea: twisting narrows over shallow sills, a small first basin, a wide main basin with a long fault-block island and a scatter of block islets, a rift gulf to the west with a delta at its head, a ring-shaped caldera island, a waist where a cape and a long peninsula pinch it, a fjord-like sound behind that peninsula, a deep southern basin, and a narrow outer gate to the ocean. Its west shore has a barrier lagoon; its east shore is the lifted, steep rift shoulder. The lake country fills fault sags on the rift's western flank: a large branching lake with islands, a long narrow fault lake, a pair of twin lakes joined by a short neck, a shallow low lake near the coast and a small upland lake, each at its own level and linked by rivers. Kreney is an archipelago continent: the passive north, east and south margins have wide shelves of drowned continental crust, and nine large and medium islands stand on them, cut off by shallow straits when the sea rose (like Tasmania or Sri Lanka). Low coasts were drowned unevenly, so they are crooked, with sounds reaching deep inland, capes, and scatters of offshore islets; the steep west coast above the trench stays straight. Other coastal islands each have a cause: forearc islands off the west coast, drowned ridges, and reef and barrier islands in the tropical north. The southern hotspot has a trail of older cones running south-south-east, and the far-south islands sit on an oceanic plateau like Kerguelen. Little of Kreney is a flat sheet: most land is rolling hill country, and only the breadbasket and cradle plains stay truly flat. The southern island's north coast is the rift's uplifted shoulder: a ragged escarpment up to about 1,800 m high, cut by gorges, rises behind a narrow coastal strip, and the plateau behind it slopes gently south. Around the southern hotspot lies a stepped basalt plateau cut by canyons, and the old shield country has rolling hills with steep granite inselbergs. The fjord islands, the drowned end of the Alps above the south-west trench, are a broken chain of crooked mountain islands: glaciers cut deep fjords into them, narrow at the head and wide at the mouth, and a few channels split them along their length; skerries fringe the outer coast. Across the south-west trench, on the African plate itself, lies a microcontinent: a crooked island of about 92,000 km², a sliver of old continental crust torn off long ago and now riding toward the trench, where it will one day collide with the fjord islands. It has an old worn range of about 2,100 m, a hooked south-east lobe and only a narrow shelf before the deep ocean. Lakes are few in the north-west lobe and the desert basin: only the larger lakes and salt pans remain.

## Named regions

The regions everyone refers to (Lake country, Cradle lands, Breadbasket plains and so on) are drawn as one layer: `regions` in the GIS and `data/vectors/regions.geojson`. The atlas shows them on a labelled map. There are 18 regions: the 17 regions of the history table that lie on the map, plus the Northern Kreneyan Alps, which the table doesn't have yet. Each region grows from a few seed points in `generator/regions6.py`. Crossing high ground costs more, so borders follow mountain crests. Islands join the nearest region. To move a border, move a seed and rerun the script, or edit the polygon in QGIS. `history_key` matches the region's row in `history/09_regions_by_era.csv`, so the who-held-what snapshots can be joined to the map.

## Base lands

`generator/lands6.py` cuts every named region into small **base lands** of about 11,500 km² (345 on the main map, plus the far-south islands as one). Borders follow ridges, steep slopes and the biggest rivers; islands far from a big coast are their own lands or grouped with nearby islands. In the GIS they are the `lands` layer (`LDS-0001` …): each has its region, relief, setting (coast, inland, island), mean and top height, main climate and biome, rain, January and July temperature, and a one-line description. Most lands stay unnamed; name only those that matter.

Regions, kingdoms per era, provinces and settlements are all built from lands: a border that splits a region is just a few lands assigned differently.

## Climate and biomes

The climate model (`generator/climate6.py`) carries three wind systems across the terrain and lets each drop rain as it climbs:
- **Westerlies.** They blow all year in the far south. In winter they swing north to about 30°S, which gives the west coast and the south coast of the mainland wet winters and dry summers, a Mediterranean climate.
- **South-east trades.** They blow off a warm ocean and water the east coast, mostly in summer.
- **Summer monsoon.** It comes in from the north over the North Gulf and onto the plains.

Temperature depends on latitude, height (6 °C cooler per 1,000 m) and distance from the sea, because seasons are bigger inland. Two ocean currents also play a part: a cold one up the west coast and a warm one down the east coast. In winter, polar air from the south sweeps up over the open southern plains and pools in the interior, far from the sea (`polar_winter` in `climate6.py`). This gives the heartland Central European winters: around 0 °C in July on the Breadbasket and in the Cradle lands, colder on the Copper hills. Coasts stay mild, the tropical north is spared, and the big lakes soften the cold on their shores, so the sheltered lake lowlands still have rice summers, like the Po valley. Inland summers run a little hotter. The subtropical high dries the western interior. The big lakes set off summer storms around their shores. Summer runs from October to March.

Results:
- **Temperate climates** cover about three-fifths of the land. The coasts of the north and centre get monsoon rain in summer and dry winters (Cwa, and Cwb on the uplands). The south of the mainland, the southern island and most islands are oceanic (Cfb).
- **Continental climates** (D) cover about a fifth: the heartland's cold winters, hot summers on the plains and lakes (Dwa, Dfa) and warm ones on the uplands (Dwb, Dfb).
- **Dry lands** cover about an eighth:
  - The desert basin is a cold desert (BWk) of under 200 mm a year, with salt pans.
  - It is ringed by steppe, which reaches the copper hills.
  - A Mediterranean climate runs along the west coast below the Alps and the mainland's south coast.
- **Tropics.** The tropical north-east is savanna with mangroves on its coasts, and monsoon forest on the windward range.
- **Cold climates.** The high Alps and the southern island's ranges and lava plateau are tundra, cold highland or ice.
- **Natural vegetation.** Without farms, the plains would be prairie and loess steppe (the breadbasket's horse country). Open woodland would grow around the lake country, subtropical forest on the wet coasts, and Gondwanan temperate rainforest on the fjord islands, the microcontinent and the southern island's wet slopes. Alpine tundra would cover the high ranges.
- **Key regions.** Monthly normals for 16 key regions are in `data/climate_normals.csv` and the `climate_stations` layer. The atlas page shows them as charts.

The climate also drives the rivers and lakes, so each rebuild can change them a little. The desert basin keeps only salt pans larger than 150 km².

## Atlas website (docs/)

`docs/map/` is an interactive atlas that runs as a plain static site, ready for GitHub Pages (Settings, Pages, deploy from the `main` branch, `/docs` folder). It shows terrain, Köppen climate zones, natural vegetation, and monthly temperature, rainfall and snow cover. Tap a land for its climate chart and snow months. January is summer and July is winter.

- Layers are 3 km grids in `docs/map/layers/`, made by `generator/atlas/layers.py` from the climate model's monthly fields.
- Snow cover comes from a simple monthly snowpack model: snow builds up below freezing and melts at 3.5 mm per degree-day. Ground counts as snow-covered above 10 mm of water in the pack. Snow that lasts all twelve months marks glaciers and permanent snowfields (about 27,000 km²).
- `data/tables/lands_climate.csv` gives every base land's monthly temperature, rain and snow, its height, Köppen class and biome. Use it when placing cities, farms and roads.
- The "Provinces (2026 draft)" mode shows the 42 first-level units from `data/tables/provinces_draft_v1.csv`: Republic provinces, member kingdoms, the free city, the Sheltan's crown lands, the High Hima and the Union lands, with the smaller hima striped. `generator/atlas/prov.py` rebuilds `docs/map/data/provinces.json` from the GIS.
- The history mode ("Who ruled") appears only when `docs/map/data/history.json` is present. That file is kept out of git for now.

## The GIS (start here for new work)

`gis/kreney.gpkg` is the master map. It holds every land mass, lake, river, catchment, peak, range and named place, each with a permanent ID (`RIV-0012`, `PEK-0001`, ...), name fields and coordinates. It has the 2026 draft provinces, and empty, ready-made layers for settlements, roads, railways and ferries. See [gis/README.md](gis/README.md) for how to edit and name things, and [gis/DATA_DICTIONARY.md](gis/DATA_DICTIONARY.md) for every field. The GeoJSON and GeoTIFF files under `data/` are the generator snapshot it was seeded from.

## Coordinates

Kreney sits at real coordinates, centred on **67.0E, 35.8S**. Vectors are plain longitude/latitude, so they line up with any real-world basemap. Rasters use the Kreney projection: azimuthal equidistant centred on 67.0E, 35.8S, on a sphere of radius 6,371 km, in metres:

```
+proj=aeqd +lat_0=-35.8 +lon_0=67 +x_0=0 +y_0=0 +R=6371000 +units=m +no_defs
```

For working maps, set the QGIS project to this projection (take it from the elevation layer) so Kreney is not stretched.

## Opening it in QGIS (free)

1. Drag the `.tif` and `.geojson` files into a new QGIS project.
2. Right-click `elevation_main_1500m` > Set CRS > Set Project CRS from Layer.
3. Style the elevation as Hillshade (blend mode Multiply) over a second copy styled as a colour ramp; put land, lakes and rivers on top.

## Adding cities, roads and rail

These layers now exist in `gis/kreney.gpkg` (see `gis/DATA_DICTIONARY.md` for their full fields). The original plan was:

| Layer | Geometry | Suggested fields |
| --- | --- | --- |
| cities | point | name, population, rank (capital / regional / town), founded, role (port, gate, river, pass, mining) |
| roads | line | name, class (motorway / trunk / regional / historic route), opened |
| rail | line | name, class (high-speed / main line / freight / regional), gauge, opened |
| ferries | line | name, from, to, kind |
| provinces | polygon | name, capital, population |

Draw with snapping on to the coastline and rivers. Attach the GeoPackage in a chat in the Kreney project and Claude can check it against the terrain, fill gaps (for example by routing a road along the easiest grades), and redraw the atlas with it.

## Regenerating the terrain

Requirements: Python 3.10+, numpy, scipy, pillow, shapely, scikit-image, rasterio, pyproj. Runs in about 3 minutes on two cores. From `generator/`:

```
MODE=main python3 gen6.py && MODE=main python3 render6.py     # detailed map, 1.5 km
MODE=over python3 gen6.py && MODE=over python3 render6.py     # overview to Antarctica, 4.5 km
python3 export6.py                                            # rivers, sea road, population, stats
cp relief_main.webp ../atlas/kreney_relief.webp; cp relief_over.webp ../atlas/kreney_overview.webp
python3 build_page6.py                                        # atlas/index.html
python3 export_kit.py                                         # a fresh copy of this kit in ../export
```

- `design6.py` holds the design: outlines traced from the sketch, mountain chains, volcanoes, the strait sea and its features, the lake country, the desert basin, the island chain, fjord zones and the plate lines. Change the geography there.
- `gen6.py` builds the height field, `render6.py` the climate, rivers and shaded relief, `export6.py` the population model and figures.
- All randomness uses fixed seeds, so the same design gives the same map.
