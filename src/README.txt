GB eBook Reader - v0.6
======================

Usage
  python3 epub2txt.py mybook.epub     EPUB -> mybook.txt + mybook.cover.jpg
  python3 pack.py mybook.txt          -> mybook.gb (flash to an MBC5 cart)

  pack.py options: --title, --author, --cover IMAGE, --no-cover
  Covers need Pillow; numpy makes packing fast:  pip install pillow numpy

Controls
  Cover screen: any button.
  Menu: Up/Down choose, A select (or Left/Right to toggle settings).
  Menu items: Resume, Start from the beginning, View cover,
              Page sound On/Off, Page wipe On/Off.
  Reading: Right/A next page, Left/B previous page, START = menu.
  Your page is saved to cart RAM on every turn (needs SRAM/FRAM).

Files
  reader.gb       template ROM (shows version + "No book in ROM" on its own)
  epub2txt.py     converts a DRM-free EPUB to a clean .txt
  pack.py         wraps a .txt to 32x13 and appends it to the template
  main.c          reader (GBDK-2020)
  gen_render.py   generates render.s (asm line renderer + VRAM blit)
  decode.s        BPE page decoder (asm)
  mkfont.py       builds pre-shifted font tables into ROM bank 1
  spleen-5x8.bdf  font (Spleen by Frederic Cambus, BSD-2-Clause)
  build.sh        rebuilds reader.gb
  CHANGELOG.txt

Notes
  - 32 cols x 13 lines + page counter. 5x8 font in 5px cells, 10px line pitch.
  - Two or more blank lines in the .txt start a new page.
  - Text converted to plain ASCII; UTF-8 or Windows-1252 .txt input.
  - BPE compressed, ~55% of plain text: a typical novel is ~350-500KB.
  - MBC5+RAM+BATT header (0x1B), 8KB RAM; bookmark + settings at 0xA000 (14 bytes).
  - pack.py and main.c share the page layout: use matching versions.
