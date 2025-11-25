#!/usr/bin/env bash
set -euo pipefail

# Inputs
l4_local_dir=$1
outdir="${l4_local_dir}/mean"
tmpdir="$(mktemp -d)"

mkdir -p "$outdir"

# 1) List all input TIFFs
find "$l4_local_dir" -maxdepth 1 -type f -iname "*.tif" | sort > "${tmpdir}/filelist.txt"
echo Temp dir: $tmpdir

# 2) Build a single stacked VRT at a COMMON 16 m grid, resampling with nearest-neighbor
#    -separate puts each input as a separate band (common grid, matched geotransform)
gdalbuildvrt \
  -separate \
  -resolution user -tr 16 16 -tap \
  -r near \
  "${tmpdir}/stack_16m.vrt" \
  -input_file_list "${tmpdir}/filelist.txt"

# (Optional) If your sources have no explicit NoData, set one here (uncomment and adjust):
# gdal_edit.py -unsetnodata "${tmpdir}/stack_16m.vrt"   # clear any preexisting nodata
# gdal_edit.py -a_nodata  -9999 "${tmpdir}/stack_16m.vrt"

# 3) Compute SUM and VALID COUNT per pixel across bands (ignoring NaNs/NoData),
#    then MEAN = SUM / COUNT, all on the 16 m grid.
#    Note: --allBands=A makes "A" a (bands, rows, cols) array in the expression.
gdal_calc.py \
  -A "${tmpdir}/stack_16m.vrt" --A_band=all \
  --calc="numpy.nansum(A, axis=0)" \
  --NoDataValue=nan \
  --type=Float32 \
  --overwrite \
  --outfile "${tmpdir}/sum_16m.tif"

gdal_calc.py \
  -A "${tmpdir}/stack_16m.vrt" --A_band=all \
  --calc="numpy.sum(numpy.isfinite(A), axis=0)" \
  --NoDataValue=0 \
  --type=UInt16 \
  --overwrite \
  --outfile "${tmpdir}/count_16m.tif"

gdal_calc.py \
  -A "${tmpdir}/sum_16m.tif" -B "${tmpdir}/count_16m.tif" \
  --calc="A / numpy.where(B==0, numpy.nan, B)" \
  --NoDataValue=nan \
  --type=Float32 \
  --overwrite \
  --creation-option="COMPRESS=DEFLATE" \
  --outfile "${outdir}/mean_16m.tif"

echo "Wrote mean raster: ${outdir}/mean_16m.tif"
