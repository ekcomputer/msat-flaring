#!/usr/bin/env bash
set -euo pipefail

# First arg: directory with input L4s
# Second arg: threshold in kg/hr to use
# Third arg: projection to use

## Hard-coded for 4 km to 250m resolution diff

# Usage: bash /Users/ekyzivat/Library/CloudStorage/Dropbox/Python/msat-background-offset/notebooks/multi_pass_analysis/mean_emissions.sh \
# /Volumes/metis/MSAT/l4_core/multi_pass_analysis/t53_widyan -t_srs EPSG:32638

# bash /Users/ekyzivat/Library/CloudStorage/Dropbox/Python/msat-background-offset/notebooks/multi_pass_analysis/mean_emissions.sh \
# Use for Iraq/Iran/Kuwait (and Saudi) scenes
# /Volumes/metis/MSAT/l4_core/multi_pass_analysis/combined_55_92_53 -t_srs '+proj=tmerc +lat_0=30.1 +lon_0=48.9 +k=0.9996 +x_0=0 +y_0=0 +datum=WGS84 +units=m +no_defs'

l4_local_dir=$1
shift || true                      # drop the first arg
THRESH=$1
shift || true                      # drop the second arg
projection_args=( "$@" )  # Default to "" if no third argument is provided
# Use for Iraq/Iran only (more N)
# e.g. -t_srs '+proj=tmerc +lat_0=31.2 +lon_0=48.6 +k=0.9996 +x_0=0 +y_0=0 +datum=WGS84 +units=m +no_defs'

outdir="${l4_local_dir}/mean"
wrk="${outdir}/_wrk"
mkdir -p "$outdir" "$wrk"

# 0) Gather sources
find -L "$l4_local_dir" -maxdepth 1 \( -type f -o -type l \) -iname "*.tif" | sort > "${wrk}/src.txt"

# 1) WARP all inputs to a common 250 m grid with NEGATIVE NS resolution (north-up)
#    (nearest neighbor, aligned pixels)
# : > "${wrk}/warped.txt"
# i=0
# while IFS= read -r src; do
#   i=$((i+1))
#   dst="${wrk}/$(printf '%05d' "$i")_250m.tif"
#   gdalwarp -q \
#     "${projection_args[@]}" \
#     -r near -tr 250 250 -tap \
#     -b 1 \
#     -multi -wo NUM_THREADS=ALL_CPUS \
#     -of GTiff \
#     -co COMPRESS=DEFLATE -co TILED=YES -co BIGTIFF=IF_SAFER \
#     "$src" "$dst" >/dev/null
#   echo "$dst" >> "${wrk}/warped.txt"
# done < "${wrk}/src.txt"

# 2) Build VRT on the common grid (bands are separate inputs)
# gdalbuildvrt \
#   -separate \
#   -r near \
#   "${wrk}/stack_250m.vrt" \
#   $(tr '\n' ' ' < "${wrk}/warped.txt")

# 3) Sum + valid count across ALL bands (max 12) from the VRT, then compute mean
band_count="$(gdalinfo "${wrk}/stack_250m.vrt" | awk '/^Band /{n++} END{print n+0}')"
# if (( band_count < 1 || band_count > 24 )); then
#   echo "Error: expected 1..12 bands, got ${band_count}" >&2
#   exit 1
# fi

letters="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
calc_args=() vars=()
for (( b=1; b<=band_count; b++ )); do
  L="${letters:b-1:1}"
  calc_args+=("-${L}" "${wrk}/stack_250m.vrt" "--${L}_band=${b}")
  vars+=("${L}")
done
vars_joined="$(IFS=,; echo "${vars[*]}")"

# Build sum and count expressions band-by-band
sum_terms=()
cnt_terms=()
for L in "${vars[@]}"; do
    sum_terms+=("numpy.where(numpy.isfinite(${L}) & (${L} > $THRESH), 1, 0)")
  cnt_terms+=("numpy.isfinite(${L}).astype(numpy.uint16)")
done
sum_expr="$(IFS=+; echo "${sum_terms[*]}")"
cnt_expr="$(IFS=+; echo "${cnt_terms[*]}")"

# SUM across bands
gdal_calc.py --quiet \
  "${calc_args[@]}" \
  --calc="${sum_expr}" \
  --NoDataValue=nan --type=Float32 --overwrite --hideNoData \
  --creation-option="COMPRESS=DEFLATE" \
  --outfile "${wrk}/sumif_gt${THRESH}_250m.tif"

# # COUNT(valid) across bands
gdal_calc.py --quiet \
  "${calc_args[@]}" \
  --calc="${cnt_expr}" \
  --NoDataValue=0 --type=UInt16 --overwrite --hideNoData \
  --creation-option="COMPRESS=DEFLATE" \
  --outfile "${wrk}/count_250m.tif"

# Persistence = count of significant / count of valid
gdal_calc.py --quiet \
  -A "${wrk}/sumif_gt${THRESH}_250m.tif" -B "${wrk}/count_250m.tif" \
  --calc="A / numpy.where(B==0, numpy.nan, B)" \
  --NoDataValue=nan --type=Float32 --overwrite --hideNoData \
  --creation-option="COMPRESS=DEFLATE" \
  --outfile "${wrk}/sumif_norm_250m.tif"

# 4) Resample back to 4 km using max resampling and -tap
gdalwarp -q \
  -r max -tr 4000 -4000 -tap \
  -multi -wo NUM_THREADS=ALL_CPUS \
  -of GTiff \
  -co COMPRESS=DEFLATE -co TILED=YES -co BIGTIFF=IF_SAFER \
 "${wrk}/sumif_norm_250m.tif" "${outdir}/persistence_gt${THRESH}_4km.tif"

gdalwarp -q \
  -r max -tr 4000 -4000 -tap \
  -multi -wo NUM_THREADS=ALL_CPUS \
  -of GTiff \
  -co COMPRESS=DEFLATE -co TILED=YES -co BIGTIFF=IF_SAFER \
  "${wrk}/sumif_gt${THRESH}_250m.tif" "${outdir}/sumif_gt${THRESH}_4km.tif"

echo "Done → ${outdir}/persistence_gt${THRESH}_4km.tif"
echo "Done → ${outdir}/sumif_gt${THRESH}_4km.tif"