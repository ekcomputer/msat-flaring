import geopandas as gpd
import numpy as np
import pandas as pd
import rioxarray as rxr
import xarray as xr
from pyproj import Geod
from rasterio.enums import Resampling
from rasterio.features import shapes
from rasterstats import zonal_stats
from shapely.geometry import shape
from shapely.ops import unary_union

""" scripted version of my GIS workflow, which provides ability to run over multiple buffer lengths."""

equidistant_proj = "+proj=aeqd +lon_0=51.328125 +lat_0=26.7481019 +datum=WGS84 +units=m +no_defs"
equal_area_proj = "+proj=laea +lon_0=51.328125 +lat_0=26.7481019 +datum=WGS84 +units=m +no_defs"

import geopandas as gpd
from shapely.ops import unary_union

agg_map = {"Detection freq. 2024": "mean", "BCM 2024": "sum", "Avg temp., K": "mean"}


def buffer_in_projection(
    gdf: gpd.GeoDataFrame,
    equidistant_proj: str,
    distance: float,
    mask: gpd.GeoDataFrame | gpd.GeoSeries | None = None,
    dissolve: bool = False,
    dissolve_by: str | None = None,
    **buffer_kwargs,
) -> gpd.GeoDataFrame:
    """
    Buffer geometries in an equidistant projection, optionally subtract a mask,
    then reproject back to the original CRS.

    Parameters
    ----------
    gdf : GeoDataFrame
        Input geometries.
    equidistant_proj : str
        Projection string (e.g. EPSG:xxxx, PROJ string) to use for buffering.
    distance : float
        Buffer distance in units of the equidistant projection.
    mask : GeoDataFrame or GeoSeries, optional
        Geometries to subtract from the buffered geometries.
    dissolve : bool, default False
        If True, dissolve all resulting geometries into a single feature.
    **buffer_kwargs :
        Additional keyword arguments passed to GeoSeries.buffer.

    Returns
    -------
    GeoDataFrame
        Buffered (and optionally masked/dissolved) geometries in the original CRS.
    """
    if gdf.crs is None:
        raise ValueError("Input GeoDataFrame must have a CRS defined.")

    orig_crs = gdf.crs

    # Work on a copy and remember original index so we can restore it
    gdf_work = gdf.copy()
    gdf_work["_orig_idx"] = gdf_work.index

    # Reproject to the equidistant projection for buffering
    if gdf_work.crs != equidistant_proj:
        gdf_work = gdf_work.to_crs(equidistant_proj)

    # Buffer in projected CRS
    gdf_work["geometry"] = gdf_work.geometry.buffer(distance, **buffer_kwargs)

    # Optional masking (subtract mask from buffers)
    if mask is not None:
        if isinstance(mask, (gpd.GeoDataFrame, gpd.GeoSeries)):
            if getattr(mask, "crs", None) is not None:
                mask_proj = mask.to_crs(equidistant_proj)
            else:
                # Assume same CRS as the buffered geometries
                mask_proj = gpd.GeoSeries(mask, crs=gdf_work.crs)
        else:
            raise TypeError("mask must be a GeoDataFrame, GeoSeries, or None.")

        # Union mask geometries and subtract in one go to avoid increasing feature count
        mask_union = unary_union(mask_proj.geometry)
        gdf_work["geometry"] = gdf_work.geometry.difference(mask_union)

    # Dissolve all overlapping features if requested
    if dissolve:
        # Dissolve in projected CRS, then reproject back
        # single feature per country; attributes aggregated by country. Not easy to keep individual objects
        gdf_diss = gdf_work.dissolve(aggfunc=agg_map, by=dissolve_by)
        gdf_diss = gdf_diss.to_crs(orig_crs)
        # Drop helper index column if it survived aggregation
        if "_orig_idx" in gdf_diss.columns:
            gdf_diss = gdf_diss.drop(columns="_orig_idx")
        return gdf_diss

    # Restore original index, drop helper column, and go back to original CRS
    gdf_work = gdf_work.set_index("_orig_idx")
    gdf_work.index.name = gdf.index.name
    gdf_work = gdf_work.to_crs(orig_crs)
    # gdf_work = gdf_work.drop(columns="_orig_idx")

    return gdf_work


def pixel_area_geographic(da):
    """
    Compute pixel area (m²) for a WGS84 geographic raster (2D y,x).

    Returns a DataArray with the same (y, x) shape giving per-pixel area.
    """

    if not hasattr(da, "rio"):
        raise TypeError("da must be a rioxarray-enabled DataArray.")
    if da.rio.crs is None:
        # Assume WGS84 if no CRS is defined
        da = da.rio.write_crs("EPSG:4326")
    if not da.rio.crs.is_geographic:
        raise ValueError("da must have a geographic CRS (e.g. EPSG:4326).")
    if not {"y", "x"}.issubset(set(da.dims)):
        raise ValueError("da must have 'y' and 'x' dimensions.")

    geod = Geod(ellps="WGS84")

    lats = da["y"].values
    lons = da["x"].values
    ny, nx = len(lats), len(lons)

    if ny < 2 or nx < 2:
        raise ValueError("Need at least 2x2 pixels to compute areas.")

    # Build pixel edge arrays assuming approximately regular spacing
    lat_edges = np.empty(ny + 1, dtype=float)
    lon_edges = np.empty(nx + 1, dtype=float)

    lat_edges[1:-1] = 0.5 * (lats[:-1] + lats[1:])
    lon_edges[1:-1] = 0.5 * (lons[:-1] + lons[1:])

    lat_edges[0] = lats[0] - 0.5 * (lats[1] - lats[0])
    lat_edges[-1] = lats[-1] + 0.5 * (lats[-1] - lats[-2])

    lon_edges[0] = lons[0] - 0.5 * (lons[1] - lons[0])
    lon_edges[-1] = lons[-1] + 0.5 * (lons[-1] - lons[-2])

    # Compute area per pixel by looping over cells
    areas = np.zeros((ny, nx), dtype="float64")

    for j in range(ny):
        lat_s = lat_edges[j]
        lat_n = lat_edges[j + 1]
        for i in range(nx):
            lon_w = lon_edges[i]
            lon_e = lon_edges[i + 1]

            poly_lons = [lon_w, lon_e, lon_e, lon_w, lon_w]
            poly_lats = [lat_s, lat_s, lat_n, lat_n, lat_s]

            area, _ = geod.polygon_area_perimeter(poly_lons, poly_lats)
            areas[j, i] = abs(area)  # m², always positive

    area_da = xr.DataArray(
        areas,
        coords={"y": da["y"], "x": da["x"]},
        dims=("y", "x"),
        name="pixel_area_m2",
        attrs={"units": "m2"},
    )
    area_da.rio.write_crs(da.rio.crs, inplace=True)

    return area_da


def reproject_fluxes(projected_raster, output_cell_size):
    """
    Convert a flux raster defined on a projected CRS to WGS84, keeping
    both total flux per pixel and flux per km².

    Steps:
      1) In projected CRS: divide by pixel area -> flux_per_km2
      2) Reproject flux_per_km2 to WGS84 at requested resolution
      3) In WGS84: multiply by geographic pixel area -> flux (sum per pixel)
      4) Return DataArray with band 1: flux, band 2: flux_per_km2

    Parameters
    ----------
    projected_raster : xarray.DataArray
        Single-band raster in a projected (non-geographic) CRS with rioxarray
        spatial metadata.
    output_cell_size : float or (float, float)
        Target cell size in degrees for WGS84 (e.g., 0.05 or (0.05, 0.05)).

    Returns
    -------
    xarray.DataArray
        DataArray with dims (band, y, x), CRS=WGS84.
        band=1: flux (sum per pixel in WGS84)
        band=2: flux_per_km2 (rate per km² in WGS84)
    """
    da = projected_raster.squeeze("band", drop=True)

    if not hasattr(da, "rio"):
        raise TypeError("projected_raster must be a rioxarray-enabled DataArray.")
    if da.rio.crs is None:
        raise ValueError("projected_raster must have a CRS defined.")
    if da.rio.crs.is_geographic:
        raise ValueError("projected_raster must be in a projected (non-geographic) CRS.")

    # Compute pixel area in the projected CRS (assumed in meters)
    res_x, res_y = da.rio.resolution()  # can be negative; area uses absolute value
    pixel_area_m2 = abs(res_x * res_y)
    pixel_area_km2 = pixel_area_m2 / 1e6

    # Convert sum per pixel -> rate per km² in projected CRS
    flux_sum_proj = da
    flux_per_km2_proj = flux_sum_proj / pixel_area_km2

    # Coerce output_cell_size to tuple for rioxarray
    if isinstance(output_cell_size, (int, float)):
        resolution = (float(output_cell_size), float(output_cell_size))
    else:
        resolution = output_cell_size

    # Reproject flux_per_km2 to WGS84 (density -> bilinear is appropriate)
    flux_per_km2_wgs84 = flux_per_km2_proj.rio.reproject(
        "EPSG:4326",
        resolution=resolution,
        resampling=Resampling.bilinear,
    )
    flux_per_km2_wgs84 = flux_per_km2_wgs84.where(flux_per_km2_wgs84 < 1e38)

    # Compute geographic pixel area (m²) on the WGS84 grid, then convert to km²
    # Assumes you have defined pixel_area_geographic(da) -> DataArray of m²
    area_m2_wgs84 = pixel_area_geographic(flux_per_km2_wgs84)
    area_km2_wgs84 = area_m2_wgs84 / 1e6

    # Convert rate per km² back to sum per pixel in WGS84
    flux_wgs84 = flux_per_km2_wgs84 * area_km2_wgs84

    # Name the outputs
    flux_wgs84.name = "flux"
    flux_per_km2_wgs84.name = "flux_km2"

    # Stack into a 2-band DataArray
    out = xr.Dataset(
        {
            "flux": flux_wgs84.astype(np.float64),
            "flux_km2": flux_per_km2_wgs84.astype(np.float64),
            "area_km2": area_km2_wgs84.astype(np.float64),
        }
    )
    # put dims in order y,x and rename to lat/lon
    # out = out.to_array(dim="band").transpose("band", "y", "x")
    out = out.rename({"y": "lat", "x": "lon"})

    # Ensure CRS is set to WGS84
    out = out.rio.write_crs("EPSG:4326", inplace=False)

    return out


def load_netcdf_with_crs(filepath: str, crs: str = "EPSG:4326") -> xr.Dataset:
    """
    Load a NetCDF file using rioxarray and assign a CRS.

    Parameters
    ----------
    filepath : str
        Path to the NetCDF file.
    crs : str, default "EPSG:4326"
        Coordinate reference system to assign (e.g., "EPSG:4326", PROJ string).

    Returns
    -------
    xarray.Dataset
        Loaded dataset with CRS metadata.
    """
    ds = xr.load_dataset(filepath)
    # ds = ds.squeeze("band", drop=True)
    ds = ds.rio.write_crs(crs, inplace=False)
    return ds


def valid_data_outline(da) -> gpd.GeoDataFrame:
    """
    Determine the valid data region of a rioxarray DataArray.

    Returns a GeoDataFrame with a single Polygon/MultiPolygon geometry
    representing the outline of all pixels that contain valid data
    (non-NaN, non-masked).

    Parameters
    ----------
    da : xarray.DataArray
        Input raster, 2D or with a 'band' dimension, with rioxarray
        spatial metadata (transform, CRS).

    Returns
    -------
    geopandas.GeoDataFrame
        Single-row GeoDataFrame with the unioned valid-data region.
        If no valid data, returns an empty GeoDataFrame with the same CRS.
    """
    if not hasattr(da, "rio"):
        raise TypeError("Input must be a rioxarray-enabled DataArray.")
    if da.rio.crs is None:
        raise ValueError("DataArray must have a CRS defined.")

    # Build a boolean mask of valid data
    data = da.data
    if "band" in da.dims:
        # valid if any band at that pixel is non-NaN and abs < 1e38
        band_axis = da.get_axis_num("band")
        valid_mask = np.any((~np.isnan(data)) & (np.abs(data) < 1e38), axis=band_axis)
    else:
        valid_mask = (~np.isnan(data)) & (np.abs(data) < 1e38)

    # Convert to uint8 for rasterio.features.shapes
    valid_uint8 = valid_mask.astype("uint8")

    transform = da.rio.transform()

    geoms = []
    for geom, val in shapes(valid_uint8, mask=valid_mask, transform=transform):
        if val != 1:
            continue
        geoms.append(shape(geom))

    if not geoms:
        return gpd.GeoDataFrame(geometry=[], crs=da.rio.crs)

    outline = unary_union(geoms)

    return gpd.GeoDataFrame({"geometry": [outline]}, crs=da.rio.crs)


def reproject_multiply(
    ds1: xr.Dataset,
    ds2: xr.Dataset,
    nc1_bands: list[str],
    fraction_var: str,
    copy_vars: None,
    resampling: Resampling = Resampling.bilinear,
) -> xr.Dataset:
    """
    Load nc1 and nc2, reproject nc2[fraction_var] to the grid/extent of nc1,
    multiply each band in `nc1_bands` by the fraction, and return the result.

    Parameters
    ----------
    nc1_path : str
        Path to NetCDF file containing the flux bands to be scaled.
    nc2_path : str
        Path to NetCDF file containing the fraction variable.
    nc1_bands : list of str
        List of variable names in nc1 to multiply by the fraction.
    fraction_var : str
        Variable name in nc2 representing the multiplicative fraction.
    copy_vars : list of str, optional
        Variable names from nc2 to copy to the output dataset.
    resampling : rasterio.enums.Resampling, optional
        Resampling method to use when reprojecting the fraction to nc1's grid.

    Returns
    -------
    xr.Dataset
        Dataset containing the multiplied bands (same variable names as in
        `nc1_bands`), on nc1's grid and CRS.
    """

    if not nc1_bands:
        raise ValueError("nc1_bands must be a non-empty list of variable names.")
    ds2 = ds2.squeeze(drop=True)

    # Use the first band in nc1 as the template grid
    template = ds1[nc1_bands[0]]

    if not hasattr(template, "rio") or template.rio.crs is None:
        raise ValueError("Template variable in nc1 must have a valid CRS via rioxarray.")

    # Fraction DataArray from nc2
    frac_da = ds2[fraction_var]

    if not hasattr(frac_da, "rio"):
        # ensure CRS exists; user may need to write it before calling
        raise ValueError("fraction_var in nc2 must be rioxarray-enabled with a valid CRS.")

    if frac_da.rio.crs is None:
        # try to inherit global CRS if present
        if hasattr(ds2, "rio") and ds2.rio.crs is not None:
            frac_da = frac_da.rio.write_crs(ds2.rio.crs, inplace=False)
        else:
            raise ValueError("fraction_var has no CRS; write a CRS before reprojecting.")

    # Reproject fraction to match nc1 grid (extent, resolution, CRS)
    frac_match = frac_da.rio.reproject_match(template, resampling=resampling)
    frac_match = frac_match.rename({"y": "lat", "x": "lon"})

    # Multiply each requested band by the fraction
    out_vars = {}
    for band_name in nc1_bands:
        if band_name not in ds1:
            raise KeyError(f"Band '{band_name}' not found in nc1 dataset.")

        da1 = ds1[band_name]

        da1_squeezed = da1.squeeze(drop=True)
        out_vars[band_name] = da1_squeezed * frac_match
        # out_vars[band_name].attrs.update(da1.attrs)

    # Save fraction var
    out_vars[fraction_var] = frac_match

    # Copy additional variables from nc2
    if copy_vars:
        for var_name in copy_vars:
            if var_name not in ds2:
                raise KeyError(f"Variable '{var_name}' not found in nc2 dataset.")
            var_da = ds2[var_name].squeeze(drop=True)
            if hasattr(var_da, "rio") and var_da.rio.crs is not None:
                var_da = var_da.rio.reproject_match(template, resampling=resampling)
            var_da = var_da.rename({"y": "lat", "x": "lon"})
            out_vars[var_name] = var_da

    # Build output dataset on nc1 grid
    out_ds = xr.Dataset(out_vars, coords=template.coords)
    if hasattr(template, "rio") and template.rio.crs is not None:
        out_ds = out_ds.rio.write_crs(template.rio.crs, inplace=False)

    # Copy useful global attrs from nc1
    # out_ds.attrs.update(ds1.attrs)

    return out_ds


def load_countries(
    pth="/Volumes/thebe/Other/GIS_data/Natural_Earth/packages/Natural_Earth_quick_start/10m_cultural/ne_10m_admin_0_countries.shp",
    mask_pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_55_92_53_selected_v2/James/edk_out/_geoprocessing/kuwait_landfill_mask.gpkg.shp",
    use_mask=None,
    bbox=None,
    to_crs=None,
):
    """
    Load countries GeoDataFrame and optionally subtract a masked region.

    Parameters
    ----------
    pth : str
    Path to countries shapefile.
    mask_pth : str
    Path to mask GeoPackage/shapefile.
    use_mask : str, optional. Options for kuwait landfill are: minimal, aggressive, plume, full-plume
    If provided, filters mask by `domain == use_mask` and subtracts from countries.

    Returns
    -------
    GeoDataFrame
    Countries geometry, optionally masked.
    """
    gdf = gpd.read_file(pth, columns=["NAME"], engine="pyogrio", bbox=bbox)

    if to_crs is not None and gdf.crs != to_crs:
        gdf = gdf.to_crs(to_crs)

    if use_mask is not None:
        mask_gdf = gpd.read_file(mask_pth)
        mask_filtered = mask_gdf[mask_gdf["domain"] == use_mask]

        if not mask_filtered.empty:
            mask_geom = unary_union(mask_filtered.geometry)
            gdf["geometry"] = gdf.geometry.difference(mask_geom)

    return gdf


def load_viirs(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/VIIRS_Global_flaring_d.7_slope_0.029353_2024_v20240730_web_IDmatch.gpkg",
    bbox=[40, 17, 66, 34],
):
    gdf = gpd.read_file(pth, bbox=bbox)
    return gdf  # 17.81311080, 40.13400343 to 34.04314040, 65.95085873


def load_tesselated_oilfields(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_55_92_53_selected_v2/James/edk_out/derived/oilfield-tesselation/OGIM-fields-tesselation.gpkg",
):
    gdf = gpd.read_file(pth, columns=["OGIM_ID", "NAME", "COUNTRY", "AREA_KM2_2"])
    return gdf
