import geopandas as gpd

# Paths
points_path = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/VIIRS_Global_flaring_d.7_slope_0.029353_2024_v20240730_web_IDmatch.gpkg"
polygons_path = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_55_92_53/country_intersect_observations.shp"
output_path = (
    "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_55_92_53/country_sum_output.gpkg"
)

# Load both layers
points = gpd.read_file(points_path)
polygons = gpd.read_file(polygons_path)

# Ensure both layers use the same CRS
if points.crs != polygons.crs:
    points = points.to_crs(polygons.crs)

# Spatial join: assign each point to its containing polygon
joined = gpd.sjoin(points, polygons, how="inner", predicate="within")

# Group by polygon identifier and sum the field
summary = joined.groupby("SOVEREIGNT", as_index=False)["BCM 2024"].sum()

# Rename column for clarity
summary = summary.rename(columns={"BCM 2024": "BCM_2024_sum"})

# Merge the summed values back to the polygon layer
result = polygons.merge(summary, on="SOVEREIGNT", how="left")

print(result[["SOVEREIGNT", "BCM_2024_sum"]])

# Write out result (with geometry preserved)
result.to_file(output_path, driver="GPKG")

print(f"✅ Saved: {output_path}")
