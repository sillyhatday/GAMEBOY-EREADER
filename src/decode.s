; BPE page decoder for GB eBook Reader.
; In:  _comp_buf  0-terminated BPE-coded page (WRAM)
;      pair tables mapped at 0x6000 (left) / 0x6100 (right); left==0 = literal
; Out: _page_text filled with 32-col lines ('\n' pads the line with spaces);
;      _bd_end = first unwritten byte (C pads the rest).
; Pending right halves are kept on the CPU stack (depth limited by pack.py).
    .module decode
    .globl _comp_buf, _page_text, _bpe_decode, _bd_end
    .area _DATA
_bd_end:: .ds 2
_bd_src:  .ds 2
    .area _CODE

COLS = 32

_bpe_decode::
    ld  hl,#_comp_buf
    ld  a,l
    ld  (_bd_src),a
    ld  a,h
    ld  (_bd_src+1),a
    ld  hl,#_page_text
    ld  b,#COLS
    xor a
    push af                 ; sentinel (A = 0)
bd_next:
    ld  a,(_bd_src)
    ld  e,a
    ld  a,(_bd_src+1)
    ld  d,a
    ld  a,(de)
    inc de
    ld  c,a
    ld  a,e
    ld  (_bd_src),a
    ld  a,d
    ld  (_bd_src+1),a
    ld  a,c
    or  a
    jr  z,bd_done
bd_sym:
    ld  e,a
    ld  d,#0x60
    ld  a,(de)              ; left half
    or  a
    jr  z,bd_lit
    ld  c,a
    inc d
    ld  a,(de)              ; right half -> stack
    push af
    ld  a,c
    jr  bd_sym
bd_lit:
    ld  a,e
    cp  #10
    jr  z,bd_nl
    inc b
    dec b
    jr  z,bd_pop            ; line full: drop
    ld  (hl+),a
    dec b
bd_pop:
    pop af
    or  a
    jr  nz,bd_sym
    push af                 ; sentinel back, fetch next source byte
    jr  bd_next
bd_nl:
    ld  a,#0x20
bd_pad:
    inc b
    dec b
    jr  z,bd_nl_end
    ld  (hl+),a
    dec b
    jr  bd_pad
bd_nl_end:
    ld  b,#COLS
    jr  bd_pop
bd_done:
    pop af                  ; sentinel
    ld  a,l
    ld  (_bd_end),a
    ld  a,h
    ld  (_bd_end+1),a
    ret
