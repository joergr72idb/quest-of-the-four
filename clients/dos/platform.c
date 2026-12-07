/* Quest of the Four - DOS client (IBM PC/AT, CGA, FujiNet on COM1): screen, keyboard, joystick,
 * clock.
 *
 * The screen is CGA's 40x25 colour text mode (BIOS mode 1) with the blink bit turned into a fourth
 * background bit, so every character cell has one of 16 foreground and 16 background colours.
 * The client writes straight into the video memory at B800:0000: a word per cell, the character
 * (IBM PC character set, code page 437) and its colours. 40 columns on CGA do not snow.
 * A map cell is two characters: the tile's two characters on its background colour; a figure
 * keeps the tile's background and draws its own characters over it.
 *
 * Input: the keyboard through the BIOS (INT 16h), the arrow keys step; a joystick on the game port
 * (port 201h), if one answers at the start: centre measured then, fire = button A.
 */
#include <stdlib.h>
#include <string.h>
#include <dos.h>
#include <conio.h>
#include <bios.h>
#include "fujinet-network.h"
#include "platform.h"
#include "quest_platform.h"

/* CGA colours */
enum { BLACK, BLUE, GREEN, CYAN, RED, MAGENTA, BROWN, LGREY, DGREY, LBLUE, LGREEN, LCYAN, LRED,
       LMAGENTA, YELLOW, WHITE };
#define CELL(ch, fg, bg) ((unsigned short)(((bg) << 12) | ((fg) << 8) | (unsigned char)(ch)))
#define TEXT_ATTR (WHITE)                       /* white on black */

unsigned short __far *plat_screen = (unsigned short __far *)MK_FP(0xB800, 0);
unsigned short __far *plat_rowp;

/* the tiles: two characters each, on the tile's background (index = tile ID) */
unsigned short plat_tl[16] = {
    CELL(0x22, LGREEN, GREEN),                  /* grass: tufts */
    CELL(0xB1, LGREY, DGREY),                   /* wall: stone */
    CELL(0xF7, LCYAN, CYAN),                    /* swamp: water */
    CELL(0x06, BLACK, GREEN),                   /* forest: dark trees */
    CELL(0x1E, LGREY, GREEN),                   /* mountain: grey peak, ... */
    CELL(0x28, LCYAN, BLUE),                    /* moongate: ( ) */
    CELL(0x7F, YELLOW, GREEN),                  /* shrine: a little temple */
    CELL(0xDC, LMAGENTA, CYAN),                 /* altar */
    CELL(0xB0, LRED, RED),                      /* home floor house 1 .. 4 */
    CELL(0xB0, LBLUE, BLUE),
    CELL(0xB0, LGREEN, GREEN),
    CELL(0xB0, YELLOW, BROWN),
    CELL('?', WHITE, BLACK), CELL('?', WHITE, BLACK), CELL('?', WHITE, BLACK),
    CELL('?', WHITE, BLACK)                     /* unknown */
};
unsigned short plat_tr[16] = {
    CELL(0x2C, LGREEN, GREEN),
    CELL(0xB1, LGREY, DGREY),
    CELL(0x7E, LCYAN, CYAN),
    CELL(0x06, BLACK, GREEN),
    CELL(0x1E, WHITE, GREEN),                   /* ... the next one with snow */
    CELL(0x29, LCYAN, BLUE),
    CELL(0xFA, YELLOW, GREEN),
    CELL(0xDC, LMAGENTA, CYAN),
    CELL(0xB0, LRED, RED),
    CELL(0xB0, LBLUE, BLUE),
    CELL(0xB0, LGREEN, GREEN),
    CELL(0xB0, YELLOW, BROWN),
    CELL('?', WHITE, BLACK), CELL('?', WHITE, BLACK), CELL('?', WHITE, BLACK),
    CELL('?', WHITE, BLACK)
};
static const unsigned char house_fg[4] = { LRED, LBLUE, LGREEN, YELLOW };

static int old_mode = -1;
static unsigned char cur_row, cur_col;          /* the connect screen's console */

/* ---- set-up ---- */

static void restore(void)
{
    union REGS r;

    if (old_mode >= 0) {
        r.h.ah = 0x00;
        r.h.al = (unsigned char)old_mode;
        int86(0x10, &r, &r);                    /* the old mode, a cleared screen */
    }
}

unsigned char plat_init(void)
{
    union REGS r;

    if (network_init() != FN_ERR_OK)
        return 0;
    r.h.ah = 0x0F;                              /* the current video mode */
    int86(0x10, &r, &r);
    old_mode = r.h.al;
    r.h.ah = 0x00;
    r.h.al = 0x01;                              /* 40x25 colour text */
    int86(0x10, &r, &r);
    /* CGA mode control: 40 columns, text, colour, video on, no blinking - bit 7 of a colour
       byte is then a background bit (16 backgrounds). The BIOS keeps a copy at 0040:0065. */
    outp(0x3D8, 0x08);
    *(unsigned char __far *)MK_FP(0x40, 0x65) = 0x08;
    r.h.ah = 0x01;
    r.w.cx = 0x2000;                            /* no cursor */
    int86(0x10, &r, &r);
    atexit(restore);
    plat_clear();
    return 1;
}

/* the BIOS timer, 18.2 ticks a second since midnight (0040:006C) */
unsigned int plat_clock(void)
{
    return *(volatile unsigned int __far *)MK_FP(0x40, 0x6C);
}

/* ---- the connect screen ---- */

void plat_clear(void)
{
    unsigned short __far *p = plat_screen;
    unsigned int i;

    for (i = 0; i < 40 * 25; ++i)
        *p++ = CELL(' ', TEXT_ATTR, BLACK);
    cur_row = cur_col = 0;
}

static void newline(void)
{
    cur_col = 0;
    if (++cur_row == 25) {                      /* scroll up one row */
        _fmemmove(plat_screen, plat_screen + 40, 24 * 40 * 2);
        PLAT_ROW(24);
        for (cur_col = 0; cur_col < 40; ++cur_col)
            plat_rowp[cur_col] = CELL(' ', TEXT_ATTR, BLACK);
        cur_col = 0;
        cur_row = 24;
    }
}

void plat_print(const char *s)
{
    for (; *s; ++s) {
        if (*s == '\n') {
            newline();
            continue;
        }
        plat_screen[cur_row * 40 + cur_col] = CELL(*s, TEXT_ATTR, BLACK);
        if (++cur_col == 40)
            newline();
    }
}

void plat_wait_key(void)
{
    union REGS r;

    r.h.ah = 0x00;
    int86(0x16, &r, &r);
}

/* ---- the game screen ---- */

void plat_game_screen(void)
{
    plat_clear();
}

void plat_text(unsigned char row, unsigned char col, const char *s, unsigned char width)
{
    unsigned short __far *p = plat_screen + row * 40 + col;

    while (width && col < 40) {
        *p++ = CELL(*s ? *s++ : ' ', TEXT_ATTR, BLACK);
        --width;
        ++col;
    }
}

void plat_divider(unsigned char row)
{
    unsigned short __far *p = plat_screen + row * 40;
    unsigned char i;

    for (i = 0; i < 40; ++i)
        *p++ = CELL(0xC4, LGREY, BLACK);
}

/* a tile with flags (our own home floor) or outside the table (outside the map) */
void plat_tile_slow(unsigned char x, unsigned char tile, unsigned char flags)
{
    unsigned short l, r;

    if (tile == 0xFF)
        l = r = CELL(' ', BLACK, BLACK);
    else {
        l = plat_tl[tile & 15];
        r = plat_tr[tile & 15];
        if (flags & CELL_OWN) {                 /* our own home floor: denser, white */
            l = (l & 0xF000) | (WHITE << 8) | 0xB2;
            r = (r & 0xF000) | (WHITE << 8) | 0xB2;
        }
    }
    plat_rowp[x << 1] = l;
    plat_rowp[(x << 1) + 1] = r;
}

void plat_cell(unsigned char row, unsigned char x, unsigned char tile,
               unsigned char kind, unsigned char id, unsigned char flags)
{
    unsigned short bg;
    unsigned short l, r;
    unsigned char fg;

    PLAT_ROW(row);
    if (kind == K_NONE) {
        plat_tile_slow(x, tile, flags);
        return;
    }
    bg = tile < 16 ? plat_tl[tile] & 0xF000 : 0;    /* figures stand on the tile's colour */
    fg = id >= 1 && id <= 4 ? house_fg[id - 1] : WHITE;
    switch (kind) {
    case K_PLAYER:
    case K_BOUNTY:                              /* hero + number (or '!' with a bounty) */
        l = bg | (fg << 8) | (flags & CELL_OWN ? 0x01 : 0x02);
        if (flags & CELL_CORE)                  /* carries the core: the core instead of the number */
            r = bg | (YELLOW << 8) | 0x04;
        else if (flags & CELL_OWN)              /* our own: the number inverse */
            r = (WHITE << 12) | (BLACK << 8) | (kind == K_BOUNTY ? '!' : '0' + id);
        else
            r = bg | (WHITE << 8) | (kind == K_BOUNTY ? '!' : '0' + id);
        break;
    case K_AWAY:                                /* connection gone: number + z */
        l = bg | (DGREY << 8) | ('0' + id);
        r = bg | (DGREY << 8) | 'z';
        break;
    case K_CORE:                                /* a diamond; sealed on the altar: magenta */
        fg = tile == TILE_ALTAR ? LMAGENTA : YELLOW;
        l = bg | (fg << 8) | 0x04;
        r = bg | (fg << 8) | 0x04;
        break;
    case K_ORC:      l = bg | (LGREEN << 8) | 0xEA;   r = bg | (BROWN << 8) | '/';   break;
    case K_SKELETON: l = bg | (WHITE << 8) | 0x01;    r = bg | (LGREY << 8) | 0xC5;  break;
    case K_DRAGON:   l = bg | (LRED << 8) | 0x15;     r = bg | (YELLOW << 8) | '~';  break;
    case K_PHANTOM:  l = bg | (LCYAN << 8) | 0xE8;    r = bg | (LGREY << 8) | 0xB0;  break;
    default:         l = r = CELL('?', WHITE, BLACK);                                break;
    }
    plat_rowp[x << 1] = l;
    plat_rowp[(x << 1) + 1] = r;
}

/* ---- input ---- */

unsigned char plat_key(void)
{
    unsigned short k;
    unsigned char c;

    /* INT 16h: function 1 says "a key is waiting" in the zero flag, which int86() does not
       return - _bios_keybrd() does */
    if (!_bios_keybrd(_KEYBRD_READY))
        return 0;
    k = _bios_keybrd(_KEYBRD_READ);
    switch (k >> 8) {                           /* scan code */
    case 0x48: return QK_UP;
    case 0x50: return QK_DOWN;
    case 0x4B: return QK_LEFT;
    case 0x4D: return QK_RIGHT;
    }
    c = (unsigned char)k;
    if (c >= 'a' && c <= 'z')
        c -= 32;
    switch (c) {
    case 'Q': case 'P': case 'Y': case 'N': case 'X': case '1': case '2': case '3': case '4':
        return c;
    case 27:                                    /* Esc quits too */
        return QK_QUIT;
    }
    return 0;
}

/* The game port: write anything to 201h, then bits 0 (x) and 1 (y) stay 1 for a time that grows
   with the stick's position. Counting the loop gives a number; the centre is measured once. */
static unsigned int jx0, jy0;
static unsigned char joy_ok = 2;                /* 2 = not tested yet */

static void joy_read(unsigned int *x, unsigned int *y)
{
    unsigned int n = 0, xs = 0, ys = 0;
    unsigned char v;

    _disable();
    outp(0x201, 0);
    do {
        v = inp(0x201);
        if (v & 1) ++xs;
        if (v & 2) ++ys;
    } while ((v & 3) && ++n < 3000);
    _enable();
    *x = xs;
    *y = ys;
}

static void joy_test(void)
{
    joy_read(&jx0, &jy0);
    /* nothing on the port: the bits never go 1 (or never go 0) */
    joy_ok = jx0 > 5 && jx0 < 2900 && jy0 > 5 && jy0 < 2900;
}

unsigned char plat_stick(void)
{
    unsigned int x, y;

    if (joy_ok == 2)
        joy_test();
    if (!joy_ok)
        return 0;
    joy_read(&x, &y);
    if (y < jy0 / 2) return QK_UP;
    if (y > jy0 + jy0 / 2) return QK_DOWN;
    if (x < jx0 / 2) return QK_LEFT;
    if (x > jx0 + jx0 / 2) return QK_RIGHT;
    return 0;
}

unsigned char plat_fire(void)
{
    if (joy_ok != 1)
        return 0;
    return !(inp(0x201) & 0x10);                /* button A, 0 while pressed */
}
