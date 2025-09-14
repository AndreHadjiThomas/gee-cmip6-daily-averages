#!/usr/bin/env python3
# -*- coding: utf-8 -*-
\"\"\"
CMIP6 Daily Climate Averages export from Google Earth Engine

- Filters NASA/GDDP-CMIP6 by date/model/scenario
- Computes daily mean over a user-defined region of interest
- Exports a CSV to Google Drive with (date, <var>_mean, ...)
- Region can be bbox, point+radius, or polygon (GeoJSON/Shapefile)

Usage examples in README.
\"\"\"
import os
import sys
import json
import argparse
from typing import List, Tuple

import ee
import numpy as np
import pandas as pd

# Optional deps for polygon input
try:
    import geopandas as gpd
    from shapely.geometry import shape as shp_shape
except Exception:  # pragma: no cover
    gpd = None
    shp_shape = None

# ----------------------------
# ROI builders
# ----------------------------

def build_roi_from_bbox(lon_min: float, lat_min: float, lon_max: float, lat_max: float) -> ee.Geometry:
    return ee.Geometry.Rectangle([lon_min, lat_min, lon_max, lat_max])

def build_roi_from_point(lon: float, lat: float, radius_m: float) -> ee.Geometry:
    return ee.Geometry.Point([lon, lat]).buffer(radius_m)

def build_roi_from_file(path: str) -> ee.Geometry:
    if path.lower().endswith((".geojson", ".json")):
        with open(path, "r") as f:
            gj = json.load(f)
        # Use full union of all features
        if "features" in gj:
            geoms = [ee.Geometry(feat["geometry"]) for feat in gj["features"]]
            return ee.Geometry(ee.Geometry.MultiGeometry(geoms).dissolve())
        else:
            return ee.Geometry(gj["geometry"] if "geometry" in gj else gj)
    else:
        if gpd is None:
            raise ImportError("geopandas is required to read shapefiles. Install via requirements.txt.")
        gdf = gpd.read_file(path)
        if gdf.empty:
            raise ValueError("Shapefile/GeoPackage contains no geometries.")
        # Reproject to WGS84 if needed
        if gdf.crs and gdf.crs.to_epsg() != 4326:
            gdf = gdf.to_crs(4326)
        # Union all shapes
        unioned = gdf.unary_union
        # Convert Shapely geometry to GeoJSON-like dict
        geom_dict = json.loads(gdf.to_json())["features"][0]["geometry"] if gdf.shape[0] == 1 else json.loads(gpd.GeoSeries([unioned], crs=4326).__geo_interface__)["features"][0]["geometry"]
        return ee.Geometry(geom_dict)

# ----------------------------
# EE helpers
# ----------------------------

def get_filtered_collection(start: str, end: str, model: str, scenario: str) -> ee.ImageCollection:
    ic = ee.ImageCollection("NASA/GDDP-CMIP6")
    ic = ic.filter(ee.Filter.date(start, end))
    if model:
        ic = ic.filter(ee.Filter.eq("model", model))
    if scenario:
        ic = ic.filter(ee.Filter.eq("scenario", scenario))
    return ic

def feature_from_image(image: ee.Image, roi: ee.Geometry, variables: List[str], scale: int) -> ee.Feature:
    date = ee.Date(image.get("system:time_start")).format("YYYY-MM-dd")
    reduced = image.reduceRegion(
        reducer=ee.Reducer.mean(),
        geometry=roi,
        scale=scale,
        bestEffort=True
    )
    props = {"date": date}
    # Attach mean for each selected var
    for var in variables:
        props[f"{var}_mean"] = reduced.get(var)
    return ee.Feature(None, props)

def export_daily_means(ic: ee.ImageCollection, roi: ee.Geometry, variables: List[str],
                       scale: int, description: str, drive_folder: str | None):
    # Restrict bands to variables of interest
    ic_sel = ic.select(variables)
    fc = ic_sel.map(lambda img: feature_from_image(img, roi, variables, scale))

    task = ee.batch.Export.table.toDrive(
        collection=fc,
        description=description or "cmip6_daily_averages",
        fileFormat="CSV",
        folder=drive_folder if drive_folder else None
    )
    task.start()
    print("Started export task.")
    print("  Task ID   :", task.id)
    print("  Desc      :", description or "cmip6_daily_averages")
    if drive_folder:
        print("  Drive dir :", drive_folder)
    print("Check the Earth Engine Tasks tab or the Python logs for status.")

# ----------------------------
# Main
# ----------------------------

def main(argv=None):
    p = argparse.ArgumentParser(description="Export daily CMIP6 (NASA/GDDP-CMIP6) regional means to Google Drive (CSV).")
    p.add_argument("--start", required=True, help="Start date YYYY-MM-DD")
    p.add_argument("--end", required=True, help="End date YYYY-MM-DD")
    p.add_argument("--model", default="", help="Climate model, e.g., CanESM5")
    p.add_argument("--scenario", default="", help="Scenario, e.g., ssp245")
    p.add_argument("--vars", nargs="+", required=True, choices=["tasmax", "tasmin", "pr"], help="Variables to include")
    p.add_argument("--roi_mode", choices=["bbox", "point", "shapefile"], required=True, help="ROI definition mode")
    # bbox
    p.add_argument("--lon_min", type=float)
    p.add_argument("--lat_min", type=float)
    p.add_argument("--lon_max", type=float)
    p.add_argument("--lat_max", type=float)
    # point
    p.add_argument("--lon", type=float)
    p.add_argument("--lat", type=float)
    p.add_argument("--radius_m", type=float, default=5000)
    # polygon
    p.add_argument("--shape_path", type=str, help="Path to .shp/.gpkg/.geojson/.json")
    # export
    p.add_argument("--scale", type=int, default=10000, help="Reducer scale in meters (default 10000)")
    p.add_argument("--description", type=str, default="cmip6_daily_averages", help="Export task description")
    p.add_argument("--drive_folder", type=str, default=None, help="Google Drive folder name (optional)")
    # EE project (optional)
    p.add_argument("--ee_project", type=str, default=None, help="Google Cloud project to initialize EE with (optional)")
    args = p.parse_args(argv)

    # Initialize EE
    try:
        if args.ee_project:
            ee.Initialize(project=args.ee_project)
        else:
            ee.Initialize()
    except Exception:
        print("Earth Engine not initialized. Starting authentication flow...")
        ee.Authenticate()
        if args.ee_project:
            ee.Initialize(project=args.ee_project)
        else:
            ee.Initialize()

    # Build ROI
    if args.roi_mode == "bbox":
        for k in ["lon_min", "lat_min", "lon_max", "lat_max"]:
            if getattr(args, k) is None:
                raise ValueError(f"--{k} is required for roi_mode=bbox")
        roi = build_roi_from_bbox(args.lon_min, args.lat_min, args.lon_max, args.lat_max)
    elif args.roi_mode == "point":
        for k in ["lon", "lat"]:
            if getattr(args, k) is None:
                raise ValueError(f"--{k} is required for roi_mode=point")
        roi = build_roi_from_point(args.lon, args.lat, args.radius_m)
    else:  # shapefile
        if not args.shape_path:
            raise ValueError("--shape_path is required for roi_mode=shapefile")
        roi = build_roi_from_file(args.shape_path)

    # Filter collection
    ic = get_filtered_collection(args.start, args.end, args.model, args.scenario)

    # Export
    export_daily_means(ic, roi, args.vars, args.scale, args.description, args.drive_folder)

if __name__ == "__main__":
    main()
