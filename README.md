# CMIP6 Daily Climate Averages from Google Earth Engine

Export **daily spatial means** of CMIP6 variables (NASA/GDDP-CMIP6) over a region of interest to **Google Drive** as CSV. Choose the region via **bounding box**, **point + radius**, or a **polygon** from a GeoJSON/Shapefile.

## Features
- Filter **NASA/GDDP-CMIP6** by date, model (e.g., `CanESM5`), and scenario (e.g., `ssp245`, `ssp370`)
- Select variables: `tasmax`, `tasmin`, `pr`
- Compute **daily regional means** using `reduceRegion`
- Export to **Google Drive** (CSV) with an easy description and folder prefix
- Robust CLI — no Colab‑specific code required

## Quickstart
```bash
# (optional) create venv
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

pip install -r requirements.txt

# Authenticate Earth Engine (first time)
python -c "import ee; ee.Authenticate(); ee.Initialize()"
# Or use the CLI: earthengine authenticate

# Example 1: Bounding box over a period, 3 vars
python gee_cmip6_export.py   --start 2000-01-01 --end 2000-12-31   --model CanESM5 --scenario ssp245   --vars tasmax tasmin pr   --roi_mode bbox --lon_min -75 --lat_min 45 --lon_max -73 --lat_max 47   --drive_folder "GEE_Exports" --description "cmip6_quebec_2000"

# Example 2: Polygon from shapefile
python gee_cmip6_export.py   --start 2010-01-01 --end 2010-12-31   --model CanESM5 --scenario ssp370   --vars pr   --roi_mode shapefile --shape_path ./my_roi.shp   --description "cmip6_pr_2010"
```

## CLI options
Run `python gee_cmip6_export.py -h` for details. Key flags:
- `--start`, `--end` (ISO dates, required)
- `--model` (e.g., `CanESM5`), `--scenario` (e.g., `ssp245`)
- `--vars` (one or more of: `tasmax` `tasmin` `pr`)
- **Region of interest** (one of):
  - `--roi_mode bbox --lon_min ... --lat_min ... --lon_max ... --lat_max ...`
  - `--roi_mode point --lon ... --lat ... --radius_m ...`
  - `--roi_mode shapefile --shape_path /path/to/shape.(shp|geojson)`
- `--scale` (m, default `10000`), `--drive_folder` (Drive folder), `--description` (export job name)
- `--ee_project` (optional Google Cloud project for EE initialization)

## Output
- A single CSV with columns like: `date`, `tasmax_mean`, `tasmin_mean`, `pr_mean`
- The Earth Engine export task will appear in your GEE Tasks panel and Google Drive

## Notes
- You must have a Google account enabled for **Google Earth Engine**.
- The script calls `ee.Initialize()` and will prompt to authenticate on first use.
- CRS is assumed geographic (WGS84). Shapefiles are reprojected as needed.

## License
MIT
