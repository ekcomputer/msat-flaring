#!/usr/bin/env bash

## Use for zonal stats on each sector of emissions
set -euo pipefail

RASTER_DIR="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_55_92_53_selected_v2/James"
ZONES_GPKG="/Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_55_92_53_selected_v2/James/edk_out/derived/country_intersect_observations.gpkg"
OUT_DIR="${RASTER_DIR}/edk_out/derived/zstats_csv"
mkdir -p "$OUT_DIR"

# EDIT THIS if your GeoPackage has a specific layer name (use `ogrinfo -so "$ZONES_GPKG"` to list layers)
ZONES_LAYER=""   # leave empty if GPKG has only one layer, otherwise e.g. ZONES_LAYER="--zones-layer countries"

# Choose the variable/band from the NetCDF. If the file exposes one band, you can keep -b 1.
# If you need a named variable, set VAR=YourVar and use NETCDF:"$f":$VAR instead of -b 1 below.
USE_SUBDATASET=1

for f in "${RASTER_DIR}"/zagros_area_weighted_flux_053_055_092_INT_MethaneSAT_*.nc; do
  base="$(basename "$f" .nc)"
  # We keep everything after "INT_"
  VAR="$(echo "$base" | sed -E 's/.*INT_//')"
  echo "Detected VAR: $VAR from file: $base.nc"

  out_csv="${OUT_DIR}/${base}_zonal_sum.csv"

  # Build raster input spec (either band 1 or a named subdataset)
  if [[ $USE_SUBDATASET -eq 1 ]]; then
    RIN="NETCDF:\"$f\":${VAR}"
    BANDS=()                 # band selection not needed when you address a subdataset directly
  else
    RIN="$f"
    BANDS=( -b 1 )           # adjust if the sum should come from a different band
  fi

  # If you need to include identifying fields from polygons in the CSV, add more --include-field args
  gdal raster zonal-stats \
    --zones "$ZONES_GPKG" \
    --stat sum \
    --pixels fractional \
    --include-field NAME \
    -f CSV \
    --overwrite \
    -i "$RIN" \
    -o "$out_csv"

  echo "Wrote: $out_csv"
done

    # --input "$RIN" \
    # "${BANDS[@]}" \
    # $ZONES_LAYER \

