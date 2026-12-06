/* Quest of the Four - C64 client: screen, font, colours, joystick, keyboard, clock.
 *
 * Memory: the program is linked below $C000 (Makefile: __HIMEM__), and the VIC looks at bank 3:
 * screen at $C000, font at $C800. The font is a RAM copy of the character ROM's upper case /
 * graphics set, with the theme's tiles in characters $40-$5F (the same 8x8 bitmaps as on the
 * Atari: tools/tiles2atari.py -> build/tiles.h) and their inverse in $C0-$DF. Unlike the Atari's
 * text screen, every character cell has its own colour (colour RAM at $D800): tiles in their
 * colours, heroes in the colour of their house.
 *
 * Text: string literals are PETSCII (cc65), server texts ASCII - both upper case; scr() turns
 * either into screen codes.
 */
#include <c64.h>
#include <cbm.h>
#include <string.h>
#include "platform.h"
#include "quest_platform.h"
#include "tiles.h"

#define SCREEN    ((unsigned char *)0xC000)
#define FONT      ((unsigned char *)0xC800)
#define COLOURS   ((unsigned char *)0xD800)
#define G_UNKNOWN 0x3F          /* '?' */
#define INV       0x80

/* the C64's colours */
enum { BLACK, WHITE, RED, CYAN, PURPLE, GREEN, BLUE, YELLOW, ORANGE, BROWN, LIGHTRED,
       DARKGREY, GREY, LIGHTGREEN, LIGHTBLUE, LIGHTGREY };

/* colour of each tile ID 0x00-0x07, then of the home floors and heroes of houses 1-4 */
static const unsigned char tile_colour[8] = {
    GREEN, LIGHTGREY, LIGHTBLUE, LIGHTGREEN, GREY, CYAN, YELLOW, PURPLE
};
static const unsigned char house_colour[5] = { WHITE, LIGHTRED, LIGHTBLUE, LIGHTGREEN, YELLOW };

static unsigned char crow, ccol;        /* the cursor of the connect screen */

/* PETSCII (literals) or ASCII (server) -> screen code of the upper case set */
static unsigned char scr(unsigned char c)
{
    if (c >= 0xC1 && c <= 0xDA) return c - 0xC0;      /* PETSCII A-Z */
    if (c >= 0x40 && c <= 0x5F) return c - 0x40;      /* ASCII @ A-Z [ ] ..., PETSCII a-z */
    if (c >= 0x61 && c <= 0x7A) return c - 0x60;      /* ASCII a-z: shown upper case */
    if (c >= 0x20 && c <= 0x3F) return c;             /* space, digits, punctuation */
    return 0x20;
}

static void put(unsigned char row, unsigned char col, unsigned char code, unsigned char colour)
{
    unsigned int at = row * 40 + col;

    SCREEN[at] = code;
    COLOURS[at] = colour;
}

unsigned char plat_init(void)
{
    unsigned char i, j, port = *(unsigned char *)1;

    /* the font: copy the character ROM (visible at $D000 with I/O switched off), then the tiles.
       $01 goes back to what it was, not to the KERNAL's $37: cc65's startup switched the BASIC
       ROM off ($36), and the C stack lives in the RAM below it (found 2026-11-28: with $37 the
       first return after the copy ran into BASIC). */
    __asm__("sei");
    *(unsigned char *)1 = port & 0xFB;  /* CHAREN off: the character ROM at $D000 */
    memcpy(FONT, (void *)0xD000, 2048);
    *(unsigned char *)1 = port;
    __asm__("cli");
    for (i = 0; i < NGLYPHS; ++i)
        for (j = 0; j < 8; ++j) {
            FONT[(GLYPH_FIRST + i) * 8 + j] = glyphs[i][j];
            FONT[(GLYPH_FIRST + INV + i) * 8 + j] = ~glyphs[i][j];
        }
    /* the VIC: bank 3 ($C000-$FFFF; only bits 0-1 of $DD00, the others are the IEC bus),
       screen at +$0000, font at +$0800 */
    CIA2.pra = CIA2.pra & 0xFC;
    VIC.addr = 0x02;
    *(unsigned char *)0x0288 = 0xC0;    /* the KERNAL's idea of the screen, for safety */
    VIC.bordercolor = BLACK;
    VIC.bgcolor0 = BLACK;
    plat_clear();
    return 1;                           /* the FujiNet answers on device 16 without setup */
}

/* the KERNAL's jiffy clock at $A0-$A2, 60 per second */
unsigned int plat_clock(void)
{
    unsigned char hi, lo;


    do {
        hi = *(volatile unsigned char *)0xA1;
        lo = *(volatile unsigned char *)0xA2;
    } while (hi != *(volatile unsigned char *)0xA1);
    return (hi << 8) | lo;
}

/* ---- the connect screen ---- */

void plat_clear(void)
{
    memset(SCREEN, 0x20, 1000);
    memset(COLOURS, WHITE, 1000);
    crow = ccol = 0;
}

void plat_print(const char *s)
{
    for (; *s; ++s) {
        if (*s == '\n' || ccol == 40) {
            ccol = 0;
            if (++crow == 25) {         /* scroll the console */
                memmove(SCREEN, SCREEN + 40, 960);
                memset(SCREEN + 960, 0x20, 40);
                crow = 24;
            }
            if (*s == '\n')
                continue;
        }
        put(crow, ccol++, scr(*s), WHITE);
    }
}

void plat_wait_key(void)
{
    while (cbm_k_getin())               /* forget earlier keys */
        ;
    while (!cbm_k_getin())
        ;
}

/* ---- the game screen ---- */

void plat_game_screen(void)
{
    plat_clear();
}

void plat_text(unsigned char row, unsigned char col, const char *s, unsigned char width)
{
    unsigned char colour = row >= 22 ? LIGHTGREY : WHITE;

    while (width && col < 40) {
        put(row, col++, *s ? scr(*s++) : 0x20, colour);
        --width;
    }
}

void plat_divider(unsigned char row)
{
    unsigned char col;

    for (col = 0; col < 40; ++col)
        put(row, col, G_DIVIDER, DARKGREY);
}

void plat_cell(unsigned char row, unsigned char x, unsigned char tile,
               unsigned char kind, unsigned char id, unsigned char flags)
{
    unsigned char col = x * 2, l, r, c, inv = flags & CELL_OWN ? INV : 0;

    switch (kind) {
    case K_PLAYER:                      /* hero + number in the house colour, our own inverse */
    case K_BOUNTY:                      /* with a bounty on their head: hero + '!' */
        c = house_colour[id & 3 ? id : 4];
        put(row, col, (flags & CELL_CORE ? G_HERO_CORE : G_HERO) | inv, c);
        put(row, col + 1, (kind == K_BOUNTY ? '!' : '0' + id) | inv, kind == K_BOUNTY ? RED : c);
        return;
    case K_AWAY:                        /* connection gone: number + z, grey */
        put(row, col, '0' + id, GREY);
        put(row, col + 1, 'Z' - 0x40, GREY);
        return;
    case K_CORE:                        /* a free core is inverse, a sealed one rests on the altar
                                           (tile = the tile under the figure) - as on the Atari */
        inv = tile == TILE_ALTAR ? 0 : INV;
        l = G_CORE_L | inv;
        r = G_CORE_R | inv;
        c = ORANGE;
        break;
    case K_ORC:      l = G_ORC_L;      r = G_ORC_R;      c = GREEN;      break;
    case K_SKELETON: l = G_SKELETON_L; r = G_SKELETON_R; c = WHITE;      break;
    case K_DRAGON:   l = G_DRAGON_L;   r = G_DRAGON_R;   c = RED;        break;
    case K_PHANTOM:  l = G_PHANTOM_L;  r = G_PHANTOM_R;  c = LIGHTGREY;  break;
    case K_NONE:
        if (tile < 8) {
            static const unsigned char left[8] = {
                G_GRASS_L, G_WALL_L, G_SWAMP_L, G_FOREST_L, G_MOUNTAIN_L, G_MOONGATE_L, G_SHRINE_L, G_ALTAR_L };
            static const unsigned char right[8] = {
                G_GRASS_R, G_WALL_R, G_SWAMP_R, G_FOREST_R, G_MOUNTAIN_R, G_MOONGATE_R, G_SHRINE_R, G_ALTAR_R };
            l = left[tile];
            r = right[tile];
            c = tile_colour[tile];
        } else if (tile >= TILE_HOME && tile < TILE_HOME + 4) {
            l = G_HOME_L | inv;         /* our own home floor inverse as well */
            r = G_HOME_R | inv;
            c = house_colour[tile - TILE_HOME + 1];
        } else if (tile == 0xFF) {      /* outside the map */
            l = r = 0x20;
            c = BLACK;
        } else {
            l = r = G_UNKNOWN;
            c = WHITE;
        }
        break;
    default:
        l = r = G_UNKNOWN;
        c = WHITE;
    }
    put(row, col, l, c);
    put(row, col + 1, r, c);
}

/* ---- input ---- */

/* joystick in port 2: CIA 1 port A, active low (port 1 would read as keys) */
unsigned char plat_stick(void)
{
    unsigned char j = ~CIA1.pra;

    if (j & 1) return 1;
    if (j & 2) return 2;
    if (j & 4) return 3;
    if (j & 8) return 4;
    return 0;
}

unsigned char plat_fire(void)
{
    return (~CIA1.pra & 0x10) != 0;
}

/* the KERNAL's key buffer (PETSCII): cursor keys = one step */
unsigned char plat_key(void)
{
    unsigned char k = cbm_k_getin();

    switch (k) {
    case 0:            return 0;
    case CH_CURS_UP:   return QK_UP;
    case CH_CURS_DOWN: return QK_DOWN;
    case CH_CURS_LEFT: return QK_LEFT;
    case CH_CURS_RIGHT:return QK_RIGHT;
    case 'q': case 'Q': return QK_QUIT;
    case 'p': case 'P': return 'P';
    case 'y': case 'Y': return 'Y';
    case 'n': case 'N': return 'N';
    case 'x': case 'X': return 'X';
    case '1': case '2': case '3': case '4': return k;
    }
    return 0;
}
