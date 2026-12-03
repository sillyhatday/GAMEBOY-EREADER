#!/bin/sh
# Builds reader.gb (template). Needs GBDK-2020 (set GBDK=/path/to/gbdk).
set -e
GBDK=${GBDK:-../gbdk}
python3 gen_render.py
$GBDK/bin/lcc -Wm-yt0x1B -Wm-ya1 -Wm-yn"GB READER" -o reader.gb main.c render.s decode.s
python3 mkfont.py reader.gb spleen-5x8.bdf
rm -f *.o *.ihx *.map *.noi *.lst *.sym *.asm
