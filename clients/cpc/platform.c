/* Quest of the Four - CPC client: screen, font, colours, joystick, keyboard, clock - all through
 * the firmware.
 *
 * Mode 1: 40 columns, 4 pens. The theme's tiles (themes/aetheria/tiles.txt, the same 8x8
 * bitmaps as on the Atari: tools/tiles2atari.py -> build/tiles.h) become user-defined characters
 * &C0-&DF (TXT SET M TABLE / TXT SET MATRIX). Pens: 0 black, 1 bright white, 2 green, 3 bright
 * yellow (house Amstrad's colour): our own hero, our own home floor and the core are yellow.
 *
 * The firmware is slow to draw, which is why the core redraws only the cells that changed.
 * The firmware calls take their arguments in registers; like the kit's samples, the wrappers
 * here are naked assembly that reads them from globals (no dependence on SDCC's calling
 * convention).
 */
#include <string.h>
#include "cpc.h"
#include "fujinet-network.h"
#include "platform.h"
#include "quest_platform.h"
#include "tiles.h"

#define UDG       0x80          /* our tile G_x is CPC character G_x + &80 (&C0-&DF) */
#define U(g)      ((unsigned char)((g) + UDG))
#define G_UNKNOWN '?'
#define FIRST_UDG (GLYPH_FIRST + UDG)

enum { PEN_BG, PEN_WHITE, PEN_GREEN, PEN_YELLOW };

static unsigned char mtable[(256 - FIRST_UDG) * 8];    /* the firmware's user character table */

/* ---- firmware wrappers: arguments in these globals ---- */

static unsigned char ga, gb, gc;
static unsigned int ghl, gde;
static unsigned long gtime;

static void fw_set_cursor(void) __naked          /* TXT SET CURSOR: H = column, L = row (1-based) */
{
    __asm
        ld      a, (_gb)
        ld      h, a
        ld      a, (_gc)
        ld      l, a
        jp      0xBB75
    __endasm;
}

static void fw_set_pen(void) __naked             /* TXT SET PEN */
{
    __asm
        ld      a, (_ga)
        jp      0xBB90
    __endasm;
}

static void fw_set_paper(void) __naked           /* TXT SET PAPER */
{
    __asm
        ld      a, (_ga)
        jp      0xBB96
    __endasm;
}

static void fw_wr_char(void) __naked             /* TXT WR CHAR: the character, no control codes */
{
    __asm
        ld      a, (_ga)
        jp      0xBB5D
    __endasm;
}

static void fw_set_ink(void) __naked             /* SCR SET INK: pen A, colours B and C */
{
    __asm
        ld      a, (_gb)
        ld      b, a
        ld      c, a
        ld      a, (_ga)
        jp      0xBC32
    __endasm;
}

static void fw_set_border(void) __naked          /* SCR SET BORDER: colours B and C */
{
    __asm
        ld      a, (_gb)
        ld      b, a
        ld      c, a
        jp      0xBC38
    __endasm;
}

static void fw_mode1(void) __naked               /* SCR SET MODE 1: also clears the screen */
{
    __asm
        ld      a, #1
        jp      0xBC0E
    __endasm;
}

static void fw_cursor_off(void) __naked          /* TXT CUR DISABLE */
{
    __asm
        jp      0xBB7E
    __endasm;
}

static void fw_set_m_table(void) __naked         /* TXT SET M TABLE: DE = first character, HL = table */
{
    __asm
        ld      de, (_gde)
        ld      hl, (_ghl)
        jp      0xBBAB
    __endasm;
}

static void fw_set_matrix(void) __naked          /* TXT SET MATRIX: A = character, HL = 8 bytes */
{
    __asm
        ld      a, (_ga)
        ld      hl, (_ghl)
        jp      0xBBA8
    __endasm;
}

static void fw_time(void) __naked                /* KL TIME PLEASE: DEHL = 1/300 s since start */
{
    __asm
        call    0xBD0D
        ld      (_gtime), hl
        ld      (_gtime + 2), de
        ret
    __endasm;
}

static unsigned char fw_joystick(void) __naked   /* KM GET JOYSTICK: H = joystick 0 */
{
    __asm
        call    0xBB24
        ld      l, h
        ld      a, h
        ret
    __endasm;
}

static unsigned char fw_read_char(void) __naked  /* KM READ CHAR: a key, or 0 (does not wait) */
{
    __asm
        call    0xBB09
        jr      c, got
        xor     a
got:    ld      l, a
        ret
    __endasm;
}

static void fw_translate(void) __naked           /* key number A gives character B, in all 3 tables */
{
    __asm
        ld      a, (_gb)
        ld      b, a
        ld      a, (_ga)
        call    0xBB27
        ld      a, (_gb)
        ld      b, a
        ld      a, (_ga)
        call    0xBB2D
        ld      a, (_gb)
        ld      b, a
        ld      a, (_ga)
        jp      0xBB33
    __endasm;
}

/* ---- helpers ---- */

static void at(unsigned char row, unsigned char col)
{
    gb = col + 1;
    gc = row + 1;
    fw_set_cursor();
}

static void pen(unsigned char p, unsigned char paper)
{
    ga = p;
    fw_set_pen();
    ga = paper;
    fw_set_paper();
}

static void out(unsigned char c)
{
    ga = c;
    fw_wr_char();
}

unsigned char plat_init(void)
{
    unsigned char i;
    static const unsigned char inks[4] = { 0, 26, 9, 24 };     /* black, bright white, green, bright yellow */

    /* joystick 0's fire buttons (key numbers 76, 77) type 'X' and 'Z' by default - X would break
       our pact. They give codes no key has now (as in retro-game-battle's CPC client). */
    ga = 76; gb = 225; fw_translate();
    ga = 77; gb = 224; fw_translate();

    fw_mode1();
    for (i = 0; i < 4; ++i) {
        ga = i;
        gb = inks[i];
        fw_set_ink();
    }
    gb = 0;
    fw_set_border();
    fw_cursor_off();
    gde = FIRST_UDG;
    ghl = (unsigned int)mtable;
    fw_set_m_table();
    for (i = 0; i < NGLYPHS; ++i) {
        ga = FIRST_UDG + i;
        ghl = (unsigned int)glyphs[i];
        fw_set_matrix();
    }
    pen(PEN_WHITE, PEN_BG);
    return network_init() == FN_ERR_OK;
}

unsigned int plat_clock(void)
{
    fw_time();
    return (unsigned int)(gtime / 6);
}

/* ---- the connect screen ---- */

void plat_clear(void)
{
    fw_mode1();
    fw_cursor_off();
    pen(PEN_WHITE, PEN_BG);
}

void plat_print(const char *s)
{
    cpc_print(s);                       /* TXT OUTPUT; '\n' becomes CR LF */
}

void plat_wait_key(void)
{
    unsigned char k;

    while (fw_read_char())              /* forget earlier keys */
        ;
    do                                  /* the keyboard only: not the joystick's codes */
        k = cpc_getkey();
    while ((k >= 8 && k <= 11) || k == 224 || k == 225);
}

/* ---- the game screen ---- */

void plat_game_screen(void)
{
    plat_clear();
}

void plat_text(unsigned char row, unsigned char col, const char *s, unsigned char width)
{
    pen(row >= 22 ? PEN_GREEN : PEN_WHITE, PEN_BG);
    at(row, col);
    while (width && col < 40) {
        out(*s ? *s++ : ' ');
        --width;
        ++col;
    }
}

void plat_divider(unsigned char row)
{
    unsigned char i;

    pen(PEN_WHITE, PEN_BG);
    at(row, 0);
    for (i = 0; i < 40; ++i)
        out(U(G_DIVIDER));
}

void plat_cell(unsigned char row, unsigned char x, unsigned char tile,
               unsigned char kind, unsigned char id, unsigned char flags)
{
    unsigned char l, r, p = PEN_WHITE, own = flags & CELL_OWN;

    switch (kind) {
    case K_PLAYER:                      /* hero + number; our own yellow on black, inverse */
    case K_BOUNTY:                      /* with a bounty on their head: hero + '!' */
        l = (flags & CELL_CORE ? G_HERO_CORE : G_HERO) + UDG;
        r = kind == K_BOUNTY ? '!' : '0' + id;
        p = PEN_YELLOW;
        break;
    case K_AWAY:     l = '0' + id; r = 'z'; break;
    case K_CORE:                        /* a free core is inverse, a sealed one rests on the altar
                                           (tile = the tile under the figure) - as on the Atari */
        l = U(G_CORE_L);
        r = U(G_CORE_R);
        p = PEN_YELLOW;
        own = tile != TILE_ALTAR;
        break;
    case K_ORC:      l = U(G_ORC_L);      r = U(G_ORC_R);      p = PEN_GREEN;  break;
    case K_SKELETON: l = U(G_SKELETON_L); r = U(G_SKELETON_R); break;
    case K_DRAGON:   l = U(G_DRAGON_L);   r = U(G_DRAGON_R);   p = PEN_YELLOW; break;
    case K_PHANTOM:  l = U(G_PHANTOM_L);  r = U(G_PHANTOM_R);  break;
    case K_NONE:
        switch (tile) {
        case TILE_GRASS:    l = G_GRASS_L;    r = G_GRASS_R;    p = PEN_GREEN; break;
        case TILE_WALL:     l = G_WALL_L;     r = G_WALL_R;     break;
        case TILE_SWAMP:    l = G_SWAMP_L;    r = G_SWAMP_R;    p = PEN_GREEN; break;
        case TILE_FOREST:   l = G_FOREST_L;   r = G_FOREST_R;   p = PEN_GREEN; break;
        case TILE_MOUNTAIN: l = G_MOUNTAIN_L; r = G_MOUNTAIN_R; break;
        case TILE_MOONGATE: l = G_MOONGATE_L; r = G_MOONGATE_R; break;
        case TILE_SHRINE:   l = G_SHRINE_L;   r = G_SHRINE_R;   p = PEN_YELLOW; break;
        case TILE_ALTAR:    l = G_ALTAR_L;    r = G_ALTAR_R;    p = PEN_YELLOW; break;
        default:
            if (tile >= TILE_HOME && tile < TILE_HOME + 4) {
                l = G_HOME_L;
                r = G_HOME_R;
                p = own ? PEN_YELLOW : PEN_WHITE;
            } else
                l = r = 0;
        }
        if (l) {
            l += UDG;
            r += UDG;
        } else if (tile == 0xFF)
            l = r = ' ';                /* outside the map */
        else
            l = r = G_UNKNOWN;
        own = 0;                        /* tiles are never inverse */
        break;
    default:
        l = r = G_UNKNOWN;
    }
    if (own)
        pen(PEN_BG, PEN_YELLOW);        /* our own hero: inverse */
    else
        pen(p, PEN_BG);
    at(row, x * 2);
    out(l);
    out(r);
}

/* ---- input ---- */

static unsigned char joy;

/* KM GET JOYSTICK: bits 0 up, 1 down, 2 left, 3 right, 4/5 fire */
unsigned char plat_stick(void)
{
    joy = fw_joystick();
    if (joy & 1) return 1;
    if (joy & 2) return 2;
    if (joy & 4) return 3;
    if (joy & 8) return 4;
    return 0;
}

unsigned char plat_fire(void)
{
    return (joy & 0x30) != 0;           /* read with the stick just before */
}

/* the keyboard: cursor keys = one step (in the emulator they are joystick 0) */
unsigned char plat_key(void)
{
    unsigned char k = fw_read_char();

    switch (k) {
    case 240: return QK_UP;
    case 241: return QK_DOWN;
    case 242: return QK_LEFT;
    case 243: return QK_RIGHT;
    case 'q': case 'Q': return QK_QUIT;
    case 'p': case 'P': return 'P';
    case 'y': case 'Y': return 'Y';
    case 'n': case 'N': return 'N';
    case 'x': case 'X': return 'X';
    case '1': case '2': case '3': case '4': return k;
    }
    return 0;                           /* also the joystick's codes 8-11, 224, 225 */
}
