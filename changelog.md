v0.6  2026-12-02
  - BPE text compression (unused byte values become pair codes; asm
    decoder in decode.s). Wuthering Heights: 632KB text -> 351KB,
    ROM 1MB -> 512KB. Page index table keeps every page directly addressable.
  - Page-turn wipe: next page wipes in right-to-left, previous page
    left-to-right (tile column at a time, LCD on - no blank flash).
  - Page-turn sound: short noise burst on channel 4 (SND_* defines in main.c).
  - Menu: View cover, Page sound On/Off, Page wipe On/Off. Settings saved in
    cart RAM and kept when a different book is flashed.
  - Template refuses books packed by an older pack.py (header format byte).
  - pack.py uses numpy if available (fast); pure-Python fallback is slower.

v0.5  2026-12-02
  - Bookmark saved to cart RAM (SRAM/FRAM) on every page turn.
    Header is now MBC5+RAM+BATTERY (0x1B), 8KB RAM. Saves are tied to
    the book (CRC32 id), so a different book on the cart starts fresh.
  - Title menu: "Resume (page N of M)" / "Start from the beginning".
    START while reading returns to the menu.
  - Optional cover: shown at power-on, any button continues. Fitted to
    160x144 and Floyd-Steinberg dithered to the 4 GB greys.
  - epub2txt.py saves the EPUB cover as book.cover.jpg/.png.
  - pack.py: picks up book.cover.* automatically (--cover / --no-cover),
    reads title/author from the .txt's first lines (--title / --author).
    Covers need Pillow.
  - pack.py and reader.gb v0.5 must be used together (new header layout).

v0.4  2026-12-02
  - New epub2txt.py: converts a DRM-free EPUB to a clean .txt (spine order,
    skips cover/title/licence pages, chapter headings, blank-line paragraphs).
  - pack.py: two or more blank lines start a new page (chapters start on a
    fresh page).
  - pack.py: long dashes (U+2015, U+2E3A, U+2E3B) mapped to hyphens.

v0.3  2026-11-30
  - pack.py: fixed Windows (CRLF) line endings showing as '?' at every line end.
  - pack.py: invisible characters (word joiner, zero-width space, BOM) removed.
  - pack.py: hard-wrapped text with no blank lines is re-joined into
    paragraphs (a short line ends a paragraph; "word-" + "word" joined).
  - pack.py: lists any characters it couldn't map (shown as '?').

v0.2  2026-11-30
  - Larger font: Spleen 5x8 (4px glyphs) replaces 3px font.
  - 32 cols x 13 lines (was 40 x 17), 10px line spacing.
  - Font tables pre-shifted and stored in ROM bank 1; new asm renderer.
  - Version shown on the template's "No book" screen.
  - Page turn ~8 frames render + ~2 frames blank.

v0.1  2026-11-30
  - First version: 3x8 font, 40 cols x 17 lines, page back/forward.
