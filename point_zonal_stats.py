import geopandas as gpd

"""Use like zonal stats, but for points instead of raster data"""

equal_area_proj = "+proj=laea +lon_0=51.328125 +lat_0=26.7481019 +datum=WGS84 +units=m +no_defs"

# Paths
points_path = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/VIIRS_Global_flaring_d.7_slope_0.029353_2024_v20240730_web_IDmatch.gpkg"
# polygons_path = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_55_92_53/country_intersect_observations.shp"
# output_path = (
#     "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_55_92_53/country_sum_output.gpkg"
# )
# country_field = "SOVEREIGNT"

# polygons_path = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/comb_UAE_Oman_8_48_46_47/mean/derived/country_intersect_observations.gpkg"
# output_path = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/comb_UAE_Oman_8_48_46_47/mean/derived/flares_by_country.gpkg"
# country_field = "NAME"

## Global analysis by country
# polygons_path = "/Volumes/thebe/Other/GIS_data/Natural_Earth/packages/Natural_Earth_quick_start/10m_cultural/ne_10m_admin_0_countries.shp"
# output_path = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/edk_out/flares_by_country.gpkg"
country_field = "NAME"

## Regional analysis, three domains
polygons_path = (
    # "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/common/country_intersect_observations.gpkg"
    "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/3regions_outline_intersect_countries.gpkg"
)
output_path = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/edk_out/flares_by_country_3regions.gpkg"

# Configuration
agg_map = {"Detection freq. 2024": "mean", "BCM 2024": "sum", "Avg temp., K": "mean"}

# Load both layers
points = gpd.read_file(points_path)
polygons = gpd.read_file(polygons_path, columns=country_field)

# Add area attribute to polygons using equal area projection
polygons_ea = polygons.to_crs(equal_area_proj)
polygons["area_km2"] = polygons_ea.geometry.area / 1e6

# Dissolve polygons by country_field (in case countries are in multiple features, as is in the case of my regional analysis)
polygons = polygons.dissolve(by=country_field).reset_index()

# Ensure both layers use the same CRS
if points.crs != polygons.crs:
    points = points.to_crs(polygons.crs)

# Spatial join: assign each point to its containing polygon
joined = gpd.sjoin(points, polygons, how="inner", predicate="within")
# Group by polygon identifier and aggregate
summary = joined.groupby(country_field, as_index=False).agg(agg_map)

# Rename column for claritya
output_col_names = {}
rename_dict = {}
for field, method in agg_map.items():
    col_name = f"{field.replace(' ', '_')}_{method}"
    output_col_names[field] = col_name
    rename_dict[field] = col_name

summary = summary.rename(columns=rename_dict)

# Merge the summed values back to the polygon layer
result = polygons.merge(summary, on=country_field, how="left")

print(result.sort_values(col_name).loc[:5, [country_field, col_name]])

# Write out result (with and w/o geometry preserved)
result.to_file(output_path, driver="GPKG")
result[[country_field, "area_km2"] + list(rename_dict.values())].to_csv(
    output_path.replace(".gpkg", ".csv")
)
print(f"✅ Saved: {output_path}")
