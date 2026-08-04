#!/usr/bin/env bash

set -euo pipefail

if [ "$#" -ne 1 ]; then
    echo "Usage: $0 icon.png"
    exit 1
fi

INPUT="$1"

if [ ! -f "$INPUT" ]; then
    echo "Error: '$INPUT' not found."
    exit 1
fi

BASE="${INPUT%.png}"
ICONSET="${BASE}.iconset"
ICNS="${BASE}.icns"

rm -rf "$ICONSET"
mkdir "$ICONSET"

make_icon() {
    local size=$1
    local name=$2

    sips -z "$size" "$size" "$INPUT" \
        --out "$ICONSET/$name" >/dev/null
}

make_icon 16   icon_16x16.png
make_icon 32   icon_16x16@2x.png
make_icon 32   icon_32x32.png
make_icon 64   icon_32x32@2x.png
make_icon 128  icon_128x128.png
make_icon 256  icon_128x128@2x.png
make_icon 256  icon_256x256.png
make_icon 512  icon_256x256@2x.png
make_icon 512  icon_512x512.png

# The 512@2x icon is just the original 1024x1024 image.
cp "$INPUT" "$ICONSET/icon_512x512@2x.png"

iconutil -c icns "$ICONSET" -o "$ICNS"

rm -rf "$ICONSET"

echo "Created: $ICNS"