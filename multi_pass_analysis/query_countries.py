#!/usr/bin/env python3
"""
Add country names to lon/lat points using Natural Earth countries.

Usage (with your paths):
    python add_country_from_coords.py \
        --in-csv "/Volumes/metis/MSAT/targets/target-list-full-v15.csv" \
        --countries-shp "/Volumes/thebe/Other/GIS_data/Natural_Earth/packages/Natural_Earth_quick_start/10m_cultural/ne_10m_admin_0_countries.shp" \
        --country-field SOVEREIGNT \
        --out-csv "/Volumes/metis/MSAT/targets/target-list-full-v15_with_country.csv"

Notes:
- The input CSV can be comma- or tab-separated and must have columns named 'lon' and 'lat'.
- CRS is assumed to be WGS84 (EPSG:4326) for the coordinates.
"""

from __future__ import annotations

import argparse
import sys

import geopandas as gpd
import pandas as pd


def read_points_csv(path: str) -> pd.DataFrame:
    # auto-detect delimiter (comma, tab, semicolon, etc.)
    df = pd.read_csv(path, sep=None, engine="python")
    # normalize column names (lowercase/strip)
    df.columns = [c.strip().lower() for c in df.columns]

    required = {"lon", "lat"}
    if not required.issubset(df.columns):
        raise ValueError(f"Input CSV must contain columns {required}. Found: {list(df.columns)}")

    # coerce to numeric and drop rows without valid coords
    df["lon"] = pd.to_numeric(df["lon"], errors="coerce")
    df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
    df = df.dropna(subset=["lon", "lat"])

    # sanity bounds (optional): keep only plausible lon/lat
    df = df[
        (df["lon"] >= -180) & (df["lon"] <= 180) & (df["lat"] >= -90) & (df["lat"] <= 90)
    ].copy()
    return df


def attach_country(points_df: pd.DataFrame, countries_shp: str, country_field: str) -> pd.DataFrame:
    # avoid name collisions with sjoin internals
    conflict_cols = {"index_left", "index_right"}
    points_df = points_df.drop(
        columns=[c for c in conflict_cols if c in points_df.columns], errors="ignore"
    )

    # make point GeoDataFrame
    gdf_pts = gpd.GeoDataFrame(
        points_df.copy(),
        geometry=gpd.points_from_xy(points_df["lon"], points_df["lat"]),
        crs="EPSG:4326",
    )

    # read countries; ensure EPSG:4326
    countries = gpd.read_file(countries_shp)
    # drop potential conflicts there too
    countries = countries.drop(
        columns=[c for c in conflict_cols if c in countries.columns], errors="ignore"
    )

    if countries.crs is None or countries.crs.to_epsg() != 4326:
        countries = countries.to_crs("EPSG:4326")

    if country_field not in countries.columns:
        raise ValueError(
            f"Field '{country_field}' not found in countries shapefile. Available: {list(countries.columns)}"
        )

    countries = countries[[country_field, "geometry"]]

    # spatial join with custom suffixes to avoid 'index_left/right'
    joined = gpd.sjoin(
        gdf_pts,
        countries,
        how="left",
        predicate="intersects",
        lsuffix="pt",
        rsuffix="cty",
    )

    # Fallback for any still-missing countries: nearest polygon
    missing_idx = joined.index[joined[country_field].isna()]
    if len(missing_idx) > 0:
        nearest = gpd.sjoin_nearest(
            joined.loc[missing_idx, ["geometry"]],
            countries,
            how="left",
            distance_col="nearest_dist",
            lsuffix="pt",
            rsuffix="cty",
        )
        joined.loc[missing_idx, country_field] = nearest[country_field].values

    # clean up helper columns that sjoin may have added across versions
    drop_cols = ["geometry", "index_cty", "index_right", "nearest_dist"]
    out = pd.DataFrame(
        joined.drop(columns=[c for c in drop_cols if c in joined.columns], errors="ignore")
    )
    out = out.rename(columns={country_field: "country"})
    return out


def main():
    ap = argparse.ArgumentParser(
        description="Add country names to lon/lat points using Natural Earth countries."
    )
    ap.add_argument(
        "--in-csv", required=True, help="Path to input CSV with 'lon' and 'lat' columns."
    )
    ap.add_argument(
        "--countries-shp", required=True, help="Path to Natural Earth countries shapefile (.shp)."
    )
    ap.add_argument(
        "--country-field",
        default="SOVEREIGNT",
        help="Field in countries shapefile to use (default: SOVEREIGNT).",
    )
    ap.add_argument("--out-csv", required=True, help="Path to output CSV.")
    args = ap.parse_args()

    try:
        df = read_points_csv(args.in_csv)
        result = attach_country(df, args.countries_shp, args.country_field)
        # write comma-separated CSV
        result.to_csv(args.out_csv, index=False)
        print(f"✅ Wrote {len(result):,} rows to: {args.out_csv}")
    except Exception as e:
        print(f"❌ Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
