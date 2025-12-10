import pandas as pd


def load_flares_by_country(
    pth="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/shp/edk_out/flares_by_country_3regions.csv",
):
    """TODO: update with updated 3region outline (v. similar)"""
    return (
        pd.read_csv(pth, index_col="NAME")
        .dropna(subset="Avg_temp.,_K_mean")
        .drop(columns="Unnamed: 0")
    )
