/* Quest of the Four - Sinclair QL client: screen, tiles, keyboard, clock. C68.
 *
 * Mode 4 (512x256, 4 colours: black, red, green, white). The 40x24 game screen is a QDOS window
 * of 480x250 pixels at 16,3 (24 rows + a spare) with CSIZE 2,0: 12x10 pixels per character. Text (status bar,
 * messages, the connect screen) goes through QDOS; the map cells are drawn straight into screen
 * memory in the same grid: a map cell is two characters = 24 pixels = 3 whole bytes per plane.
 * The theme's 8x8 tiles (tools/tiles2atari.py -> build/tiles.h) are widened to 12 pixels (every
 * second pixel doubled) and get a blank line above and below.
 *
 * Mode 4 screen memory: 128 bytes a line, each word = 8 pixels, the first byte green, the second
 * red; white = both. The QL has no yellow: house QL's colour (own hero, own home floor) is white,
 * the dragon and the core are red.
 *
 * Input: held keys through KEYROW (IPC): row 1 = ENTER, LEFT, UP, ESC, RIGHT, \, SPACE, DOWN -
 * the cursor keys are the joystick, SPACE is fire. From the console's queue: a cursor key press is
 * one step (as on the other clients), letters are the commands.
 * The clock is fndrv's poll counter (fn_ticks()).
 */
#include <stdio.h>
#include <string.h>
#include <qdos.h>
#include <sys/qlib.h>
#include "fujinet-network.h"
#include "platform.h"
#include "quest_platform.h"
#include "tiles.h"

/* C68 startup: our window is the program's console; no "press a key" at the end. 25 text rows:
   the 25th is a spare, so text that ends in the last column of row 23 does not scroll the window */
WINDOWDEF_t _condetails = { 0, 0, 0, 7, 480, 250, 16, 3 };
char *_endmsg = 0;

#define SCREEN   ((unsigned char *)0x20000L)
#define WIN_X    16
#define WIN_Y    3

enum { C_BLACK = 0, C_RED = 2, C_GREEN = 4, C_WHITE = 7 };

static chanid_t con;
static unsigned short wide[256];        /* 8 pixels -> 12 pixels (bit 11 = left) */

static void text_colour(unsigned char ink)
{
    sd_setin(con, -1, ink);
    sd_setpa(con, -1, C_BLACK);
    sd_setst(con, -1, C_BLACK);
}

unsigned char plat_init(void)
{
    short mode = 0, tv = -1;            /* MT.DMODE: 512 pixel mode (mode 4), display unchanged */
    int i, b;

    for (i = 0; i < 256; ++i) {
        unsigned short w = 0;
        for (b = 7; b >= 0; --b) {      /* pixels 0..7, left to right: 1,2,1,2,... wide */
            unsigned short px = (i >> b) & 1;
            w = (unsigned short)((w << 1) | px);
            if (b & 1)
                ;
            else
                w = (unsigned short)((w << 1) | px);
        }
        wide[i] = w;
    }
    mt_dmode(&mode, &tv);
    memset(SCREEN, 0, 0x8000);          /* the whole screen black: no SuperBASIC borders around ours */
    con = (chanid_t)fgetchid(stdout);
    sd_setsz(con, -1, 2, 0);            /* 12x10 characters */
    sd_curs(con, -1);                   /* no cursor */
    text_colour(C_WHITE);
    sd_clear(con, -1);
    return network_init() == FN_ERR_OK;
}

unsigned int plat_clock(void)
{
    return (unsigned int)fn_ticks();
}

/* ---- the connect screen ---- */

void plat_clear(void)
{
    text_colour(C_WHITE);
    sd_clear(con, -1);
    sd_pos(con, -1, 0, 0);
}

void plat_print(const char *s)
{
    io_sstrg(con, -1, (void *)s, (short)strlen(s));
}

void plat_wait_key(void)
{
    char c;

    while (io_fbyte(con, 0, &c) == 0)   /* forget earlier keys */
        ;
    io_fbyte(con, -1, &c);
}

/* ---- the game screen ---- */

void plat_game_screen(void)
{
    plat_clear();
}

void plat_text(unsigned char row, unsigned char col, const char *s, unsigned char width)
{
    char line[41];
    unsigned char n = 0;

    while (width && col + n < 40) {
        line[n++] = *s ? *s++ : ' ';
        --width;
    }
    text_colour(row >= 22 ? C_GREEN : C_WHITE);
    sd_pos(con, -1, col, row);
    io_sstrg(con, -1, line, n);
}

static const unsigned char blank[8];

/* one 24-pixel map cell (glyphs gl and gr) at character row, columns 2x and 2x+1: 3 bytes per
   plane a line */
static void draw(unsigned char row, unsigned char x, const unsigned char *gl, const unsigned char *gr,
                 unsigned char ink, unsigned char inverse)
{
    unsigned char *p;
    unsigned char line, g, rd;
    unsigned long bits;
    int i;

    /* pixel x = 16 + 24x: byte column (16 + 24x) / 8 = 2 + 3x; each 8 pixels are a word */
    p = SCREEN + (long)(WIN_Y + row * 10) * 128 + (2 + 3 * x) * 2;
    for (line = 0; line < 10; ++line, p += 128) {
        if (line == 0 || line == 9)
            bits = 0;
        else
            bits = ((unsigned long)wide[gl[line - 1]] << 12) | wide[gr[line - 1]];
        if (inverse)
            bits = ~bits & 0xFFFFFFL;
        for (i = 0; i < 3; ++i) {
            unsigned char v = (unsigned char)(bits >> (16 - 8 * i));
            g = (ink & 4) ? v : 0;      /* green plane */
            rd = (ink & 2) ? v : 0;     /* red plane */
            if (inverse) {              /* ink on a white background: background bits in both */
                g = v;
                rd = v;
            }
            p[i * 2] = g;
            p[i * 2 + 1] = rd;
        }
    }
}

#define GL(c) glyphs[(c) - GLYPH_FIRST]

void plat_divider(unsigned char row)
{
    unsigned char x;

    for (x = 0; x < 20; ++x)
        draw(row, x, GL(G_DIVIDER), GL(G_DIVIDER), C_WHITE, 0);
}

/* characters that are not tiles (digits, '!', '?', blank) as text through QDOS, n of them from
   character column col */
static void text_at(unsigned char row, unsigned char col, const char *s, short n,
                    unsigned char ink, unsigned char inv)
{
    sd_setin(con, -1, inv ? C_BLACK : ink);
    sd_setpa(con, -1, inv ? C_WHITE : C_BLACK);
    sd_setst(con, -1, inv ? C_WHITE : C_BLACK);
    sd_pos(con, -1, col, row);
    io_sstrg(con, -1, (void *)s, n);
}

void plat_cell(unsigned char row, unsigned char x, unsigned char tile,
               unsigned char kind, unsigned char id, unsigned char flags)
{
    unsigned char l = 0, r = 0, ink = C_WHITE, own = flags & CELL_OWN;
    char tl = 0, tr = 0;                /* text instead of glyphs */

    switch (kind) {
    case K_PLAYER:                      /* hero glyph + number; our own inverse */
    case K_BOUNTY:
        l = flags & CELL_CORE ? G_HERO_CORE : G_HERO;     /* an 8-pixel glyph, the number beside it */
        tr = kind == K_BOUNTY ? '!' : (char)('0' + id);
        break;
    case K_AWAY:     tl = (char)('0' + id); tr = 'z'; break;
    case K_CORE:     l = G_CORE_L;     r = G_CORE_R;     ink = C_RED;   break;
    case K_ORC:      l = G_ORC_L;      r = G_ORC_R;      ink = C_GREEN; break;
    case K_SKELETON: l = G_SKELETON_L; r = G_SKELETON_R; break;
    case K_DRAGON:   l = G_DRAGON_L;   r = G_DRAGON_R;   ink = C_RED;   break;
    case K_PHANTOM:  l = G_PHANTOM_L;  r = G_PHANTOM_R;  break;
    case K_NONE:
        own = 0;                        /* tiles are never inverse */
        switch (tile) {
        case TILE_GRASS:    l = G_GRASS_L;    r = G_GRASS_R;    ink = C_GREEN; break;
        case TILE_WALL:     l = G_WALL_L;     r = G_WALL_R;     break;
        case TILE_SWAMP:    l = G_SWAMP_L;    r = G_SWAMP_R;    ink = C_GREEN; break;
        case TILE_FOREST:   l = G_FOREST_L;   r = G_FOREST_R;   ink = C_GREEN; break;
        case TILE_MOUNTAIN: l = G_MOUNTAIN_L; r = G_MOUNTAIN_R; break;
        case TILE_MOONGATE: l = G_MOONGATE_L; r = G_MOONGATE_R; break;
        case TILE_SHRINE:   l = G_SHRINE_L;   r = G_SHRINE_R;   break;
        case TILE_ALTAR:    l = G_ALTAR_L;    r = G_ALTAR_R;    ink = C_RED;   break;
        default:
            if (tile >= TILE_HOME && tile < TILE_HOME + 4) {
                l = G_HOME_L;
                r = G_HOME_R;
                ink = (flags & CELL_OWN) ? C_WHITE : C_RED;
            } else if (tile == 0xFF)
                tl = tr = ' ';          /* outside the map */
            else
                tl = tr = '?';
        }
        break;
    default:
        tl = tr = '?';
    }
    if (l && r) {
        draw(row, x, GL(l), GL(r), ink, own);
    } else if (l) {                     /* a hero: glyph left, its number or '!' right as text */
        draw(row, x, GL(l), blank, ink, own);
        text_at(row, (unsigned char)(x * 2 + 1), &tr, 1, ink, own);
    } else {
        char s[2];
        s[0] = tl;
        s[1] = tr;
        text_at(row, (unsigned char)(x * 2), s, 2, ink, own);
    }
}

/* ---- input ---- */

static unsigned char row1;


/* KEYROW(1): bit 1 left, 2 up, 4 right, 6 space, 7 down */
unsigned char plat_stick(void)
{
    row1 = (unsigned char)keyrow(1);     /* C68 library (sys/qlib.h): KEYROW through the IPC */
    if (row1 & 0x04) return 1;
    if (row1 & 0x80) return 2;
    if (row1 & 0x02) return 3;
    if (row1 & 0x10) return 4;
    return 0;
}

unsigned char plat_fire(void)
{
    return (row1 & 0x40) != 0;          /* read with the stick just before */
}

/* keys from the console queue: a cursor key press = one step (held, KEYROW above walks), letters */
unsigned char plat_key(void)
{
    char c;

    if (io_fbyte(con, 0, &c) != 0)
        return 0;
    switch ((unsigned char)c) {
    case 0xD0: return QK_UP;
    case 0xD8: return QK_DOWN;
    case 0xC0: return QK_LEFT;
    case 0xC8: return QK_RIGHT;
    case 'q': case 'Q': return QK_QUIT;
    case 'p': case 'P': return 'P';
    case 'y': case 'Y': return 'Y';
    case 'n': case 'N': return 'N';
    case 'x': case 'X': return 'X';
    case '1': case '2': case '3': case '4': return (unsigned char)c;
    }
    return 0;
}
