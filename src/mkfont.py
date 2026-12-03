#!/usr/bin/env python3
"""Build pre-shifted font tables from Spleen 5x8 (BSD-2, Frederic Cambus)
and patch them into ROM bank 1 of the reader template.

usage: mkfont.py reader.gb [font.bdf]

Layout at bank 1 (0x4000): 12 tables x 128 chars x 8 rows = 12KB
  table k = 0..7  : glyph >> k        (right part, shift k)
  table k = 8..11 : glyph << 1,2,3,4  (left part spilling into next byte)
  entry address   = 0x4000 + k*1024 + char*8 + row
"""
import sys

def load_bdf(path):
    glyphs, enc, bm = {}, None, None
    for line in open(path):
        w = line.split()
        if not w: continue
        if w[0] == 'ENCODING': enc = int(w[1])
        elif w[0] == 'BITMAP': bm = []
        elif w[0] == 'ENDCHAR':
            if enc is not None and enc < 128: glyphs[enc] = bm
            bm = None
        elif bm is not None: bm.append(int(w[0], 16))
    return glyphs

def tables(glyphs):
    out = bytearray(12 * 1024)
    for c in range(128):
        g = glyphs.get(c if 32 <= c < 127 else 32, [0] * 8)
        for r in range(8):
            b = g[r] & 0xF8
            for k in range(8):
                out[k * 1024 + c * 8 + r] = b >> k
            for i, s in enumerate((1, 2, 3, 4)):
                out[(8 + i) * 1024 + c * 8 + r] = (b << s) & 0xFF
    return out

if __name__ == '__main__':
    rom = bytearray(open(sys.argv[1], 'rb').read())
    t = tables(load_bdf(sys.argv[2] if len(sys.argv) > 2 else 'spleen-5x8.bdf'))
    assert all(b == 0xFF or b == 0 for b in rom[0x4000:0x8000]), 'code spilled into bank 1'
    rom[0x4000:0x4000 + len(t)] = t
    open(sys.argv[1], 'wb').write(rom)
