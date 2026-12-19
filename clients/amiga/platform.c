/* Quest of the Four - Commodore Amiga client: screen, tiles, text, keyboard, joystick, clock.
 *
 * Its own screen, 320x200 low resolution in 16 colours (4 bit planes): 40x25 cells of 8x8 pixels.
 * Every plane is a separate bitmap, so one 8-pixel cell is one byte per plane and row. The client
 * writes those bytes itself: the theme's tiles (tools/tiles2st.py -> build/tiles.h, the STE set:
 * the STE and the Amiga both have 16 levels per colour channel) in their colours, text from the
 * system's 8x8 font (topaz 8, GfxBase->DefaultFont). Only Kickstart 1.2+ calls (OpenScreen,
 * OpenWindow, LoadRGB4, DateStamp), so it runs on an A500 with 1.3 as well as with AROS.
 *
 * Keyboard: a backdrop window on the screen gets the keys (IDCMP: VANILLAKEY for characters,
 * RAWKEY for the cursor keys). Joystick in port 2 (the game port): JOY1DAT and the fire bit in
 * CIA A, read directly as most Amiga games do.
 */
#include <stdlib.h>
#include <string.h>
#include <exec/types.h>
#include <exec/memory.h>
#include <intuition/intuition.h>
#include <intuition/screens.h>
#include <graphics/gfxbase.h>
#include <graphics/text.h>
#include <dos/dos.h>
#include <proto/exec.h>
#include <proto/intuition.h>
#include <proto/graphics.h>
#include <proto/dos.h>
#include "fujinet-network.h"
#include "platform.h"
#include "quest_platform.h"
#include "tiles.h"

struct IntuitionBase *IntuitionBase;
struct GfxBase *GfxBase;

#define COLS  40
#define ROWS  25
#define INK   15                /* white */
#define PAPER 0                 /* black */
#define GREY  12                /* the ST client's grey for a player who is away */

static struct Screen *scr;
static struct Window *win;
static UBYTE *plane[4];
static UWORD bpr;               /* bytes per row of one plane */
static UBYTE font8[256][8];     /* the system font as 8x8 cells */
static unsigned char cur_row, cur_col;
static unsigned char net_open;
static UWORD *blank_pointer;   /* an empty sprite in chip RAM: no mouse pointer on the game screen */

static const struct glyph *glyphs = ste_glyphs;

/* ---- drawing ---- */

static void put_cell(unsigned char row, unsigned char col, UBYTE planes[8][4])
{
    ULONG off = (ULONG)row * 8 * bpr + col;
    unsigned char y, b;

    for (y = 0; y < 8; ++y, off += bpr)
        for (b = 0; b < 4; ++b)
            plane[b][off] = planes[y][b];
}

/* pixels in mask get colour c: its 4 bits go into the 4 planes */
static void paint(UBYTE planes[8][4], unsigned char y, UBYTE mask, unsigned char c)
{
    unsigned char b;

    for (b = 0; b < 4; ++b)
        planes[y][b] = (planes[y][b] & ~mask) | (c & (1 << b) ? mask : 0);
}

/* a glyph over what is already in planes: background (unless clear), X in ink, o in ink2 */
static void compose(UBYTE planes[8][4], const struct glyph *g, unsigned char house)
{
    unsigned char y, bg = g->bg, ink = g->ink, ink2 = g->ink2;

    if (bg == C_HOUSE) bg = house;
    if (ink == C_HOUSE) ink = house;
    if (ink2 == C_HOUSE) ink2 = house;
    for (y = 0; y < 8; ++y) {
        if (bg != C_CLEAR)
            paint(planes, y, (UBYTE)~(g->x[y] | g->o[y]), bg);
        paint(planes, y, g->x[y], ink);
        paint(planes, y, g->o[y], ink2);
    }
}

static void draw_char(unsigned char row, unsigned char col, unsigned char ch, unsigned char fg, unsigned char bg)
{
    UBYTE planes[8][4];
    unsigned char y;

    for (y = 0; y < 8; ++y) {
        memset(planes[y], 0, 4);
        paint(planes, y, (UBYTE)~font8[ch][y], bg);
        paint(planes, y, font8[ch][y], fg);
    }
    put_cell(row, col, planes);
}

/* ---- set up and restore ---- */

/* the system font (topaz 8: 8x8, every character 8 wide) as 8 bytes per character */
static void read_font(void)
{
    struct TextFont *tf = GfxBase->DefaultFont;
    UBYTE *data = (UBYTE *)tf->tf_CharData;
    ULONG *loc = (ULONG *)tf->tf_CharLoc;
    UWORD c, y, x, h = tf->tf_YSize < 8 ? tf->tf_YSize : 8;

    memset(font8, 0, sizeof font8);
    for (c = tf->tf_LoChar; c <= tf->tf_HiChar; ++c) {
        UWORD start = loc[c - tf->tf_LoChar] >> 16, width = loc[c - tf->tf_LoChar] & 0xFFFF;

        if (width > 8)
            width = 8;
        for (y = 0; y < h; ++y) {
            UBYTE *row = data + y * tf->tf_Modulo, bits = 0;

            for (x = 0; x < width; ++x)
                if (row[(start + x) >> 3] & (0x80 >> ((start + x) & 7)))
                    bits |= 0x80 >> x;
            font8[c][y] = bits;
        }
    }
}

static void restore(void)
{
    struct IntuiMessage *m;

    if (net_open)
        network_shutdown();
    if (win) {
        while ((m = (struct IntuiMessage *)GetMsg(win->UserPort)))
            ReplyMsg((struct Message *)m);
        ClearPointer(win);
        CloseWindow(win);
    }
    if (blank_pointer)
        FreeMem(blank_pointer, 12);
    if (scr)
        CloseScreen(scr);
    if (GfxBase)
        CloseLibrary((struct Library *)GfxBase);
    if (IntuitionBase)
        CloseLibrary((struct Library *)IntuitionBase);
}

unsigned char plat_init(void)
{
    struct NewScreen ns = { 0, 0, 320, 200, 4, 0, 1, 0, CUSTOMSCREEN | SCREENQUIET,
                            NULL, NULL, NULL, NULL };
    struct NewWindow nw = { 0, 0, 320, 200, 0, 1, IDCMP_RAWKEY | IDCMP_VANILLAKEY,
                            WFLG_BACKDROP | WFLG_BORDERLESS | WFLG_ACTIVATE | WFLG_RMBTRAP
                            | WFLG_NOCAREREFRESH,
                            NULL, NULL, NULL, NULL, NULL, 320, 200, 320, 200, CUSTOMSCREEN };
    UWORD rgb4[16];
    int i;

    atexit(restore);
    IntuitionBase = (struct IntuitionBase *)OpenLibrary("intuition.library", 33);
    GfxBase = (struct GfxBase *)OpenLibrary("graphics.library", 33);
    if (!IntuitionBase || !GfxBase)
        return 0;
    if (!(scr = OpenScreen(&ns)))
        return 0;
    nw.Screen = scr;
    if (!(win = OpenWindow(&nw)))
        return 0;
    if ((blank_pointer = AllocMem(12, MEMF_CHIP | MEMF_CLEAR)))
        SetPointer(win, blank_pointer, 1, 16, 0, 0);
    for (i = 0; i < 4; ++i)
        plane[i] = scr->RastPort.BitMap->Planes[i];
    bpr = scr->RastPort.BitMap->BytesPerRow;
    /* the STE's palette words keep the lowest bit of each level in bit 3; the Amiga's are 0RGB */
    for (i = 0; i < 16; ++i) {
        UWORD w = ste_palette[i], v = 0, s;

        for (s = 0; s < 12; s += 4) {
            UWORD n = (w >> s) & 15;
            v |= (((n & 7) << 1) | (n >> 3)) << s;
        }
        rgb4[i] = v;
    }
    LoadRGB4(&scr->ViewPort, rgb4, 16);
    read_font();
    plat_clear();
    if (network_init() != FN_ERR_OK)
        return 0;
    net_open = 1;
    return 1;
}

unsigned int plat_clock(void)
{
    struct DateStamp ds;

    DateStamp(&ds);                     /* 50 ticks a second, counting on across midnight */
    return (unsigned int)(ds.ds_Days * 4320000UL + ds.ds_Minute * 3000UL + ds.ds_Tick);
}

/* ---- the connect screen: a scrolling 40x25 console ---- */

void plat_clear(void)
{
    int b;

    for (b = 0; b < 4; ++b)
        memset(plane[b], 0, (ULONG)bpr * ROWS * 8);
    cur_row = cur_col = 0;
}

static void newline(void)
{
    int b;

    cur_col = 0;
    if (++cur_row == ROWS) {
        for (b = 0; b < 4; ++b) {
            memmove(plane[b], plane[b] + 8 * bpr, (ULONG)(ROWS - 1) * 8 * bpr);
            memset(plane[b] + (ULONG)(ROWS - 1) * 8 * bpr, 0, 8 * bpr);
        }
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
    UBYTE planes[8][4];
    unsigned char col;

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

static void font_into(UBYTE planes[8][4], unsigned char ch, unsigned char c)
{
    unsigned char y;

    for (y = 0; y < 8; ++y)
        paint(planes, y, font8[ch][y], c);
}

void plat_cell(unsigned char row, unsigned char x, unsigned char tile,
               unsigned char kind, unsigned char id, unsigned char flags)
{
    UBYTE left[8][4], right[8][4];
    unsigned char gl, gr, house = 0, y;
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
        font_into(right, kind == K_BOUNTY ? '!' : '0' + id, flags & CELL_OWN ? INK : house);
        if (flags & CELL_OWN)                   /* our own hero: underlined */
            paint(right, 7, 0xFF, INK);
        break;
    case K_AWAY:                                /* connection gone: number + z, grey */
        font_into(left, '0' + id, GREY);
        font_into(right, 'z', GREY);
        break;
    case K_CORE:     compose(left, &glyphs[G_CORE_L], 0);     compose(right, &glyphs[G_CORE_R], 0);     break;
    case K_ORC:      compose(left, &glyphs[G_ORC_L], 0);      compose(right, &glyphs[G_ORC_R], 0);      break;
    case K_SKELETON: compose(left, &glyphs[G_SKELETON_L], 0); compose(right, &glyphs[G_SKELETON_R], 0); break;
    case K_DRAGON:   compose(left, &glyphs[G_DRAGON_L], 0);   compose(right, &glyphs[G_DRAGON_R], 0);   break;
    case K_PHANTOM:  compose(left, &glyphs[G_PHANTOM_L], 0);  compose(right, &glyphs[G_PHANTOM_R], 0);  break;
    default:
        font_into(left, '?', INK);
        font_into(right, '?', INK);
    }
    put_cell(row, col, left);
    put_cell(row, col + 1, right);
}

/* ---- input ---- */

#define RAW_UP    0x4C
#define RAW_DOWN  0x4D
#define RAW_RIGHT 0x4E
#define RAW_LEFT  0x4F

/* one key from the window's messages: 0, QK_UP..QK_RIGHT, or the character (upper case);
   any = also keys the game does not use (as 0xFF) */
static unsigned char next_key(int any)
{
    struct IntuiMessage *m;
    unsigned char k = 0;

    while (!k && (m = (struct IntuiMessage *)GetMsg(win->UserPort))) {
        ULONG cls = m->Class;
        UWORD code = m->Code;

        ReplyMsg((struct Message *)m);
        if (cls == IDCMP_VANILLAKEY) {
            k = (unsigned char)code;
            if (k >= 'a' && k <= 'z')
                k -= 'a' - 'A';
            switch (k) {
            case 'Q': case 'P': case 'Y': case 'N': case 'X':
            case '1': case '2': case '3': case '4':
                break;
            default:
                k = any ? 0xFF : 0;
            }
        } else if (cls == IDCMP_RAWKEY && !(code & IECODE_UP_PREFIX)) {
            switch (code) {
            case RAW_UP:    k = QK_UP;    break;
            case RAW_DOWN:  k = QK_DOWN;  break;
            case RAW_LEFT:  k = QK_LEFT;  break;
            case RAW_RIGHT: k = QK_RIGHT; break;
            default:        k = any ? 0xFF : 0;
            }
        }
    }
    return k;
}

unsigned char plat_key(void)
{
    return next_key(0);
}

void plat_wait_key(void)
{
    while (next_key(1))                         /* forget keys pressed before */
        ;
    for (;;) {
        WaitPort(win->UserPort);
        if (next_key(1))
            return;
    }
}

#define JOY1DAT (*(volatile UWORD *)0xDFF00C)   /* the joystick in port 2 */
#define CIAAPRA (*(volatile UBYTE *)0xBFE001)   /* bit 7 = fire in port 2, 0 = pressed */

unsigned char plat_stick(void)
{
    UWORD j = JOY1DAT;

    if ((j >> 9 ^ j >> 8) & 1) return 1;        /* up */
    if ((j >> 1 ^ j) & 1)      return 2;        /* down */
    if (j & 0x0200)            return 3;        /* left */
    if (j & 0x0002)            return 4;        /* right */
    return 0;
}

unsigned char plat_fire(void)
{
    return !(CIAAPRA & 0x80);
}
