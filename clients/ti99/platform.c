/* Quest of the Four - TI-99/4A client: screen, fonts, colours, joystick, keyboard, clock.
 *
 * The screen is the video chip's bitmap mode (Graphics II): 32x24 characters, 256 patterns for each
 * third of the screen (8 rows), and two colours for every pixel row of a pattern. The map uses it as a
 * character screen: every tile and figure half is a pattern with its colours, loaded once, and a map
 * cell is two bytes in the name table. That is what makes scrolling fast enough.
 *
 * The text (status, messages, connect screen) is 40 columns in the console's own font, whose
 * characters are 6 pixels wide: four characters fill three screen characters. Every text row therefore
 * has 30 patterns of its own, and text is drawn into those. The lowest third of the game screen holds
 * both: patterns 0-63 are tiles, 64-243 the six text rows.
 *
 * 32 characters hold 16 map cells of the 20 the core sends: a window, normally cells 2-17 with the hero
 * (cell 10) in the middle. At the left and right edge of the map the core does not scroll and the hero walks
 * away from the middle: the window follows. For that all 20 cells are kept in video memory (V_CELLS).
 *
 * Video memory: patterns >0000, names >1800, sprites >1B00 (none), colours >2000, all cells >3800.
 *
 * The clock counts the video interrupt. The console's interrupt routine reads the video chip's status,
 * which spoils a video address being set just then: vaddr() keeps it out for those two bytes.
 */
#include <stdarg.h>
#include <string.h>
#include <stdio.h>
#include <vdp.h>
#include <kscan.h>
#include "fujinet-network.h"
#include "platform.h"
#include "quest_platform.h"
#include "tiles.h"

#define V_PATTERNS 0x0000
#define V_NAMES    0x1800
#define V_SPRITES  0x1B00
#define V_COLOURS  0x2000
#define V_CELLS    0x3800               /* the names of the whole viewport, 17 rows of 40 */

/* ---- small parts of a C library that libti99ALL does not have ------------------------------- */

int strncmp(const char *a, const char *b, int n)
{
    for (; n > 0; --n, ++a, ++b)
        if (*a != *b || !*a)
            return (unsigned char)*a - (unsigned char)*b;
    return 0;
}

int sprintf(char *out, const char *fmt, ...)
{
    char *start = out, digits[6];
    const char *s;
    unsigned int v;
    unsigned char width, n;
    va_list ap;

    va_start(ap, fmt);
    for (; *fmt; ++fmt) {
        if (*fmt != '%') {
            *out++ = *fmt;
            continue;
        }
        for (width = 0, ++fmt; *fmt >= '0' && *fmt <= '9'; ++fmt)
            width = width * 10 + (*fmt - '0');
        if (*fmt == 's') {
            for (s = va_arg(ap, const char *); *s; ++s)
                *out++ = *s;
        } else if (*fmt == 'c') {
            *out++ = (char)va_arg(ap, int);
        } else {                                /* u */
            v = va_arg(ap, unsigned int);
            n = 0;
            do
                digits[n++] = '0' + v % 10;
            while ((v /= 10) != 0);
            for (; width > n; --width)
                *out++ = ' ';
            while (n)
                *out++ = digits[--n];
        }
    }
    va_end(ap);
    *out = 0;
    return out - start;
}

/* ---- video memory ---------------------------------------------------------------------------- */

static void vaddr(unsigned int a)               /* the next bytes are written from here on */
{
    VDP_INT_DISABLE;
    VDP_SET_ADDRESS_WRITE(a);
    VDP_INT_ENABLE;
}

static void vfill(unsigned int a, unsigned char c, int n)
{
    vaddr(a);
    raw_vdpmemset(c, n);
}

static void vcopy(unsigned int a, const unsigned char *p, int n)
{
    vaddr(a);
    raw_vdpmemcpy(p, n);
}

/* ---- the clock --------------------------------------------------------------------------------- */

/* called by the console's interrupt routine, in its own registers */
void quest_tick(void);
__asm__("\tpseg\n\teven\n\tdef quest_tick\nquest_tick\n\tinc @quest_frames\n\tb *r11\n");
volatile unsigned int quest_frames;

unsigned int plat_clock(void)
{
    return quest_frames;
}

/* ---- the tiles' patterns ----------------------------------------------------------------------- */

/* the video chip's colours: ink * 16 + paper */
#define BLACK    1
#define GREEN    2
#define LGREEN   3
#define BLUE     4
#define LBLUE    5
#define DRED     6
#define CYAN     7
#define RED      8
#define LRED     9
#define YELLOW   10
#define LYELLOW  11
#define DGREEN   12
#define MAGENTA  13
#define GREY     14
#define WHITE    15
#define ON(ink, paper) ((ink) << 4 | (paper))
#define INVERSE(c)     ((unsigned char)((c) << 4 | (c) >> 4))
#define TEXT_COLOUR    ON(WHITE, BLACK)

/* pattern numbers 0-63: the same in all three thirds. L and R halves are neighbours. */
#define P_BLANK    0
#define P_UNKNOWN  1
#define P_TILES    2            /* 8 tiles x 2 */
#define P_HOME     18           /* 4 houses x 2 */
#define P_HERO     26           /* 4 */
#define P_HEROCORE 30           /* 4: carries the core */
#define P_NUMBER   34           /* 4: the number in the house's colour */
#define P_BOUNTY   38           /* ! */
#define P_AWAY     39           /* 4: the number in grey */
#define P_AWAYZ    43           /* Z */
#define P_CORE     44           /* sealed on the altar */
#define P_FREECORE 46
#define P_ORC      48
#define P_SKELETON 50
#define P_DRAGON   52
#define P_PHANTOM  54
#define P_OWN      56           /* our own house inverse: home L, home R, hero, hero + core, number, ! */
#define P_DIVIDER  62
#define P_TEXT     64           /* game screen, lowest third: 6 text rows x 30 */

static const unsigned char house_colour[4] = {
    ON(LRED, BLACK), ON(LBLUE, BLACK), ON(LGREEN, BLACK), ON(LYELLOW, BLACK)
};

static unsigned char font[64][8];       /* the console's characters 32-95, 6 pixels wide */
static unsigned char own_house;         /* whose inverse patterns are loaded */
static unsigned char game;              /* the game screen is up */
static unsigned char crow, ccol;        /* the cursor of the connect screen */
static unsigned char window;            /* the first viewport cell shown, 0-4 */
static unsigned char moved;             /* the window has moved: show all rows again */
static unsigned char draw_row;          /* the map row being drawn */
static unsigned char line[40], in_line; /* its names, when a cell of it has changed */
static char cline[41];                  /* its line */

#define GLYPH(code) glyphs[(code) - GLYPH_FIRST]
#define LETTER(c)   font[(c) - 32]

/* pattern n in one colour pair, in all three thirds */
static void pattern(unsigned char n, const unsigned char *g, unsigned char colour)
{
    unsigned int a;

    for (a = n * 8; a < 0x1800; a += 0x800) {
        vcopy(V_PATTERNS + a, g, 8);
        vfill(V_COLOURS + a, colour, 8);
    }
}

/* the console's letters stand at the left of their 8 pixels; as a figure's number in the middle */
static void letter(unsigned char n, unsigned char c, unsigned char colour)
{
    unsigned char g[8], i;

    for (i = 0; i < 8; ++i)
        g[i] = LETTER(c)[i] >> 1;
    pattern(n, g, colour);
}

static void pair(unsigned char n, unsigned char l, unsigned char r, unsigned char colour)
{
    pattern(n, GLYPH(l), colour);
    pattern(n + 1, GLYPH(r), colour);
}

static void load_tiles(void)
{
    static const struct { unsigned char n, l, r, colour; } pairs[] = {
        { P_TILES,      G_GRASS_L,    G_GRASS_R,    ON(GREEN, BLACK) },
        { P_TILES + 2,  G_WALL_L,     G_WALL_R,     ON(GREY, BLACK) },
        { P_TILES + 4,  G_SWAMP_L,    G_SWAMP_R,    ON(CYAN, BLUE) },
        { P_TILES + 6,  G_FOREST_L,   G_FOREST_R,   ON(DGREEN, BLACK) },
        { P_TILES + 8,  G_MOUNTAIN_L, G_MOUNTAIN_R, ON(YELLOW, BLACK) },
        { P_TILES + 10, G_MOONGATE_L, G_MOONGATE_R, ON(CYAN, BLACK) },
        { P_TILES + 12, G_SHRINE_L,   G_SHRINE_R,   ON(WHITE, BLACK) },
        { P_TILES + 14, G_ALTAR_L,    G_ALTAR_R,    ON(MAGENTA, BLACK) },
        { P_CORE,       G_CORE_L,     G_CORE_R,     ON(LYELLOW, BLACK) },
        { P_FREECORE,   G_CORE_L,     G_CORE_R,     ON(BLACK, LYELLOW) },
        { P_ORC,        G_ORC_L,      G_ORC_R,      ON(LGREEN, BLACK) },
        { P_SKELETON,   G_SKELETON_L, G_SKELETON_R, ON(WHITE, BLACK) },
        { P_DRAGON,     G_DRAGON_L,   G_DRAGON_R,   ON(RED, BLACK) },
        { P_PHANTOM,    G_PHANTOM_L,  G_PHANTOM_R,  ON(CYAN, BLACK) },
    };
    unsigned char i, c;

    letter(P_BLANK, ' ', ON(BLACK, BLACK));
    letter(P_UNKNOWN, '?', TEXT_COLOUR);
    for (i = 0; i < sizeof pairs / sizeof pairs[0]; ++i)
        pair(pairs[i].n, pairs[i].l, pairs[i].r, pairs[i].colour);
    for (i = 0; i < 4; ++i) {
        c = house_colour[i];
        pair(P_HOME + i * 2, G_HOME_L, G_HOME_R, c);
        pattern(P_HERO + i, GLYPH(G_HERO), c);
        pattern(P_HEROCORE + i, GLYPH(G_HERO_CORE), c);
        letter(P_NUMBER + i, '1' + i, c);
        letter(P_AWAY + i, '1' + i, ON(GREY, BLACK));
    }
    letter(P_BOUNTY, '!', ON(RED, BLACK));
    letter(P_AWAYZ, 'Z', ON(GREY, BLACK));
    pattern(P_DIVIDER, GLYPH(G_DIVIDER), ON(GREY, BLACK));
    own_house = 0;
}

/* our own house: only known when its first cell is drawn */
static void load_own(unsigned char house)
{
    unsigned char c = INVERSE(house_colour[house - 1]);

    own_house = house;
    pair(P_OWN, G_HOME_L, G_HOME_R, c);
    pattern(P_OWN + 2, GLYPH(G_HERO), c);
    pattern(P_OWN + 3, GLYPH(G_HERO_CORE), c);
    letter(P_OWN + 4, '0' + house, c);
    letter(P_OWN + 5, '!', ON(BLACK, RED));
}

static void look(void);

/* ---- text: 40 columns of 6 pixels, from pixel 8 ------------------------------------------------ */

/* the first of the 30 patterns of a text row */
static unsigned char row_patterns(unsigned char row)
{
    if (game)                           /* rows 17-20, 22, 23 */
        return P_TEXT + (row > 21 ? row - 18 : row - 17) * 30;
    return (row & 7) * 30;
}

/* the names of a text row: its patterns one after the other, a blank at both ends */
static void text_row(unsigned char row)
{
    unsigned char i, n = row_patterns(row), blank = game ? P_BLANK : 255;

    vaddr(V_NAMES + row * 32);
    VDPWD(blank);
    for (i = 0; i < 30; ++i)
        VDPWD(n++);
    VDPWD(blank);
}

void plat_text(unsigned char row, unsigned char col, const char *s, unsigned char width)
{
    unsigned char out[24], i, c, blank;
    unsigned int a;
    const unsigned char *g[4], *g0, *g1, *g2, *g3;

    /* the core's columns and widths are multiples of 4 */
    a = V_PATTERNS + (row >> 3) * 0x800 + (row_patterns(row) + (col >> 2) * 3) * 8;
    while (width && col < 40) {
        if (game && !(col & 15))
            look();
        for (i = 0, blank = 1; i < 4; ++i) {
            c = ' ';
            if (width && *s) {
                c = *s++;
                if (c >= 'a' && c <= 'z')
                    c -= 32;            /* shown upper case */
                if (c < 32 || c > 95)
                    c = ' ';
            }
            if (width)
                --width;
            if (c != ' ')
                blank = 0;
            g[i] = LETTER(c);
        }
        if (blank) {                    /* much faster, and most fields end with blanks */
            vfill(a, 0, 24);
            a += 24;
            col += 4;
            continue;
        }
        g0 = g[0]; g1 = g[1]; g2 = g[2]; g3 = g[3];
        for (i = 0; i < 8; ++i) {       /* 4 x 6 pixels -> 3 bytes */
            out[i] = *g0++ | *g1 >> 6;
            out[i + 8] = *g1++ << 2 | *g2 >> 4;
            out[i + 16] = *g2++ << 4 | *g3++ >> 2;
        }
        vcopy(a, out, 24);
        a += 24;
        col += 4;
    }
}

/* ---- setup and the connect screen --------------------------------------------------------------- */

unsigned char plat_init(void)
{
    static const unsigned char regs[8] = { 0x02, 0xE0, 0x06, 0xFF, 0x03, 0x36, 0x03, BLACK };
    unsigned char i, l;

    VDP_SET_REGISTER(1, 0x80);          /* screen off while it is set up */
    gPattern = 0;
    charset();                          /* the console's characters, from its GROM */
    vdpmemread(0x100, font[0], sizeof font);
    for (i = 0; i < 64; ++i)
        for (l = 0; l < 8; ++l)
            font[i][l] &= 0xFC;
    VDP_INT_CTRL = VDP_INT_CTRL_DISABLE_ALL;    /* no sprites, no sound list, no QUIT key */
    VDP_INT_HOOK = (volatile void *)quest_tick;
    VDP_SCREEN_TIMEOUT = 1;             /* odd: the console never switches the screen off */
    plat_clear();
    vfill(V_SPRITES, 0xD0, 1);          /* no sprites */
    VDP_INT_DISABLE;
    for (i = 0; i < 8; ++i)
        VDP_SET_REGISTER(i, regs[i]);
    VDP_REG1_KSCAN_MIRROR = regs[1];
    VDP_INT_ENABLE;
    return network_init() == FN_ERR_OK;
}

void plat_clear(void)
{
    unsigned char r;

    game = 0;
    vfill(V_NAMES, 255, 768);
    vfill(V_PATTERNS, 0, 0x1800);
    vfill(V_COLOURS, TEXT_COLOUR, 0x1800);
    for (r = 0; r < 24; ++r)
        text_row(r);
    crow = ccol = 0;
    cline[0] = 0;
}

void plat_print(const char *s)
{
    for (;;) {
        if (*s && *s != '\n' && ccol < 40) {
            cline[ccol++] = *s++;
            cline[ccol] = 0;
            continue;
        }
        plat_text(crow, 0, cline, 40);
        if (!*s)
            return;
        if (*s == '\n')
            ++s;
        if (++crow == 24)               /* the core never prints that much */
            plat_clear();
        ccol = 0;
        cline[0] = 0;
    }
}

/* ---- the game screen ---------------------------------------------------------------------------- */

void plat_game_screen(void)
{
    unsigned char r;

    vfill(V_NAMES, 255, 768);           /* nothing to see while the patterns change */
    vfill(V_PATTERNS, 0, 0x1800);
    vfill(V_COLOURS, TEXT_COLOUR, 0x1800);
    load_tiles();
    game = 1;
    vfill(V_NAMES, P_BLANK, 768);
    vfill(V_CELLS, P_BLANK, VIEW_H * 40);
    window = 2;
    moved = in_line = 0;
    for (r = 17; r < 24; ++r)
        if (r != 21)
            text_row(r);
}

void plat_divider(unsigned char row)
{
    vfill(V_NAMES + row * 32, P_DIVIDER, 32);
}

/* The cells of a row are collected in line[] and go to the video memory together: setting a video
   address for every cell took as long as a whole tick when all of them changed. */

static void vread(unsigned int a, unsigned char *p, int n)
{
    VDP_INT_DISABLE;
    VDP_SET_ADDRESS(a);
    VDP_INT_ENABLE;
    while (n--)
        *p++ = VDPRD();
}

static void line_done(void)
{
    if (!in_line)
        return;
    in_line = 0;
    vcopy(V_CELLS + draw_row * 40, line, 40);
    if (!moved)
        vcopy(V_NAMES + draw_row * 32, line + window * 2, 32);
}

/* all rows are drawn: the last one is still in line[], and perhaps the window has moved */
static void map_done(void)
{
    unsigned char r;

    line_done();
    if (!moved)
        return;
    moved = 0;
    for (r = 0; r < VIEW_H; ++r) {
        vread(V_CELLS + r * 40 + window * 2, line, 32);
        vcopy(V_NAMES + r * 32, line, 32);
    }
}

/* our hero stands in viewport cell x: show the 16 cells around it */
static void follow(unsigned char x)
{
    unsigned char w = x < 8 ? 0 : x > 12 ? 4 : x - 8;

    if (w != window) {
        window = w;
        moved = 1;
    }
}

static void put_cell(unsigned char x, unsigned char l, unsigned char r)
{
    if (!in_line) {
        vread(V_CELLS + draw_row * 40, line, 40);
        in_line = 1;
    }
    x *= 2;
    line[x] = l;
    line[x + 1] = r;
}

void plat_cell(unsigned char row, unsigned char x, unsigned char tile,
               unsigned char kind, unsigned char id, unsigned char flags)
{
    unsigned char l, r, own = flags & CELL_OWN;

    if (kind == K_NONE) {
        if (tile < 8) {
            l = P_TILES + tile * 2;
            r = l + 1;
        } else if (tile < TILE_HOME + 4) {
            if (own) {                  /* our own home floor inverse */
                if (own_house != tile - TILE_HOME + 1)
                    load_own(tile - TILE_HOME + 1);
                l = P_OWN;
            } else
                l = P_HOME + (tile - TILE_HOME) * 2;
            r = l + 1;
        } else
            l = r = tile == 0xFF ? P_BLANK : P_UNKNOWN;
    } else if (kind == K_PLAYER || kind == K_BOUNTY) {
        if (own)
            follow(x);
        id = (id - 1) & 3;              /* hero + number (or ! with a bounty) in the house's colour */
        if (own) {
            if (own_house != id + 1)
                load_own(id + 1);
            l = flags & CELL_CORE ? P_OWN + 3 : P_OWN + 2;
            r = kind == K_BOUNTY ? P_OWN + 5 : P_OWN + 4;
        } else {
            l = (flags & CELL_CORE ? P_HEROCORE : P_HERO) + id;
            r = kind == K_BOUNTY ? P_BOUNTY : P_NUMBER + id;
        }
    } else if (kind == K_AWAY) {        /* connection gone: number + Z, grey */
        l = P_AWAY + ((id - 1) & 3);
        r = P_AWAYZ;
    } else {
        switch (kind) {
        case K_CORE:     l = tile == TILE_ALTAR ? P_CORE : P_FREECORE; break;
        case K_ORC:      l = P_ORC;      break;
        case K_SKELETON: l = P_SKELETON; break;
        case K_DRAGON:   l = P_DRAGON;   break;
        case K_PHANTOM:  l = P_PHANTOM;  break;
        default:         l = 0;          break;
        }
        r = l + 1;
        if (!l)
            l = r = P_UNKNOWN;
    }
    put_cell(x, l, r);
}

/* a cell without a figure, of the row from plat_row() */
void plat_tile(unsigned char x, unsigned char tile, unsigned char flags)
{
    if (tile < 8) {
        tile = P_TILES + tile * 2;
        put_cell(x, tile, tile + 1);
    } else
        plat_cell(draw_row, x, tile, K_NONE, 0, flags);
}

/* ---- input ------------------------------------------------------------------------------------- */

/* one column of the keyboard: 8 keys, a bit is set while its key is down.
   Column 0: = space enter - FCTN SHIFT CTRL (bits 0-6). Columns 1, 2: bit 5 = S, D; bit 6 = W, E;
   bit 7 = X, C. Column 6: joystick 1, bits 0-4 = fire, left, right, down, up. */
static unsigned char column(unsigned char n)
{
    unsigned char k;

    __asm__ volatile("li r12,>0024\n\tldcr %1,3\n\tsrc r12,7\n\tli r12,>0006\n\tstcr %0,8"
                     : "=r"(k) : "r"(n) : "r12", "cc");
    return ~k;
}

#define SPACE 2

/* noticed while the screen was drawn: several messages in a row take long enough for more than one key */
#define KEYS 8
static unsigned char keys[KEYS], nkeys, fire_seen;

static unsigned char fire_down(void)
{
    return (column(6) & 1) || (column(0) & SPACE);
}

unsigned char plat_fire(void)
{
    unsigned char f = fire_seen;

    fire_seen = 0;
    return f || fire_down();
}

unsigned char plat_stick(void)
{
    unsigned char k = column(6), s;

    if (k & 0x10) return 1;
    if (k & 0x08) return 2;
    if (k & 0x02) return 3;
    if (k & 0x04) return 4;
    if (column(0) & SPACE) {            /* SPACE is fire: the arrow keys point at a house */
        k = column(2);
        s = column(1);
        if (k & 0x40) return 1;         /* E */
        if (s & 0x80) return 2;         /* X */
        if (s & 0x20) return 3;         /* S */
        if (k & 0x20) return 4;         /* D */
    }
    return 0;
}

/* the console's keyboard routine. It uses the interrupt routine's registers: keep that out. */
static unsigned char scan(void)
{
    VDP_INT_DISABLE;
    kscan(KSCAN_MODE_BASIC);
    VDP_INT_ENABLE;
    return KSCAN_KEY;
}

/* FCTN + E S D X = the arrow keys, one step; held down they repeat, which the console does not do */
static unsigned char new_key(void)
{
    static unsigned char held;
    static unsigned int next;
    unsigned char k = scan(), dir;

    dir = k == KEY_UP ? QK_UP : k == KEY_DOWN ? QK_DOWN : k == KEY_LEFT ? QK_LEFT : k == KEY_RIGHT ? QK_RIGHT : 0;
    if (column(0) & SPACE)
        return 0;                       /* SPACE held: the arrow keys are the stick */
    if (!(KSCAN_STATUS & KSCAN_MASK)) { /* no new key */
        if (!dir || dir != held) {
            held = 0;
            return 0;
        }
        if ((int)(plat_clock() - next) < 0)
            return 0;
        next = plat_clock() + PLAT_HZ / 5;
        return dir;
    }
    held = dir;
    next = plat_clock() + PLAT_HZ / 2;
    if (dir)
        return dir;
    if (k >= 'a' && k <= 'z')
        k -= 32;
    if (k == 'P' || k == 'Y' || k == 'N' || k == 'X' || k == 'Q' || (k >= '1' && k <= '4'))
        return k;
    return 0;
}

unsigned char plat_key(void)
{
    unsigned char k;

    map_done();                         /* the core asks for keys right after drawing */
    if (!nkeys)
        return new_key();
    k = keys[0];
    --nkeys;
    memcpy(keys, keys + 1, KEYS - 1);
    return k;
}

/* Drawing the map takes 0.1 to 0.3 s, a message 0.1 s: longer than a short press. So the keys are looked
   at in between. */
static void look(void)
{
    if (nkeys < KEYS && (keys[nkeys] = new_key()) != 0)
        ++nkeys;
    if (fire_down())
        fire_seen = 1;
}

/* the core calls this before each row of the map */
void plat_row(unsigned char row)
{
    line_done();
    draw_row = row;
    if (!(row & 3))
        look();
}

void plat_wait_key(void)
{
    nkeys = 0;
    do
        scan();
    while (!(KSCAN_STATUS & KSCAN_MASK));
}
