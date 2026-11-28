/* Quest of the Four - Atari XL/XE client (FujiNet, cc65 + fujinet-lib).
 *
 * This file is also meant as a worked example for anyone writing a client for another machine.
 * The protocol itself is specified in docs/protocol.md (the source of truth), and
 * docs/client-guide.md walks through a client step by step, with a real byte dump of a session.
 * tools/mini_client.py is the same client in Python for a terminal, in about 250 lines.
 *
 * Each part below is tagged:
 *   [PROTOCOL]  the same on every machine: port it as it is
 *   [ATARI]     Atari specific (screen memory, font, joystick, FujiNet calls): replace it
 *
 * How a session runs (session() and play()):
 *
 *   connect TCP ---> "HELLO ATARI <NAME> ATARI" ---> "MAP <w> <h> <bytes>" + <bytes> tile IDs
 *               ---> "START <tick-ms> <player> <token>" ---> binary frames, forever:
 *                    [type][len][payload] ... [01][01][counter] = TICK: now redraw
 *
 *   The client sends text lines: MOVE <U|D|L|R|N> when the joystick changes, STEP <U|D|L|R>
 *   for one key press, KEY <c> for the diplomacy keys, FIRE [<U|D|L|R>|HOLD] for the fire
 *   button, PING when it has been quiet for 5 s, BYE to leave. The client does not know what
 *   a key means in the game: the server decides (pact offer, answer, radio message, ...).
 *
 * The client keeps the whole map (up to 64x64 = 4 KB) in RAM and scrolls its 20x17 viewport
 * itself; the server sends only figures, status texts and messages per tick (decision 3).
 * Each cell is two characters wide, so the viewport fills the 40 columns (decision 11):
 *
 *   rows  0-16   the map, 20 cells x 2 characters; the player in cell 10, row 8 (decision 12)
 *   rows 17-20   eight status fields, two per row, 20 columns each (STATUS frame)
 *   row  21      a divider
 *   rows 22-23   the last two messages (MSG frame)
 *
 * Disconnects (decisions 14-16): PING after 5 s without sending anything; 10 s without a byte
 * from the server counts as lost. Then the client reconnects by itself for about a minute and
 * sends the token from START, so the server gives back the same figure.
 *
 * Controls: joystick 1 (held = keep walking), CTRL + arrow keys (one step per press), Q quits.
 * Diplomacy (docs/rules.md): P then 1-4 offers a pact to a house, Y / N answers, X breaks the
 * pact, 1-4 alone sends a radio message to the ally. On the joystick: fire + direction points
 * at a house (they sit N, S, W, E) - a pact offer, or with an ally a radio message; fire alone
 * says yes to an offer; fire held for 3 s breaks the pact.
 */
#include <atari.h>
#include <conio.h>
#include <stdio.h>
#include <string.h>
#include "fujinet-network.h"

/* set by the Makefile: make SERVER=192.168.17.138 PORT=6540 NAME=ATARIXL */
#ifndef SERVER_HOST
#define SERVER_HOST "127.0.0.1"
#endif
#ifndef SERVER_PORT
#define SERVER_PORT "6540"
#endif
#ifndef PLAYER_NAME
#define PLAYER_NAME "ATARIXL"
#endif

/* [PROTOCOL] sizes from docs/protocol.md */
#define MAP_MAX   64            /* the map is at most 64x64 (decision 8) */
#define VIEW_W    20            /* viewport in cells (decision 10) */
#define VIEW_H    17
#define VIEW_PX   10            /* where the player stands in the viewport (cell, row), decision 12 */
#define VIEW_PY   8
#define VIEW_ROW  0             /* first screen row of the viewport */
#define MAX_FIG   16            /* figures in one FIGURES frame: 4 players + guardians + core */

/* [PROTOCOL] frame types: the first byte of every binary frame */
#define T_TICK    0x01          /* [counter]: end of the tick, redraw now */
#define T_FIGURES 0x10          /* [id][kind][x][y] x n: all figures in our viewport */
#define T_STATUS  0x11          /* [field 0-7][text]: one status field changed */
#define T_MSG     0x12          /* [text]: a message line */
#define T_TILES   0x13          /* [x][y][tile] x n: map cells changed (moon gates) */
#define T_TEXT    0xFF          /* back to text lines */

/* [PROTOCOL] tile IDs in the map (decision 17) */
#define TILE_GRASS    0x00
#define TILE_WALL     0x01
#define TILE_SWAMP    0x02
#define TILE_FOREST   0x03
#define TILE_MOUNTAIN 0x04
#define TILE_MOONGATE 0x05
#define TILE_SHRINE   0x06
#define TILE_ALTAR    0x07      /* the sealed core rests on it */
#define TILE_HOME     0x08      /* 0x08-0x0B: home floor of house 1-4 (decision 19) */

/* [PROTOCOL] figure kinds in FIGURES */
#define K_PLAYER   1
#define K_ORC      2
#define K_AWAY     3            /* a player whose connection is gone (decision 15) */
#define K_CORE     4            /* the aether core (decision 18) */
#define K_SKELETON 5
#define K_DRAGON   6
#define K_BOUNTY   7            /* a player with a bounty on their head (broke a pact) */
#define K_PHANTOM  8            /* an aether phantom */

/* [ATARI] our own characters, generated from themes/aetheria/tiles.txt by tools/tiles2atari.py
   (screen codes 0x40-0x5F). tiles.h defines G_<NAME>_L / G_<NAME>_R for the left and right
   half of each 16 pixel wide tile, G_<NAME> for 8 pixel wide ones, and glyphs[][8]. */
#include "tiles.h"
#define G_UNKNOWN 0x1F          /* '?' for tile IDs we don't know (docs/protocol.md, Karte) */
#define INV       0x80          /* bit 7 of a screen code: inverse video */

static char host[40] = SERVER_HOST;
static char port[6] = SERVER_PORT;
static char spec[64];                   /* FujiNet device spec, N:TCP://host:port/ */
static char text[64];                   /* scratch buffer for lines and messages */
static char token[12];                  /* from START, sent back when reconnecting */
static unsigned char tries;             /* reconnect attempts since the last START */

/* [PROTOCOL] the game state the client keeps */
static unsigned char map[MAP_MAX * MAP_MAX];   /* tile IDs, row by row: map[y * mw + x] */
static unsigned char mw, mh, me;               /* map width, height, our player number 1-4 */
static unsigned char fig_id[MAX_FIG], fig_kind[MAX_FIG], fig_x[MAX_FIG], fig_y[MAX_FIG];
static unsigned char nfig;                     /* figures from the last FIGURES frame */

/* [ATARI] screen memory and font */
static unsigned char *screen;                  /* 40x24 bytes of screen codes (SAVMSC) */
static unsigned char fontbuf[2048];            /* the font goes to the 1 KB boundary inside */

/* ---- receiving ------------------------------------------------------------------------ */
/*
 * The bytes from the server come in pieces of any size: TCP does not keep frame boundaries.
 * So nothing here waits for "a whole frame". fill() fetches whatever has arrived into rx[],
 * and the parsers take it from there one byte at a time.
 */

static unsigned char rx[128];
static unsigned char rxpos, rxlen;      /* next unread byte in rx, bytes in rx */
static unsigned char lost;              /* set once the connection is gone */
static unsigned int last_rx, last_tx;   /* jiffies of the last byte in, last line out */

#define PING_AFTER   250                /* jiffies: 5 s (PAL; 4.2 s on NTSC) */
#define SILENCE_LOST 500                /* 10 s without a byte from the server */

/* [ATARI] a clock: the low 16 bits of RTCLOK, counted up 50 times per second (PAL) by the OS */
static unsigned int jiffies(void)
{
    unsigned char hi, lo;

    do {
        hi = OS.rtclok[1];
        lo = OS.rtclok[2];
    } while (hi != OS.rtclok[1]);       /* the VBI may count between the two reads */
    return (hi << 8) | lo;
}

/* [ATARI] fetches what has arrived (FujiNet: ask how many bytes wait, then read them without
   blocking). 0 = nothing new, 1 = bytes in rx. Sets `lost` when the connection is gone or the
   server has been silent too long - it sends a TICK every 250 ms, so silence means trouble. */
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

/* [PROTOCOL] one byte, waiting for it; -1 = connection gone. Only used in the handshake;
   in the game loop the frame parser must not wait (see play()). */
static int get_byte(void)
{
    while (!fill())
        if (lost)
            return -1;
    return rx[rxpos++];
}

/* [PROTOCOL] one text line from the server. Lines end with CR LF; take LF as the end and drop
   CR, so a server that sends only LF works too. Returns the length, -1 = connection gone. */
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

/* [PROTOCOL] one text line to the server, ended with CR LF. Remembers the time for PING. */
static void send_line(const char *s)
{
    unsigned char n = strlen(s);

    memcpy(text, s, n);
    text[n] = 13;
    text[n + 1] = 10;
    network_write(spec, text, n + 2);   /* [ATARI] */
    last_tx = jiffies();
}

/* ---- screen [ATARI] ------------------------------------------------------------------- */
/*
 * The client writes straight into screen memory (40 bytes per row, 24 rows), which is much
 * faster than printing. Screen memory holds "internal" screen codes, not ATASCII, hence
 * internal(). On other machines: C64 screen RAM at $0400 with screen codes, CPC firmware
 * TXT OUTPUT or direct writes, Apple II text page 1 with its interleaved row addresses.
 */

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

static void show_status(void)
{
    /* rows 17-20: eight status fields from the server (STATUS frame), row 21 the divider */
    memset(screen + 17 * 40, 0, 7 * 40);
    memset(screen + 21 * 40, G_DIVIDER, 40);
}

/* [PROTOCOL layout] status field n goes to row 17 + n/2, column 0 or 20 (docs/rules.md,
   Statusleiste). The client never builds these texts itself: they come from the server's theme,
   so a new theme (other language, other words) needs no client change. */
static void status_field(unsigned char field, const char *s)
{
    unsigned char row = 17 + (field >> 1), col = (field & 1) * 20;

    memset(screen + row * 40 + col, 0, 20);
    put_str(row, col, s);
}

static void message(const char *s)
{
    /* the last two messages, scrolling up in rows 22-23 */
    memmove(screen + 22 * 40, screen + 23 * 40, 40);
    clear_row(23);
    put_str(23, 0, s);
}

/* the two characters of a map cell, set by tile_glyphs() */
static unsigned char cell_l, cell_r;

/* [ATARI] tile ID -> two characters. This is where each client decides what a tile looks like
   (decision 9); the protocol only sends IDs. A first version can use the ASCII substitutes from
   docs/protocol.md (Tiles): '.', '#', '~', 'T', '^', 'O', '+', ':'. */
static void tile_glyphs(unsigned char t)
{
    cell_r = 0;
    switch (t) {
    case TILE_GRASS:    cell_l = G_GRASS_L;    cell_r = G_GRASS_R;    break;
    case TILE_WALL:     cell_l = G_WALL_L;     cell_r = G_WALL_R;     break;
    case TILE_SWAMP:    cell_l = G_SWAMP_L;    cell_r = G_SWAMP_R;    break;
    case TILE_FOREST:   cell_l = G_FOREST_L;   cell_r = G_FOREST_R;   break;
    case TILE_MOUNTAIN: cell_l = G_MOUNTAIN_L; cell_r = G_MOUNTAIN_R; break;
    case TILE_MOONGATE: cell_l = G_MOONGATE_L; cell_r = G_MOONGATE_R; break;
    case TILE_SHRINE:   cell_l = G_SHRINE_L;   cell_r = G_SHRINE_R;   break;
    case TILE_ALTAR:    cell_l = G_ALTAR_L;    cell_r = G_ALTAR_R;    break;
    default:
        if (t >= TILE_HOME && t < TILE_HOME + 4) {     /* own house inverse: mono screen, no colours */
            cell_l = G_HOME_L;
            cell_r = G_HOME_R;
            if (t - TILE_HOME + 1 == me) {
                cell_l |= INV;
                cell_r |= INV;
            }
        } else
            cell_l = cell_r = G_UNKNOWN;
    }
}

/* [PROTOCOL logic, ATARI output] redraws the viewport from the map and the figures. Called once
   per TICK, never in between: only after TICK is the picture of a tick complete. */
static void draw(void)
{
    static unsigned char row[40];
    unsigned char ox, oy, vx, vy, y, i, g, pass;
    unsigned char *p, *m;
    static unsigned char px, py;                        /* kept while the hero is fallen */
    unsigned char core_x = 255, core_y = 255;

    /* where are we? Our figure has id == our player number. A fallen hero is missing from
       FIGURES until the respawn; then the viewport stays where it was. */
    for (i = 0; i < nfig; ++i) {
        if (fig_id[i] == me) {
            px = fig_x[i];
            py = fig_y[i];
        }
        if (fig_kind[i] == K_CORE) {
            core_x = fig_x[i];
            core_y = fig_y[i];
        }
    }
    /* viewport origin: the player at (VIEW_PX, VIEW_PY), clamped at the map edges, so the screen
       is always full of map (decision 12). The server computes the same viewport to decide which
       figures to send (decision 13): keep this rule exactly. */
    ox = px > VIEW_PX ? px - VIEW_PX : 0;
    oy = py > VIEW_PY ? py - VIEW_PY : 0;
    if (mw > VIEW_W && ox > mw - VIEW_W) ox = mw - VIEW_W;
    if (mw <= VIEW_W) ox = 0;
    if (mh > VIEW_H && oy > mh - VIEW_H) oy = mh - VIEW_H;
    if (mh <= VIEW_H) oy = 0;

    /* one screen row at a time into row[], then copied to the screen in one go (less flicker) */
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
            /* figures over the map; the core first, so a carrier stands on top of it (a carried
               core has the same position as its carrier, decision 18) */
            for (pass = 0; pass < 2; ++pass)
            for (i = 0; i < nfig; ++i) {
                if (fig_y[i] != y || fig_x[i] < ox || fig_x[i] >= ox + VIEW_W)
                    continue;
                if ((fig_kind[i] == K_CORE) != (pass == 0))
                    continue;
                p = row + (fig_x[i] - ox) * 2;
                if (fig_kind[i] == K_PLAYER || fig_kind[i] == K_BOUNTY) {
                    /* player: figure + number, own one inverse; with a bounty: figure + '!' */
                    g = fig_id[i] == me ? INV : 0;
                    p[0] = (fig_x[i] == core_x && fig_y[i] == core_y ? G_HERO_CORE : G_HERO) | g;
                    p[1] = internal(fig_kind[i] == K_BOUNTY ? '!' : '0' + fig_id[i]) | g;
                } else if (fig_kind[i] == K_AWAY) {     /* player away (decision 15): number + z */
                    p[0] = internal('0' + fig_id[i]);
                    p[1] = internal('z');
                } else if (fig_kind[i] == K_CORE) {
                    p[0] = G_CORE_L;
                    p[1] = G_CORE_R;
                } else if (fig_kind[i] == K_SKELETON) {
                    p[0] = G_SKELETON_L;
                    p[1] = G_SKELETON_R;
                } else if (fig_kind[i] == K_DRAGON) {
                    p[0] = G_DRAGON_L;
                    p[1] = G_DRAGON_R;
                } else if (fig_kind[i] == K_PHANTOM) {
                    p[0] = G_PHANTOM_L;
                    p[1] = G_PHANTOM_R;
                } else {                                /* orc, and kinds we don't know yet */
                    p[0] = G_ORC_L;
                    p[1] = G_ORC_R;
                }
            }
        }
        memcpy(screen + (VIEW_ROW + vy) * 40, row, 40);
    }
}

/* ---- input [ATARI] -------------------------------------------------------------------- */

static unsigned char fire(void)         /* 1 = fire button of joystick 1 pressed */
{
    return GTIA_READ.trig0 == 0;        /* the hardware, like stick() */
}

static unsigned char stick(void)        /* 0 none, 1-4 = U D L R */
{
    unsigned char j = ~PIA.porta & 0x0F;   /* the hardware: the OS skips STICK0 while SIO runs */

    if (j & 1) return 1;
    if (j & 2) return 2;
    if (j & 4) return 3;
    if (j & 8) return 4;
    return 0;
}

/* keyboard: OS.ch holds the code of the last key pressed (0xFF = none) */
#define KC_Q     0x2F
#define KC_P     0x0A          /* diplomacy keys, sent as KEY <c> */
#define KC_Y     0x2B
#define KC_N     0x23
#define KC_X     0x16
#define KC_1     0x1F
#define KC_2     0x1E
#define KC_3     0x1A
#define KC_4     0x18
#define FIRE_HOLD 150          /* jiffies: fire held 3 s = break the pact */
#define KC_UP    0x8E          /* CTRL + arrow keys */
#define KC_DOWN  0x8F
#define KC_LEFT  0x86
#define KC_RIGHT 0x87

/* why a session ended */
#define END_QUIT  0             /* Q: left on purpose (BYE) */
#define END_LOST  1             /* connection gone: reconnect with the token */
#define END_OTHER 2             /* refused or out of step: ask before connecting again */

/* ---- the match ------------------------------------------------------------------------ */

/* [PROTOCOL] the game loop: input, then all bytes that have arrived, redraw on TICK.
 *
 * Input, two kinds (docs/protocol.md, Im Prototyp):
 *   joystick  MOVE <dir> whenever the direction changes, MOVE N when let go. The server keeps
 *             walking one step per tick until it gets MOVE N. Sent only on change (the server
 *             would otherwise count a flood).
 *   keyboard  STEP <dir> per key press: exactly one step at the next tick. A key has no
 *             reliable "let go" on most machines, and MOVE D followed at once by MOVE N would
 *             usually reach the server inside one tick and do nothing.
 *   keys      P Y N X 1-4 go to the server as KEY <c>.
 *   fire      while fire is held the stick does not walk: fire + direction sends FIRE <dir>
 *             once; fire let go without a direction sends FIRE; fire held 3 s sends FIRE HOLD.
 *
 * Frames are parsed by a small state machine that takes one byte at a time, because TCP may
 * deliver half a frame now and the rest later:
 *   state 0  expect the type byte
 *   state 1  expect the length byte
 *   state 2  collect `flen` payload bytes
 *   state 3  frame complete: handle it, back to state 0
 * Unknown types are skipped by their length, so new frame types never break old clients.
 */
static unsigned char play(void)
{
    static const char dirs[] = "NUDLR";
    static unsigned char payload[256];
    unsigned char state = 0, ftype = 0, flen = 0, fpos = 0;
    unsigned char dir = 0, now, keydir, k, i, c, last = 0, have_last = 0;
    unsigned char fire_down = 0, fire_used = 0;
    unsigned int behind = 0, fire_t = 0;

    clrscr();
    show_status();
    for (;;) {
        /* input */
        keydir = 0;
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
            else {                      /* diplomacy: the server knows what the key means */
                switch (k & 0xBF) {
                case KC_P: c = 'P'; break;
                case KC_Y: c = 'Y'; break;
                case KC_N: c = 'N'; break;
                case KC_X: c = 'X'; break;
                case KC_1: c = '1'; break;
                case KC_2: c = '2'; break;
                case KC_3: c = '3'; break;
                case KC_4: c = '4'; break;
                default:   c = 0;
                }
                if (c) {
                    sprintf(text, "KEY %c", c);
                    send_line(text);
                }
            }
        }
        if (keydir) {                   /* a key press: one step */
            sprintf(text, "STEP %c", dirs[keydir]);
            send_line(text);
        }
        now = stick();
        if (fire()) {                   /* fire held: the stick points at a house */
            if (!fire_down) {
                fire_down = 1;
                fire_used = 0;
                fire_t = jiffies();
            }
            if (!fire_used && now) {
                sprintf(text, "FIRE %c", dirs[now]);
                send_line(text);
                fire_used = 1;
            } else if (!fire_used && jiffies() - fire_t > FIRE_HOLD) {
                send_line("FIRE HOLD");
                fire_used = 1;
            }
            now = 0;                    /* no walking while fire is held */
        } else if (fire_down) {
            fire_down = 0;
            if (!fire_used)
                send_line("FIRE");      /* fire alone: yes to a pact offer */
        }
        if (now != dir) {               /* the joystick: only when it changes */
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
                if (ftype == 0x00) {    /* never sent: we are out of step, reconnect */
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
                /* the complete list every tick: what is missing is not visible (decision 13) */
                nfig = 0;
                for (i = 0; i + 3 < flen && nfig < MAX_FIG; i += 4, ++nfig) {
                    fig_id[nfig] = payload[i];
                    fig_kind[nfig] = payload[i + 1];
                    fig_x[nfig] = payload[i + 2];
                    fig_y[nfig] = payload[i + 3];
                }
            } else if (ftype == T_STATUS) {
                /* only sent when a field changes: keep what is on the screen otherwise */
                if (flen > 19) flen = 19;               /* field + at most 18 characters */
                payload[flen] = 0;
                if (flen && payload[0] < 8)
                    status_field(payload[0], (char *)payload + 1);
            } else if (ftype == T_TILES) {
                /* map cells that changed; sent to everyone, so our map copy stays right */
                for (i = 0; i + 2 < flen; i += 3)       /* [x][y][tile]: moon gates move */
                    if (payload[i] < mw && payload[i + 1] < mh)
                        map[payload[i + 1] * mw + payload[i]] = payload[i + 2];
            } else if (ftype == T_MSG) {
                if (flen > 40) flen = 40;
                payload[flen] = 0;
                message((char *)payload);
            } else if (ftype == T_TICK) {
                /* the counter goes up by 1 per tick (0-255, wraps): a jump means we fell behind */
                if (have_last && payload[0] != (unsigned char)(last + 1)) {
                    ++behind;
                    sprintf(text, "BEHIND %u", behind);
                    message(text);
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

/* [PROTOCOL] one connection: HELLO, MAP + map bytes, START, then play(). */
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

    sprintf(spec, "N:TCP://%s:%s/", host, port);       /* [ATARI] FujiNet device spec */
    rxpos = rxlen = 0;
    lost = 0;
    last_rx = jiffies();
    if (network_open(spec, OPEN_MODE_RW, OPEN_TRANS_NONE) != FN_ERR_OK) {
        cputs("NO CONNECTION\r\n");
        network_close(spec);
        return END_LOST;
    }
    /* HELLO <PLATFORM> <NAME> <VARIANT> [<PIN>|- [<TOKEN>]] - with a token after a lost
       connection, "-" standing in for the PIN we don't have */
    if (token[0]) {
        sprintf(line, "HELLO ATARI " PLAYER_NAME " ATARI - %s", token);
        send_line(line);
    } else
        send_line("HELLO ATARI " PLAYER_NAME " ATARI");

    /* "MAP <w> <h> <bytes>", or an error line such as "ERR FULL" (then the server closes) */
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
    /* the map bytes follow the line directly: w*h tile IDs, row by row from the top left */
    for (i = 0; i < n; ++i) {
        c = get_byte();
        if (c < 0)
            goto closed;
        map[i] = c;
        if ((i & 511) == 0)
            cputc('.');
    }
    cputs("\r\n");
    /* "START <tick-ms> <player 1-4> <token>": from the next byte on, binary frames */
    if (get_line(line, sizeof line) < 0)
        goto closed;
    if (strncmp(line, "START ", 6) != 0) {
        cputs(line);
        cputs("\r\n");
        goto out;
    }
    p = line + 6;
    number(&p);                                          /* the tick length: we just follow TICK */
    me = number(&p);
    for (i = 0; i < sizeof token - 1 && *p > ' '; ++i)   /* the token, kept for a reconnect */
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

    OS.soundr = 0;                      /* [ATARI] quiet SIO */
    OS.crsinh = 1;                      /* no cursor */
    screen = OS.savmsc;
    clrscr();
    if (network_init() != FN_ERR_OK) {
        cputs("NO FUJINET FOUND.\r\n");
        cgetc();
        return 0;
    }
    setup_font();
    /* [PROTOCOL] reconnect loop: after a lost connection try again every 2 s, 30 times - about
       as long as the server holds the figure (60 s, decision 15). The token makes the server give
       back the same figure. After BYE the token is dropped: next time we are a new player. */
    for (;;) {
        r = session();
        if (r == END_LOST && tries < 30) {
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
