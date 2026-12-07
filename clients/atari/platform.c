/* Quest of the Four - Atari XL/XE client: screen, font, joystick, keyboard, clock.
 *
 * The screen is the OS's 40x24 text screen (GRAPHICS 0). The client writes straight into screen
 * memory, which is much faster than printing; screen memory holds "internal" screen codes, not
 * ATASCII, hence internal(). The theme's tiles (themes/aetheria/tiles.txt) become characters
 * 0x40-0x5F of a RAM copy of the font (tools/tiles2atari.py -> build/tiles.h). GRAPHICS 0 has
 * one colour, so our own home floor and our own hero are drawn inverse instead of in colour.
 */
#include <atari.h>
#include <conio.h>
#include <string.h>
#include "fujinet-network.h"
#include "platform.h"
#include "quest_platform.h"

/* G_<NAME>_L / G_<NAME>_R: the left and right half of each 16 pixel wide tile, G_<NAME> for
   8 pixel wide ones, glyphs[][8] the bitmaps */
#include "tiles.h"
#define G_UNKNOWN 0x1F          /* '?' */
#define INV       0x80          /* bit 7 of a screen code: inverse video */

unsigned char *plat_screen;                    /* 40x24 bytes of screen codes (SAVMSC) */
#define screen plat_screen
unsigned char *plat_rowp;                      /* PLAT_ROW's row */
unsigned char plat_tl[256], plat_tr[256];       /* tile ID -> left/right screen code */
static void setup_tiles(void);
static unsigned char fontbuf[2048];            /* the font goes to the 1 KB boundary inside */

static unsigned char internal(unsigned char c)  /* ATASCII -> screen code */
{
    if (c < 0x20) return c + 0x40;
    if (c < 0x60) return c - 0x20;
    return c;
}

/* Copies the ROM font to RAM and replaces characters 0x40-0x5F with the theme's tiles. The
   font must start on a 1 KB boundary, because CHBAS holds only the high byte of its address. */
static void setup_font(void)
{
    unsigned char *font = (unsigned char *)(((unsigned)fontbuf + 1023) & 0xFC00);
    unsigned char i;

    memcpy(font, (void *)0xE000, 1024);                 /* the ROM font */
    for (i = 0; i < NGLYPHS; ++i)
        memcpy(font + (GLYPH_FIRST + i) * 8, glyphs[i], 8);
    OS.chbas = (unsigned)font >> 8;
}

unsigned char plat_init(void)
{
    OS.soundr = 0;                      /* quiet SIO: it would buzz on every poll */
    OS.crsinh = 1;                      /* no cursor */
    screen = OS.savmsc;
    clrscr();
    if (network_init() != FN_ERR_OK)
        return 0;
    setup_font();
    setup_tiles();
    return 1;
}

/* a clock: the low 16 bits of RTCLOK, counted up 50 times per second (PAL) by the OS */
unsigned int plat_clock(void)
{
    unsigned char hi, lo;

    do {
        hi = OS.rtclok[1];
        lo = OS.rtclok[2];
    } while (hi != OS.rtclok[1]);       /* the VBI may count between the two reads */
    return (hi << 8) | lo;
}

/* ---- the connect screen ---- */

void plat_clear(void)
{
    clrscr();
}

void plat_print(const char *s)
{
    while (*s) {
        if (*s == '\n')
            cputs("\r\n");
        else
            cputc(*s);
        ++s;
    }
}

void plat_wait_key(void)
{
    OS.ch = 0xFF;
    cgetc();
}

/* ---- the game screen ---- */

void plat_game_screen(void)
{
    clrscr();
}

void plat_text(unsigned char row, unsigned char col, const char *s, unsigned char width)
{
    unsigned char *p = screen + row * 40 + col;

    while (width && col < 40) {
        *p++ = *s ? internal(*s++) : 0;
        --width;
        ++col;
    }
}

void plat_divider(unsigned char row)
{
    memset(screen + row * 40, G_DIVIDER, 40);
}

/* tile ID -> two characters; a first version of a client can use the ASCII substitutes from
   docs/protocol.md (Tiles) instead */
void plat_cell(unsigned char row, unsigned char x, unsigned char tile,
               unsigned char kind, unsigned char id, unsigned char flags)
{
    unsigned char *p = screen + row * 40 + x * 2;
    unsigned char inv = flags & CELL_OWN ? INV : 0;

    switch (kind) {
    case K_PLAYER:                      /* hero + number, our own inverse */
    case K_BOUNTY:                      /* with a bounty on their head: hero + '!' */
        p[0] = (flags & CELL_CORE ? G_HERO_CORE : G_HERO) | inv;
        p[1] = internal(kind == K_BOUNTY ? '!' : '0' + id) | inv;
        return;
    case K_AWAY:                        /* connection gone: number + z */
        p[0] = internal('0' + id);
        p[1] = internal('z');
        return;
    case K_CORE:                        /* no colours: a free core is inverse, a sealed one rests on
                                           the altar (tile = the tile under the figure) */
        inv = tile == TILE_ALTAR ? 0 : INV;
        p[0] = G_CORE_L | inv;
        p[1] = G_CORE_R | inv;
        return;
    case K_ORC:      p[0] = G_ORC_L;      p[1] = G_ORC_R;      return;
    case K_SKELETON: p[0] = G_SKELETON_L; p[1] = G_SKELETON_R; return;
    case K_DRAGON:   p[0] = G_DRAGON_L;   p[1] = G_DRAGON_R;   return;
    case K_PHANTOM:  p[0] = G_PHANTOM_L;  p[1] = G_PHANTOM_R;  return;
    case K_NONE:     break;
    default:         p[0] = p[1] = G_UNKNOWN;                  return;
    }
    p[0] = plat_tl[tile] | inv;
    p[1] = plat_tr[tile] | inv;
}

/* the tile tables: tile ID -> two screen codes (our own home floor: plus inverse) */
static void setup_tiles(void)
{
    unsigned int t;
    unsigned char l, r;

    for (t = 0; t < 256; ++t) {
        switch (t) {
        case TILE_GRASS:    l = G_GRASS_L;    r = G_GRASS_R;    break;
        case TILE_WALL:     l = G_WALL_L;     r = G_WALL_R;     break;
        case TILE_SWAMP:    l = G_SWAMP_L;    r = G_SWAMP_R;    break;
        case TILE_FOREST:   l = G_FOREST_L;   r = G_FOREST_R;   break;
        case TILE_MOUNTAIN: l = G_MOUNTAIN_L; r = G_MOUNTAIN_R; break;
        case TILE_MOONGATE: l = G_MOONGATE_L; r = G_MOONGATE_R; break;
        case TILE_SHRINE:   l = G_SHRINE_L;   r = G_SHRINE_R;   break;
        case TILE_ALTAR:    l = G_ALTAR_L;    r = G_ALTAR_R;    break;
        case 0xFF:          l = r = 0;                          break;     /* outside the map */
        default:
            if (t >= TILE_HOME && t < TILE_HOME + 4) {
                l = G_HOME_L;
                r = G_HOME_R;
            } else
                l = r = G_UNKNOWN;
        }
        plat_tl[t] = l;
        plat_tr[t] = r;
    }
}

/* ---- input ---- */

/* the hardware, not STICK0/STRIG0: the OS skips copying them while SIO runs - nearly always here */
unsigned char plat_stick(void)
{
    unsigned char j = ~PIA.porta & 0x0F;

    /* The OS starts its attract mode (colours cycle, the "screensaver") after about 9 minutes
       without a key press, and the joystick doesn't count as one. The game screen changes all
       the time anyway, so keep the counter at 0. plat_stick() runs every pass of the loop. */
    OS.atract = 0;

    if (j & 1) return 1;
    if (j & 2) return 2;
    if (j & 4) return 3;
    if (j & 8) return 4;
    return 0;
}

unsigned char plat_fire(void)
{
    return GTIA_READ.trig0 == 0;
}

/* keyboard: OS.ch holds the code of the last key pressed (0xFF = none) */
#define KC_Q     0x2F
#define KC_P     0x0A
#define KC_Y     0x2B
#define KC_N     0x23
#define KC_X     0x16
#define KC_1     0x1F
#define KC_2     0x1E
#define KC_3     0x1A
#define KC_4     0x18
#define KC_UP    0x8E           /* CTRL + arrow keys */
#define KC_DOWN  0x8F
#define KC_LEFT  0x86
#define KC_RIGHT 0x87

unsigned char plat_key(void)
{
    unsigned char k = OS.ch;

    if (k == 0xFF)
        return 0;
    OS.ch = 0xFF;
    switch (k) {
    case KC_UP:    return QK_UP;
    case KC_DOWN:  return QK_DOWN;
    case KC_LEFT:  return QK_LEFT;
    case KC_RIGHT: return QK_RIGHT;
    }
    switch (k & 0xBF) {                 /* with or without Shift */
    case KC_Q: return QK_QUIT;
    case KC_P: return 'P';
    case KC_Y: return 'Y';
    case KC_N: return 'N';
    case KC_X: return 'X';
    case KC_1: return '1';
    case KC_2: return '2';
    case KC_3: return '3';
    case KC_4: return '4';
    }
    return 0;
}
