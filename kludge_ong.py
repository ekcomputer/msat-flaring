import xarray as xr
import rioxarray as rxr


def kludge_ong():
    # Hot fix to put James ONG disagg into my netcdf
    # Load the source file
    ds_source = xr.load_dataset(
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_55_92_53_selected_v2/James/zagros_area_weighted_flux_053_055_092_INT_MethaneSAT_ONG.nc"
    )

    # Extract the MethaneSAT_ONG field as numpy array and transpose
    ong_flux_array = ds_source["MethaneSAT_ONG"].values

    # Load the target file
    ds_target = xr.load_dataset(
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/Zagros_WGS84_ONG.nc"
    )

    # Update the flux variable with numpy array
    ds_target["flux"].values = ong_flux_array

    # Save the updated file
    ds_target.to_netcdf(
        "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_scripted/Zagros_WGS84_ONG.nc"
    )

    # Close datasets
    ds_source.close()
    ds_target.close()


if __name__ == "__main__":
    kludge_ong()
