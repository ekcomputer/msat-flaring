import geopandas as gpd
import numpy as np

"""
Use for aggregating flares pre-marked as part of certain groups

TODO:
* 3 points with Null IDMYC don't make it into output
* Fix, then change join to inner
"""
# Paths
points_path = "file:///Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_55_92_53_selected_v2/James/edk_out/_geoprocessing/VIIRS24_reproj_b8km.gpkg"
polygons_path = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_55_92_53_selected_v2/James/edk_out/_geoprocessing/VIIRS24_reproj_b8km_dis_sel.gpkg"
output_path = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_55_92_53_selected_v2/James/edk_out/derived/zstats_flares/flare_group_agg_8km.gpkg"
id_field = "index_right"

# Load both layers
points = gpd.read_file(points_path)
polygons = gpd.read_file(polygons_path)
points["agg count"] = 1
points.fillna(-9999, inplace=True)

# remove fields
polygons = gpd.GeoDataFrame(geometry=polygons.geometry, crs=polygons.crs)

# Ensure both layers use the same CRS
if points.crs != polygons.crs:
    points = points.to_crs(polygons.crs)

# Spatial join: assign each point to its containing polygon
joined = gpd.sjoin(
    points.drop(columns=["ID 2024", "IDMYC", "ID2023"]), polygons, how="inner", predicate="within"
)

# Group by polygon identifier and sum the field
numeric_cols = joined.select_dtypes(include=[np.number]).columns.tolist()
if id_field in numeric_cols:
    numeric_cols.remove(id_field)

# other columns (exclude id and geometry)
other_cols = [c for c in joined.columns if c not in numeric_cols + [id_field]]
agg_map = {c: "mean" for c in numeric_cols}
agg_map["BCM 2024"] = "sum"
agg_map["agg count"] = "sum"
summary = joined.groupby(id_field, as_index=True).agg(agg_map)

# Merge the summed values back to the polygon layer
result = polygons.merge(summary, left_index=True, right_on=id_field, how="inner")  # right

# Write out result (with geometry preserved)
result.to_file(output_path, driver="GPKG")

print(f"✅ Saved: {output_path}")
