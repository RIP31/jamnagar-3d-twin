# Jamnagar 3D digital twin

Interactive 3D model of central Jamnagar (Saat Rasta, Lakhota Lake and Palace, Town Hall, Bedi Gate), built with CesiumJS and 3D Tiles from open data. Open `index.html` through any static web server (GitHub Pages serves it as-is).

## Data sources and licences

| Layer | Source | Licence |
| --- | --- | --- |
| Building footprints | Overture Maps 2026-11-18 (Microsoft ML, Google Open Buildings, OpenStreetMap) | ODbL |
| Names and building use | Overture places, OpenStreetMap tags | CDLA-Permissive-2.0, ODbL |
| Building heights | 19 from OSM/Overture floor counts, the rest estimated (marked per building) | — |
| Roads, lake, parks, flyover | OpenStreetMap | ODbL |
| Terrain | Copernicus GLO-30 DSM, percentile-filtered to approximate bare ground | Copernicus DEM licence |
| Trees | ESA WorldCover 2021 v200 tree-cover pixels | CC BY 4.0 |
| Imagery | Esri World Imagery (streamed from Esri's public service, or the keyed basemap service when you add a key in the app), with Copernicus Sentinel-2 L2A of 10 Dec 2026 as the open fallback | Esri terms of use, attribution required / Copernicus open |

## Layout

- `index.html`, `config.js` — viewer
- `buildings.json`, `trees.json`, `landmarks.json`, `tiles/` — 3D Tiles 1.1 (GLB content)
- `data/` — terrain grid, roads, parks, lake GeoJSON
- `pipeline/` — Python and Blender scripts that build everything above

## Imagery and keys

No key is needed and none is stored in this repository. The app tries, in order:

1. Esri's keyed basemap service, if a key is saved in your browser (Layers panel, "ArcGIS key (optional)") or set in `config.js`.
2. Esri's public World Imagery service (`services.arcgisonline.com`), which needs no token.
3. The local Sentinel-2 image (`sentinel2.jpg`), if Esri cannot be reached or its tiles keep failing. It covers the old-city core only.

A key in `config.js` would be public, so keep keys in the browser field, or restrict any key to the `rip31.github.io` referrer.
