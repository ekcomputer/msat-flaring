import os
from pathlib import Path

import geopandas as gpd


def clip_shapefiles_to_kml(shapefile_paths, crop_shapefile_path, output_dir):
    """
    Loads shapefiles from a list of paths, crops them to the input crop_shapefile
    (using 'overlaps' predicate), and writes each out as a KML with the same stem name
    to the output directory.

    Args:
        shapefile_paths (list of str or Path): List of input shapefile paths.
        crop_shapefile_path (str or Path): Path to the crop shapefile.
        output_dir (str or Path): Directory to write KML files.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Load crop shapefile
    crop_gdf = gpd.read_file(crop_shapefile_path)
    crop_geom = crop_gdf.unary_union

    for shp_path in shapefile_paths:
        shp_path = Path(shp_path)
        gdf = gpd.read_file(shp_path)

        # Ensure CRS matches
        if gdf.crs != crop_gdf.crs:
            gdf = gdf.to_crs(crop_gdf.crs)

        # Find features that overlap with crop geometry
        overlaps_mask = gdf.geometry.within(crop_geom)
    
        clipped_gdf = gdf[overlaps_mask].copy()

        # Optionally, clip geometries to crop_geom
        # clipped_gdf['geometry'] = clipped_gdf.geometry.intersection(crop_geom)

        # Write to KML
        # kml_path = output_dir / (shp_path.stem + ".kml")
        # clipped_gdf.to_file(kml_path, driver='KML')
        kml_path = output_dir / (shp_path.stem + ".shp")
        clipped_gdf.to_file(kml_path)


if __name__ == "__main__":
    # Example usage
    shapefile_list = [
        "/Volumes/metis/Salata-industry-emissions/Carbon-mapper/shp/CMapper_combined_20241218.shp",
        "/Volumes/metis/Salata-industry-emissions/IMEO/shp/unep_methanedata_detected_plumes_20250606.shp",
        "/Volumes/metis/Salata-industry-emissions/SRON/shp/SRON_combined_20250606.shp",
    ]
    crop_shapefile = "/Volumes/metis/MAIR25/Flight-planning/shp/study_area_2025.shp"
    output_directory = "/Volumes/metis/MAIR25/Flight-planning/kmz/edk"

    clip_shapefiles_to_kml(shapefile_list, crop_shapefile, output_directory)
