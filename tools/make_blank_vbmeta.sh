#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
#
# Build a vbmeta image with verity and verification disabled.
# Run from the root of a TWRP/AOSP checkout (needs external/avb/avbtool).
#
#   ./device/iflytek/ctg3/tools/make_blank_vbmeta.sh [/tmp/vbmeta-disabled.img]

set -euo pipefail

OUT="${1:-/tmp/vbmeta-disabled.img}"
AVBTOOL="$(pwd)/external/avb/avbtool"

if [ ! -f "${AVBTOOL}" ]; then
    echo "error: ${AVBTOOL} not found; run this from the build root" >&2
    exit 1
fi

python3 "${AVBTOOL}" make_vbmeta_image --flags 3 --padding_size 4096 \
        --output "${OUT}"
echo "wrote ${OUT}"
echo "flash it with: fastboot flash vbmeta ${OUT}"
echo "restore the stock image later with: fastboot flash vbmeta stock-vbmeta.img"

