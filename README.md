<div align="center">

# ☀️🌾 Agrivoltaic Site Optimizer — Jodhpur, Rajasthan

**Where in Jodhpur district can solar panels and crops share the same land?**
Every 30 m patch of cropland scored on sunlight, power-line and road access, slope and aspect, ranked into five suitability tiers and grouped into five land zones.

[![Live dashboard](https://img.shields.io/badge/Live_dashboard-Open-00d4ff?style=for-the-badge&logo=leaflet&logoColor=white)](https://sathwikramaka.github.io/agrivoltaic-site-optimizer-jodhpur/)
[![A3 map](https://img.shields.io/badge/A3_map-PDF-00ff88?style=for-the-badge&logo=qgis&logoColor=white)](docs/figures/agrivoltaic_suitability_A3.pdf)
[![Notebook](https://img.shields.io/badge/Notebook-Open-f37626?style=for-the-badge&logo=jupyter&logoColor=white)](notebooks/agrivoltaic_optimizer.ipynb)

![Python](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)
![Earth Engine](https://img.shields.io/badge/Google_Earth_Engine-4285F4?logo=googleearth&logoColor=white)
![Rasterio](https://img.shields.io/badge/Rasterio-2E7D32)
![GeoPandas](https://img.shields.io/badge/GeoPandas-139C5A?logo=pandas&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)
![QGIS](https://img.shields.io/badge/QGIS-589632?logo=qgis&logoColor=white)
![Leaflet](https://img.shields.io/badge/Leaflet-199900?logo=leaflet&logoColor=white)

<img src="docs/figures/dashboard.jpg" width="900" alt="Dashboard: zoomable map of Jodhpur district coloured by agrivoltaic suitability, with Prime land in the north-west around Phalodi">

</div>

---

## 📊 Key results

| | Result |
|---|---|
| 🌾 **Cropland scored** | **14,495 km²** (17,041,548 cells at ~30 m), 64% of the district's 22,812 km² |
| 🏆 **Prime agrivoltaic zone** | **2,891 km²**, the best-scoring fifth of cropland, mostly in the north-west around Phalodi and the Bhadla solar park |
| ☀️ Daily sunlight | Prime **5.61** vs all cropland 5.53 kWh/m² |
| ⚡ Distance to a power line | Prime **2.1 km** vs 3.9 km; **61%** of Prime land is within 2 km of a line (43% of all cropland) |
| 🧭 Facing south | **61%** of Prime land vs 37% of all cropland |
| 🧩 Land zones (K-means, K = 5) | Zone 1 (sunnier, south-facing) holds the most Prime land: 55% of its 3,204 km² is Prime |
| ⏱️ Runtime | About 3 minutes end to end on a laptop CPU |

<img src="docs/figures/agrivoltaic_suitability_A3.png" width="100%" alt="A3 map of agrivoltaic suitability tiers across Jodhpur district, Prime land concentrated in the north-west">

<sub>A3 print layout from the QGIS project (<a href="docs/figures/agrivoltaic_suitability_A3.pdf">PDF</a>).</sub>

## 🔍 What makes it different

- **Farmland stays farmland** — only cropland is scored, so the result is co-location of panels and crops, never land conversion.
- **Whole district at 30 m** — all 47.6 million cells of the 30 m grid over the district, scored with vectorised raster maths in a few minutes on a laptop.
- **Inputs that measure what they say** — gridded irradiance from Earth Engine, slope from the DEM in metres, distances in their true UTM projection (see *Changes in v2* below).
- **Two views of the same land** — five suitability tiers from the weighted score, and five K-means land zones that group cropland by profile.
- **Zoomable dashboard** — every layer drawn from its native 30 m cells on a real basemap, in light or dark mode, with values for any clicked spot; also a QGIS project and an A3 print map.
- **Reproducible** — `scripts/verify_runs.py` re-derives both notebook runs pixel for pixel.

## 🛰️ Data

**SRTM** 1″ DEM (slope and aspect) · **ESA WorldCover** 10 m land cover · **TerraClimate** solar radiation, 2015–2024 mean, via **Google Earth Engine** (`gee/ghi_terraclimate.js`) · **OpenStreetMap** power lines and roads · **GADM** district boundary

## 🖥️ Dashboard

| Zoom to single 30 m cells | Dark mode |
|---|---|
| <img src="docs/figures/dashboard_map.jpg" width="430" alt="Satellite view zoomed in near Phalodi, each 30 m cell drawn as a sharp square, with a popup showing a Prime cell's values"> | <img src="docs/figures/dashboard_dark.jpg" width="430" alt="The dashboard in dark mode, suitability tiers over a dark base map"> |
| **Prime land vs all cropland** | **Five land zones** |
| <img src="docs/figures/dashboard_results.jpg" width="430" alt="Bar comparison of Prime land and all cropland"> | <img src="docs/figures/dashboard_zones.jpg" width="430" alt="Five small maps, one per K-means land zone"> |

A single static page on GitHub Pages: switch between the suitability tiers, the land zones and each input layer, change the base map, switch between light and dark mode, and click anywhere for that spot's tier, zone, sunlight, slope, facing and distances. The page draws each layer from its native 30 m cells, so they stay sharp at any zoom.
**[Open the live dashboard →](https://sathwikramaka.github.io/agrivoltaic-site-optimizer-jodhpur/)**

## 🚀 Run it yourself

```bash
python -m venv .venv
.venv\Scripts\activate              # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

| Want to… | Do this |
|---|---|
| See the dashboard locally | `python -m http.server 8765 -d docs` → http://localhost:8765 |
| Reproduce the results | Put the inputs in `data/raw/` (GHI from `gee/ghi_terraclimate.js` in the Earth Engine Code Editor), run `notebooks/agrivoltaic_optimizer.ipynb` top to bottom |
| Rebuild the dashboard data | `python scripts/build_dashboard.py` (writes `docs/tiles/` and `docs/assets/`, about 3 minutes) |
| Check both runs pixel for pixel | `python scripts/verify_runs.py` |
| Open the maps in QGIS | `qgis/agrivoltaic_jodhpur.qgz` (paths are relative; includes the A3 layout) |

<details>
<summary><b>MCDA weights</b></summary>

| Criterion | Weight | Why |
|---|---|---|
| Land use / land cover | 30% | Only cropland (ESA WorldCover class 40) is eligible for co-location |
| Irradiance (GHI) | 25% | Solar energy potential, the main driver of PV output |
| Distance to a power line | 20% | Closer to the grid means cheaper connection |
| Distance to a road | 10% | Access for building and maintenance |
| Slope | 10% | Flatter ground suits panel mounting |
| Aspect | 5% | South-facing ground gets more sun |

</details>

<details>
<summary><b>Notebook, cell by cell</b></summary>

| Cell | What it does |
|---|---|
| 1 | Environment check (library versions, GPU if present) |
| 2 | MCDA weight matrix definition and validation |
| 3 | File path configuration |
| 4 | Raster alignment check (CRS, resolution, bounds) |
| 5 | Quick alignment summary |
| 6 | Reproject and resample to the DEM grid; slope and aspect from the DEM in metres |
| 7 | Min–max normalisation and LULC cropland mask (aspect scored by how south-facing it is) |
| 8 | Weighted MCDA composite score |
| 9 | Percentile-based suitability classes (5 tiers) |
| 10 | K-means clustering (elbow over K = 2–7, final K = 5) |
| 11 | Results summary with latitude-corrected areas |

<img src="docs/figures/elbow_chart.png" width="480" alt="Elbow plot of K-means inertia for K = 2 to 7">

</details>

<details>
<summary><b>Inputs and outputs</b></summary>

| Input layer | Source | File in `data/raw/` |
|---|---|---|
| DEM | SRTM 1″ | `dem_jodhpur.tif` |
| LULC | ESA WorldCover 10 m (40 = cropland) | `LULC Raster.tif` |
| GHI | TerraClimate srad, 2015–2024 mean, from Earth Engine | `ghi_terraclimate_jodhpur.tif` |
| Grid distance | OSM transmission lines, metres in UTM 43N | `Grid Distance.tif` |
| Road distance | OSM road network, metres in UTM 43N | `Road Distance.tif` |
| AOI boundary | Jodhpur district | `AOI Shapefile.shp` |

| Output in `data/output/` | Description |
|---|---|
| `agrivoltaic_suitability.tif` | Suitability raster, 5 tiers |
| `cluster_output.tif` | K-means land zones, 5 clusters |

</details>

<details>
<summary><b>Folder layout</b></summary>

```
notebooks/   agrivoltaic_optimizer.ipynb, the full 11-cell pipeline
scripts/     build_dashboard.py (dashboard data), verify_runs.py (pixel checks)
docs/        the dashboard (GitHub Pages): tiles/ (30 m map layers), assets/, figures/ and the A3 map
qgis/        QGIS project with the A3 layout, reference places
gee/         Earth Engine script for the GHI layer
data/        raw/, processed/, output/, output_v1/ (kept local, not in Git)
```

</details>

<details>
<summary><b>Changes in v2</b></summary>

The method and weights are unchanged; these fixes make each input measure what its name says. The first run's outputs are kept in `data/output_v1/`, and `scripts/verify_runs.py` reproduces both runs pixel for pixel.

- **Distance rasters in their real CRS.** `Grid Distance.tif` and `Road Distance.tif` hold UTM 43N metres but are tagged WGS 84, so they were warped off the map and scored 0 everywhere. Cell 6 now reads them as EPSG:32643.
- **Slope in metres.** Slope had been computed on the degree-based DEM, so almost any rise read about 90°. Cell 6 now derives slope and aspect with the true pixel size at each latitude (median 2.1° on cropland).
- **Aspect by southness.** Raw degrees ranked north-west best. Aspect now scores (1 − cos θ) / 2: south 1, north 0, flat 0.5.
- **Gridded irradiance.** The original GHI raster held one value for the whole district. GHI now comes from TerraClimate via Earth Engine.
- **DEM voids** score a neutral 0.5 instead of turning the score into NaN.
- **Reported numbers.** Cell 11 prints computed values with latitude-corrected areas.

</details>

## ⚠️ Limitations

Irradiance varies only about 6% across cropland, but min–max scaling stretches it to the full 0–1 range, so it explains most of the score and Prime follows TerraClimate's ~4 km north-west gradient; fixed physical scales would rebalance the criteria. Tiers are percentiles, so each holds a fifth of cropland whatever the data says. The weights are expert-assigned, not fitted or tested for sensitivity. Input rasters are not in the repository. Suitability is a screening layer: land tenure, water, crop shade tolerance and line capacity are not included.

## 👥 Team

SpatioFarm · Semester 2 project, Indian Institute of Remote Sensing (IIRS-ISRO), Dehradun · M.Sc. Agriculture Analytics (DAU · AAU · IIRS-ISRO)

| Member | Links |
|---|---|
| **Sathwik Ramaka** — ML and spatial analysis | [LinkedIn](https://www.linkedin.com/in/sathwikramaka/) · [GitHub](https://github.com/sathwikramaka) |
| **Himanshu Bhanja** | [LinkedIn](https://www.linkedin.com/in/himanshu-bhanja-70362a2bb/) |
| **Swathi A Patil** | [LinkedIn](https://www.linkedin.com/in/swathi-a-patil-69462b3b1/) · [GitHub](https://github.com/swathipatil-analytics) |
| **Kadiri Yaswanthi** | [LinkedIn](https://www.linkedin.com/in/kadiri-yaswanthi-9a632b204/) · [GitHub](https://github.com/YASWANTHI2410) |

<sub>MIT licence</sub>
