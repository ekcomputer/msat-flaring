#!/usr/bin/env bash
set -euo pipefail

l4_local_dir="${1:-/path/to/l4_local_dir}"
outdir="${l4_local_dir}/mean"
wrk="${outdir}/_wrk"
mkdir -p "$outdir" "$wrk"

# 1) Resample EACH input to real GeoTIFFs on a common 16 m grid (nearest-neighbor)
#    Note: -tr 16 -16 (negative Y), -tap for aligned grid, and DEFLATE compression.
find "$l4_local_dir" -maxdepth 1 -type f -iname "*.tif" | sort > "${wrk}/src.txt"

i=0
: > "${wrk}/warped.txt"
while IFS= read -r src; do
  i=$((i+1))
  dst="${wrk}/$(printf '%05d' "$i")_16m.tif"
  gdalwarp -q \
    -b 1 \
    -r near \
    -tr 250 -250 \
    -tap \
    -multi -wo NUM_THREADS=ALL_CPUS \
    -of GTiff \
    -co COMPRESS=DEFLATE -co TILED=YES -co BIGTIFF=IF_SAFER \
    "$src" "$dst" >/dev/null
  echo "$dst" >> "${wrk}/warped.txt"
done < "${wrk}/src.txt"

# 2) Stack all warped TIFFs directly into a single N-band TIFF
echo Merging: $(tr '\n' ' ' < "${wrk}/warped.txt")

gdal_merge.py -separate \
  -o "${wrk}/stack_16m.tif" \
  -co COMPRESS=DEFLATE -co TILED=YES -co BIGTIFF=IF_SAFER \
  $(tr '\n' ' ' < "${wrk}/warped.txt")

# 3) SUM, COUNT(valid), and MEAN across bands on the 16 m grid
gdal_calc.py \
  -A "${wrk}/stack_16m.tif" --A_band=1 \
  -B "${wrk}/stack_16m.tif" --B_band=2 \
  -C "${wrk}/stack_16m.tif" --C_band=3 \
  --calc="numpy.nansum([A, B, C], axis=2)" \
  --NoDataValue=nan --type=Float32 --overwrite \
  --creation-option="COMPRESS=DEFLATE" \
  --outfile "${wrk}/sum_16m.tif"

gdal_calc.py \
  -A "${wrk}/stack_16m.tif" \
  --calc="numpy.sum(numpy.isfinite(A), axis=0)" \
  --NoDataValue=0 --type=UInt16 --overwrite \
  --creation-option="COMPRESS=DEFLATE" \
  --outfile "${wrk}/count_16m.tif"

gdal_calc.py \
  -A "${wrk}/sum_16m.tif" -B "${wrk}/count_16m.tif" \
  --calc="A / numpy.where(B==0, numpy.nan, B)" \
  --NoDataValue=nan --type=Float32 --overwrite \
  --creation-option="COMPRESS=DEFLATE" \
  --outfile "${outdir}/mean_16m.tif"

echo "Done → ${outdir}/mean_16m.tif"
