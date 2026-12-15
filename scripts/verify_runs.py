"""Check that both notebook runs are reproduced exactly, and print the comparison statistics.

  v3  the current notebook run: reads data/processed/*.tif, re-applies the fixed physical scales and the
      weights, and checks the tiers against data/output/agrivoltaic_suitability.tif pixel for pixel
  v2  the previous run (min-max scaling): checked against data/output_v2/ when present
  v1  the original run (data/output_v1/): re-implemented from the raw inputs with its bugs (distance rasters
      read in the wrong CRS, slope from the degree-based DEM, aspect in raw degrees, one GHI value) and
      checked against data/output_v1/agrivoltaic_suitability.tif pixel for pixel

Usage:  python scripts/verify_runs.py    (run the notebook first)
"""
import json, os, pathlib, re, warnings
for v in ("PROJ_LIB", "PROJ_DATA"):  # a PostGIS install points these at an old proj.db; use the wheels' own
    os.environ.pop(v, None)
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject

warnings.simplefilter("ignore", RuntimeWarning)
ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW, PROC, OUT, OUT2, OUT1 = (ROOT / "data" / d for d in ("raw", "processed", "output", "output_v2", "output_v1"))
SCALES = {"ghi": (4.0, 7.0), "grid": (0, 20_000), "road": (0, 5_000), "slope": (0, 10)}  # notebook cell 7 (v3)
W8 = {"lulc": .30, "ghi": .25, "grid": .20, "road": .10, "slope": .10, "aspect": .05}
V1_COUNTS = [3372858, 3432590, 3355978, 3471240, 3408882]  # original notebook, cell 9 output
V1_ELBOW = [1293040.25, 325443.03, 146321.75, 77430.09, 50151.98, 33929.54]  # original notebook, cell 10


def read(path):
    with rasterio.open(path) as s:
        return s.read(1).astype("f4"), s.nodata


with rasterio.open(RAW / "dem_jodhpur.tif") as s:
    H, W, T, CRS0 = s.height, s.width, s.transform, s.crs
    dem = s.read(1).astype("f4"); dem[dem == s.nodata] = np.nan


def valid(a, nodata=None):  # the cells the notebook's normalize_minmax keeps
    a = a.copy()
    if nodata is not None:
        a[a == nodata] = np.nan
    a[a < 0] = np.nan
    return a


def span(a, nodata=None):
    a = valid(a, nodata)
    return [float(np.nanmin(a)), float(np.nanmax(a))]


def minmax(a, nodata=None):  # the notebook's normalize_minmax
    a = valid(a, nodata)
    mn, mx = np.nanmin(a), np.nanmax(a)
    return np.zeros_like(a) if mx - mn == 0 else (a - mn) / (mx - mn)


def score(layers, agri):
    comp = np.zeros((H, W), "f4")
    for k, w in W8.items():
        comp += (layers[k] if k == "lulc" else np.where(agri, layers[k], 0.0)) * w
    return comp


def tiers(comp, agri):
    s = comp[agri]  # one call per break, like the notebook: float32 breaks (a list of q gives float64 ones)
    p = np.array([np.percentile(s, q) for q in (20, 40, 60, 80)])
    cls = np.zeros((H, W), "u1")
    for i, lo in enumerate([-np.inf, *p]):
        cls[agri & (comp >= lo)] = i + 1
    return cls, p


def var_share(layers, agri):
    """cov(contribution_k, score) / var(score): shares sum to 1 over the criteria."""
    c = {k: np.broadcast_to(layers[k], (H, W))[agri].astype("f8") * w for k, w in W8.items()}
    s = sum(c.values()); vs = s.var()
    return {k: float(((v - v.mean()) * (s - s.mean())).mean() / vs) for k, v in c.items()}


def check(cls, path, name, max_diff=0):
    """max_diff > 0 allows a few boundary cells when the processed layers were rebuilt with other library
    versions (float rounding of ~1e-5 in slope/aspect moves cells that sit exactly on a percentile break)."""
    with rasterio.open(path) as s:
        ref = s.read(1)
    diff = int((cls != ref).sum())
    print(f"{name}: tiers {[int((cls == c).sum()) for c in range(1, 6)]}, {diff} of {cls.size:,} cells differ from {path.parent.name}/{path.name}")
    assert diff <= max_diff, f"could not reproduce {path}"
    return ref


# ---------- v2: the notebook's own aligned layers ----------
lulc, _ = read(PROC / "lulc_aligned.tif")
agri = lulc == 40
ghi, ghi_nd = read(PROC / "ghi_aligned.tif")
grid_m, _ = read(PROC / "grid_dist_aligned.tif")
road_m, _ = read(PROC / "road_dist_aligned.tif")
slope_t, _ = read(PROC / "slope_deg.tif")
slope_t[slope_t < 0] = np.nan  # -9999 = DEM void (the notebook's minmax drops < 0 too, so scores are unchanged)
aspect_t, _ = read(PROC / "aspect_deg.tif")
south = np.where(aspect_t >= 0, (1 - np.cos(np.radians(aspect_t))) / 2, 0.5).astype("f4")
v2 = {"lulc": agri.astype("f4"), "ghi": minmax(ghi, ghi_nd), "grid": 1 - minmax(grid_m), "road": 1 - minmax(road_m),
      "slope": np.nan_to_num(1 - minmax(slope_t), nan=0.5), "aspect": south}
comp2 = score(v2, agri)
cls2, brk2 = tiers(comp2, agri)


def up(a, lo, hi, nodata=None):  # the notebook's scale_up (v3)
    return np.clip((valid(a, nodata) - lo) / (hi - lo), 0, 1)


v3 = {"lulc": agri.astype("f4"), "ghi": up(ghi, *SCALES["ghi"], ghi_nd), "grid": 1 - up(grid_m, *SCALES["grid"]),
      "road": 1 - up(road_m, *SCALES["road"]), "slope": np.nan_to_num(1 - up(slope_t, *SCALES["slope"]), nan=0.5), "aspect": south}
comp3 = score(v3, agri)
cls3, brk3 = tiers(comp3, agri)
check(cls3, OUT / "agrivoltaic_suitability.tif", "v3")
if (OUT2 / "agrivoltaic_suitability.tif").exists():
    check(cls2, OUT2 / "agrivoltaic_suitability.tif", "v2", max_diff=500)
if not ((OUT1 / "agrivoltaic_suitability.tif").exists() and (RAW / "slope.tif").exists() and (RAW / "GHI Raster.tif").exists()):
    print("v1 files (data/output_v1/, raw slope.tif and GHI Raster.tif) not present: v1 comparison skipped")
    raise SystemExit(0)


# ---------- v1: the original run, bugs included ----------
def warp_band(name, rs):  # the original cell 6: band source, the file's own (wrong) CRS tag
    out = np.zeros((H, W), "f4")
    with rasterio.open(RAW / name) as s:
        reproject(rasterio.band(s, 1), out, dst_transform=T, dst_crs=CRS0, resampling=rs)
    return out


slope1, _ = read(RAW / "slope.tif")
aspect1, _ = read(RAW / "aspect.tif")
with rasterio.open(RAW / "GHI Raster.tif") as s:
    ghi1_nd = s.nodata
    ghi1_vals = np.unique(valid(s.read(1).astype("f4"), ghi1_nd))
ghi1_vals = ghi1_vals[np.isfinite(ghi1_vals)]
v1 = {"lulc": agri.astype("f4"), "ghi": minmax(warp_band("GHI Raster.tif", Resampling.bilinear), ghi1_nd),
      "grid": 1 - minmax(warp_band("Grid Distance.tif", Resampling.bilinear)),
      "road": 1 - minmax(warp_band("Road Distance.tif", Resampling.bilinear)),
      "slope": 1 - minmax(slope1), "aspect": minmax(aspect1)}
comp1 = score(v1, agri)
cls1, brk1 = tiers(comp1, agri)
assert [int((cls1 == c).sum()) for c in range(1, 6)] == V1_COUNTS
check(cls1, OUT1 / "agrivoltaic_suitability.tif", "v1")
with rasterio.open(OUT / "cluster_output.tif") as s:
    clusters = s.read(1)
flat_v1 = slope1 == 0

# ---------- stats ----------
lat = np.radians(T.f + (np.arange(H) + .5) * T.e)
px_km2 = (T.a * (111.41284 * np.cos(lat) - 0.0935 * np.cos(3 * lat))) * (abs(T.e) * (111.13292 - 0.55982 * np.cos(2 * lat)))


def area(mask):
    return float(mask.sum(axis=1) @ px_km2)


def profile(m):  # real-world irradiance, terrain and access of a set of pixels (v2 layers)
    g = ghi[m]
    return {"ghi": float(g[g > 0].mean()), "slope_deg": float(np.nanmean(slope_t[m])), "south": float(south[m].mean()),
            "grid_km": float(np.nanmean(grid_m[m]) / 1e3), "road_km": float(np.nanmean(road_m[m]) / 1e3),
            "flat_v1_pct": float(flat_v1[m].mean() * 100)}


# v2 without the GHI criterion (weight 0, the rest unchanged): how much of the result is irradiance
comp0 = comp2 - np.where(agri, v2["ghi"], 0.0) * W8["ghi"]
cls0, _ = tiers(comp0, agri)
noghi = {"kept_pct": float(((cls0 == 5) & (cls2 == 5)).sum() / (cls2 == 5).sum() * 100),
         "share": var_share({**v2, "ghi": np.zeros_like(ghi)}, agri), "prof": None}

cross = np.bincount((cls1[agri].astype(int) - 1) * 5 + cls2[agri] - 1, minlength=25).reshape(5, 5)
clu = []
for c in range(1, 6):
    m = clusters == c
    a = aspect_t[m & (aspect_t >= 0)]
    p = np.percentile(a, [10, 90]) if a.size else [np.nan] * 2
    clu.append({"id": c, "km2": round(area(m), 1), **profile(m), "asp_p10": float(p[0]), "asp_p90": float(p[1]),
                "prime_pct": float((cls2[m] == 5).mean() * 100), "flat_pct": float((aspect_t[m] == -1).mean() * 100)})

nb = json.loads((ROOT / "notebooks" / "agrivoltaic_optimizer.ipynb").read_text(encoding="utf-8"))
nb_text = "".join("".join(o.get("text", "")) for c in nb["cells"] for o in c.get("outputs", []))
elbow2 = [float(v.replace(",", "")) for v in re.findall(r"K=\d → Inertia: ([\d,\.]+)", nb_text)]
assert len(elbow2) == 6, "run the notebook first (no elbow output found)"

g_crop = ghi[agri & (ghi > 0)]
stats = {
    "grid": {"H": H, "W": W, "res": T.a, "bounds": list(rasterio.transform.array_bounds(H, W, T))},
    "px_total": H * W, "px_crop": int(agri.sum()), "km2_crop": round(area(agri), 1),
    "ghi_range": [float(g_crop.min()), float(g_crop.max())], "ghi_v1": [float(ghi1_vals.min()), float(ghi1_vals.max())],
    "slope_v1_med": float(np.nanmedian(slope1[agri])), "slope_med": float(np.nanmedian(slope_t[agri])),
    "slope_p95": float(np.nanpercentile(slope_t[agri], 95)), "flat_v1_px": int(flat_v1[agri].sum()),
    "score_v1": [float(comp1[agri].min()), float(comp1[agri].max())], "score_v2": [float(comp2[agri].min()), float(comp2[agri].max())],
    "breaks_v1": brk1.tolist(), "breaks_v2": brk2.tolist(),
    "tiers_v1": [round(area(cls1 == c), 1) for c in range(1, 6)], "tiers_v2": [round(area(cls2 == c), 1) for c in range(1, 6)],
    "share_v1": var_share(v1, agri), "share_v2": var_share(v2, agri),
    "kept_pct": float(cross[4, 4] / cross[4].sum() * 100), "cross": cross.tolist(),
    "noghi": {**noghi, "prof": profile(cls0 == 5)}, "prof_crop": profile(agri), "prof_v1": profile(cls1 == 5), "prof_v2": profile(cls2 == 5),
    "clusters": clu, "elbow_v1": V1_ELBOW, "elbow_v2": elbow2,
}
print(json.dumps({k: stats[k] for k in ["km2_crop", "ghi_range", "score_v2", "tiers_v2", "share_v1", "share_v2", "kept_pct",
                                        "prof_crop", "prof_v1", "prof_v2"]}, indent=1))
for c in clu:
    print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in c.items()})
