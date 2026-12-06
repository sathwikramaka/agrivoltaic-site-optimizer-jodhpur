"""Build the dashboard's data (docs/assets/) from the notebook outputs in data/.

Writes Web-Mercator map overlays (PNG, ~60 m), one thumbnail per K-means zone, and assets/data.js
(summary numbers plus ~240 m value grids for the click popup). docs/index.html reads them.

Usage:  python scripts/build_dashboard.py    (run notebooks/agrivoltaic_optimizer.ipynb first)
"""
import base64, gzip, json, os, pathlib, warnings
for v in ("PROJ_LIB", "PROJ_DATA"):  # a PostGIS install can point these at an old proj.db
    os.environ.pop(v, None)
import numpy as np
import rasterio
import geopandas as gpd
from matplotlib import colormaps
from PIL import Image
from rasterio.enums import Resampling
from rasterio.features import geometry_mask
from rasterio.transform import array_bounds
from rasterio.warp import calculate_default_transform, reproject, transform_bounds

warnings.simplefilter("ignore", RuntimeWarning)
ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA, OUT = ROOT / "data", ROOT / "docs" / "assets"
OUT.mkdir(parents=True, exist_ok=True)
WEIGHTS = {"lulc": .30, "ghi": .25, "grid": .20, "road": .10, "slope": .10, "aspect": .05}
TIERS = ["Unsuitable", "Low", "Moderate", "High", "Prime"]
TIER_COL = ["#d73027", "#fc8d59", "#fee08b", "#91cf60", "#1a9850"]  # same as the QGIS project and A3 map
ZONE_COL = ["#66c2a5", "#fc8d62", "#8da0cb", "#e78ac3", "#a6d854"]
CROP_COL = "#f096ff"  # ESA WorldCover's own cropland colour
MERC_RES = 60  # overlay pixel size in metres
F = 8          # popup grid: one centre sample per 8 x 8 cells (~240 m)


def band(path):
    with rasterio.open(path) as s:
        return s.read(1)


def floats(path):  # negative values are nodata (-9999) in the processed layers
    a = band(path).astype("f4")
    a[a < 0] = np.nan
    return a


# ---------- inputs ----------
with rasterio.open(DATA / "output" / "agrivoltaic_suitability.tif") as s:
    tier = s.read(1); T, CRS, H, W = s.transform, s.crs, s.height, s.width
zone = band(DATA / "output" / "cluster_output.tif")
crop = tier > 0
with rasterio.open(DATA / "processed" / "ghi_aligned.tif") as s:
    ghi = s.read(1).astype("f4"); ghi[(ghi == s.nodata) | (ghi <= 0)] = np.nan
grid_m, road_m = floats(DATA / "processed" / "grid_dist_aligned.tif"), floats(DATA / "processed" / "road_dist_aligned.tif")
slope = floats(DATA / "processed" / "slope_deg.tif")
aspect = band(DATA / "processed" / "aspect_deg.tif").astype("f4")  # degrees from north, -1 flat, -9999 void
flat = aspect == -1
aspect[aspect < 0] = np.nan
south = np.where(np.isfinite(aspect), (1 - np.cos(np.radians(aspect))) / 2, 0.5).astype("f4")

aoi = gpd.read_file(DATA / "raw" / "AOI Shapefile.shp")
district = geometry_mask(aoi.to_crs(CRS).geometry, (H, W), T, invert=True)

# ---------- numbers ----------
lat = np.radians(T.f + (np.arange(H) + .5) * T.e)
px_km2 = (T.a * (111.41284 * np.cos(lat) - 0.0935 * np.cos(3 * lat))) * (abs(T.e) * (111.13292 - 0.55982 * np.cos(2 * lat)))


def km2(mask):
    return round(float(mask.sum(axis=1) @ px_km2), 1)


def profile(m):
    return {"ghi": float(np.nanmean(ghi[m])), "slope": float(np.nanmean(slope[m])), "south_pct": float((south[m] > .7).mean() * 100),
            "grid_km": float(np.nanmean(grid_m[m]) / 1e3), "road_km": float(np.nanmean(road_m[m]) / 1e3),
            "grid2_pct": float((grid_m[m] <= 2000).mean() * 100)}


prof_crop = profile(crop)
zones = []
for k in range(1, 6):
    m = zone == k
    p = profile(m)
    s_mean = float(south[m].mean())
    facing = "south-facing" if s_mean > .7 else "north-facing" if s_mean < .3 else "east/west-facing or flat"
    zones.append({"id": k, "km2": km2(m), **p, "south": s_mean, "flat_pct": float(flat[m].mean() * 100),
                  "prime_pct": float((tier[m] == 5).mean() * 100), "sunnier": p["ghi"] > prof_crop["ghi"], "facing": facing})
stats = {
    "px_total": int(H * W), "px_crop": int(crop.sum()), "km2_crop": km2(crop), "km2_district": round(float(aoi.to_crs(32643).area.sum() / 1e6), 1),
    "tiers": [{"name": n, "km2": km2(tier == i + 1), "color": c} for i, (n, c) in enumerate(zip(TIERS, TIER_COL))],
    "weights": WEIGHTS, "prof": {"crop": prof_crop, "prime": profile(tier == 5)}, "zones": zones, "zone_colors": ZONE_COL,
}

# ---------- Web-Mercator overlays ----------
west, south_b, east, north = array_bounds(H, W, T)
mT, mW, mH = calculate_default_transform(CRS, "EPSG:3857", W, H, west, south_b, east, north, resolution=MERC_RES)
lb = transform_bounds("EPSG:3857", "EPSG:4326", *array_bounds(mH, mW, mT))
stats["overlay_bounds"] = [[lb[1], lb[0]], [lb[3], lb[2]]]


def to_merc(a, rs):  # uint8 codes, 0 = nothing
    out = np.zeros((mH, mW), "u1")
    reproject(a, out, src_transform=T, src_crs=CRS, dst_transform=mT, dst_crs="EPSG:3857", resampling=rs, src_nodata=0, dst_nodata=0)
    return out


def hexrgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def save(codes, colors, name):  # palette PNG, index 0 transparent
    im = Image.fromarray(codes, "P")
    pal = [0, 0, 0] + [v for c in colors for v in hexrgb(c)]
    im.putpalette(pal + [0] * (768 - len(pal)))
    im.save(OUT / name, optimize=True, transparency=0)
    return f"assets/{name}"


def ramp(name, n=254):
    cm = colormaps[name]
    return ["#%02x%02x%02x" % tuple(int(round(v * 255)) for v in cm(i / (n - 1))[:3]) for i in range(n)]


def scaled(a, lo, hi, inside, n):  # n colour steps (1..n) inside the district, 0 elsewhere; few steps keep the PNG small
    c = np.where(np.isfinite(a), np.round(np.clip((a - lo) / (hi - lo), 0, 1) * (n - 1)) + 1, 0)
    return np.where(inside, c, 0).astype("u1")


g_lo, g_hi = float(np.nanmin(ghi[district])), float(np.nanmax(ghi[district]))
layers = {}
layers["suit"] = {"name": "Suitability", "url": save(to_merc(tier, Resampling.nearest), TIER_COL, "suitability.png"),
                  "legend": {"type": "classes", "items": [[c, n] for n, c in zip(TIERS, TIER_COL)][::-1], "note": "Cropland only. Each tier covers a fifth of it."}}
layers["zones"] = {"name": "Land zones", "url": save(to_merc(zone, Resampling.nearest), ZONE_COL, "zones.png"),
                   "legend": {"type": "classes", "items": [[ZONE_COL[z["id"] - 1], f"Zone {z['id']}"] for z in zones], "note": "Cropland grouped by similar sunlight, terrain and access."}}
CONT = [  # key, name, array, lo, hi, colormap, colour steps, legend low label, legend high label, note
    ("ghi", "Sunlight", ghi, g_lo, g_hi, "YlOrRd", 12, f"{g_lo:.2f}", f"{g_hi:.2f} kWh/m²/day", "Average daily sunlight, 2015–2024."),
    ("grid", "Power lines", grid_m, 0, 30000, "magma_r", 12, "on a line", "30+ km", "Distance to the nearest high-voltage line."),
    ("road", "Roads", road_m, 0, 5000, "magma_r", 10, "on a road", "5+ km", "Distance to the nearest road."),
    ("slope", "Slope", slope, 0, 8, "Reds", 8, "flat", "8°+", "How steep the ground is."),
    ("aspect", "Facing direction", south, 0, 1, "RdBu_r", 9, "faces north", "faces south", "Which way the ground faces. Flat ground is neutral."),
]
for key, name, a, lo, hi, cm, n, l0, l1, note in CONT:
    cols = ramp(cm, n)
    layers[key] = {"name": name, "url": save(to_merc(scaled(a, lo, hi, district, n), Resampling.nearest), cols, f"{key}.png"),
                   "legend": {"type": "ramp", "stops": cols, "lo": l0, "hi": l1, "note": note}}
layers["crop"] = {"name": "Cropland", "url": save(to_merc(crop.astype("u1"), Resampling.nearest), [CROP_COL], "cropland.png"),
                  "legend": {"type": "classes", "items": [[CROP_COL, "Cropland"]], "note": f"{int(stats['km2_crop'] + .5):,} km² of cropland, from ESA WorldCover."}}
stats["layers"] = layers

# ---------- zone thumbnails ----------
Z = 12
zs, cs, ds = zone[Z // 2::Z, Z // 2::Z], crop[Z // 2::Z, Z // 2::Z], district[Z // 2::Z, Z // 2::Z]
for k in range(1, 6):
    rgba = np.zeros(zs.shape + (4,), "u1")
    rgba[ds] = [238, 241, 245, 255]  # district
    rgba[cs] = [216, 221, 229, 255]  # other cropland
    rgba[zs == k] = hexrgb(ZONE_COL[k - 1]) + [255]
    Image.fromarray(rgba, "RGBA").save(OUT / f"zone_{k}.png", optimize=True)

# ---------- popup grids (EPSG:4326, centre samples) ----------
c = lambda a: a[F // 2::F, F // 2::F]


def code(a, step, off=0.0):  # value = off + (code - 1) * step; 0 = no data
    q = np.round((a - off) / step) + 1
    return np.where(np.isfinite(a), np.clip(q, 1, 254), 0).astype("u1")


asp = c(aspect)
grids = {"tier": c(tier), "zone": c(zone), "district": c(district).astype("u1"),
         "ghi": code(c(ghi), .002, g_lo - .002), "grid": code(c(grid_m), 200), "road": code(c(road_m), 50),
         "slope": code(c(slope), .1), "aspect": np.where(c(flat), 255, code(asp, 360 / 253))}
gH, gW = grids["tier"].shape
stats["grid"] = {"w": gW, "h": gH, "west": west, "north": north, "dx": T.a * F, "dy": -T.e * F,
                 "dec": {"ghi": [.002, g_lo - .002], "grid": [200, 0], "road": [50, 0], "slope": [.1, 0], "aspect": [360 / 253, 0]}}
packed = {k: base64.b64encode(gzip.compress(np.ascontiguousarray(v).tobytes(), 9)).decode() for k, v in grids.items()}

boundary = json.loads(aoi.to_crs(4326).simplify(0.002).to_json())
for f in boundary["features"]:
    f["properties"] = {}
stats["places"] = [["Jodhpur", 26.2389, 73.0243], ["Phalodi", 27.1310, 72.3647], ["Osian", 26.72, 72.91], ["Bilara", 26.18, 73.70],
                   ["Bhadla Solar Park", 27.5176, 71.9304]]
js = f"window.AGV = {json.dumps(stats, separators=(',', ':'))};\nwindow.AGV_BOUNDARY = {json.dumps(boundary, separators=(',', ':'))};\nwindow.AGV_GRIDS = {json.dumps(packed)};\n"
(OUT / "data.js").write_text(js, encoding="utf-8")

for p in sorted(OUT.iterdir()):
    print(f"{p.name:22s} {p.stat().st_size / 1e6:6.2f} MB")
print(json.dumps({k: stats[k] for k in ("km2_crop", "km2_district", "prof")}, indent=1))
for z in zones:
    print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in z.items()})
