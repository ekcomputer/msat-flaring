from __future__ import annotations

from pathlib import Path
from typing import Literal, cast

import geopandas as gpd
import pandas as pd
from shapely.geometry import box

"""
     
Note: /Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/MSAT/merged/dp_low_merged.gpkg
only includes pixels with dp_low (cloud flag)

"""
def spatial_join_viirs_to_msat_clouds(
    viirs_path: str = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/edk_out/viirs_b2km.gpkg",
    msat_path: str = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/MSAT/merged/dp_low_merged.gpkg",
    output_path: str = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/edk_out/viirs_b2km_jn_msat_clouds.gpkg",
    viirs_layer: str | None = None,
    msat_layer: str | None = None,
    output_layer: str = "viirs_b2km_jn_msat_clouds",
    chunk_size: int = 100_000,
) -> gpd.GeoDataFrame:
    """
    Spatially left-join VIIRS features to intersecting MSAT features.

    All attributes from both input files are retained in the output.
    The join predicate is ``intersects`` and the join type is left.

    Parameters
    ----------
    viirs_path
            Path to the VIIRS input GeoPackage (left table).
    msat_path
            Path to the MSAT input GeoPackage (right table).
    output_path
            Path to output GeoPackage.
    viirs_layer
            Optional layer name for VIIRS input.
    msat_layer
            Optional layer name for MSAT input.
    output_layer
            Output layer name in GeoPackage.
    chunk_size
            Number of MSAT rows to process per chunk. Lower this if memory is tight.
    """
    engine: Literal["pyogrio"] = "pyogrio"
    if viirs_layer is None:
        viirs_gdf = cast(
            gpd.GeoDataFrame, gpd.read_file(viirs_path, engine=engine)
        )
    else:
        viirs_gdf = cast(
            gpd.GeoDataFrame,
            gpd.read_file(viirs_path, engine=engine, layer=viirs_layer),
        )

    if viirs_gdf.empty:
        raise ValueError(f"No features found in VIIRS dataset: {viirs_path}")

    if msat_layer is None:
        msat_sample = cast(
            gpd.GeoDataFrame,
            gpd.read_file(msat_path, engine=engine, rows=slice(0, 1)),
        )
    else:
        msat_sample = cast(
            gpd.GeoDataFrame,
            gpd.read_file(
                msat_path, engine=engine, layer=msat_layer, rows=slice(0, 1)
            ),
        )

    if msat_sample.empty:
        raise ValueError(f"No features found in MSAT dataset: {msat_path}")

    if viirs_gdf.crs is None:
        raise ValueError(
            "VIIRS dataset CRS is undefined; cannot perform spatial join reliably."
        )
    if msat_sample.crs is None:
        raise ValueError(
            "MSAT dataset CRS is undefined; cannot perform spatial join reliably."
        )
    msat_crs = msat_sample.crs
    viirs_gdf = viirs_gdf.to_crs(msat_crs)

    left_with_id = viirs_gdf.reset_index(drop=True).copy()
    left_with_id.insert(0, "_left_id", range(len(left_with_id)))

    # Restrict reads to the VIIRS extent to reduce IO for very large MSAT datasets.
    minx, miny, maxx, maxy = [float(v) for v in viirs_gdf.total_bounds]
    left_extent = gpd.GeoDataFrame(
        geometry=[box(minx, miny, maxx, maxy)], crs=msat_crs
    )
    bbox_in_msat_crs = tuple(left_extent.total_bounds)

    if msat_layer is None:
        msat_bbox = cast(
            gpd.GeoDataFrame,
            gpd.read_file(msat_path, engine=engine, bbox=bbox_in_msat_crs),
        )
    else:
        msat_bbox = cast(
            gpd.GeoDataFrame,
            gpd.read_file(
                msat_path,
                engine=engine,
                layer=msat_layer,
                bbox=bbox_in_msat_crs,
            ),
        )

    # Chunking the right side helps with memory pressure when the subset is still large.
    matched_chunks: list[gpd.GeoDataFrame] = []
    total_rows = len(msat_bbox)

    for start in range(0, total_rows, chunk_size):
        stop = min(start + chunk_size, total_rows)
        msat_chunk = cast(gpd.GeoDataFrame, msat_bbox.iloc[start:stop].copy())
        chunk_join = gpd.sjoin(
            left_with_id,
            msat_chunk,
            how="inner",
            predicate="intersects",
            lsuffix="viirs",
            rsuffix="msat",
        )
        if not chunk_join.empty:
            matched_chunks.append(chunk_join)

    if matched_chunks:
        matched = pd.concat(matched_chunks, ignore_index=True)
        matched_left_ids = set(matched["_left_id"].astype(int).tolist())
        unmatched = left_with_id.loc[
            ~left_with_id["_left_id"].isin(matched_left_ids)
        ].copy()
        for col in matched.columns:
            if col not in unmatched.columns:
                unmatched[col] = pd.NA
        unmatched = unmatched.reindex(columns=matched.columns)
        joined = pd.concat([matched, unmatched], ignore_index=True)
    else:
        joined = gpd.sjoin(
            left_with_id,
            msat_bbox.iloc[0:0].copy(),
            how="left",
            predicate="intersects",
            lsuffix="viirs",
            rsuffix="msat",
        )

    joined = joined.sort_values("_left_id", kind="stable").drop(
        columns=["_left_id"]
    )

    # Keep a GeoDataFrame with VIIRS geometry.
    joined = gpd.GeoDataFrame(
        joined, geometry=left_with_id.geometry.name, crs=msat_crs
    )

    # Parse MSAT acquisition timestamp token (YYYYMMDDTHHMMSSZ) from file name.
    timestamp_token = (
        joined["file"]
        .astype("string")
        .str.extract(r"(\d{8}T\d{6}Z)", expand=False)
    )
    joined["msat_flare_date"] = pd.to_datetime(
        timestamp_token,
        format="%Y%m%dT%H%M%SZ",
        errors="coerce",
    )

    output_parent = Path(output_path).parent
    output_parent.mkdir(parents=True, exist_ok=True)
    joined.to_file(output_path, layer=output_layer, driver="GPKG")
    print(f"Saved to {output_path}")

    return joined


if __name__ == "__main__":
    # clouds
    # spatial_join_viirs_to_msat_clouds(
    #     viirs_path="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/edk_out/viirs_b2km.gpkg",
    #     msat_path="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/MSAT/merged/dp_low_merged.gpkg",
    #     output_path="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/edk_out/viirs_b2km_jn_msat_clouds.gpkg",
    #     viirs_layer=None,
    #     msat_layer=None,
    #     output_layer="viirs_b2km_jn_msat_clouds",
    #     chunk_size=100_000,
    # )
    # flare detections, need to afterwards manually remove VIIRS flares outside of MSAT detection area
    # need to manually keep only mean_rad > 2.9e13
    spatial_join_viirs_to_msat_clouds(
        viirs_path="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/edk_out/viirs_b1km.gpkg",
        msat_path="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/MSAT/merged/high_rad_merged.gpkg",
        output_path="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/edk_out/viirs_b1km_jn_msat_flare.gpkg",
        viirs_layer=None,
        msat_layer=None,
        output_layer="viirs_b1km_jn_msat_flare",
        chunk_size=100_000,
    )
