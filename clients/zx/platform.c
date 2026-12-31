/* Quest of the Four - ZX Spectrum 48K client: screen, fonts, colours, joystick, keyboard, clock.
 *
 * The screen is the Spectrum's 256x192 bitmap with an 8x8 colour cell (attribute) each. The map
 * cells are the theme's 16x8 tiles (tools/tiles2atari.py -> build/tiles.h, the Atari's 8x8
 * halves), so each tile half sits in one colour cell and has its own ink colour, as on the C64;
 * "inverse" (our own hero, our home floor) swaps ink and paper in the attribute. 256 pixels hold
 * 16 map cells of the 20 viewport cells the core sends: a window, normally cells 2-17 with the
 * hero (cell 10) in the middle. At the left and right edge of the map the viewport stands still
 * and the hero walks away from the middle: the window follows. For that all 20 cells are kept.
 *
 * Text (connect screen, status, messages) is 40 columns in a 6-pixel font: the ROM's font
 * (at $3D00) with its 6 used columns squeezed to 5 and one blank column, made in plat_init().
 * Text cells don't line up with the colour cells: text rows are white on black.
 *
 * Input: the ROM's keyboard scan (LAST_K, FLAGS bit 5, from the 50 Hz interrupt) is the key
 * buffer; cursor keys 5-8 (with or without CAPS SHIFT) = one step. The joystick is a Kempston
 * (port 31); without one, SPACE is the fire button, and while it is held the cursor keys are the
 * stick (the direction to fire at), not steps.
 */
#include <string.h>
#include <stdlib.h>              /* inp, outp */
#include "fujinet-network.h"
#include "platform.h"
#include "quest_platform.h"
#include "tiles.h"

#define ATTRS    ((unsigned char *)0x5800)
#define ROMFONT  ((const unsigned char *)0x3D00)
#define LAST_K   (*(volatile unsigned char *)23560)
#define FLAGS    (*(volatile unsigned char *)23611)
#define FRAMES   (*(volatile unsigned int *)23672)  /* the low two of its three bytes */
#define BORDCR   (*(unsigned char *)23624)

/* colours: ink + 8 * paper, BRIGHT 0x40 */
enum { BLACK, BLUE, RED, MAGENTA, GREEN, CYAN, YELLOW, WHITE };
#define BRIGHT 0x40
#define INK(c) (c)
#define INVERSE(a) ((a) & BRIGHT | ((a) & 7) << 3)   /* black on the ink colour */

/* colour of each tile ID 0x00-0x07, then of the home floors and heroes of houses 1-4 */
static const unsigned char tile_colour[8] = {
    GREEN, WHITE, CYAN, GREEN | BRIGHT, YELLOW, CYAN | BRIGHT, YELLOW | BRIGHT, MAGENTA | BRIGHT
};
static const unsigned char house_colour[5] = {
    WHITE | BRIGHT, RED | BRIGHT, BLUE | BRIGHT, GREEN | BRIGHT, YELLOW | BRIGHT
};

static unsigned char font6[96][8];      /* the text font: 5 pixels + a blank column, left aligned */
static unsigned char cell_t[VIEW_H * VIEW_W], cell_f[VIEW_H * VIEW_W];
                                        /* all 20 viewport cells: the tile; kind << 4 | id << 2 | flags */
static unsigned char window;            /* the first viewport cell shown, 0-4 */
static unsigned char crow, ccol;        /* the cursor of the connect screen */

/* the screen address of character row r (0-23), pixel line l (0-7), byte column b (0-31).
   b is added here as a number: sccz80 (z88dk 2.5) scaled "line_at(r, l) + b" by 2 when the
   function returned the address of the line (found 2026-12-08, the text came out spread). */
static unsigned char *line_at(unsigned char r, unsigned char l, unsigned char b)
{
    return (unsigned char *)(0x4000 + ((unsigned int)(r & 0x18) << 8) + ((unsigned int)l << 8)
                             + ((r & 7) << 5) + b);
}

/* ---- text: 40 columns of 6 pixels, from pixel 8 ---- */

static unsigned char glyph_of(unsigned char c)
{
    if (c >= 'a' && c <= 'z')
        c -= 32;                        /* shown upper case */
    return c >= 32 && c < 128 ? c - 32 : 0;
}

/* one character at text column col (0-39) of character row r */
static void put6(unsigned char r, unsigned char col, unsigned char c)
{
    unsigned int x = 8 + col * 6;
    unsigned char b = x >> 3, shift = x & 7, l, keep_l, keep_r, *p;
    const unsigned char *g = font6[glyph_of(c)];
    unsigned int v;

    keep_l = ~(0xFC >> shift);
    keep_r = ~(unsigned char)(0xFC00 >> shift);
    for (l = 0; l < 8; ++l) {
        p = line_at(r, l, b);
        v = (unsigned int)g[l] << 8 >> shift;
        p[0] = (p[0] & keep_l) | (v >> 8);
        if (shift > 2)
            p[1] = (p[1] & keep_r) | (unsigned char)v;
    }
}

/* clears character rows r0..r1 (bitmap) and sets their colour */
static void clear_rows(unsigned char r0, unsigned char r1, unsigned char attr)
{
    unsigned char r, l;

    for (r = r0; r <= r1; ++r) {
        for (l = 0; l < 8; ++l)
            memset(line_at(r, l, 0), 0, 32);
        memset(ATTRS + r * 32, attr, 32);
    }
}

/* ---- setup and clock ---- */

unsigned char plat_init(void)
{
    unsigned char i, l, b;

    /* the 6-pixel font from the ROM's: columns 1, 2, 3+4, 5, 6 -> bits 7-3, bit 2 blank */
    for (i = 0; i < 96; ++i)
        for (l = 0; l < 8; ++l) {
            b = ROMFONT[i * 8 + l];
            font6[i][l] = (b & 0x60) << 1 | ((b & 0x18) ? 0x20 : 0) | (b & 0x06) << 2;
        }
    BORDCR = 0;                         /* black border, also for the ROM's own use */
    outp(0xFE, 0);
    plat_clear();
    return network_init() == FN_ERR_OK;
}

/* the ROM's frame counter: three bytes, the low two are enough */
unsigned int plat_clock(void)
{
    unsigned int t;

    do                                  /* the interrupt may count between the two bytes */
        t = FRAMES;
    while (t != FRAMES);
    return t;
}

/* ---- the connect screen ---- */

void plat_clear(void)
{
    clear_rows(0, 23, INK(WHITE));
    crow = ccol = 0;
}

static void scroll_text(void)
{
    unsigned char r, l;

    for (r = 0; r < 23; ++r)
        for (l = 0; l < 8; ++l)
            memcpy(line_at(r, l, 0), line_at(r + 1, l, 0), 32);
    clear_rows(23, 23, INK(WHITE));
}

void plat_print(const char *s)
{
    for (; *s; ++s) {
        if (*s == '\n' || ccol == 40) {
            ccol = 0;
            if (++crow == 24) {
                scroll_text();
                crow = 23;
            }
            if (*s == '\n')
                continue;
        }
        put6(crow, ccol++, *s);
    }
}

void plat_wait_key(void)
{
    FLAGS &= ~0x20;                     /* forget earlier keys */
    while (!(FLAGS & 0x20))
        ;
    FLAGS &= ~0x20;
}

/* ---- the game screen ---- */

void plat_game_screen(void)
{
    plat_clear();
    memset(cell_t, 0xFF, sizeof cell_t);    /* outside the map: blank */
    memset(cell_f, 0, sizeof cell_f);
    window = 2;
}

void plat_text(unsigned char row, unsigned char col, const char *s, unsigned char width)
{
    while (width && col < 40) {
        put6(row, col++, *s ? *s++ : ' ');
        --width;
    }
}

void plat_divider(unsigned char row)
{
    memset(line_at(row, 3, 0), 0xFF, 32);
    memset(ATTRS + row * 32, INK(WHITE), 32);
}

/* an 8x8 glyph at character row r, column c, in colour attr */
static void put8(unsigned char r, unsigned char c, const unsigned char *g, unsigned char attr)
{
    unsigned char l;

    for (l = 0; l < 8; ++l)
        *line_at(r, l, c) = g[l];
    ATTRS[r * 32 + c] = attr;
}

#define GLYPH(code) glyphs[(code) - GLYPH_FIRST]
#define ROMCHAR(c)  (ROMFONT + ((c) - 32) * 8)

static void show_cell(unsigned char row, unsigned char x, unsigned char tile,
                      unsigned char kind, unsigned char id, unsigned char flags)
{
    static const unsigned char blank[8];
    const unsigned char *l, *r;
    unsigned char col, c, own = flags & CELL_OWN;

    if (x < window || x > window + 15)  /* outside the 16 shown cells */
        return;
    col = (x - window) * 2;
    switch (kind) {
    case K_PLAYER:                      /* hero + number in the house colour, our own inverse */
    case K_BOUNTY:                      /* with a bounty on their head: hero + '!' */
        c = house_colour[id & 3 ? id : 4];
        if (own)
            c = INVERSE(c);
        put8(row, col, GLYPH(flags & CELL_CORE ? G_HERO_CORE : G_HERO), c);
        put8(row, col + 1, ROMCHAR(kind == K_BOUNTY ? '!' : '0' + id),
             kind == K_BOUNTY ? (own ? INVERSE(RED | BRIGHT) : RED | BRIGHT) : c);
        return;
    case K_AWAY:                        /* connection gone: number + z, grey */
        put8(row, col, ROMCHAR('0' + id), WHITE);
        put8(row, col + 1, ROMCHAR('Z'), WHITE);
        return;
    case K_CORE:                        /* a free core inverse, a sealed one on the altar plain */
        l = GLYPH(G_CORE_L);
        r = GLYPH(G_CORE_R);
        c = tile == TILE_ALTAR ? YELLOW | BRIGHT : INVERSE(YELLOW | BRIGHT);
        break;
    case K_ORC:      l = GLYPH(G_ORC_L);      r = GLYPH(G_ORC_R);      c = GREEN | BRIGHT;   break;
    case K_SKELETON: l = GLYPH(G_SKELETON_L); r = GLYPH(G_SKELETON_R); c = WHITE | BRIGHT;   break;
    case K_DRAGON:   l = GLYPH(G_DRAGON_L);   r = GLYPH(G_DRAGON_R);   c = RED | BRIGHT;     break;
    case K_PHANTOM:  l = GLYPH(G_PHANTOM_L);  r = GLYPH(G_PHANTOM_R);  c = CYAN;             break;
    case K_NONE:
        if (tile < 8) {
            static const unsigned char left[8] = {
                G_GRASS_L, G_WALL_L, G_SWAMP_L, G_FOREST_L, G_MOUNTAIN_L, G_MOONGATE_L, G_SHRINE_L, G_ALTAR_L };
            static const unsigned char right[8] = {
                G_GRASS_R, G_WALL_R, G_SWAMP_R, G_FOREST_R, G_MOUNTAIN_R, G_MOONGATE_R, G_SHRINE_R, G_ALTAR_R };
            l = GLYPH(left[tile]);
            r = GLYPH(right[tile]);
            c = tile_colour[tile];
        } else if (tile >= TILE_HOME && tile < TILE_HOME + 4) {
            l = GLYPH(G_HOME_L);
            r = GLYPH(G_HOME_R);
            c = house_colour[tile - TILE_HOME + 1];
            if (own)
                c = INVERSE(c);         /* our own home floor inverse as well */
        } else if (tile == 0xFF) {      /* outside the map */
            l = r = blank;
            c = BLACK;
        } else {
            l = r = ROMCHAR('?');
            c = WHITE;
        }
        break;
    default:
        l = r = ROMCHAR('?');
        c = WHITE;
    }
    put8(row, col, l, c);
    put8(row, col + 1, r, c);
}

/* moves one line of 32 bytes n bytes to the left (left = 1) or to the right */
static void shift_line(unsigned char *p, unsigned char n, unsigned char left)
{
    if (left)
        memmove(p, p + n, 32 - n);
    else
        memmove(p + n, p, 32 - n);
}

/* our hero stands in viewport cell x: show the 16 cells around it. The picture is shifted, only
   the columns that come into view are drawn. Rows below the hero may still hold the cells of the
   last tick: the core sends their changes after this. */
static void follow(unsigned char x)
{
    unsigned char w = x < 8 ? 0 : x > 12 ? 4 : x - 8;
    unsigned char left = w > window, n = left ? w - window : window - w, r, l, i, f, id;
    unsigned int c;

    if (!n)
        return;
    window = w;
    for (r = 0; r < VIEW_H; ++r) {
        for (l = 0; l < 8; ++l)
            shift_line(line_at(r, l, 0), n * 2, left);
        shift_line(ATTRS + r * 32, n * 2, left);
        x = left ? w + 16 - n : w;      /* the first new column */
        c = r * VIEW_W + x;
        for (i = 0; i < n; ++i, ++x, ++c) {
            f = cell_f[c];
            id = f >> 2 & 3;
            show_cell(r, x, cell_t[c], f >> 4, id ? id : 4, f & 3);
        }
    }
}

void plat_cell(unsigned char row, unsigned char x, unsigned char tile,
               unsigned char kind, unsigned char id, unsigned char flags)
{
    unsigned int c = row * VIEW_W + x;

    cell_t[c] = tile;
    cell_f[c] = kind << 4 | (id & 3) << 2 | flags;
    if (kind != K_NONE && (flags & CELL_OWN))
        follow(x);
    show_cell(row, x, tile, kind, id, flags);
}

/* ---- input ---- */

/* keyboard half-rows (active low): 6-0 at port $EFFE (0 = bit 0, 8 = bit 2, 7 = bit 3, 6 = bit 4),
   1-5 at $F7FE (5 = bit 4), SPACE at $7FFE bit 0 */
static unsigned char space_held(void)
{
    return !(inp(0x7FFE) & 1);
}

/* the cursor keys as a stick: 1-4 = up, down, left, right */
static unsigned char cursor_stick(void)
{
    unsigned char k = ~inp(0xEFFE);

    if (k & 0x08) return 1;             /* 7 */
    if (k & 0x10) return 2;             /* 6 */
    if (!(inp(0xF7FE) & 0x10)) return 3;    /* 5 */
    if (k & 0x04) return 4;             /* 8 */
    return 0;
}

/* a Kempston joystick: bits 0-4 right, left, down, up, fire. Without one, the port reads what
   happens to be on the bus (often $FF): bits 5-7 set mean "no Kempston". */
static unsigned char kempston(void)
{
    unsigned char k = inp(31);

    return k & 0xE0 ? 0 : k;
}

unsigned char plat_stick(void)
{
    unsigned char k = kempston();

    if (k & 8) return 1;
    if (k & 4) return 2;
    if (k & 2) return 3;
    if (k & 1) return 4;
    return space_held() ? cursor_stick() : 0;
}

unsigned char plat_fire(void)
{
    return (kempston() & 0x10) != 0 || space_held();
}

/* the ROM's last key (LAST_K, new when FLAGS bit 5 is set): cursor keys = one step */
unsigned char plat_key(void)
{
    unsigned char k;

    if (!(FLAGS & 0x20))
        return 0;
    FLAGS &= ~0x20;
    k = LAST_K;
    if (space_held())                   /* SPACE held: the cursor keys are the stick */
        return 0;
    switch (k) {
    case 11: case '7': return QK_UP;    /* CAPS SHIFT + 7 = cursor up, or 7 alone */
    case 10: case '6': return QK_DOWN;
    case 8:  case '5': return QK_LEFT;
    case 9:  case '8': return QK_RIGHT;
    case 'q': case 'Q': return QK_QUIT;
    case 'p': case 'P': return 'P';
    case 'y': case 'Y': return 'Y';
    case 'n': case 'N': return 'N';
    case 'x': case 'X': return 'X';
    case '1': case '2': case '3': case '4': return k;
    }
    return 0;
}
