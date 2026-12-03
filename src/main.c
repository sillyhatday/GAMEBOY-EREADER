// GB eBook Reader - template ROM (MBC5+RAM+BATT)
#define VERSION "0.6"
//
// Screen: full 160x144 bitmap via a mid-frame tile-data switch (LY 72).
// Font: Spleen 5x8 in 5px cells, 10px line pitch = 32 cols x 13 lines + status.
// ROM bank 1: pre-shifted font tables (patched in by mkfont.py).
// ROM bank 2: book header, optional cover, BPE pair tables (see pack.py).
// Bank 3+: page index (4 bytes/page: bank, addr), then BPE-compressed pages.
#include <gb/gb.h>
#include <stdint.h>
#include <string.h>

#define COLS 32
#define TEXT_LINES 13
#define LINE_H 10
#define TOP 2
#define FONT_BANK 1
#define DATA_BANK 2
#define INDEX_BANK 3
#define PAGE_BYTES (COLS * TEXT_LINES)
#define BPE_L ((const uint8_t *)0x6000)   // in DATA_BANK: left/right halves of
#define BPE_R ((const uint8_t *)0x6100)   // each pair code (L[c]==0: literal)

// Page-turn sound (channel 4 noise). Swap these to change the sound.
#define SND_NR41 0x00
#define SND_NR42 0xA1     // start vol 10, fade out quickly
#define SND_NR43 0x31     // noise "shh"
#define SND_NR44 0x80     // trigger

extern uint8_t *rl_text, *rl_dA, *rl_dB;
extern uint8_t rl_nA, rl_nB;
void render_line(void);
void copy_vram(void);
void bpe_decode(void);
extern uint8_t *bd_end;

uint8_t vbuf[6144];               // image of VRAM 0x8000-0x97FF
uint8_t page_text[PAGE_BYTES];
uint8_t comp_buf[448];
static uint8_t line_buf[COLS];
static uint16_t page_count;
static uint16_t cur_page;
static uint8_t has_cover;
static uint8_t book_id[4];
static uint8_t title[3][COLS];    // 2 title lines + author line, pre-centred by pack.py
static uint8_t opt_sound = 1, opt_wipe = 1;

// ---- cart RAM (SRAM/FRAM at 0xA000): bookmark + settings ----
// 0 "GBRS" | 4 book id | 8 page lo,hi | 10 check | 11 settings | 12 ~settings | 13 0xA5
#define SAVE ((volatile uint8_t *)0xA000)

static uint8_t save_sum(uint8_t p_lo, uint8_t p_hi) {
    return (uint8_t)(0x5A ^ book_id[0] ^ book_id[1] ^ book_id[2] ^ book_id[3] ^ p_lo ^ p_hi);
}

static void ram_on(void)  { *(volatile uint8_t *)0x4000 = 0; *(volatile uint8_t *)0x0000 = 0x0A; }
static void ram_off(void) { *(volatile uint8_t *)0x0000 = 0x00; }

static void save_settings(void) {
    uint8_t f = (opt_sound ? 1 : 0) | (opt_wipe ? 2 : 0);
    ram_on();
    SAVE[11] = f; SAVE[12] = ~f; SAVE[13] = 0xA5;
    ram_off();
}

static void save_all(void) {
    uint8_t lo = (uint8_t)cur_page, hi = (uint8_t)(cur_page >> 8);
    save_settings();
    ram_on();
    SAVE[0] = 'G'; SAVE[1] = 'B'; SAVE[2] = 'R'; SAVE[3] = 'S';
    SAVE[4] = book_id[0]; SAVE[5] = book_id[1]; SAVE[6] = book_id[2]; SAVE[7] = book_id[3];
    SAVE[8] = lo; SAVE[9] = hi; SAVE[10] = save_sum(lo, hi);
    ram_off();
}

// Loads settings; returns saved page + 1, or 0 if no valid bookmark for this book.
static uint16_t load_save(void) {
    uint16_t r = 0;
    uint8_t lo, hi;
    ram_on();
    if (SAVE[13] == 0xA5 && (uint8_t)~SAVE[11] == SAVE[12]) {
        opt_sound = SAVE[11] & 1; opt_wipe = (SAVE[11] >> 1) & 1;
    }
    if (SAVE[0] == 'G' && SAVE[1] == 'B' && SAVE[2] == 'R' && SAVE[3] == 'S') {
        lo = SAVE[8]; hi = SAVE[9];
        if (SAVE[4] == book_id[0] && SAVE[5] == book_id[1] && SAVE[6] == book_id[2] &&
            SAVE[7] == book_id[3] && SAVE[10] == save_sum(lo, hi)) {
            r = lo | (hi << 8);
            r = (r < page_count) ? r + 1 : 0;
        }
    }
    ram_off();
    return r;
}

static void rom_bank(uint16_t b) {
    *(volatile uint8_t *)0x2000 = (uint8_t)b;
    *(volatile uint8_t *)0x3000 = (uint8_t)(b >> 8);
}

// ---- split-screen tile data switch ----
static void vbl_isr(void) { LCDC_REG |= LCDCF_BG8000; }
static void lcd_isr(void) {
    while (STAT_REG & 3) ;        // wait for HBlank of line 71
    LCDC_REG &= ~LCDCF_BG8000;
}

// Tile rows 0-8: tiles 0-179 at 0x8000 (LCDC.4=1).
// Rows 9-14: 0x9000+ (signed ids 0-119); rows 15-17: 0x8B40+ (ids 180-239).
static uint16_t row_base(uint8_t ty) {
    if (ty < 9) return ty * 320;
    if (ty < 15) return 0x1000 + (ty - 9) * 320;
    return 0x0B40 + (ty - 15) * 320;
}

static void setup_screen(void) {
    uint8_t r, c, t;
    DISPLAY_OFF;
    for (r = 0; r < 18; r++)
        for (c = 0; c < 20; c++) {
            if (r < 9) t = r * 20 + c;
            else if (r < 15) t = (r - 9) * 20 + c;
            else t = 180 + (r - 15) * 20 + c;
            *(uint8_t *)(0x9800 + r * 32 + c) = t;
        }
    BGP_REG = 0xE4;
    SCX_REG = 0; SCY_REG = 0;
    LYC_REG = 71;
    STAT_REG = STATF_LYC;
    disable_interrupts();
    add_VBL(vbl_isr);
    add_LCD(lcd_isr);
    set_interrupts(VBL_IFLAG | LCD_IFLAG);
    enable_interrupts();
    memset(vbuf, 0, sizeof vbuf);
}

// Render 32 chars (WRAM) as text line n (0-13). Font bank must be mapped.
static void draw_line(uint8_t n, const uint8_t *s) {
    uint8_t y = TOP + n * LINE_H, ty = y >> 3, off = y & 7;
    rl_text = (uint8_t *)s;
    rl_dA = vbuf + row_base(ty) + off * 2;
    rl_nA = 8 - off;
    rl_dB = vbuf + row_base(ty + 1);
    rl_nB = LINE_H - rl_nA;
    render_line();
}

static uint8_t num(uint8_t *d, uint16_t v) {
    uint8_t tmp[5], k = 0, n = 0;
    do { tmp[k++] = '0' + v % 10; v /= 10; } while (v);
    while (k) d[n++] = tmp[--k];
    return n;
}

static void blit(void) {
    DISPLAY_OFF;                  // waits for VBlank
    copy_vram();
    LCDC_REG |= LCDCF_BG8000 | LCDCF_BGON;
    DISPLAY_ON;
}

// Copy vbuf to VRAM with the LCD on, one 8px tile column at a time.
// dir 0: right-to-left (next page), 1: left-to-right (previous page).
static void wipe(uint8_t dir) {
    uint8_t i, tx, ty;
    uint16_t o;
    for (i = 0; i < 20; i++) {
        tx = dir ? i : 19 - i;
        for (ty = 0; ty < 18; ty++) {
            o = row_base(ty) + tx * 16;
            set_data((uint8_t *)(0x8000 + o), vbuf + o, 16);
        }
    }
}

static void page_sound(void) {
    NR52_REG = 0x80;
    NR50_REG = 0x77;
    NR51_REG |= 0x88;
    NR41_REG = SND_NR41;
    NR42_REG = SND_NR42;
    NR43_REG = SND_NR43;
    NR44_REG = SND_NR44;
}

static void wait_release(void) {
    while (joypad()) wait_vbl_done();
}

static uint8_t wait_press(void) {
    uint8_t j;
    wait_release();
    while (!(j = joypad())) wait_vbl_done();
    return j;
}

// Write up to COLS chars of s as text line n (font bank must be mapped).
static void put(uint8_t n, const char *s) {
    uint8_t i = 0;
    memset(line_buf, ' ', COLS);
    while (i < COLS && s[i]) { line_buf[i] = s[i]; i++; }
    draw_line(n, line_buf);
}

// Fetch and BPE-decode page p into page_text (32x13 grid, space padded).
static void load_page(uint16_t p) {
    uint32_t lin = (uint32_t)p * 4;
    const uint8_t *e, *src;
    uint8_t *d, *end = page_text + PAGE_BYTES;
    uint16_t bank, addr, i;

    rom_bank(INDEX_BANK + (uint16_t)(lin >> 14));
    e = (const uint8_t *)(0x4000 + ((uint16_t)lin & 0x3FFF));
    bank = e[0] | (e[1] << 8);
    addr = e[2] | (e[3] << 8);
    rom_bank(bank);
    src = (const uint8_t *)addr;
    for (i = 0; i < sizeof comp_buf - 1 && (comp_buf[i] = src[i]) != 0; i++) ;
    comp_buf[i] = 0;

    rom_bank(DATA_BANK);
    bpe_decode();
    d = bd_end;
    while (d < end) *d++ = ' ';
}

// dir: 0 = no effect (from menu), 1 = forward, 2 = back
static void show_page(uint8_t dir) {
    uint8_t line, n, status[12];
    const uint8_t *s;
    load_page(cur_page);

    n = num(status, cur_page + 1);
    status[n++] = '/';
    n += num(status + n, page_count);
    memset(line_buf, ' ', COLS - n);
    memcpy(line_buf + COLS - n, status, n);

    rom_bank(FONT_BANK);
    for (line = 0, s = page_text; line < TEXT_LINES; line++, s += COLS) draw_line(line, s);
    draw_line(TEXT_LINES, line_buf);
    if (dir && opt_sound) page_sound();
    if (dir && opt_wipe) wipe(dir == 2);
    else blit();
    save_all();
}

static void show_cover(void) {
    rom_bank(DATA_BANK);
    memcpy(vbuf, (const uint8_t *)0x4100, sizeof vbuf);
    blit();
    wait_press();
}

// Title menu. Returns with cur_page set.
enum { M_RESUME, M_START, M_COVER, M_SOUND, M_WIPE };

static void menu(void) {
    uint16_t saved = load_save();
    uint8_t items[5], ni = 0, sel = 0, i, n, j, it;
    char buf[COLS + 1];
    if (saved) items[ni++] = M_RESUME;
    items[ni++] = M_START;
    if (has_cover) items[ni++] = M_COVER;
    items[ni++] = M_SOUND;
    items[ni++] = M_WIPE;
    while (1) {
        memset(vbuf, 0, sizeof vbuf);
        rom_bank(FONT_BANK);
        draw_line(1, title[0]);
        draw_line(2, title[1]);
        draw_line(4, title[2]);
        for (i = 0; i < ni; i++) {
            it = items[i];
            memset(buf, 0, sizeof buf);
            buf[1] = (i == sel) ? '>' : ' ';
            buf[0] = buf[2] = ' ';
            if (it == M_RESUME) {
                memcpy(buf + 3, "Resume  (page ", 14);
                n = 17 + num((uint8_t *)buf + 17, saved);
                memcpy(buf + n, " of ", 4); n += 4;
                n += num((uint8_t *)buf + n, page_count);
                buf[n] = ')';
            } else if (it == M_START) strcpy(buf + 3, "Start from the beginning");
            else if (it == M_COVER) strcpy(buf + 3, "View cover");
            else if (it == M_SOUND) strcpy(buf + 3, opt_sound ? "Page sound:  On" : "Page sound:  Off");
            else strcpy(buf + 3, opt_wipe ? "Page wipe:   On" : "Page wipe:   Off");
            put(6 + i + (it >= M_SOUND), buf);
        }
        put(13, " A: select  START in book: menu");
        put(0, "                            v" VERSION);
        blit();
        j = wait_press();
        if (j & J_UP) { sel = sel ? sel - 1 : ni - 1; continue; }
        if (j & J_DOWN) { sel = (sel + 1) % ni; continue; }
        if (!(j & (J_A | J_START | J_LEFT | J_RIGHT))) continue;
        it = items[sel];
        if (it == M_SOUND) { opt_sound ^= 1; save_settings(); if (opt_sound) page_sound(); }
        else if (it == M_WIPE) { opt_wipe ^= 1; save_settings(); }
        else if (it == M_COVER) { if (j & (J_A | J_START)) show_cover(); }
        else if (j & (J_A | J_START)) break;
    }
    cur_page = items[sel] == M_RESUME ? saved - 1 : 0;
    memset(vbuf, 0, sizeof vbuf);
    wait_release();
}

void main(void) {
    const uint8_t *h = (const uint8_t *)0x4000;
    setup_screen();
    rom_bank(DATA_BANK);
    if (h[0] != 'B' || h[1] != 'O' || h[2] != 'O' || h[3] != 'K' || h[7] != 6) {
        rom_bank(FONT_BANK);
        put(5, "   GB eBook Reader v" VERSION);
        put(7, "  No book in ROM - use pack.py");
        put(8, "   (from the same version)");
        blit();
        while (1) wait_vbl_done();
    }
    page_count = h[4] | (h[5] << 8);
    has_cover = h[6] & 1;
    memcpy(book_id, h + 8, 4);
    memcpy(title, h + 16, sizeof title);

    if (has_cover) show_cover();
    menu();
    show_page(0);
    while (1) {
        uint8_t j = joypad();
        if ((j & (J_RIGHT | J_A)) && cur_page + 1 < page_count) { cur_page++; show_page(1); }
        else if ((j & (J_LEFT | J_B)) && cur_page > 0) { cur_page--; show_page(2); }
        else if (j & J_START) { wait_release(); menu(); show_page(0); }
        else { wait_vbl_done(); continue; }
        while (joypad() & (J_RIGHT | J_A | J_LEFT | J_B)) wait_vbl_done();
    }
}
