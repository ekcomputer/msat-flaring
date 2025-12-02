from typing import Optional, Sequence

import geopandas as gpd
import numpy as np
import pandas as pd

# joins.py
combined_MSAT_plumes_VNF_pth = "/Volumes/metis/MSAT/l4_di/data/pruned_merged/origins_jn_flares.csv"


def load_and_join(
    plumes_path: str = "/Volumes/metis/MSAT/l4_di/data/pruned_merged/origins_t53t55t92.gpkg",
    flares_path: str = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/VIIRS_Global_flaring_d.7_slope_0.029353_2024_v20240730_web_IDmatch.gpkg",
    id_field: str = "IDMYC",
    id_field2: str = "IDMYC2",
) -> gpd.GeoDataFrame:
    """
    Load plumes (left) and flares (right) GeoPackages and perform:
      1) inner merge on `id_field` (left plumes x right flares)
      2) if `id_field2` exists in the left (plumes) table, merge again
         left_on=id_field2, right_on=id_field (also inner join)

    The left (plumes) geometry is preserved. Flare geometries are kept as
    geometry_flare1, geometry_flare2 columns (if present).
    """
    plumes = gpd.read_file(plumes_path).dropna(subset=id_field)
    flares = gpd.read_file(flares_path)

    # object type
    plumes[id_field] = plumes[id_field].astype(float)
    plumes[id_field2] = plumes[id_field2].astype(float)
    flares[id_field] = flares[id_field].astype(float)

    # First inner join on id_field
    if id_field not in plumes.columns or id_field not in flares.columns:
        raise KeyError(f"Required id field '{id_field}' not found in both inputs.")
    merged = plumes.merge(
        flares,
        how="inner",
        on=id_field,
        suffixes=("", "_flare"),
        # validate="m:1",
    )

    # Second join: if left has id_field2, join flares again (as flare2)
    if id_field2 in merged.columns:
        flares2 = flares.copy()
        flares2 = flares2.drop(columns="geometry")

        # right_on is id_field from flares2
        merged = merged.merge(
            flares2.fillna(-99),
            how="left",
            left_on=id_field2,
            right_on=id_field,
            suffixes=("", "_flare2"),
        )

    return merged


def combine_by_sum(
    df,
    primary_field: str = "BCM 2024",
    secondary_field: str = "BCM 2024_flare2",
    out_field: str = "BCM_total",
    inplace: bool = False,
    mean: bool = False,
) -> gpd.GeoDataFrame:
    """
    Create a summed field = primary_field + secondary_field (treat NaN as 0).
    If secondary_field does not exist, the output equals primary_field.
    Returns a GeoDataFrame (modified copy unless inplace=True).
    """
    if primary_field not in df.columns:
        raise KeyError(f"Primary field '{primary_field}' not found in GeoDataFrame.")

    target = df if inplace else df.copy()
    primary = pd.to_numeric(target[primary_field], errors="coerce").fillna(0)

    if secondary_field in target.columns:
        secondary = pd.to_numeric(target[secondary_field], errors="coerce").fillna(0)
        if mean is True:
            # If secondary is 0 use primary, otherwise compute mean
            # target[out_field] = primary
            target[out_field] = np.where(secondary > 0, (primary + secondary) / 2, primary)
        else:
            target[out_field] = primary + secondary
    else:
        # If secondary doesn't exist, just copy primary into out_field
        target[out_field] = primary

    return target


def aggregate_by_id(df, id_field: str = "IDMYC") -> gpd.GeoDataFrame:
    """
    Group by `id_field`. For numeric columns take the mean, for all other columns take the first value.

    Assumptions:
    * Close to the aggregated come from different days, which is why they are averaged, not summed
    * plums to the aggregated have the same match up to id_field2 (or lack thereof)
    """
    if id_field not in df.columns:
        raise KeyError(f"id field '{id_field}' not found in dataframe")

    # numeric columns (exclude the id field)
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    if id_field in numeric_cols:
        numeric_cols.remove(id_field)

    # other columns (exclude id and geometry)
    other_cols = [c for c in df.columns if c not in numeric_cols + [id_field]]

    agg_map = {c: "mean" for c in numeric_cols}
    agg_map.update({c: "first" for c in other_cols})

    grouped = df.groupby(id_field, dropna=False).agg(agg_map).reset_index()

    return grouped


if __name__ == "__main__":
    # Example usage
    merged_df = load_and_join()
    combined_df = combine_by_sum(merged_df)
    combined_df = combine_by_sum(
        combined_df,
        primary_field="Detection freq. 2024",
        secondary_field="Detection freq. 2024_flare2",
        out_field="Detection freq. mean",
        mean=True,
    )
    grouped = aggregate_by_id(combined_df)
    grouped.to_csv(combined_MSAT_plumes_VNF_pth)
    print(f"wrote: {combined_MSAT_plumes_VNF_pth}")
    print(combined_df.head())
