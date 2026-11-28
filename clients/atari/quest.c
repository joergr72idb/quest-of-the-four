/* Quest of the Four - Atari XL/XE client prototype (FujiNet, cc65 + fujinet-lib).
 *
 * Speaks Quest Protocol 1 (docs/protocol.md): HELLO, then MAP (tile IDs) and START as text
 * lines, then binary frames [type][len][payload] until TEXT. The map stays in RAM; the client
 * scrolls its 20x17 viewport itself and redraws once per TICK frame.
 *
 * Each cell is two characters wide, so the viewport fills the 40 columns (decision 11 in
 * docs/protocol.md). Joystick 1 or CTRL+arrows move, Q quits.
 *
 * Disconnects (decisions 14-16): PING after 5 s without sending anything; 10 s without a byte
 * from the server counts as lost. Then the client reconnects by itself for about a minute and
 * sends the token from START, so the server gives back the same figure.
 */
#include <atari.h>
#include <conio.h>
#include <stdio.h>
#include <string.h>
#include "fujinet-network.h"

#ifndef SERVER_HOST
#define SERVER_HOST "127.0.0.1"
#endif
#ifndef SERVER_PORT
#define SERVER_PORT "6540"
#endif
#ifndef PLAYER_NAME
#define PLAYER_NAME "ATARIXL"
#endif

#define MAP_MAX   64
#define VIEW_W    20
#define VIEW_H    17
#define VIEW_PX   10            /* where the player stands in the viewport (cell, row), decision 12 */
#define VIEW_PY   8
#define VIEW_ROW  0             /* first screen row of the viewport; rows 17-20 status,
                                   21 divider, 22-23 messages (decision 10) */
#define MAX_FIG   16

#define T_TICK    0x01
#define T_FIGURES 0x10
#define T_MSG     0x12
#define T_TEXT    0xFF

/* tiles (docs/protocol.md, decision 17) */
#define TILE_GRASS    0x00
#define TILE_WALL     0x01
#define TILE_SWAMP    0x02
#define TILE_FOREST   0x03
#define TILE_MOUNTAIN 0x04
#define TILE_MOONGATE 0x05
#define TILE_SHRINE   0x06
#define TILE_HOME     0x08      /* 0x08-0x0B: home floor of house 1-4 (decision 19) */

/* figure kinds */
#define K_PLAYER   1
#define K_GUARDIAN 2
#define K_AWAY     3
#define K_CORE     4            /* the aether core (decision 18) */

/* our own characters: internal codes 0x40-0x4D (ATASCII's control graphics, never printed;
   the divider in row 21 uses 0x52, which stays as it is) */
#define G_GRASS   0x40
#define G_WALL    0x41
#define G_SWAMP   0x42
#define G_PLAYER  0x43
#define G_GUARD_L 0x44
#define G_GUARD_R 0x45
#define G_FOREST  0x46
#define G_MOUNT   0x47
#define G_GATE_L  0x48
#define G_GATE_R  0x49
#define G_SHRINE  0x4A
#define G_HOME    0x4B
#define G_CORE_L  0x4C
#define G_CORE_R  0x4D
#define G_UNKNOWN 0x1F          /* '?' */
#define INV       0x80

#define NGLYPHS   14
static const unsigned char glyphs[NGLYPHS][8] = {
    { 0x00, 0x00, 0x00, 0x00, 0x10, 0x00, 0x00, 0x00 },     /* grass: one dot */
    { 0xFF, 0x11, 0x11, 0x11, 0xFF, 0x88, 0x88, 0x88 },     /* citadel wall: bricks */
    { 0x00, 0x32, 0x4C, 0x00, 0x00, 0x32, 0x4C, 0x00 },     /* swamp: waves */
    { 0x18, 0x18, 0x7E, 0x18, 0x18, 0x24, 0x42, 0x00 },     /* player */
    { 0x03, 0x0F, 0x19, 0x3F, 0x3F, 0x3F, 0x2A, 0x00 },     /* guardian, left half */
    { 0xC0, 0xF0, 0x98, 0xFC, 0xFC, 0xFC, 0xA8, 0x00 },     /* guardian, right half */
    { 0x10, 0x38, 0x7C, 0x38, 0x7C, 0xFE, 0x10, 0x10 },     /* forest: a fir */
    { 0x00, 0x08, 0x1C, 0x36, 0x6B, 0xDD, 0xFF, 0x00 },     /* mountain */
    { 0x07, 0x18, 0x20, 0x40, 0x40, 0x20, 0x18, 0x07 },     /* moon gate, left half */
    { 0xE0, 0x18, 0x04, 0x02, 0x02, 0x04, 0x18, 0xE0 },     /* moon gate, right half */
    { 0x18, 0x18, 0x7E, 0x7E, 0x18, 0x18, 0x18, 0x00 },     /* shrine: a cross */
    { 0x00, 0x44, 0x00, 0x11, 0x00, 0x44, 0x00, 0x11 },     /* home floor: fine dots */
    { 0x01, 0x03, 0x07, 0x0F, 0x0F, 0x07, 0x03, 0x01 },     /* core, left half */
    { 0x80, 0xC0, 0xE0, 0xF0, 0xF0, 0xE0, 0xC0, 0x80 },     /* core, right half */
};

static char host[40] = SERVER_HOST;
static char port[6] = SERVER_PORT;
static char spec[64];
static char text[64];
static char token[12];                  /* from START, sent back when reconnecting */
static unsigned char tries;             /* reconnect attempts since the last START */

static unsigned char map[MAP_MAX * MAP_MAX];
static unsigned char mw, mh, me;
static unsigned char fig_id[MAX_FIG], fig_kind[MAX_FIG], fig_x[MAX_FIG], fig_y[MAX_FIG];
static unsigned char nfig;
static unsigned char *screen;
static unsigned char fontbuf[2048];            /* the font goes to the 1 KB boundary inside */

/* ---- receiving ------------------------------------------------------------------------ */

static unsigned char rx[128];
static unsigned char rxpos, rxlen;
static unsigned char lost;
static unsigned int last_rx, last_tx;   /* jiffies of the last byte in, last line out */

#define PING_AFTER   250                /* jiffies: 5 s (PAL; 4.2 s on NTSC) */
#define SILENCE_LOST 500                /* 10 s without a byte from the server */

static unsigned int jiffies(void)       /* the low 16 bits of RTCLOK, 50 per second (PAL) */
{
    unsigned char hi, lo;

    do {
        hi = OS.rtclok[1];
        lo = OS.rtclok[2];
    } while (hi != OS.rtclok[1]);       /* the VBI may count between the two reads */
    return (hi << 8) | lo;
}

/* Fetches what has arrived. 0 = nothing new, 1 = bytes in rx, sets `lost` when the
   connection is gone. */
static unsigned char fill(void)
{
    static uint16_t waiting;
    static uint8_t connected, err;
    int16_t r;

    if (rxpos < rxlen)
        return 1;
    rxpos = rxlen = 0;
    if (network_status(spec, &waiting, &connected, &err) != FN_ERR_OK) {
        lost = 1;
        return 0;
    }
    if (waiting == 0) {
        if (!connected || jiffies() - last_rx > SILENCE_LOST)
            lost = 1;
        return 0;
    }
    if (waiting > sizeof rx)
        waiting = sizeof rx;
    r = network_read_nb(spec, rx, waiting);
    if (r <= 0) {
        if (r < 0)
            lost = 1;
        return 0;
    }
    rxlen = r;
    last_rx = jiffies();
    return 1;
}

static int get_byte(void)               /* waits; -1 = connection gone */
{
    while (!fill())
        if (lost)
            return -1;
    return rx[rxpos++];
}

static signed char get_line(char *buf, unsigned char max)
{
    unsigned char n = 0;
    int c;

    for (;;) {
        c = get_byte();
        if (c < 0)
            return -1;
        if (c == 10)
            break;
        if (c != 13 && n + 1 < max)
            buf[n++] = c;
    }
    buf[n] = 0;
    return n;
}

static void send_line(const char *s)
{
    unsigned char n = strlen(s);

    memcpy(text, s, n);
    text[n] = 13;
    text[n + 1] = 10;
    network_write(spec, text, n + 2);
    last_tx = jiffies();
}

/* ---- screen --------------------------------------------------------------------------- */

static unsigned char internal(unsigned char c)  /* ATASCII -> screen code */
{
    if (c < 0x20) return c + 0x40;
    if (c < 0x60) return c - 0x20;
    return c;
}

static void put_str(unsigned char row, unsigned char col, const char *s)
{
    unsigned char *p = screen + row * 40 + col;

    while (*s && col++ < 40)
        *p++ = internal(*s++);
}

static void clear_row(unsigned char row)
{
    memset(screen + row * 40, 0, 40);
}

static void setup_font(void)
{
    unsigned char *font = (unsigned char *)(((unsigned)fontbuf + 1023) & 0xFC00);
    unsigned char i;

    memcpy(font, (void *)0xE000, 1024);                 /* the ROM font */
    for (i = 0; i < NGLYPHS; ++i)
        memcpy(font + (G_GRASS + i) * 8, glyphs[i], 8);
    OS.chbas = (unsigned)font >> 8;
}

static void show_status(void)
{
    sprintf(text, "QUEST OF THE FOUR    PLAYER %u", me);
    clear_row(17);
    put_str(17, 0, text);
    clear_row(19);
    put_str(19, 0, "STICK=MOVE           Q=QUIT");
    memset(screen + 21 * 40, internal(0x12), 40);       /* divider: ATASCII line */
}

static void message(const char *s)
{
    /* the last two messages, scrolling up in rows 22-23 */
    memmove(screen + 22 * 40, screen + 23 * 40, 40);
    clear_row(23);
    put_str(23, 0, s);
}

/* the two characters of a map cell */
static unsigned char cell_l, cell_r;

static void tile_glyphs(unsigned char t)
{
    cell_r = 0;
    switch (t) {
    case TILE_GRASS:    cell_l = G_GRASS;  break;
    case TILE_WALL:     cell_l = G_WALL;   break;
    case TILE_SWAMP:    cell_l = G_SWAMP;  break;
    case TILE_FOREST:   cell_l = G_FOREST; break;
    case TILE_MOUNTAIN: cell_l = G_MOUNT;  break;
    case TILE_MOONGATE: cell_l = G_GATE_L; cell_r = G_GATE_R; break;
    case TILE_SHRINE:   cell_l = G_SHRINE; break;
    default:
        if (t >= TILE_HOME && t < TILE_HOME + 4)       /* own house inverse: mono screen, no colours */
            cell_l = t - TILE_HOME + 1 == me ? G_HOME | INV : G_HOME;
        else
            cell_l = G_UNKNOWN;
    }
    if (!cell_r)
        cell_r = cell_l;
}

static void draw(void)
{
    static unsigned char row[40];
    unsigned char ox, oy, vx, vy, y, i, g, pass;
    unsigned char *p, *m;
    unsigned char px = 0, py = 0;

    for (i = 0; i < nfig; ++i)
        if (fig_id[i] == me) {
            px = fig_x[i];
            py = fig_y[i];
        }
    /* viewport origin: the player at (VIEW_PX, VIEW_PY), clamped at the map edges */
    ox = px > VIEW_PX ? px - VIEW_PX : 0;
    oy = py > VIEW_PY ? py - VIEW_PY : 0;
    if (mw > VIEW_W && ox > mw - VIEW_W) ox = mw - VIEW_W;
    if (mw <= VIEW_W) ox = 0;
    if (mh > VIEW_H && oy > mh - VIEW_H) oy = mh - VIEW_H;
    if (mh <= VIEW_H) oy = 0;

    for (vy = 0; vy < VIEW_H; ++vy) {
        y = oy + vy;
        memset(row, 0, sizeof row);
        if (y < mh) {
            m = map + y * mw + ox;
            p = row;
            for (vx = 0; vx < VIEW_W && ox + vx < mw; ++vx) {
                tile_glyphs(*m++);                      /* two characters per cell */
                *p++ = cell_l;
                *p++ = cell_r;
            }
            /* figures over the map; the core first, so a carrier stands on top of it */
            for (pass = 0; pass < 2; ++pass)
            for (i = 0; i < nfig; ++i) {
                if (fig_y[i] != y || fig_x[i] < ox || fig_x[i] >= ox + VIEW_W)
                    continue;
                if ((fig_kind[i] == K_CORE) != (pass == 0))
                    continue;
                p = row + (fig_x[i] - ox) * 2;
                if (fig_kind[i] == K_PLAYER) {          /* player: figure + number, own one inverse */
                    g = fig_id[i] == me ? INV : 0;
                    p[0] = G_PLAYER | g;
                    p[1] = internal('0' + fig_id[i]) | g;
                } else if (fig_kind[i] == K_AWAY) {     /* player away (decision 15): number + z */
                    p[0] = internal('0' + fig_id[i]);
                    p[1] = internal('z');
                } else if (fig_kind[i] == K_CORE) {
                    p[0] = G_CORE_L;
                    p[1] = G_CORE_R;
                } else {
                    p[0] = G_GUARD_L;
                    p[1] = G_GUARD_R;
                }
            }
        }
        memcpy(screen + (VIEW_ROW + vy) * 40, row, 40);
    }
    sprintf(text, "X %2u  Y %2u  MAP %ux%u          ", px, py, mw, mh);
    put_str(18, 0, text);                               /* padded: no clear, no flicker */
}

/* ---- input ---------------------------------------------------------------------------- */

static unsigned char stick(void)        /* 0 none, 1-4 = U D L R */
{
    unsigned char j = ~PIA.porta & 0x0F;   /* the hardware: the OS skips STICK0 while SIO runs */

    if (j & 1) return 1;
    if (j & 2) return 2;
    if (j & 4) return 3;
    if (j & 8) return 4;
    return 0;
}

/* keyboard: OS.ch holds the last key code (0xFF = none) */
#define KC_Q     0x2F
#define KC_UP    0x8E          /* CTRL + arrow keys */
#define KC_DOWN  0x8F
#define KC_LEFT  0x86
#define KC_RIGHT 0x87

/* why a session ended */
#define END_QUIT  0             /* Q: left on purpose (BYE) */
#define END_LOST  1             /* connection gone: reconnect with the token */
#define END_OTHER 2             /* refused or out of step: ask before connecting again */

/* ---- the match ------------------------------------------------------------------------ */

static unsigned char play(void)
{
    static const char dirs[] = "NUDLR";
    static unsigned char payload[255];
    unsigned char state = 0, ftype = 0, flen = 0, fpos = 0;
    unsigned char dir = 0, now, keydir = 0, k, i, c, last = 0, have_last = 0;
    unsigned int behind = 0;

    clrscr();
    show_status();
    for (;;) {
        /* input */
        k = OS.ch;
        if (k != 0xFF) {
            OS.ch = 0xFF;
            if ((k & 0xBF) == KC_Q) {                   /* with or without Shift */
                send_line("BYE");
                return END_QUIT;
            } else if (k == KC_UP) keydir = 1;
            else if (k == KC_DOWN) keydir = 2;
            else if (k == KC_LEFT) keydir = 3;
            else if (k == KC_RIGHT) keydir = 4;
        }
        now = stick();
        if (!now && keydir) {           /* a key press moves one step */
            now = keydir;
            keydir = 0;
        }
        if (now != dir) {
            dir = now;
            sprintf(text, "MOVE %c", dirs[dir]);
            send_line(text);
        } else if (jiffies() - last_tx > PING_AFTER)
            send_line("PING");          /* still here (decision 14) */

        /* frames: [type][len][payload], parsed as the bytes come */
        while (fill()) {
            c = rx[rxpos++];
            if (state == 0) {
                ftype = c;
                if (ftype == 0x00) {    /* out of step: the protocol says reconnect */
                    message("OUT OF STEP (TYPE 0)");
                    return END_LOST;
                }
                state = 1;
            } else if (state == 1) {
                flen = c;
                fpos = 0;
                state = flen ? 2 : 3;
            } else {
                payload[fpos++] = c;
                if (fpos == flen)
                    state = 3;
            }
            if (state != 3)
                continue;
            state = 0;

            if (ftype == T_FIGURES) {
                nfig = 0;
                for (i = 0; i + 3 < flen && nfig < MAX_FIG; i += 4, ++nfig) {
                    fig_id[nfig] = payload[i];
                    fig_kind[nfig] = payload[i + 1];
                    fig_x[nfig] = payload[i + 2];
                    fig_y[nfig] = payload[i + 3];
                }
            } else if (ftype == T_MSG) {
                if (flen > 38) flen = 38;
                payload[flen] = 0;
                message((char *)payload);
            } else if (ftype == T_TICK) {
                if (have_last && payload[0] != (unsigned char)(last + 1)) {
                    ++behind;
                    sprintf(text, "BEHIND %u", behind);
                    put_str(20, 0, text);
                }
                last = payload[0];
                have_last = 1;
                draw();
                break;                  /* back to the input once per tick */
            } else if (ftype == T_TEXT) {
                message("SERVER ENDED THE MATCH");
                return END_OTHER;
            }
            /* unknown types: skipped by their length */
        }
        if (lost) {
            message("CONNECTION LOST");
            return END_LOST;
        }
    }
}

/* reads a decimal number at *p, moves p past it and the spaces after it */
static unsigned int number(const char **p)
{
    unsigned int n = 0;

    while (**p >= '0' && **p <= '9')
        n = n * 10 + (*(*p)++ - '0');
    while (**p == ' ')
        ++*p;
    return n;
}

static unsigned char session(void)
{
    static char line[48];
    unsigned char result = END_OTHER;
    unsigned int n, i, w, h;
    const char *p;
    int c;

    clrscr();
    cputs("QUEST OF THE FOUR - PROTOTYPE\r\n");
    cputs("ATARI XL/XE + FUJINET\r\n\r\n");
    sprintf(text, "SERVER %s:%s\r\n", host, port);
    cputs(text);
    cputs("CONNECTING...\r\n");

    sprintf(spec, "N:TCP://%s:%s/", host, port);
    rxpos = rxlen = 0;
    lost = 0;
    last_rx = jiffies();
    if (network_open(spec, OPEN_MODE_RW, OPEN_TRANS_NONE) != FN_ERR_OK) {
        cputs("NO CONNECTION\r\n");
        network_close(spec);
        return END_LOST;
    }
    if (token[0]) {                     /* reconnect: no PIN, then the token */
        sprintf(line, "HELLO ATARI " PLAYER_NAME " ATARI - %s", token);
        send_line(line);
    } else
        send_line("HELLO ATARI " PLAYER_NAME " ATARI");

    if (get_line(line, sizeof line) < 0)
        goto closed;
    if (strncmp(line, "MAP ", 4) != 0) {
        cputs(line);
        cputs("\r\n");
        goto out;
    }
    p = line + 4;
    w = number(&p);
    h = number(&p);
    n = number(&p);
    if (w == 0 || h == 0 || w > MAP_MAX || h > MAP_MAX || n != w * h) {
        cputs("BAD MAP LINE\r\n");
        goto out;
    }
    mw = w;
    mh = h;
    sprintf(text, "MAP %ux%u ", w, h);
    cputs(text);
    for (i = 0; i < n; ++i) {
        c = get_byte();
        if (c < 0)
            goto closed;
        map[i] = c;
        if ((i & 511) == 0)
            cputc('.');
    }
    cputs("\r\n");
    if (get_line(line, sizeof line) < 0)
        goto closed;
    if (strncmp(line, "START ", 6) != 0) {
        cputs(line);
        cputs("\r\n");
        goto out;
    }
    p = line + 6;
    number(&p);                                          /* the tick length: only for show */
    me = number(&p);
    for (i = 0; i < sizeof token - 1 && *p > ' '; ++i)   /* the token */
        token[i] = *p++;
    token[i] = 0;
    tries = 0;
    result = play();
    goto out;
closed:
    cputs("CONNECTION CLOSED\r\n");
    result = END_LOST;
out:
    network_close(spec);
    return result;
}

int main(void)
{
    unsigned char r;
    unsigned int t;

    OS.soundr = 0;                      /* quiet SIO */
    OS.crsinh = 1;                      /* no cursor */
    screen = OS.savmsc;
    clrscr();
    if (network_init() != FN_ERR_OK) {
        cputs("NO FUJINET FOUND.\r\n");
        cgetc();
        return 0;
    }
    setup_font();
    for (;;) {
        r = session();
        if (r == END_LOST && tries < 30) {             /* about a minute, as long as the hold */
            ++tries;
            sprintf(text, "RECONNECTING (%u/30)...         ", tries);
            put_str(23, 0, text);
            t = jiffies();
            while (jiffies() - t < 100)                 /* 2 s */
                ;
            continue;
        }
        tries = 0;
        if (r == END_QUIT)
            token[0] = 0;                               /* left on purpose: start as new */
        put_str(23, 0, "PRESS A KEY TO CONNECT AGAIN       ");
        OS.ch = 0xFF;
        cgetc();
    }
}
