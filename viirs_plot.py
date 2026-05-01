import datetime
import os
import sys

import matplotlib.dates as mdates
import matplotlib.lines as mlines
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

sys.path.insert(0, os.path.dirname(__file__))
from load import load_comb_msat_imeo_origins, load_edited_plume_origins
from units import mmscmd2kg_hr

FILL = 999999  # sentinel passed to na_values at read time

# ── Cloud-status colours (blue=clear, red=cloudy, grey=no data, green=sunlit) ──
CLOUD_COLORS = {
    "clear": "#1f77b4",
    "cloudy": "#e61158",
    "no cloud data": "#888888",
    "sunlit": "#2ca02c",
}
CLOUD_ORDER = ["clear", "cloudy", "no cloud data", "sunlit"]  # first goes on top

# ── Detection-type markers (marker, scatter s, linewidths) ──────────────────
#   "detection"       → filled dot
#   "detection, no T" → thin vertical bar (taller)
#   "no detection"    → thin vertical bar (shorter, rug only)
# marker, size, line width
DET_STYLE = {
    "detection": ("o", 14, 0.0),
    "detection, no T": (2, 12, 0.6),
    "no detection": (3, 28, 0.6),
}
DET_ZORDER = {"detection": 3, "detection, no T": 2, "no detection": 1}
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

    # Detection type
    no_det = df["Rad_M10"].isna()
    det_no_temp = df["Rad_M10"].notna() & df["Temp_BB"].isna()
    df["detection_type"] = np.where(
        no_det,
        "no detection",
        np.where(det_no_temp, "detection, no T", "detection"),
    )
    return df


def _build_title(df, iso=None, flare_type=None, category=None):
    lat = df["Lat_GMTCO"].median()
    lon = df["Lon_GMTCO"].median()
    site_id = int(df["flare_id"].iloc[0])
    sats = " & ".join(sorted(df["Satellite"].dropna().unique()))

    parts = []
    if iso:
        parts.append(f"ISO: {iso}")
    parts += [f"Lat: {lat:.4f}", f"Lon: {lon:.4f}"]
    if flare_type:
        parts.append(f"Type: {flare_type}")
    if category:
        parts.append(f"Category: {category}")
    parts += [f"Satellites: {sats}", f"ID: {site_id}"]
    return "  ".join(parts)


# ── Core scatter helper ─────────────────────────────────────────────────────


def _scatter(
    ax, dates, values, cloud_status, detection_type, det_types, marker_override=None, alpha=1.0
):
    """Plot dates vs values split by cloud status × detection type."""
    for det in det_types:
        marker, ms, lw = DET_STYLE[det]
        if marker_override is not None:
            marker = marker_override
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


# ── Main plotting function ──────────────────────────────────────────────────


def plot_vnf_timeseries(
    csv_path,
    start_date=None,
    end_date=None,
    ch4_frac=1.0,
    iso=None,
    flare_type=None,
    category=None,
    figsize=(14, 10),
    plume_date=None,
    plume_flux=None,
    plume_low=None,
    plume_high=None,
    satellite=None,
    plume_axis=False,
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
        If True, add a secondary y-axis for plume flux on the flow panel to accomadate quantified
        plumes at different magnitudes than VNF flares.
    sns_context : str
        Seaborn scale for plot aesthetics, e.g. "notebook" (default), "talk", "paper", etc.

    Returns
    -------
    fig, axes : Figure and array of 3 Axes [rad, temp, flow].
    """
    df = pd.read_csv(csv_path, parse_dates=["Date_Mscan"], na_values=FILL)

    if start_date is not None:
        df = df[df["Date_Mscan"] >= pd.Timestamp(start_date)]
    if end_date is not None:
        df = df[df["Date_Mscan"] <= pd.Timestamp(end_date)]

    if df.empty:
        raise ValueError("No data in the requested date range.")
    alpha = 1 if len(df) < 500 else 0.3
    df = _classify(df)
    dates = df["Date_Mscan"]
    cs = df["cloud_status"]
    dt = df["detection_type"]
    flow_thr = mmscmd2kg_hr(df["Flow_Rate"], ch4_frac=ch4_frac) / 1000
    sns.set_context(sns_context)
    fig, axes = plt.subplots(
        3,
        1,
        figsize=figsize,
        sharex=True,
        gridspec_kw={"hspace": 0.06},
    )
    ax_rad, ax_temp, ax_flow = axes

    # ── Panel 1: Radiance M10 ────────────────────────────────────────────
    _scatter(
        ax_rad,
        dates,
        df["Rad_M10"],
        cs,
        dt,
        ["detection", "detection, no T"],
        marker_override="o",
        alpha=alpha,
    )
    ax_rad.set_ylabel("Radiance M10\n(W/m²/sr/µm)")
    if np.all(np.isnan(df["Rad_M10"])):
        ax_rad.set_ylim(bottom=0)
    else:
        ax_rad.set_ylim(bottom=0, top=np.nanpercentile(df["Rad_M10"].dropna(), 98) * 1.2)

    # ── Panel 2: Temperature + rug ───────────────────────────────────────
    _scatter(ax_temp, dates, df["Temp_BB"], cs, dt, ["detection", "detection, no T"], alpha=alpha)

    tavg = df["Temp_BB"].mean()
    ax_temp.axhline(tavg, color="black", linestyle="--", linewidth=0.8, zorder=5)

    # Rug: all observations placed below the temperature scatter data
    temp_valid = df["Temp_BB"].dropna()
    if not temp_valid.empty:
        span = temp_valid.max() - temp_valid.min()
        rug_y = temp_valid.min() - span * 0.22
    else:
        rug_y = 500.0

    _scatter(
        ax_temp,
        dates,
        pd.Series(rug_y, index=df.index),
        cs,
        dt,
        ["no detection"],
        marker_override=3,
    )

    _scatter(
        ax_temp,
        dates,
        pd.Series(rug_y, index=df.index),
        cs,
        dt,
        ["detection, no T"],
        marker_override=2,
    )

    ax_temp.set_ylabel("Temperature (K)")
    ax_temp.set_ylim(bottom=rug_y - 60)
    # ax_temp.set_ylim(top=np.percentile(df["Temp_BB"].dropna(), 98))

    # ── Panel 3: Flow Rate ───────────────────────────────────────────────
    _scatter(
        ax_flow,
        dates,
        flow_thr,
        cs,
        dt,
        ["detection", "detection, no T"],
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
        ax_flow.set_ylim(bottom=0)
    else:
        ax_flow.set_ylim(bottom=0, top=np.max([np.nanpercentile(flow_thr, 98), top_lim]) * 1.2)
    ax_flow.set_xlabel("Date")

    # ── Shared axes styling ──────────────────────────────────────────────
    for ax in axes:
        ax.tick_params(axis="x", which="both", labelbottom=False)
        ax.grid(True, alpha=0.25, linewidth=0.5)
    axes[-1].tick_params(axis="x", labelbottom=True)
    if start_date is None or (pd.to_datetime(end_date) - pd.to_datetime(start_date)).days > 365 * 2:
        axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
        axes[-1].xaxis.set_major_locator(mdates.YearLocator())
        axes[-1].xaxis.set_minor_locator(mdates.MonthLocator())
    else:
        axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%m-%y"))
        axes[-1].xaxis.set_major_locator(mdates.MonthLocator())
        axes[-1].xaxis.set_minor_locator(mdates.DayLocator(interval=5))

    # ── Legend – two rows at top ─────────────────────────────────────────
    # Row 1: cloud-status colour swatches
    cs_handles = [mpatches.Patch(color=CLOUD_COLORS[c], label=c) for c in CLOUD_ORDER[:-2]]
    # Row 2: detection-type markers (black) + Tavg dashed line + optional plume marker
    det_handles = [
        mlines.Line2D(
            [],
            [],
            color="black",
            marker=m,
            markersize=5,
            linewidth=0,
            markeredgewidth=0.8,
            label=lbl,
        )
        for lbl, (m, _, _) in DET_STYLE.items()
    ] + [
        mlines.Line2D(
            [], [], color="black", linestyle="--", linewidth=0.8, label=f"Tavg = {tavg:.1f}K"
        ),
    ]
    if plume_date is not None and plume_flux is not None:
        det_handles.append(
            mlines.Line2D(
                [],
                [],
                color=SAT_COLORS[1],
                marker="D",
                markersize=5,
                linewidth=0.8,
                label="MSAT plume",
            )
        )
        det_handles.append(
            mlines.Line2D(
                [],
                [],
                color=SAT_COLORS[0],
                marker="D",
                markersize=5,
                linewidth=0.8,
                label="IMEO plume",
            )
        )

    # Add label before legend boxes
    # Place the label to the left of the legend row
    fig.text(
        0.235,
        0.968,
        "VIIRS flare detections:",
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
    )

    # ── Title (left-aligned, above legend) ──────────────────────────────
    title = _build_title(df, iso=iso, flare_type=flare_type, category=category)
    fig.suptitle(title, fontsize=16, x=0.01, ha="left", y=0.91)
    if start_date is not None and end_date is not None:
        axes[2].set_xlim(pd.Timestamp(start_date), pd.Timestamp(end_date))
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
    plumes_df["satellite"] = plumes_df["satellite"].where(plumes_df["satellite"] == "MSAT", "IMEO")

    # units
    plumes_df["flux_lo"] = np.maximum(plumes_df["flux_lo"], 0)
    plumes_df["flux_lo"] = plumes_df["flux_lo"] / 1000
    plumes_df["flux"] = plumes_df["flux"] / 1000
    plumes_df["flux_hi"] = plumes_df["flux_hi"] / 1000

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
        output_path = os.path.join(output_dir, f"{stem}_{START_DATE}_{END_DATE}.png")

        if not os.path.exists(csv_file):
            # Skip flares with no MSAT detection
            print(f"CSV not found, skipping: {csv_file}")
            continue

        # Gather all plume rows associated with this IDMYC (from either column)
        mask = (plumes_df["IDMYC_manual"] == IDMYC) | (plumes_df["IDMYC2_manual"] == IDMYC)
        site_plumes = plumes_df[mask].dropna(subset=["datetime", "flux"])
        site_plumes_msat = site_plumes[site_plumes["satellite"] == "MSAT"]

        if site_plumes.empty:
            plume_args = {}
        else:
            plume_args = dict(
                plume_date=site_plumes["datetime"].tolist(),
                plume_flux=site_plumes["flux"].tolist(),
                plume_low=(
                    site_plumes["flux_lo"].tolist() if "flux_lo" in site_plumes.columns else None
                ),
                plume_high=(
                    site_plumes["flux_hi"].tolist() if "flux_hi" in site_plumes.columns else None
                ),
                satellite=(
                    site_plumes["satellite"].tolist()
                    if "satellite" in site_plumes.columns
                    else None
                ),
            )

        try:
            # overwrite start/end dates, using satellite detection dates
            START_DATE = (site_plumes["datetime"].min() - datetime.timedelta(days=45)).strftime(
                "%Y-%m-%d"
            )
            END_DATE = (site_plumes["datetime"].max() + datetime.timedelta(days=45)).strftime(
                "%Y-%m-%d"
            )

            # overwrite start/end dates, using MSAT detection dates
            # Note: this will throw an error if I ever use flares with no MSAT detections
            # START_DATE = (
            #     site_plumes_msat["datetime"].min() - datetime.timedelta(days=45)
            # ).strftime("%Y-%m-%d")
            # END_DATE = (site_plumes_msat["datetime"].max() + datetime.timedelta(days=45)).strftime(
            #     "%Y-%m-%d"
            # )

            output_path = os.path.join(output_dir, f"{stem}_{START_DATE}_{END_DATE}.png")
            fig, axes = plot_vnf_timeseries(
                csv_file,
                start_date=START_DATE,
                end_date=END_DATE,
                ch4_frac=0.8,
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
