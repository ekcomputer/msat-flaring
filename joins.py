from typing import Optional, Sequence

import geopandas as gpd
import numpy as np
import pandas as pd

# joins.py
combined_MSAT_plumes_VNF_pth = "/Volumes/metis/MSAT/l4_di/data/pruned_merged/origins_jn_flares.csv"
combined_IMEO_plumes_VNF_pth = (
    "/Volumes/metis/Salata-industry-emissions/IMEO/shp/edk_out/unep_jn_vnf.csv"
)
########################
# MSAT plumes joined VNF
########################


def load_and_join_msat(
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

    Used when one plume is near two flares and I want to sum the flare volumes
    as indicated by a second column indicating the secondary flare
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


def aggregate_by_id(
    df, id_field: str = "IDMYC", numeric_agg="mean", std_cols=[]
) -> gpd.GeoDataFrame:
    """
    Group by `id_field`. For numeric columns take the operation in numeric_agg (default=mean),
    for all other columns take the first value.

    Assumptions:
    * plumes to be  aggregated come from different days, which is why they are averaged, not summed
    * plumes to be aggregated have the same match up to id_field2 (or lack thereof)
    """
    if id_field not in df.columns:
        raise KeyError(f"id field '{id_field}' not found in dataframe")

    # numeric columns (exclude the id field)
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    if id_field in numeric_cols:
        numeric_cols.remove(id_field)

    # other columns (exclude id and geometry)
    other_cols = [c for c in df.columns if c not in numeric_cols + [id_field]]

    agg_map = {c: numeric_agg for c in numeric_cols}
    agg_map.update({c: "first" for c in other_cols})
    if std_cols:
        agg_map.update({c: ["mean", "std", "count"] for c in std_cols})

    grouped = df.groupby(id_field, dropna=False).agg(agg_map).reset_index()

    return grouped


########################
# IMEO plumes joined VNF
########################


def load_imeo(
    plumes_path: str = "/Volumes/metis/Salata-industry-emissions/IMEO/shp/edk_out/unep_methanedata_detected_plumes.gpkg",
    id_field: str = "IDMYC",
) -> gpd.GeoDataFrame:
    """ """
    plumes = gpd.read_file(plumes_path).dropna(subset=id_field)

    # object type
    plumes[id_field] = plumes[id_field].astype(str)

    # First inner join on id_field
    if id_field not in plumes.columns:
        raise KeyError(f"Required id field '{id_field}' not found in both inputs.")

    return plumes


def join_imeo(
    plumes,
    flares_path: str = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/VIIRS_Global_flaring_d.7_slope_0.029353_2024_v20240730_web_IDmatch.gpkg",
    id_field: str = "IDMYC",
) -> gpd.GeoDataFrame:
    """
    Load plumes (left) and flares (right) GeoPackages and perform:
      1) inner merge on `id_field` (left plumes x right flares)

    Flare geometries are kept as geometry_flare1
    """
    flares = gpd.read_file(flares_path)

    # object type
    plumes[id_field] = plumes[id_field].astype(str)
    flares[id_field] = flares[id_field].astype(str)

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
    return merged


def aggregate_sub_flares(
    df,
    sub_flare_field: str = "IDMYC_sub",
    flare_field: str = "IDMYC",
    inplace: bool = False,
) -> gpd.GeoDataFrame:
    """
    Create a new column `flare_field` by removing all alphabetic characters
    from the values in `sub_flare_field`. Non-string and NaN values are preserved
    as missing (pd.NA). Returns a modified copy unless inplace=True.

    Used when one plume is near two flares, as indicated by a numeric index after the flare ID
    """
    if sub_flare_field not in df.columns:
        raise KeyError(f"Field '{sub_flare_field}' not found in dataframe")

    target = df if inplace else df.copy()

    s = target[sub_flare_field]
    mask = s.notna()

    # Work on string representation only for non-null values
    s_str = s.astype(str).where(mask)

    # Remove alphabetic characters (A-Z, a-z)
    cleaned = s_str.str.replace(r"[A-Za-z]", "", regex=True).str.strip()

    # Convert empty strings back to NA
    cleaned = cleaned.replace({"": pd.NA, "nan": pd.NA})

    target[flare_field] = cleaned.astype(float)

    return target


def drop_second_index(grouped_by_flare, id_field="IDMYC"):
    """To prep for aggregate_by_id in the case where `grouped_by_flare` has a column multi-index"""
    # keep only columns where the second-level is "mean" or "First", plus the id column,
    # then drop the MultiIndex by flattening names (e.g. "col_mean", "col_count")

    if isinstance(grouped_by_flare.columns, pd.MultiIndex):
        lvl0 = grouped_by_flare.columns.get_level_values(0)
        lvl1 = grouped_by_flare.columns.get_level_values(1)
        keep_mask = [(l1 in ("mean", "first")) or (l0 == id_field) for l0, l1 in zip(lvl0, lvl1)]
        grouped_by_flare = grouped_by_flare.loc[:, keep_mask].copy()
    else:
        raise
    # remove any row that resulted in a missing id after the operations
    # if id_field in grouped_by_flare.columns:
    #     grouped_by_flare.T.reset_index(level=[1], drop=True).T
    #     grouped_by_flare = grouped_by_flare.dropna(subset=[id_field]).copy()
    # return grouped_by_flare
    dropped = grouped_by_flare.T.reset_index(level=[1], drop=True).T
    # infer dtypes in dropped
    dropped = dropped.infer_objects()
    return dropped


def aggregate_imeo_by_auto_vnf(
    path: str = "/Volumes/metis/Salata-industry-emissions/IMEO/shp/edk_out/auto-join/unep_jn_vnf_global.gpkg",
    id_field: str = "IDMYC",
) -> gpd.GeoDataFrame:
    """
    Load joined IMEO VNF from `path`, group by `id_field`, aggregate numeric columns by mean
    and all other columns by first. Returns a GeoDataFrame.
    """
    plumes = gpd.read_file(path).dropna(subset=[id_field])

    if id_field not in plumes.columns:
        raise KeyError(f"Required id field '{id_field}' not found in input.")

    # numeric columns (exclude the id field)
    numeric_cols = plumes.select_dtypes(include=[np.number]).columns.tolist()
    if id_field in numeric_cols:
        numeric_cols.remove(id_field)

    # other columns (exclude numeric cols and id)
    other_cols = [c for c in plumes.columns if c not in numeric_cols] + [id_field]
    agg_map = {c: "mean" for c in numeric_cols}
    agg_map.update({c: "first" for c in other_cols})

    # First, group by location
    plumes["lat"] = plumes.geometry.y
    plumes["lon"] = plumes.geometry.x
    grouped_by_loc = plumes.groupby(["lat", "lon"], dropna=False).agg(agg_map).reset_index()

    # Next, sum flare volumes for each flare ID
    agg_map["BCM 2024"] = "sum"
    del agg_map[id_field]
    assert not np.any(plumes[id_field].isna()), f"Some plumes lack an ID: {id_field}"
    grouped = grouped_by_loc.groupby(id_field, dropna=False).agg(agg_map).reset_index()

    # ensure GeoDataFrame and preserve CRS if geometry present
    if "geometry" in grouped.columns:
        return gpd.GeoDataFrame(grouped, geometry="geometry", crs=plumes.crs)
    return gpd.GeoDataFrame(grouped, crs=plumes.crs)


if __name__ == "__main__":
    # Example usage for MSAT
    # merged_df = load_and_join_msat()
    # combined_df = combine_by_sum(merged_df)
    # combined_df = combine_by_sum(
    #     combined_df,
    #     primary_field="Detection freq. 2024",
    #     secondary_field="Detection freq. 2024_flare2",
    #     out_field="Detection freq. mean",
    #     mean=True,
    # )
    # grouped = aggregate_by_id(combined_df)
    # grouped.to_csv(combined_MSAT_plumes_VNF_pth)
    # print(f"wrote: {combined_MSAT_plumes_VNF_pth}")
    # print(combined_df.head())

    # # Example usage for IMEO
    # imeo_df = load_imeo()
    # grouped_by_sub_flare = aggregate_by_id(imeo_df, std_cols=["ch4_fluxrate"])
    # # sum sub-plumes
    # grouped_by_flare = aggregate_sub_flares(
    #     grouped_by_sub_flare.rename(columns={"IDMYC": "IDMYC_sub"})
    # )
    # # drop_second_index: and ignore any std and count stats for now
    # grouped_sum = aggregate_by_id(drop_second_index(grouped_by_flare), numeric_agg="sum")
    # merged_df = join_imeo(grouped_sum)
    # # TODO: mean of detection freq
    # # combined_df = combine_by_sum(
    # #     combined_df,
    # #     primary_field="Detection freq. 2024",
    # #     secondary_field="Detection freq. 2024_flare2",
    # #     out_field="Detection freq. mean",
    # #     mean=True,
    # # )
    # merged_df.to_csv(combined_IMEO_plumes_VNF_pth)
    # print(f"wrote: {combined_IMEO_plumes_VNF_pth}")
    # print(merged_df.head())

    # # Example usage for auto IMEO join by country
    df_imeo_auto_join = aggregate_imeo_by_auto_vnf(
        "/Volumes/metis/Salata-industry-emissions/IMEO/shp/edk_out/auto-join/unep_jn_vnf_global.gpkg"
    )
    df_imeo_auto_join.to_file(
        "/Volumes/metis/Salata-industry-emissions/IMEO/shp/edk_out/auto-join/unep_jn_vnf_global_agg.gpkg"
    )

    # # Example usage for auto IMEO join by three region
    # df_imeo_auto_join = aggregate_imeo_by_auto_vnf(
    #     "/Volumes/metis/Salata-industry-emissions/IMEO/shp/edk_out/auto-join/unep_jn_vnf_region_3regions.gpkg"
    # )
    # df_imeo_auto_join.to_file(
    #     "/Volumes/metis/Salata-industry-emissions/IMEO/shp/edk_out/auto-join/unep_jn_vnf_3regions_agg.gpkg"
    # )
