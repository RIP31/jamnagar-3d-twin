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
| Imagery | Esri World Imagery (streamed) or Copernicus Sentinel-2 L2A, 10 Dec 2026 | Esri terms / Copernicus open |

## Layout

- `index.html`, `config.js` — viewer
- `buildings.json`, `trees.json`, `landmarks.json`, `tiles/` — 3D Tiles 1.1 (GLB content)
- `data/` — terrain grid, roads, parks, lake GeoJSON
- `pipeline/` — Python and Blender scripts that build everything above
