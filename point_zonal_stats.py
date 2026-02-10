from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

"""Use like zonal stats, but for points instead of raster data

Currently calculates aggregated flare volume estimates for both all countries and observed parts of countries
"""

equal_area_proj = "+proj=laea +lon_0=51.328125 +lat_0=26.7481019 +datum=WGS84 +units=m +no_defs"

# Paths
analysis_dir = Path("/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/v3")
viirs_analysis_dir = Path(
    "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp"
)
points_path = (
    viirs_analysis_dir / "VIIRS_Global_flaring_d.7_slope_0.029353_2024_v20240730_web_IDmatch.gpkg"
)

## Global analysis by country
# polygons_path = (
#     # "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/common/country_intersect_observations.gpkg"
#     "/Volumes/thebe/Other/GIS_data/Natural_Earth/packages/Natural_Earth_quick_start/10m_cultural/ne_10m_admin_0_countries.shp"
# )
# output_path = viirs_analysis_dir / "edk_out/flares_by_country.gpkg"
# country_field = "NAME"
# additional_fields=[]

## Regional analysis, three domains
# polygons_path = (
#     # "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/common/country_intersect_observations.gpkg"
#     analysis_dir
#     / "3regions_outline_intersect_countries.gpkg"
# )
# output_path =viirs_analysis_dir / "edk_out/flares_by_country_3regions.gpkg"
# country_field = "NAME"
# additional_fields = []

## Regional oilfield analysis, three domains
polygons_path = Path(
    "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_55_92_53_selected_v2/James/edk_out/derived/oilfield-tesselation/OGIM-fields-tesselation.gpkg"
)
output_path = viirs_analysis_dir / "edk_out/flares_by_field.gpkg"  # Zagros only
region_field = "OGIM_ID"
additional_fields = ["COUNTRY", "AREA_KM2"]

# Configuration
agg_map = {
    "Detection freq. 2024": ["mean", "wt_avg"],
    "BCM 2024": ["sum", "count"],
    "Avg temp., K": ["mean", "wt_avg"],
}

# Load both layers
points = gpd.read_file(points_path)
polygons = gpd.read_file(polygons_path, columns=region_field).loc[
    :, [region_field] + ["geometry"] + additional_fields
]

# Add area attribute to polygons using equal area projection
polygons_ea = polygons.to_crs(equal_area_proj)
polygons["area_km2"] = polygons_ea.geometry.area / 1e6

# Dissolve polygons by country_field (in case countries are in multiple features, as is in the case of my regional analysis)
polygons = polygons.dissolve(by=region_field).reset_index()

# Ensure both layers use the same CRS
if points.crs != polygons.crs:
    points = points.to_crs(polygons.crs)

# Spatial join: assign each point to its containing polygon
joined = gpd.sjoin(points, polygons, how="inner", predicate="within")
if len(joined.index.unique()) < len(points):
    print(
        f"⚠️ Warning: Only {len(joined.index.unique())} out of {len(points)} global points were assigned to polygons due to overlaps."
    )
    joined = joined[~joined.index.duplicated(keep="first")]


# Function for aggregation
def wt_avg(x):
    weights = joined.loc[x.index, weight_field]
    # Filter out NaN weights and corresponding values
    valid_mask = ~np.isnan(weights) & (weights > 0)
    if valid_mask.sum() == 0 or weights[valid_mask].sum() == 0:
        return np.nan
    return np.average(x[valid_mask], weights=weights[valid_mask])


# Group by polygon identifier and aggregate with weighted averages
weight_field = "BCM 2024"
agg_funcs = {}
for field, methods in agg_map.items():
    # Map each method, replacing "wt_avg" with the function
    field_aggs = []
    for method in methods:
        if method == "wt_avg":
            field_aggs.append(wt_avg)
        else:
            field_aggs.append(method)

    # Store as list if multiple, otherwise as single value
    agg_funcs[field] = field_aggs if len(field_aggs) > 1 else field_aggs[0]

summary = joined.groupby(region_field, as_index=False).agg(agg_funcs)

# Flatten multi-level column names
if isinstance(summary.columns, pd.MultiIndex):
    summary.columns = [
        f"{col[0].replace(' ', '_')}_{col[1] if isinstance(col[1], str) else 'nan'}"
        if col[1] != ""
        else col[0]
        for col in summary.columns
    ]
else:
    # Handle single-level columns - rename based on agg_map
    rename_dict = {}
    for field, methods in agg_map.items():
        method = methods[0] if isinstance(methods, list) else methods
        rename_dict[
            field
        ] = f"{field.replace(' ', '_')}_{method if isinstance(method, str) else 'nan'}"
    summary = summary.rename(columns=rename_dict)

# Merge the summed values back to the polygon layer
result = polygons[[region_field, "area_km2", "geometry"] + additional_fields].merge(
    summary, on=region_field, how="left"
)

print(result.sort_values("BCM_2024_sum", ascending=False).loc[:5, [region_field, "BCM_2024_sum"]])

# Write out result (with and w/o geometry preserved)
result.rename(columns={"AREA_KM2": "AREA_KM2_2"}, inplace=True)  # Avoid duplicate column name error when writing to GPKG
result.to_file(output_path, driver="GPKG")
result.drop(columns="geometry").to_csv(output_path._str.replace(".gpkg", ".csv"))
print(f"✅ Saved: {output_path}")
