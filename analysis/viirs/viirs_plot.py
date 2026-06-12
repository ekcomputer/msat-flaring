import datetime
import os
import sys

import geopandas as gpd
import matplotlib.dates as mdates
import matplotlib.lines as mlines
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from load import (
    load_comb_msat_imeo_origins,
    load_edited_plume_origins,
    load_viirs_jn_msat_flares,
)
from units import mmscmd2kg_hr

FILL = 999999  # sentinel passed to na_values at read time
CH4_FRAC = 0.7
# ── Cloud-status colours (blue=clear, red=cloudy, grey=no data, green=sunlit) ──
CLOUD_COLORS = {
    "clear": "#1f77b4",
    "cloudy": "#e61158",
    "no cloud data": "#888888",
    "sunlit": "#2ca02c",
}
CLOUD_ORDER = [
    "clear",
    "cloudy",
    "no cloud data",
    "sunlit",
]  # first goes on top
MEAN_RAD_THRESHOLD = 2.9e13  # from MSAT
# ── Detection-type markers (marker, scatter s, linewidths) ──────────────────
#   "detection"    → filled dot
#   "no detection" → thin vertical bar (rug only)
# marker, size, line width
DET_STYLE = {
    "detection": ("o", 14, 0.0),
    "no detection": ("o", 28, 0.6),
}
DET_RUG_STYLE = {
    "detection": ("o", 14, 0.0),
    "no detection": (3, 90, 0.6),
}
# Dedicated style for MSAT flare-detection rug marks.
MSAT_DET_RUG_STYLE = {
    "detection": (11, 75, 0.6),
}
DET_ZORDER = {"detection": 3, "no detection": 1}
UNIQUE_SATS = ["IMEO", "MSAT"]  # for color-coding plume points
SAT_COLORS = ["#7f25c8dd", "#fe9400"]
SAT_COLOR_MAP = dict(zip(UNIQUE_SATS, SAT_COLORS))

# ── Classification helpers ──────────────────────────────────────────────────


def _classify(df):
    """Add cloud_status and detection_type columns (values already NaN-masked)."""
    df = df.copy()

    # Cloud status: priority sunlit > no cloud data > cloudy > clear
    cs = pd.Series("clear", index=df.index, dtype=object)
    cs[df["Cloud_Mask"] > 0] = "cloudy"
    cs[df["Cloud_Mask"].isna()] = "no cloud data"
    cs[df["Sunlit"] == 1] = "sunlit"
    df["cloud_status"] = cs

    # Detection type: collapse any valid radiance into "detection".
    no_det = df["Rad_M10"].isna()
    df["detection_type"] = np.where(no_det, "no detection", "detection")
    return df


def _build_title(
    df,
    use_latlon=True,
    iso=None,
    flare_type=None,
    category=None,
    tavg=None,
    IDMYC=None,
):
    lat = df["Lat_GMTCO"].median()
    lon = df["Lon_GMTCO"].median()
    site_id = int(df["flare_id"].iloc[0])
    sats = " & ".join(sorted(df["Satellite"].dropna().unique()))

    parts = []
    if iso:
        parts.append(f"ISO: {iso}")
    if use_latlon:
        parts += [f"Lat: {lat:.4f}", f"Lon: {lon:.4f}"]
    if flare_type:
        parts.append(f"Type: {flare_type}")
    if category:
        parts.append(f"Category: {category}")
    if tavg:
        parts.append(f"Avg. Temp. = {tavg:.1f} K")
    if IDMYC:
        parts.append(f"VNF ID: {IDMYC}")
    # parts += [f"Satellites: {sats}", f"ID: {site_id}"]
    return "  ".join(parts)


# ── Core scatter helper ─────────────────────────────────────────────────────


def _scatter(
    ax,
    dates,
    values,
    cloud_status,
    detection_type,
    det_types,
    type="main",  # versus rug
    alpha=1.0,
):
    """Plot dates vs values split by cloud status x detection type."""
    for det in det_types:
        if type == "main":
            marker, ms, lw = DET_STYLE[det]
        elif type == "rug":
            marker, ms, lw = DET_RUG_STYLE[det]
        elif type == "msat_rug":
            marker, ms, lw = MSAT_DET_RUG_STYLE[det]
        for cs in reversed(CLOUD_ORDER):
            mask = (cloud_status == cs) & (detection_type == det)
            if not mask.any():
                continue
            ax.scatter(
                dates[mask],
                values[mask],
                c=CLOUD_COLORS[cs],
                marker=marker,
                s=ms,
                linewidths=lw,
                alpha=alpha,
                zorder=DET_ZORDER[det],
                rasterized=True,
            )


def _define_rug_params(df):
    "df should have just one entry"
    values_valid = df.dropna()
    if values_valid.empty or np.all(np.isnan(df)).astype(bool):
        return -0.3, -0.7, None

    span = values_valid.quantile(0.97) - values_valid.min()
    rug_y = values_valid.min() - span * 0.1
    y_bottom = values_valid.min() - span * 0.2
    y_top = np.nanpercentile(values_valid, 97) * 1.2
    return rug_y, y_bottom, y_top


# ── Main plotting function ──────────────────────────────────────────────────


def plot_vnf_timeseries(
    csv_path,
    start_date=None,
    end_date=None,
    ch4_frac=1.0,
    iso=None,
    flare_type=None,
    category=None,
    figsize=(14, 7),
    plume_date=None,
    plume_flux=None,
    plume_low=None,
    plume_high=None,
    satellite=None,
    plume_axis=False,
    use_msat_detection: bool = True,
    sns_context="notebook",
):
    """
    Load a VNF multi-year site CSV and plot three time-series panels:
    Radiance M10 / Temperature (with pass rug) / Flared Gas Flow Rate (kg/hr).

    Parameters
    ----------
    csv_path : str
        Path to the site CSV file.
    start_date : str or None
        ISO date string, e.g. "2020-01-01". Inclusive.
    end_date : str or None
        ISO date string, e.g. "2023-12-31". Inclusive.
    ch4_frac : float
        Methane fraction for mmscmd → kg/hr conversion (default 1.0).
    iso : str or None
        Country ISO code for the title, e.g. "IRN".
    flare_type : str or None
        Flare type for the title, e.g. "Upstream Flare".
    category : str or None
        Category for the title, e.g. "oil".
    figsize : tuple
        Figure size passed to plt.subplots.
    plume_date : array-like of datetime.datetime or None
        Observation dates for plume detections to overlay on the flow panel.
    plume_flux : array-like or None
        Plume flux values (same units as flow rate panel, tonnes/hr) to overlay.
    plume_low : array-like or None
        Lower bound of plume flux (same units). If provided together with
        plume_high, error bars are drawn on the flow panel.
    plume_high : array-like or None
        Upper bound of plume flux (same units).
    satellite : array-like or None
        Satellite names corresponding to plume detections, for color-coding. If provided,
        must be same length as plume_date and plume_flux.
    plume_axis : bool
        If True, add a secondary y-axis for plume flux on the flow panel to accommodate quantified
        plumes at different magnitudes than VNF flares.
    msat_detection_dates : array-like of datetime.datetime or None
        If provided, these dates will be used to plot MSAT clear/cloudy detections
    sns_context : str
        Seaborn scale for plot aesthetics, e.g. "notebook" (default), "talk", "paper", etc.

    Returns
    -------
    fig, axes : Figure and array of 3 Axes [rad, temp, flow].
    """
    df = pd.read_csv(csv_path, parse_dates=["Date_Mscan"], na_values=FILL)
    if use_msat_detection is True:
        mflares_df = load_viirs_jn_msat_flares()
        mflares_mask = mflares_df["IDMYC"] == IDMYC
        mflares_df = mflares_df[mflares_mask].query(
            "mean_rad > @MEAN_RAD_THRESHOLD"
        )
    if start_date is not None:
        df = df[df["Date_Mscan"] >= pd.Timestamp(start_date)]
    if end_date is not None:
        df = df[df["Date_Mscan"] <= pd.Timestamp(end_date)]

    if df.empty:
        raise ValueError("No data in the requested date range.")
    alpha = max(
        0.4,
        1
        - len(
            df.query("(Date_Mscan > @start_date) & (Date_Mscan <= @end_date)")
        )
        / 2000,
    )
    df = _classify(df)
    dates = df["Date_Mscan"]
    cs = df["cloud_status"]
    dt = df["detection_type"]
    flow_thr = mmscmd2kg_hr(df["Flow_Rate"], ch4_frac=ch4_frac) / 1000
    sns.set_context(sns_context)
    fig, axes = plt.subplots(
        2,
        1,
        figsize=figsize,
        sharex=True,
        gridspec_kw={"hspace": 0.06},
    )
    ax_rad, ax_flow = axes

    # ── Panel 1: Radiance M10 and rug ────────────────────────────────────────────
    _scatter(
        ax_rad,
        dates,
        df["Rad_M10"],
        cs,
        dt,
        ["detection"],
        alpha=alpha,
    )
    ax_rad.set_ylabel("Radiance M10\n(W/m²/sr/µm)")
    rug_y, y_bottom, y_top = _define_rug_params(df["Rad_M10"])

    # Rug: all observations placed below the radiance scatter data

    _scatter(
        ax_rad,
        dates,
        pd.Series(rug_y, index=df.index),
        cs,
        dt,
        ["no detection"],
        type="rug",
    )

    # Rug for MSAT flare detection: axis 0, slightly above the regular rug.
    if use_msat_detection is True and not mflares_df.empty:
        if y_top is None:
            msat_rug_y = rug_y + 0.05
        else:
            msat_rug_y = rug_y + 0.02 * (y_top - y_bottom)
        msat_detection_dates = mflares_df["msat_flare_date"]
        cs_msat = mflares_df["cloud_status"]
        dt_msat = mflares_df["detection_type"]
        _scatter(
            ax_rad,
            msat_detection_dates,
            pd.Series(msat_rug_y, index=mflares_df.index),
            cs_msat,
            dt_msat,
            ["detection"],
            type="msat_rug",
        )

    ax_rad.set_ylim(bottom=y_bottom, top=y_top)

    # ── Panel 2: Flow Rate ───────────────────────────────────────────────
    _scatter(
        ax_flow,
        dates,
        flow_thr,
        cs,
        dt,
        ["detection"],
        alpha=alpha,
    )

    ## Add plumes with error bars, if provided
    top_lim = 0  # tmp
    if plume_date is not None and plume_flux is not None:
        if plume_axis is True:
            ax_flow = ax_flow.twinx()
        top_lim = np.nanmax(plume_flux)
        p_dates = np.asarray(plume_date, dtype="datetime64[ns]")
        p_flux = np.asarray(plume_flux, dtype=float)
        if plume_low is not None and plume_high is not None:
            top_lim = np.nanmax(plume_high)
            p_lo = np.asarray(plume_low, dtype=float)
            p_hi = np.asarray(plume_high, dtype=float)
            yerr = np.array([p_flux - p_lo, p_hi - p_flux])
            # Color points by satellite
            satellites = np.asarray(satellite, dtype=object)
            if satellites is not None and len(satellites) == len(p_dates):
                for sat in UNIQUE_SATS:
                    idx = satellites == sat
                    ax_flow.errorbar(
                        p_dates[idx],
                        p_flux[idx],
                        yerr=yerr[:, idx],
                        fmt="D",
                        color=SAT_COLOR_MAP[sat],
                        markersize=7,
                        linewidth=1.5,
                        capsize=3,
                        zorder=10,
                        # label=f"Plume: {sat}",
                    )
            else:
                ax_flow.errorbar(
                    p_dates,
                    p_flux,
                    yerr=yerr,
                    fmt="D",
                    color=SAT_COLORS[0],
                    markersize=7,
                    linewidth=1.5,
                    capsize=3,
                    zorder=10,
                    label="MSAT plume",
                )
        else:
            ax_flow.scatter(
                p_dates,
                p_flux,
                marker="D",
                color=SAT_COLORS[0],
                s=20,
                zorder=10,
                label="MSAT plume",
            )
    ax_flow.set_ylabel("Methane flux\n(tonnes/hr)")
    if np.all(np.isnan(flow_thr)):
        ax_flow.set_ylim(bottom=y_bottom)
    else:
        ax_flow.set_ylim(
            bottom=0,
            top=np.max([np.nanpercentile(flow_thr, 98), top_lim]) * 1.2,
        )
    ax_flow.set_xlabel("Date")

    # ── Shared axes styling ──────────────────────────────────────────────
    for ax in axes:
        ax.tick_params(axis="x", which="both", labelbottom=False)
        ax.grid(True, alpha=0.25, linewidth=0.5)
    axes[-1].tick_params(axis="x", labelbottom=True)
    if (
        start_date is None
        or (pd.to_datetime(end_date) - pd.to_datetime(start_date)).days
        > 365 * 2
    ):
        axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
        axes[-1].xaxis.set_major_locator(mdates.YearLocator())
        axes[-1].xaxis.set_minor_locator(mdates.MonthLocator())
    else:
        axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%m-%y"))
        axes[-1].xaxis.set_major_locator(mdates.MonthLocator())
        axes[-1].xaxis.set_minor_locator(mdates.DayLocator(interval=5))

    # ── Legend – two rows at top ─────────────────────────────────────────
    # Row 1: cloud-status colour swatches
    cs_handles = [
        mpatches.Patch(color=CLOUD_COLORS[c], label=c) for c in CLOUD_ORDER[:-2]
    ]
    # Row 2: detection-type markers (black)
    det_handles = [
        mlines.Line2D(
            [],
            [],
            color="black",
            marker=m,
            markersize=10,
            linewidth=0,
            markeredgewidth=0.8,
            label=lbl,
        )
        for lbl, (m, _, _) in DET_RUG_STYLE.items()
    ]
    det_handles.append(
        mlines.Line2D(
            [],
            [],
            color=CLOUD_COLORS["clear"],
            marker=MSAT_DET_RUG_STYLE["detection"][0],
            markersize=10,
            linewidth=0,
            markeredgewidth=MSAT_DET_RUG_STYLE["detection"][2],
            label="MSAT detection",
        )
    )

    plume_handles = []
    if plume_date is not None and plume_flux is not None:
        plume_handles.append(
            mlines.Line2D(
                [],
                [],
                color=SAT_COLORS[1],
                marker="D",
                markersize=5,
                linewidth=0.8,
                label="MSAT",
            )
        )
        plume_handles.append(
            mlines.Line2D(
                [],
                [],
                color=SAT_COLORS[0],
                marker="D",
                markersize=5,
                linewidth=0.8,
                label="IMEO",
            )
        )

    # Add label before legend boxes
    # Place the label to the left of the legend row
    fig.text(
        0.235,
        0.954,
        "Flare detections:",
        ha="left",
        va="bottom",
        fontsize=15,
        # fontweight="bold",
        transform=fig.transFigure,
    )
    leg1 = fig.legend(
        handles=cs_handles,
        loc="upper center",
        ncol=len(cs_handles),
        frameon=False,
        fontsize=14,
        bbox_to_anchor=(0.5, 1.005),
    )
    fig.add_artist(leg1)
    fig.legend(
        handles=det_handles,
        loc="upper center",
        ncol=len(det_handles),
        frameon=False,
        fontsize=14,
        bbox_to_anchor=(0.5, 0.972),
        # title="Flare detections",
    )
    if plume_handles:
        fig.legend(
            handles=plume_handles,
            loc="upper left",
            ncol=1,
            frameon=False,
            fontsize=14,
            title="Plume detections",
            title_fontsize=14,
            bbox_to_anchor=(0.78, 1.02),
        )

    # ── Title (above legend) ──────────────────────────────
    tavg = df[df.cloud_status == "clear"]["Temp_BB"].mean()
    # title = _build_title(
    #     df, iso=iso, flare_type=flare_type, category=category, tavg=tavg
    # )
    title = _build_title(df, use_latlon=False, IDMYC=IDMYC)
    fig.suptitle(
        title, fontsize=14, x=ax_rad.get_position().x0, ha="left", y=0.91
    )
    if start_date is not None and end_date is not None:
        axes[1].set_xlim(pd.Timestamp(start_date), pd.Timestamp(end_date))
    # fig.subplots_adjust(top=0.88, bottom=0.08, left=0.09, right=0.97, hspace=0.06)
    return fig, axes


if __name__ == "__main__":
    input_dir = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VNG/timeseries/scraped"
    output_dir = "/Volumes/metis/MSAT/l4_core/multi_pass_analysis/Flaring_data/Mines_EOG/VNG/timeseries/scraped/edk_plots"

    # Dates may be overwritten below
    START_DATE = "2024-09-01"
    END_DATE = "2025-06-30"

    os.makedirs(output_dir, exist_ok=True)

    # plumes_df = load_edited_plume_origins()
    plumes_df = load_comb_msat_imeo_origins()  # include IMEO
    # combine all non-msat satellites
    plumes_df["satellite"] = plumes_df["satellite"].where(
        plumes_df["satellite"] == "MSAT", "IMEO"
    )

    # units
    plumes_df["flux_lo"] = np.maximum(plumes_df["flux_lo"], 0)
    plumes_df["flux_lo"] = plumes_df["flux_lo"] / 1000
    plumes_df["flux"] = plumes_df["flux"] / 1000
    plumes_df["flux_hi"] = plumes_df["flux_hi"] / 1000

    # load msat flare detections
    # mflares_df = load_viirs_jn_msat_flares()
    # Collect unique IDMYCs from both manual columns, ignoring NaN
    idmyc1 = plumes_df["IDMYC_manual"].dropna().astype(int).tolist()
    idmyc2 = plumes_df["IDMYC2_manual"].dropna().astype(int).tolist()
    all_idmycs = sorted(set(idmyc1 + idmyc2))
    # Note one flare sit (11439) is not listed in spatial file, because plume 21 already has two others (11343, 11404)

    ## Plots for each file in directory, no MSAT
    # import glob
    # for csv_file in glob.glob(os.path.join(input_dir, "*.csv")):
    #     filename = os.path.basename(csv_file)
    #     stem = os.path.splitext(filename)[0]
    #     output_path = os.path.join(output_dir, f"{stem}_{START_DATE}_{END_DATE}.png")

    #     try:
    #         fig, axes = plot_vnf_timeseries(
    #             csv_file,
    #             start_date=START_DATE,
    #             end_date=END_DATE,
    #         )
    #         fig.savefig(output_path, dpi=400, bbox_inches="tight")
    #         plt.close(fig)
    #         print(f"Saved: {output_path}")
    #     except Exception as e:
    #         print(f"Error processing {filename}: {e}")

    ## Add MSAT/IMEO plumes
    for IDMYC in all_idmycs:
        stem = f"site_{IDMYC}_multiyear_vnf_series"
        csv_file = os.path.join(input_dir, f"{stem}.csv")
        output_path = os.path.join(
            output_dir, f"{stem}_{START_DATE}_{END_DATE}.png"
        )

        if not os.path.exists(csv_file):
            # Skip flares with no MSAT detection
            print(f"CSV not found, skipping: {csv_file}")
            continue

        # Gather all plume rows associated with this IDMYC (from either column)
        mask = (plumes_df["IDMYC_manual"] == IDMYC) | (
            plumes_df["IDMYC2_manual"] == IDMYC
        )
        site_plumes = plumes_df[mask].dropna(subset=["datetime", "flux"])
        site_plumes_msat = site_plumes[site_plumes["satellite"] == "MSAT"]

        # mflares_mask = mflares_df["IDMYC"] == IDMYC
        # site_flares_msat = mflares_df[mflares_mask].query(
        #     "mean_rad > @MEAN_RAD_THRESHOLD"
        # )
        if site_plumes.empty:
            plume_args = {}
        else:
            plume_args = dict(
                plume_date=site_plumes["datetime"].tolist(),
                plume_flux=site_plumes["flux"].tolist(),
                plume_low=(
                    site_plumes["flux_lo"].tolist()
                    if "flux_lo" in site_plumes.columns
                    else None
                ),
                plume_high=(
                    site_plumes["flux_hi"].tolist()
                    if "flux_hi" in site_plumes.columns
                    else None
                ),
                satellite=(
                    site_plumes["satellite"].tolist()
                    if "satellite" in site_plumes.columns
                    else None
                ),
                # msat_detection_dates=site_flares_msat.msat_flare_date.unique().tolist(),
            )

        try:
            # overwrite start/end dates, using satellite detection dates
            START_DATE = (
                site_plumes["datetime"].min() - datetime.timedelta(days=45)
            ).strftime("%Y-%m-%d")
            END_DATE = (
                site_plumes["datetime"].max() + datetime.timedelta(days=45)
            ).strftime("%Y-%m-%d")

            # overwrite start/end dates, using MSAT detection dates
            # Note: this will throw an error if I ever use flares with no MSAT detections
            # START_DATE = (
            #     site_plumes_msat["datetime"].min() - datetime.timedelta(days=45)
            # ).strftime("%Y-%m-%d")
            # END_DATE = (site_plumes_msat["datetime"].max() + datetime.timedelta(days=45)).strftime(
            #     "%Y-%m-%d"
            # )

            output_path = os.path.join(
                output_dir, f"{stem}_{START_DATE}_{END_DATE}.png"
            )
            fig, axes = plot_vnf_timeseries(
                csv_file,
                start_date=START_DATE,
                end_date=END_DATE,
                ch4_frac=CH4_FRAC,
                # plume_axis=True,
                plume_axis=False,
                sns_context="talk",
                **plume_args,
            )
            fig.savefig(output_path, dpi=400, bbox_inches="tight")
            plt.close(fig)
            print(f"Saved: {output_path}")
        except Exception as e:
            print(f"Error processing {stem}: {e}")
