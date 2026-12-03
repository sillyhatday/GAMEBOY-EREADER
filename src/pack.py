#!/usr/bin/env python3
"""GB eBook Reader v0.6 - pack a .txt book into the GB reader template ROM.
usage: pack.py book.txt [-o out.gb] [-t template.gb] [--title T] [--author A]
                        [--cover image] [--no-cover]

Title/author default to the first lines of the .txt if it starts with
"Title" / "by Author" (as written by epub2txt.py). The cover defaults to
book.cover.jpg/.png next to the .txt. Covers need Pillow (pip install pillow).

Bank 2 header: 0 "BOOK" | 4 pages u16 | 6 flags (bit0 cover) | 7 format (6)
               8 book id u32 | 16 title line 1 [32] | 48 title line 2 [32]
               80 author [32] | 0x100 cover: 6144 bytes, image of VRAM 0x8000-0x97FF
               0x2000 BPE left [256] | 0x2100 BPE right [256] (0 = literal)
Bank 3+:       page index, 4 bytes/page: bank u16, address u16
then:          pages, BPE coded, lines split by '\n', 0-terminated, never
               crossing a bank boundary
"""
import argparse, glob, os, re, sys, textwrap, unicodedata, zlib

COLS, LINES = 32, 13          # must match main.c
DATA_BANK, BANK = 2, 0x4000

SUBS = {'‘': "'", '’': "'", '“': '"', '”': '"', '–': '-',
        '—': '--', '…': '...', ' ': ' ', '­': '', '\t': '    ', '\u2e3a': '----', '\u2e3b': '------', '\u2015': '--',
        '\u2060': '', '\u200b': '', '\u200c': '', '\u200d': '', '\ufeff': '',
        'æ': 'ae', 'Æ': 'AE', 'œ': 'oe', 'ß': 'ss', '£': 'L'}

def to_ascii(s):
    s = ''.join(SUBS.get(c, c) for c in s)
    s = unicodedata.normalize('NFKD', s)
    return ''.join(c if 32 <= ord(c) < 127 or c == '\n' else ('' if unicodedata.combining(c) else '?') for c in s)

def paragraphs(text):
    lines = [l.rstrip() for l in text.split('\n')]
    blanks = sum(1 for l in lines if not l.strip())
    if blanks > len(lines) * 0.05:          # paragraphs separated by blank lines
        # two or more blank lines (e.g. before a chapter) = new page
        for i, p in enumerate(re.split(r'(\n[ \t]*\n(?:[ \t]*\n)*)', '\n'.join(lines))):
            if i % 2:
                if p.count('\n') >= 3: yield '\f'
            elif p.strip():
                yield join_lines(p.split('\n'))
        return
    # No blank lines. If hard-wrapped (most lines near one width), a short
    # line ends a paragraph; otherwise every line is a paragraph.
    lens = sorted(len(l) for l in lines if l.strip())
    width = lens[len(lens) * 9 // 10] if lens else 0
    if width < 50:
        yield from (l.strip() for l in lines)
        return
    para = []
    for l in lines:
        if not l.strip():
            if para: yield join_lines(para); para = []
            yield ''
            continue
        para.append(l)
        if len(l) < width * 0.75:
            yield join_lines(para); para = []
    if para: yield join_lines(para)

def join_lines(ls):
    out = ''
    for l in (l.strip() for l in ls):
        if not l: continue
        if out.endswith('-') and out[-2:-1].isalpha() and l[:1].isalpha():
            out += l                         # "Vinegar-" + "faced"
        else:
            out += (' ' if out else '') + l
    return out

def layout(text):
    out = []
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    for p in paragraphs(to_ascii(text)):
        if not p or p == '\f':
            out.append(p)
            continue
        out += [l.rstrip() for l in textwrap.wrap(p, COLS, initial_indent='  ')]
    pages, pg = [], []
    for l in out:
        if l == '\f':                        # page break
            if pg: pages.append(pg); pg = []
            continue
        if not pg and not l: continue        # no blank line at top of a page
        pg.append(l)
        if len(pg) == LINES: pages.append(pg); pg = []
    if pg: pages.append(pg)
    return pages


def centre(s):
    return to_ascii(s)[:COLS].center(COLS).encode('ascii')

def title_block(title, author):
    t = textwrap.wrap(to_ascii(title), COLS) or ['']
    if len(t) > 2: t = [t[0], ' '.join(t[1:])[:COLS - 3] + '...']
    t += [''] * (2 - len(t))
    return b''.join(centre(x) for x in t) + centre('by ' + author if author else '')

def row_base(ty):
    if ty < 9: return ty * 320
    if ty < 15: return 0x1000 + (ty - 9) * 320
    return 0x0B40 + (ty - 15) * 320

def cover_tiles(path):
    """Fit image to 160x144, Floyd-Steinberg dither to 4 greys, VRAM layout."""
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(path)).convert('L')
    im = ImageOps.autocontrast(im, cutoff=1)
    im.thumbnail((160, 144), Image.LANCZOS)
    w, h = im.size
    px = [[float(im.getpixel((x, y))) for x in range(w)] for y in range(h)]
    shade = [[0] * 160 for _ in range(144)]          # 0 = white .. 3 = black
    ox, oy = (160 - w) // 2, (144 - h) // 2
    for y in range(h):
        for x in range(w):
            old = px[y][x]
            q = min(3, max(0, round((255 - old) / 85)))
            err = old - (255 - q * 85)
            shade[oy + y][ox + x] = q
            for dx, dy, f in ((1, 0, 7), (-1, 1, 3), (0, 1, 5), (1, 1, 1)):
                if 0 <= x + dx < w and y + dy < h:
                    px[y + dy][x + dx] += err * f / 16
    vram = bytearray(6144)
    for y in range(144):
        for tx in range(20):
            lo = hi = 0
            for b in range(8):
                s = shade[y][tx * 8 + b]
                lo |= (s & 1) << (7 - b)
                hi |= (s >> 1) << (7 - b)
            a = row_base(y >> 3) + tx * 16 + (y & 7) * 2
            vram[a], vram[a + 1] = lo, hi
    return vram

def bpe(pages_bytes, max_depth=24):
    """Byte-pair encode a list of page byte strings (each ending in 0).
    Free byte values (not 0, '\n' or 32-126) become pair codes.
    Returns (encoded pages, L table, R table)."""
    free = [c for c in range(1, 256) if c != 10 and not 32 <= c <= 126]
    L, R = [0] * 256, [0] * 256
    depth = [0] * 256
    data = b''.join(pages_bytes)
    try:
        import numpy as np
    except ImportError:
        np = None
    for code in free:
        if np is not None:
            a = np.frombuffer(data, dtype=np.uint8).astype(np.int32)
            k = a[:-1] * 256 + a[1:]
            k = k[(a[:-1] != 0) & (a[1:] != 0)]      # never pair across pages
            cnt = np.bincount(k, minlength=65536)
            best = int(cnt.argmax()); n = int(cnt[best])
            while n >= 4 and max(depth[best >> 8], depth[best & 255]) + 1 > max_depth:
                cnt[best] = 0; best = int(cnt.argmax()); n = int(cnt[best])
        else:
            from collections import Counter
            c = Counter(x for x in zip(data, data[1:]) if x[0] and x[1]
                        and max(depth[x[0]], depth[x[1]]) < max_depth)
            if not c: break
            (l, r), n = c.most_common(1)[0]; best = l * 256 + r
        if n < 4: break
        l, r = best >> 8, best & 255
        L[code], R[code] = l, r
        depth[code] = max(depth[l], depth[r]) + 1
        data = data.replace(bytes([l, r]), bytes([code]))
    out = data.split(b'\0')[:-1]
    return [x + b'\0' for x in out], bytes(L), bytes(R)

def build(template, pages, title='', author='', cover=None):
    rom = bytearray(template[:DATA_BANK * BANK].ljust(DATA_BANK * BANK, b'\xff'))
    plain = ['\n'.join(l.rstrip() for l in pg).encode('ascii') + b'\0' for pg in pages]
    enc, L, R = bpe(plain)
    # page index (4 bytes/page) from bank 3, then compressed pages
    index_banks = (len(pages) * 4 + BANK - 1) // BANK
    pos = (DATA_BANK + 1 + index_banks) * BANK        # linear ROM address of text
    index, text = bytearray(), bytearray()
    for e in enc:
        if pos // BANK != (pos + len(e) - 1) // BANK:   # keep each page in one bank
            pad = BANK - pos % BANK
            text += b'\xff' * pad; pos += pad
        index += (pos // BANK).to_bytes(2, 'little') + (0x4000 + pos % BANK).to_bytes(2, 'little')
        text += e; pos += len(e)
    book_id = zlib.crc32(b''.join(plain) + title.encode('utf-8', 'replace')).to_bytes(4, 'little')
    hdr = bytearray(b'BOOK' + len(pages).to_bytes(2, 'little') + bytes([1 if cover else 0, 6]) + book_id)
    hdr = hdr.ljust(16, b'\0') + title_block(title, author)
    hdr = hdr.ljust(0x100, b'\0') + (cover or b'')
    hdr = hdr.ljust(0x2000, b'\0') + L + R
    rom += hdr.ljust(BANK, b'\0') + index.ljust(index_banks * BANK, b'\xff') + text
    size, code = 0x8000, 0
    while size < len(rom): size *= 2; code += 1
    if size > 8 * 1024 * 1024: sys.exit('book too big for 8MB MBC5')
    rom = rom.ljust(size, b'\xff')
    rom[0x147], rom[0x148], rom[0x149] = 0x1B, code, 0x02   # MBC5+RAM+BATT, 8KB RAM
    c = 0
    for b in rom[0x134:0x14D]: c = (c - b - 1) & 0xFF
    rom[0x14D] = c
    g = (sum(rom) - rom[0x14E] - rom[0x14F]) & 0xFFFF
    rom[0x14E:0x150] = g.to_bytes(2, 'big')
    build.stats = (sum(map(len, plain)), len(text))
    return rom

def decode_check(enc, L, R):
    out = bytearray()
    def ex(c):
        if L[c]: ex(L[c]); ex(R[c])
        else: out.append(c)
    for c in enc: ex(c)
    return bytes(out)

def split_header(text):
    """If text starts 'Title' [blank] 'by Author', return (title, author, rest)."""
    ls = text.replace('\r\n', '\n').split('\n')
    nb = [i for i, l in enumerate(ls[:6]) if l.strip()]
    if len(nb) >= 2 and ls[nb[1]].strip().lower().startswith('by '):
        return ls[nb[0]].strip(), ls[nb[1]].strip()[3:], '\n'.join(ls[nb[1] + 1:])
    return None, None, text

def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser()
    ap.add_argument('book')
    ap.add_argument('-o', '--out')
    ap.add_argument('-t', '--template', default=os.path.join(here, 'reader.gb'))
    ap.add_argument('--title')
    ap.add_argument('--author')
    ap.add_argument('--cover', help='cover image (jpg/png)')
    ap.add_argument('--no-cover', action='store_true')
    a = ap.parse_args()
    raw = open(a.book, 'rb').read()
    try: text = raw.decode('utf-8-sig')
    except UnicodeDecodeError: text = raw.decode('cp1252', 'replace')
    t, au, rest = split_header(text)
    if t: text = rest
    title = a.title or t or os.path.splitext(os.path.basename(a.book))[0]
    author = a.author or au or ''
    bad = sorted({c for c in text if to_ascii(c) == '?' and c not in '?\r'})
    if bad:
        print('unmapped characters shown as ?: ' + ' '.join('U+%04X' % ord(c) for c in bad))
    pages = layout(text)
    rom = bytearray(open(a.template, 'rb').read())
    rom[0x134:0x143] = to_ascii(title).upper().encode()[:15].ljust(15, b'\0')
    cover_path = a.cover
    if not cover_path and not a.no_cover:
        found = sorted(glob.glob(glob.escape(os.path.splitext(a.book)[0]) + '.cover.*'))
        cover_path = found[0] if found else None
    cover = None
    if cover_path and not a.no_cover:
        try:
            cover = cover_tiles(cover_path)
        except ImportError:
            print('Pillow not installed - no cover (pip install pillow)')
    rom = build(rom, pages, title, author, cover)
    out = a.out or os.path.splitext(a.book)[0] + '.gb'
    open(out, 'wb').write(rom)
    raw, comp = build.stats
    print(f'text {raw // 1024} KB -> {comp // 1024} KB compressed ({100 * comp // raw}%)')
    print(f'{title!r} by {author or "?"}: {len(pages)} pages, '
          f'{"cover, " if cover else ""}{len(rom)//1024} KB -> {out}')

if __name__ == '__main__':
    main()
