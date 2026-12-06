/* Quest of the Four - Apple II client: screen, joystick, keyboard, clock.
 *
 * The screen is the 40 column text page 1 ($0400), written directly. Its rows are interleaved in
 * memory (row_base). The text characters are fixed in ROM, so the map uses the ASCII substitutes
 * from docs/protocol.md (decision 9), doubled for the 2-character cells, plus a few MouseText
 * characters of the //e enhanced (ALTCHARSET on): a checkerboard wall, a diamond for the altar,
 * a line as the divider. Our own hero and home floor are inverse.
 *
 * Screen codes with ALTCHARSET on: $00-$3F inverse, $40-$5F MouseText, $80-$FF normal.
 */
#include <conio.h>
#include <joystick.h>
#include <string.h>
#include "fujinet-network.h"
#include "platform.h"
#include "quest_platform.h"

#define MT_CHECKER1  0x56       /* MouseText */
#define MT_CHECKER2  0x57
#define MT_DIAMOND   0x5B
#define MT_LINE      0x53

static unsigned char have_joystick;

static unsigned char *row_base(unsigned char row)
{
    return (unsigned char *)(0x400 + (row & 7) * 0x80 + (row >> 3) * 0x28);
}

static unsigned char normal(unsigned char c)    /* ASCII -> normal screen code */
{
    if (c >= 0x60) c -= 0x20;                   /* lower case shown upper case */
    return c | 0x80;
}

static unsigned char inverse(unsigned char c)   /* ASCII -> inverse screen code */
{
    if (c >= 0x60) c -= 0x20;
    return c >= 0x40 ? c - 0x40 : c;
}

unsigned char plat_init(void)
{
    videomode(VIDEOMODE_40COL);
    *(unsigned char *)0xC00F = 0;               /* ALTCHARSET on: MouseText instead of flashing */
    clrscr();
    cursor(0);
    if (network_init() != FN_ERR_OK)
        return 0;
    have_joystick = joy_install(a2e_stdjoy_joy) == JOY_ERR_OK;
    return 1;
}

/* The Apple II has no timer: count the starts of vertical blanks ($C019 bit 7 = 0 during the
   blank on the //e) each time someone asks. When the program is busy for longer than a frame,
   frames are missed and this clock runs slow - waits get longer, never shorter. The core also
   sends PING by TICK frames, so the server never misses us. */
unsigned int plat_clock(void)
{
    static unsigned int frames;
    static unsigned char was = 0x80;
    unsigned char now = *(volatile unsigned char *)0xC019 & 0x80;

    if (!now && was)
        ++frames;
    was = now;
    return frames;
}

/* ---- the connect screen ---- */

void plat_clear(void)
{
    clrscr();
}

void plat_print(const char *s)
{
    for (; *s; ++s) {
        if (*s == '\n')
            cputc('\r');
        cputc(*s);
    }
}

void plat_wait_key(void)
{
    while (kbhit())
        cgetc();
    cgetc();
}

/* ---- the game screen ---- */

void plat_game_screen(void)
{
    clrscr();
}

void plat_text(unsigned char row, unsigned char col, const char *s, unsigned char width)
{
    unsigned char *p = row_base(row) + col;

    while (width && col < 40) {
        *p++ = normal(*s ? *s++ : ' ');
        --width;
        ++col;
    }
}

void plat_divider(unsigned char row)
{
    memset(row_base(row), MT_LINE, 40);
}

void plat_cell(unsigned char row, unsigned char x, unsigned char tile,
               unsigned char kind, unsigned char id, unsigned char flags)
{
    unsigned char *p = row_base(row) + x * 2;
    const char *a = "??";

    switch (kind) {
    case K_PLAYER:                      /* @ + number (* when carrying the core), our own inverse */
    case K_BOUNTY:                      /* with a bounty on their head: @ + '!' */
        p[0] = flags & CELL_CORE ? '*' : '@';
        p[1] = kind == K_BOUNTY ? '!' : '0' + id;
        if (flags & CELL_OWN) {
            p[0] = inverse(p[0]);
            p[1] = inverse(p[1]);
        } else {
            p[0] = normal(p[0]);
            p[1] = normal(p[1]);
        }
        return;
    case K_AWAY:     p[0] = normal('0' + id); p[1] = normal('z'); return;
    case K_CORE:                        /* no colours: a free core is inverse, a sealed one rests on
                                           the altar (tile = the tile under the figure) */
        p[0] = tile == TILE_ALTAR ? normal('<') : inverse('<');
        p[1] = tile == TILE_ALTAR ? normal('>') : inverse('>');
        return;
    case K_ORC:      a = "oo"; break;
    case K_SKELETON: a = "ss"; break;
    case K_DRAGON:   a = "DD"; break;
    case K_PHANTOM:  a = "WW"; break;
    case K_NONE:
        switch (tile) {
        case TILE_GRASS:    a = ". "; break;
        case TILE_WALL:     p[0] = MT_CHECKER1; p[1] = MT_CHECKER2; return;
        case TILE_SWAMP:    a = "~~"; break;
        case TILE_FOREST:   a = "TT"; break;
        case TILE_MOUNTAIN: a = "/\\"; break;
        case TILE_MOONGATE: a = "()"; break;
        case TILE_SHRINE:   a = "++"; break;
        case TILE_ALTAR:    p[0] = p[1] = MT_DIAMOND; return;
        case 0xFF:          a = "  "; break;                      /* outside the map */
        default:
            if (tile >= TILE_HOME && tile < TILE_HOME + 4) {
                if (flags & CELL_OWN) {                         /* our own home floor inverse */
                    p[0] = p[1] = inverse(':');
                    return;
                }
                a = "::";
            }
        }
        break;
    }
    p[0] = normal(a[0]);
    p[1] = normal(a[1]);
}

/* ---- input ---- */

static unsigned char stick_now;

unsigned char plat_stick(void)
{
    unsigned char j = have_joystick ? joy_read(JOY_1) : 0;

    stick_now = j;
    if (JOY_UP(j)) return 1;
    if (JOY_DOWN(j)) return 2;
    if (JOY_LEFT(j)) return 3;
    if (JOY_RIGHT(j)) return 4;
    return 0;
}

unsigned char plat_fire(void)
{
    return JOY_BTN_1(stick_now) ? 1 : 0;    /* read with the stick just before */
}

/* the keyboard: arrow keys = one step */
unsigned char plat_key(void)
{
    char k;

    if (!kbhit())
        return 0;
    k = cgetc();
    switch (k) {
    case CH_CURS_UP:    return QK_UP;
    case CH_CURS_DOWN:  return QK_DOWN;
    case CH_CURS_LEFT:  return QK_LEFT;
    case CH_CURS_RIGHT: return QK_RIGHT;
    case 'q': case 'Q': return QK_QUIT;
    case 'p': case 'P': return 'P';
    case 'y': case 'Y': return 'Y';
    case 'n': case 'N': return 'N';
    case 'x': case 'X': return 'X';
    case '1': case '2': case '3': case '4': return k;
    }
    return 0;
}
