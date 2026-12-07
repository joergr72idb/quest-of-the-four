/* Quest of the Four - Atari ST client: screen, tiles, text, keyboard, joystick, clock.
 *
 * Low resolution, 320x200 in 16 colours: 40x25 cells of 8x8 pixels. The screen memory is
 * interleaved bit planes - every 16 pixels are 4 words, one per plane - so one 8-pixel cell is
 * one byte in each of the 4 words. The client writes those bytes itself: the theme's tiles
 * (tools/tiles2st.py -> build/tiles.h) in their colours, text from the system's 8x8 font
 * (found through Line-A). The program runs in supervisor mode (hardware, system timer).
 *
 * Joystick: the keyboard processor (IKBD) reports joystick moves only when asked to (command
 * 0x14); the packets go to the joystick vector of Kbdvbase(), which st_joy_handler takes. At the
 * end the IKBD gets the mouse back (0x08).
 */
#include <stdlib.h>
#include <string.h>
#include <osbind.h>
#include "fujinet-network.h"
#include "platform.h"
#include "quest_platform.h"
#include "tiles.h"

/* the palette and glyph colours in use: the STE (and TT, Falcon) has 16 levels per channel, the ST 8 */
static const struct glyph *glyphs = st_glyphs;
static const unsigned short *palette = st_palette;

/* the machine from the cookie jar (_MCH: high word 0 ST, 1 STE, 2 TT, 3 Falcon); old TOS has none.
   Called in supervisor mode. */
static int has_ste_palette(void)
{
    const long *jar = *(const long **)0x5A0;

    for (; jar && jar[0]; jar += 2)
        if (jar[0] == 0x5F4D4348L)                  /* '_MCH' */
            return (jar[1] >> 16) >= 1;
    return 0;
}

#define COLS 40
#define ROWS 25
#define INK  15                 /* white */
#define PAPER 0                 /* black */

static unsigned char *screen;
static const unsigned char *font;       /* 8x8 system font: row r of char c at font[r * fontw + c] */
static short fontw, font_first;
static unsigned short old_palette[16];
static short old_rez = -1;
static long old_ssp;
static unsigned char cur_row, cur_col;  /* the connect screen's text cursor */

/* The IKBD's joystick packets: TOS calls the joystick vector with a0 = its joystick buffer, three
   bytes: the header ($FE joystick 0 moved, $FF joystick 1 moved), then the state of joystick 0 and
   of joystick 1 (bits 0-3 up down left right, bit 7 fire) - TOS and EmuTOS alike (EmuTOS
   bios/aciavecs.S). A few lines of assembler keep the state of joystick 1 (the joystick port). */
volatile unsigned char st_joy1;
void st_joy_handler(void);
#define STR2(x) #x
#define STR(x) STR2(x)
#define SYM(name) STR(__USER_LABEL_PREFIX__) #name
__asm__(".text\n"
        "        .globl " SYM(st_joy_handler) "\n"
        SYM(st_joy_handler) ":\n"
        "        cmp.b   #0xFE,(%a0)\n"             /* $FE or $FF: a joystick packet */
        "        bcs.s   1f\n"
        "        move.b  2(%a0)," SYM(st_joy1) "\n"
        "1:      rts\n");
static void (*old_joyvec)(void *);

/* ---- drawing ---- */

/* one 8x8 cell from 8 bytes per plane */
static void put_cell(unsigned char row, unsigned char col, const unsigned char planes[8][4])
{
    unsigned char *p = screen + row * 8 * 160 + (col >> 1) * 8 + (col & 1);
    unsigned char y;

    for (y = 0; y < 8; ++y, p += 160) {
        p[0] = planes[y][0];
        p[2] = planes[y][1];
        p[4] = planes[y][2];
        p[6] = planes[y][3];
    }
}

/* pixels in mask get colour c: its 4 bits go into the 4 planes */
static void paint(unsigned char planes[8][4], unsigned char y, unsigned char mask, unsigned char c)
{
    unsigned char b;

    for (b = 0; b < 4; ++b)
        planes[y][b] = (planes[y][b] & ~mask) | (c & (1 << b) ? mask : 0);
}

/* a glyph over what is already in planes: background (unless clear), X in ink, o in ink2 */
static void compose(unsigned char planes[8][4], const struct glyph *g, unsigned char house)
{
    unsigned char y, bg = g->bg, ink = g->ink, ink2 = g->ink2;

    if (bg == C_HOUSE) bg = house;
    if (ink == C_HOUSE) ink = house;
    if (ink2 == C_HOUSE) ink2 = house;
    for (y = 0; y < 8; ++y) {
        if (bg != C_CLEAR)
            paint(planes, y, (unsigned char)~(g->x[y] | g->o[y]), bg);
        paint(planes, y, g->x[y], ink);
        paint(planes, y, g->o[y], ink2);
    }
}

static void draw_char(unsigned char row, unsigned char col, unsigned char ch, unsigned char fg, unsigned char bg)
{
    unsigned char planes[8][4], y, bits;

    for (y = 0; y < 8; ++y) {
        bits = font[y * fontw + ch - font_first];
        memset(planes[y], 0, 4);
        paint(planes, y, (unsigned char)~bits, bg);
        paint(planes, y, bits, fg);
    }
    put_cell(row, col, planes);
}

/* ---- set up and restore ---- */

/* Line-A init ($A000): a1 = the table of the system fonts; [1] is the 8x8 one */
static void find_font(void)
{
    register void **fonts __asm__("a1");
    const unsigned char *hdr;

    __asm__ volatile(".word 0xA000" : "=r"(fonts) : : "d0", "d1", "d2", "a0", "a2", "cc", "memory");
    hdr = fonts[1];
    font_first = *(const short *)(hdr + 36);
    font = *(const unsigned char * const *)(hdr + 76);
    fontw = *(const short *)(hdr + 80);
}

static void restore(void)
{
    static const char mouse_on[] = { 0x08 };    /* IKBD: mouse in relative mode again */
    _KBDVECS *kv = Kbdvbase();

    network_shutdown();
    kv->joyvec = old_joyvec;
    Ikbdws(0, mouse_on);
    Setpalette(old_palette);
    Cursconf(1, 0);
    if (old_rez >= 0)
        Setscreen((void *)-1, (void *)-1, old_rez);
    __asm__ volatile(".word 0xA009" : : : "d0", "d1", "d2", "a0", "a1", "a2", "cc", "memory");  /* show mouse */
    Super((void *)old_ssp);
}

unsigned char plat_init(void)
{
    static const char joy_on[] = { 0x14 };      /* IKBD: report joystick moves */
    _KBDVECS *kv;
    short i;

    old_ssp = Super(0L);
    if (Getrez() == 2) {                        /* monochrome monitor: no colours, no low resolution */
        Cconws("QUEST OF THE FOUR needs a colour monitor (low resolution).\r\n");
        Super((void *)old_ssp);
        return 0;
    }
    for (i = 0; i < 16; ++i)
        old_palette[i] = (unsigned short)Setcolor(i, -1);
    if (Getrez() != 0) {
        old_rez = Getrez();
        Setscreen((void *)-1, (void *)-1, 0);
    }
    if (has_ste_palette()) {
        glyphs = ste_glyphs;
        palette = ste_palette;
    }
    Setpalette((void *)palette);
    Cursconf(0, 0);                             /* TOS's blinking text cursor off: it inverts pixels */
    screen = Logbase();
    find_font();
    __asm__ volatile(".word 0xA00A" : : : "d0", "d1", "d2", "a0", "a1", "a2", "cc", "memory");  /* hide mouse */
    kv = Kbdvbase();
    old_joyvec = kv->joyvec;
    kv->joyvec = (void (*)(void *))st_joy_handler;
    Ikbdws(0, joy_on);
    atexit(restore);
    plat_clear();
    return network_init() == FN_ERR_OK;
}

unsigned int plat_clock(void)
{
    return (unsigned int)(*(volatile unsigned long *)0x4BA >> 2);
}

/* ---- the connect screen: a scrolling 40x25 console ---- */

void plat_clear(void)
{
    memset(screen, 0, 32000);
    cur_row = cur_col = 0;
}

static void newline(void)
{
    cur_col = 0;
    if (++cur_row == ROWS) {
        memmove(screen, screen + 8 * 160, (ROWS - 1) * 8 * 160);
        memset(screen + (ROWS - 1) * 8 * 160, 0, 8 * 160);
        cur_row = ROWS - 1;
    }
}

void plat_print(const char *s)
{
    for (; *s; ++s) {
        if (*s == '\n') {
            newline();
            continue;
        }
        draw_char(cur_row, cur_col, (unsigned char)*s, INK, PAPER);
        if (++cur_col == COLS)
            newline();
    }
}

void plat_wait_key(void)
{
    while (Bconstat(2))
        Bconin(2);
    Bconin(2);
}

/* ---- the game screen ---- */

void plat_game_screen(void)
{
    plat_clear();
}

void plat_text(unsigned char row, unsigned char col, const char *s, unsigned char width)
{
    while (width && col < COLS) {
        draw_char(row, col++, *s ? (unsigned char)*s++ : ' ', INK, PAPER);
        --width;
    }
}

void plat_divider(unsigned char row)
{
    unsigned char planes[8][4], col;

    memset(planes, 0, sizeof planes);
    compose(planes, &glyphs[G_DIVIDER], 0);
    for (col = 0; col < COLS; ++col)
        put_cell(row, col, planes);
}

/* the glyphs of a tile: left and right half */
static void tile_glyphs(unsigned char tile, unsigned char *l, unsigned char *r)
{
    switch (tile) {
    case TILE_GRASS:    *l = G_GRASS_L;    *r = G_GRASS_R;    return;
    case TILE_WALL:     *l = G_WALL_L;     *r = G_WALL_R;     return;
    case TILE_SWAMP:    *l = G_SWAMP_L;    *r = G_SWAMP_R;    return;
    case TILE_FOREST:   *l = G_FOREST_L;   *r = G_FOREST_R;   return;
    case TILE_MOUNTAIN: *l = G_MOUNTAIN_L; *r = G_MOUNTAIN_R; return;
    case TILE_MOONGATE: *l = G_MOONGATE_L; *r = G_MOONGATE_R; return;
    case TILE_SHRINE:   *l = G_SHRINE_L;   *r = G_SHRINE_R;   return;
    case TILE_ALTAR:    *l = G_ALTAR_L;    *r = G_ALTAR_R;    return;
    default:
        *l = *r = 0xFF;
        if (tile >= TILE_HOME && tile < TILE_HOME + 4) {
            *l = G_HOME_L;
            *r = G_HOME_R;
        }
    }
}

void plat_cell(unsigned char row, unsigned char x, unsigned char tile,
               unsigned char kind, unsigned char id, unsigned char flags)
{
    unsigned char left[8][4], right[8][4], gl, gr, house = 0, y;
    unsigned char col = x * 2;

    memset(left, 0, sizeof left);
    memset(right, 0, sizeof right);
    tile_glyphs(tile, &gl, &gr);
    if (gl != 0xFF) {
        house = tile >= TILE_HOME && tile < TILE_HOME + 4 ? 1 + tile - TILE_HOME : 0;
        compose(left, &glyphs[gl], house);
        compose(right, &glyphs[gr], house);
        if (flags & CELL_OWN && house)          /* our own home floor: a white frame */
            for (y = 0; y < 8; y += 7) {
                paint(left, y, 0xFF, INK);
                paint(right, y, 0xFF, INK);
            }
    }
    house = id >= 1 && id <= 4 ? id : INK;
    switch (kind) {
    case K_NONE:
        break;
    case K_PLAYER:
    case K_BOUNTY:                              /* hero in the house colour + number or '!' */
        compose(left, &glyphs[flags & CELL_CORE ? G_HERO_CORE : G_HERO], house);
        for (y = 0; y < 8; ++y) {
            unsigned char bits = font[y * fontw + (kind == K_BOUNTY ? '!' : '0' + id) - font_first];
            paint(right, y, bits, flags & CELL_OWN ? INK : house);
        }
        if (flags & CELL_OWN)                   /* our own hero: underlined */
            paint(right, 7, 0xFF, INK);
        break;
    case K_AWAY:                                /* connection gone: number + z, grey */
        for (y = 0; y < 8; ++y) {
            paint(left, y, font[y * fontw + '0' + id - font_first], 12);
            paint(right, y, font[y * fontw + 'z' - font_first], 12);
        }
        break;
    case K_CORE:
        compose(left, &glyphs[G_CORE_L], 0);
        compose(right, &glyphs[G_CORE_R], 0);
        break;
    case K_ORC:      compose(left, &glyphs[G_ORC_L], 0);      compose(right, &glyphs[G_ORC_R], 0);      break;
    case K_SKELETON: compose(left, &glyphs[G_SKELETON_L], 0); compose(right, &glyphs[G_SKELETON_R], 0); break;
    case K_DRAGON:   compose(left, &glyphs[G_DRAGON_L], 0);   compose(right, &glyphs[G_DRAGON_R], 0);   break;
    case K_PHANTOM:  compose(left, &glyphs[G_PHANTOM_L], 0);  compose(right, &glyphs[G_PHANTOM_R], 0);  break;
    default:
        for (y = 0; y < 8; ++y) {
            paint(left, y, font[y * fontw + '?' - font_first], INK);
            paint(right, y, font[y * fontw + '?' - font_first], INK);
        }
    }
    put_cell(row, col, left);
    put_cell(row, col + 1, right);
}

/* ---- input ---- */

#define SC_UP    0x48
#define SC_DOWN  0x50
#define SC_LEFT  0x4B
#define SC_RIGHT 0x4D

unsigned char plat_key(void)
{
    long k;
    unsigned char sc, c;

    if (!Bconstat(2))
        return 0;
    k = Bconin(2);
    sc = (unsigned char)(k >> 16);
    c = (unsigned char)k;
    switch (sc) {
    case SC_UP:    return QK_UP;
    case SC_DOWN:  return QK_DOWN;
    case SC_LEFT:  return QK_LEFT;
    case SC_RIGHT: return QK_RIGHT;
    }
    if (c >= 'a' && c <= 'z')
        c -= 'a' - 'A';
    switch (c) {
    case 'Q': return QK_QUIT;
    case 'P': case 'Y': case 'N': case 'X':
    case '1': case '2': case '3': case '4':
        return c;
    }
    return 0;
}

unsigned char plat_stick(void)
{
    unsigned char j = st_joy1;

    if (j & 1) return 1;
    if (j & 2) return 2;
    if (j & 4) return 3;
    if (j & 8) return 4;
    return 0;
}

unsigned char plat_fire(void)
{
    return (st_joy1 & 0x80) != 0;
}
