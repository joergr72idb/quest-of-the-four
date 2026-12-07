/* Quest of the Four - the shared core of the retro clients (Atari, C64, Apple II, CPC).
 *
 * This file is the protocol and game flow; everything that differs per machine is in each
 * client's platform.c behind quest_platform.h. It is also meant as a worked example for anyone
 * writing a client: docs/protocol.md is the specification, docs/client-guide.md walks through a
 * client step by step with a real byte dump, tools/mini_client.py is the same in Python.
 *
 * How a session runs (session() and play()):
 *
 *   connect TCP ---> "HELLO <PLAT_ID> <NAME> <PLAT_ID>" ---> "MAP <w> <h> <bytes>" + tile IDs
 *               ---> "START <tick-ms> <player> <token>" ---> binary frames, forever:
 *                    [type][len][payload] ... [01][01][counter] = TICK: now redraw
 *
 *   The client sends text lines: MOVE <U|D|L|R|N> when the joystick changes, STEP <U|D|L|R>
 *   for one key press, KEY <c> for the diplomacy keys, FIRE [<U|D|L|R>|HOLD] for the fire
 *   button, PING when it has been quiet for 5 s, BYE to leave. The client does not know what
 *   a key means in the game: the server decides (decision 20).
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
 * Disconnects (decisions 14-16): PING after 5 s without sending anything; 20 s without a byte
 * from the server counts as lost. Then the client reconnects by itself for about a minute and
 * sends the token from START, so the server gives back the same figure.
 */
#include <stdio.h>
#include <string.h>
#include "fujinet-network.h"
#include "platform.h"
#include "quest_platform.h"

#define MAX_FIG   16            /* figures in one FIGURES frame: 4 players + guardians + core */

/* frame types: the first byte of every binary frame */
#define T_TICK    0x01          /* [counter]: end of the tick, redraw now */
#define T_FIGURES 0x10          /* [id][kind][x][y] x n: all figures in our viewport */
#define T_STATUS  0x11          /* [field 0-7][text]: one status field changed */
#define T_MSG     0x12          /* [text]: a message line */
#define T_TILES   0x13          /* [x][y][tile] x n: map cells changed (moon gates, the seal) */
#define T_TEXT    0xFF          /* back to text lines */

#define PING_AFTER   (5 * PLAT_HZ)      /* clock counts: 5 s without a line of ours -> PING */
#define SILENCE_LOST (20 * PLAT_HZ)     /* 20 s without a byte from the server = lost */
#define FIRE_HOLD    (3 * PLAT_HZ)      /* fire held 3 s = break the pact */
#define RECONNECTS   30                 /* every 2 s: about as long as the server holds us */
#ifndef PLAT_POLL_GAP
#define PLAT_POLL_GAP 0                 /* clock counts between two polls of the network device */
#endif

/* why a session ended */
#define END_QUIT  0             /* Q: left on purpose (BYE) */
#define END_LOST  1             /* connection gone: reconnect with the token */
#define END_OTHER 2             /* refused or out of step: ask before connecting again */

static char spec[64];                   /* "N:TCP://host:port/" as the wire wants it */
static char text[64];                   /* scratch buffer for lines and messages */
static char token[12];                  /* from START, sent back when reconnecting */
static unsigned char tries;             /* reconnect attempts since the last START */

/* the game state the client keeps */
static unsigned char map[MAP_MAX * MAP_MAX];   /* tile IDs, row by row: map[y * mw + x] */
static unsigned char mw, mh, me;               /* map width, height, our player number 1-4 */
static unsigned char fig_id[MAX_FIG], fig_kind[MAX_FIG], fig_x[MAX_FIG], fig_y[MAX_FIG];
static unsigned char nfig;                     /* figures from the last FIGURES frame */
static char msg_last[41];                      /* the message in row 23, moves up to row 22 */

/* what each viewport cell shows now, so only changed cells are drawn again (that keeps the
   slow screens fast: the CPC draws through the firmware): the tile, and a figure byte (no
   figure: 0 or CELL_OWN on our home floor; a figure: kind << 4 | player number - 1 << 2 | flags).
   Bytes, row after row: the loop in draw() walks them with pointers, which the 6502 compilers
   do far faster than a two-dimensional array of ints. 0xFF = draw it in any case. */
static unsigned char shown_t[VIEW_H * VIEW_W], shown_f[VIEW_H * VIEW_W];

/* ---- characters on the wire ----------------------------------------------------------------- */

#ifdef PLAT_PETSCII
/* cc65 stores string literals in PETSCII on the C64, where upper and lower case are swapped
   against ASCII. Everything that goes over the wire is converted to ASCII, the text lines that
   come back to PETSCII - then the literals compare. Server texts in frames stay ASCII: the
   platform shows both (they are upper case). */
static unsigned char to_wire(unsigned char c)
{
    if (c >= 0xC1 && c <= 0xDA) return c - 0x80;    /* PETSCII A-Z -> ASCII A-Z */
    if (c >= 0x41 && c <= 0x5A) return c + 0x20;    /* PETSCII a-z -> ASCII a-z */
    return c;
}

static unsigned char from_wire(unsigned char c)
{
    if (c >= 0x61 && c <= 0x7A) return c - 0x20;    /* ASCII a-z -> PETSCII a-z */
    if (c >= 0x41 && c <= 0x5A) return c + 0x80;    /* ASCII A-Z -> PETSCII A-Z */
    return c;
}
#else
#define to_wire(c)   (c)
#define from_wire(c) (c)
#endif

/* ---- receiving -------------------------------------------------------------------------------
 *
 * The bytes from the server come in pieces of any size: TCP does not keep frame boundaries.
 * So nothing here waits for "a whole frame". fill() fetches whatever has arrived into rx[],
 * and the parsers take it from there one byte at a time.
 */

static unsigned char rx[128];
static unsigned char rxpos, rxlen;      /* next unread byte in rx, bytes in rx */
static unsigned char lost;              /* set once the connection is gone */
static unsigned int last_rx, last_tx;   /* plat_clock() of the last byte in, last line out */
#if PLAT_POLL_GAP
static unsigned int last_poll;          /* plat_clock() of the last network_status() */
#endif
static unsigned char quiet_ticks;       /* TICK frames since our last line */
static uint16_t pending;                /* bytes still waiting in the network device after a read */
static unsigned char ping_ticks;        /* PING after this many: 5 s in ticks (from START) */

#ifdef QUEST_PROFILE
/* make PROFILE=1: once a second the right end of the divider line shows
   P passes of the game loop (= joystick reads per second), M the longest pass in frames,
   D frames for the last tick's redraw, N frames spent in network calls during that second */
static unsigned int pf_t0, pf_prev, pf_net, pf_draw;
static unsigned char pf_pass, pf_long;
#endif

/* Fetches what has arrived: ask how many bytes wait, then read them without blocking.
   0 = nothing new, 1 = bytes in rx. Sets `lost` when the connection is gone or the server has
   been silent too long - it sends a TICK every tick, so silence means trouble. */
static unsigned char fill_(void)
{
    static uint16_t waiting;
    static uint8_t connected, err;
    int16_t r;

    if (rxpos < rxlen)
        return 1;
    rxpos = rxlen = 0;
#if PLAT_POLL_GAP
    /* a machine whose every poll is a slow bus transaction (the Atari's SIO) asks less often,
       which leaves more time for input and drawing; a tick still arrives within a poll gap */
    if (plat_clock() - last_poll < PLAT_POLL_GAP)
        return 0;
    last_poll = plat_clock();
#endif
    if (network_status(spec, &waiting, &connected, &err) != FN_ERR_OK) {
        lost = 1;
        return 0;
    }
    if (waiting == 0) {
        if (!connected || plat_clock() - last_rx > SILENCE_LOST)
            lost = 1;
        return 0;
    }
    r = network_read_nb(spec, rx, waiting > sizeof rx ? sizeof rx : waiting);
    if (r <= 0) {
        if (r < 0)
            lost = 1;
        return 0;
    }
    rxlen = r;
    pending = waiting - r;              /* more than rx holds: we are behind (see T_TICK) */
    last_rx = plat_clock();
    return 1;
}

#ifdef QUEST_PROFILE
static unsigned char fill(void)
{
    unsigned int t = plat_clock();
    unsigned char r = fill_();

    pf_net += plat_clock() - t;
    return r;
}
#else
#define fill fill_
#endif

/* one byte, waiting for it; -1 = connection gone. Only used in the handshake; in the game loop
   the frame parser must not wait (see play()). */
static int get_byte(void)
{
    while (!fill())
        if (lost)
            return -1;
    return rx[rxpos++];
}

/* one text line from the server. Lines end with CR LF; take LF as the end and drop CR, so a
   server that sends only LF works too. Returns the length, -1 = connection gone. */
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
            buf[n++] = from_wire(c);
    }
    buf[n] = 0;
    return n;
}

/* one text line to the server, ended with CR LF. Remembers the time for PING. */
static void send_line(const char *s)
{
#ifdef QUEST_PROFILE
    unsigned int t = plat_clock();
#endif
    static char out[64];
    unsigned char n = 0;

    while (s[n] && n < sizeof out - 2) {
        out[n] = to_wire(s[n]);
        ++n;
    }
    out[n] = 13;                        /* CR LF as numbers: '\n' differs between compilers */
    out[n + 1] = 10;
    network_write(spec, out, n + 2);
    last_tx = plat_clock();
    quiet_ticks = 0;
#ifdef QUEST_PROFILE
    pf_net += last_tx - t;
#endif
}

/* ---- the screen ------------------------------------------------------------------------------ */

/* status field n goes to row 17 + n/2, column 0 or 20 (docs/rules.md, status bar). The client
   never builds these texts itself: they come from the server's theme. */
static void status_field(unsigned char field, const char *s)
{
    plat_text(17 + (field >> 1), (field & 1) * 20, s, 20);
}

/* the last two messages: row 23 moves up to row 22 */
static void message(const char *s)
{
    plat_text(22, 0, msg_last, 40);
    strncpy(msg_last, s, 40);
    msg_last[40] = 0;
    plat_text(23, 0, msg_last, 40);
}

static void forget_screen(void)
{
    memset(shown_t, 0xFF, sizeof shown_t);
    memset(shown_f, 0xFF, sizeof shown_f);
    msg_last[0] = 0;
}

/* Redraws the viewport from the map and the figures. Called once per TICK, never in between:
   only after TICK is the picture of a tick complete. */
static void draw(void)
{
    static unsigned char ckind[VIEW_W], cid[VIEW_W], cfig[VIEW_W];
    static unsigned char px, py;                        /* kept while the hero is fallen */
    unsigned char ox, oy, vx, vy, y, i, t, k, f, inside, lim, home, core_x = 255, core_y = 255;
    register const unsigned char *row;                  /* cc65: in zero page */
    register unsigned char *st, *sf;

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

    /* This loop runs for all 340 cells on every tick, even when nothing moves: on a 6502 at
       1-2 MHz every operation in it counts (it took 400 ms on the Atari, more than a tick). So:
       one multiplication per frame, pointers instead of indexes, bytes instead of ints, and the
       cells without a figure (nearly all) take the short way. */
    home = TILE_HOME + me - 1;
    inside = mw > ox ? mw - ox : 0;                     /* map cells in a row (a small map) */
    if (inside > VIEW_W)
        inside = VIEW_W;
    row = map + (unsigned int)oy * mw + ox;
    st = shown_t;
    sf = shown_f;
    for (vy = 0; vy < VIEW_H; ++vy, row += mw, st += VIEW_W, sf += VIEW_W) {
        y = oy + vy;
        /* figures over the map. The core first, so a carrier stands on top of it (a carried
           core has the same position as its carrier, decision 18) */
        memset(ckind, K_NONE, VIEW_W);
        if (y < mh)
            for (i = 0; i < nfig; ++i) {
                if (fig_y[i] != y || fig_x[i] < ox || fig_x[i] >= ox + VIEW_W)
                    continue;
                vx = fig_x[i] - ox;
                if (fig_kind[i] == K_CORE && ckind[vx] != K_NONE)
                    continue;                           /* someone stands on it: they carry it */
                k = fig_kind[i];
                ckind[vx] = k;
                /* the number matters only for players (1-4): shown next to the hero */
                cid[vx] = k == K_PLAYER || k == K_AWAY || k == K_BOUNTY ? fig_id[i] : 0;
                cfig[vx] = (fig_id[i] == me ? CELL_OWN : 0) |
                           (fig_x[i] == core_x && fig_y[i] == core_y && k != K_CORE ? CELL_CORE : 0);
            }
        /* draw only what changed since the last tick */
#ifdef PLAT_TILE
        PLAT_ROW(vy);
#endif
        lim = y < mh ? inside : 0;                      /* map cells in this row */
        for (vx = 0; vx < VIEW_W; ++vx) {
            if (vx >= lim)
                t = 0xFF;                               /* outside a small map */
            else if ((t = row[vx]) > TILE_HOME + 3)
                t = TILE_UNKNOWN;                       /* a tile we don't know (docs: '?') */
            k = ckind[vx];
            if (k == K_NONE) {
                f = t == home ? CELL_OWN : 0;
                if (st[vx] != t || sf[vx] != f) {
                    st[vx] = t;
                    sf[vx] = f;
#ifdef PLAT_TILE
                    PLAT_TILE(vx, t, f);
#else
                    plat_cell(vy, vx, t, K_NONE, 0, f);
#endif
                }
            } else {
                f = (k << 4) | (((cid[vx] - 1) & 3) << 2) | cfig[vx];
                if (st[vx] != t || sf[vx] != f) {
                    st[vx] = t;
                    sf[vx] = f;
                    plat_cell(vy, vx, t, k, cid[vx], cfig[vx]);
                }
            }
        }
    }
}

/* ---- the match ------------------------------------------------------------------------------
 *
 * The game loop: input, then all bytes that have arrived, redraw on TICK.
 *
 * Input:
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
    unsigned char dir = 0, now, k, i, c, last = 0, have_last = 0;
    unsigned char fire_down = 0, fire_used = 0;
    unsigned int behind = 0, fire_t = 0;

    plat_game_screen();
    plat_divider(21);
    forget_screen();
#ifdef QUEST_PROFILE
    pf_t0 = pf_prev = plat_clock();
#endif
    for (;;) {
#ifdef QUEST_PROFILE
        {
            unsigned int t = plat_clock();

            if (t - pf_prev > pf_long)
                pf_long = t - pf_prev > 255 ? 255 : t - pf_prev;
            pf_prev = t;
            ++pf_pass;
            if (t - pf_t0 >= PLAT_HZ) {
                sprintf(text, "P%2u M%2u D%2u N%2u", pf_pass, pf_long, pf_draw, pf_net);
                plat_text(21, 25, text, 15);
                pf_t0 = plat_clock();   /* the line itself is not counted */
                pf_pass = pf_long = 0;
                pf_net = 0;
                pf_prev = pf_t0;
            }
        }
#endif
        /* input: keys */
        k = plat_key();
        if (k == QK_QUIT) {
            send_line("BYE");
            return END_QUIT;
        } else if (k >= QK_UP && k <= QK_RIGHT) {      /* a key press: one step */
            sprintf(text, "STEP %c", dirs[k]);
            send_line(text);
        } else if (k) {                                 /* diplomacy: the server knows what it means */
            sprintf(text, "KEY %c", k);
            send_line(text);
        }
        /* input: joystick and fire */
        now = plat_stick();
        if (plat_fire()) {              /* fire held: the stick points at a house */
            if (!fire_down) {
                fire_down = 1;
                fire_used = 0;
                fire_t = plat_clock();
            }
            if (!fire_used && now) {
                sprintf(text, "FIRE %c", dirs[now]);
                send_line(text);
                fire_used = 1;
            } else if (!fire_used && plat_clock() - fire_t > FIRE_HOLD) {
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
        } else if (plat_clock() - last_tx > PING_AFTER || quiet_ticks >= ping_ticks)
            send_line("PING");          /* still here (decision 14). Counted by the clock and by
                                           the server's TICKs: a clock may run slow (Apple II) */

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
                for (i = 0; i + 2 < flen; i += 3)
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
                ++quiet_ticks;
                /* More bytes behind this TICK means later ticks have already arrived: we are
                   late (a slow draw, an emulator that was in the background). Drawing each old
                   tick would keep us late for good, showing the past while the player's keys
                   act on the present. So skip the drawing and parse on: only the newest tick
                   is drawn, and the client catches up within one or two ticks. */
                if (rxpos < rxlen || pending)
                    continue;
#ifdef QUEST_PROFILE
#ifdef PF_FULL
                forget_screen();        /* test: every cell drawn again, the load of a scroll */
#endif
                pf_draw = plat_clock();
                draw();
                pf_draw = plat_clock() - pf_draw;
#else
                draw();
#endif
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

/* one connection: HELLO, MAP + map bytes, START, then play() */
static unsigned char session(void)
{
    static char line[48];
    unsigned char result = END_OTHER;
    unsigned int n, i, w, h;
    const char *p;
    int c;

    plat_clear();
    plat_print("QUEST OF THE FOUR\n" PLAT_TITLE "\n\n");
    sprintf(text, "SERVER %s:%s\n", SERVER_HOST, SERVER_PORT);
    plat_print(text);
    plat_print("CONNECTING...\n");

    sprintf(line, "N:TCP://%s:%s/", SERVER_HOST, SERVER_PORT);
    for (i = 0; (spec[i] = to_wire(line[i])) != 0; ++i)
        ;
    rxpos = rxlen = 0;
    lost = 0;
    last_rx = plat_clock();
    if (network_open(spec, OPEN_MODE_RW, OPEN_TRANS_NONE) != FN_ERR_OK) {
        plat_print("NO CONNECTION\n");
        network_close(spec);
        return END_LOST;
    }
    /* HELLO <PLATFORM> <NAME> <VARIANT> [<PIN>|- [<TOKEN>]] - with a token after a lost
       connection, "-" standing in for the PIN we don't have */
    if (token[0])
        sprintf(line, "HELLO " PLAT_ID " " PLAYER_NAME " " PLAT_ID " - %s", token);
    else
        strcpy(line, "HELLO " PLAT_ID " " PLAYER_NAME " " PLAT_ID);
    send_line(line);

    /* "MAP <w> <h> <bytes>", or an error line such as "ERR FULL" (then the server closes) */
    if (get_line(line, sizeof line) < 0)
        goto closed;
    if (strncmp(line, "MAP ", 4) != 0) {
        plat_print(line);
        plat_print("\n");
        goto out;
    }
    p = line + 4;
    w = number(&p);
    h = number(&p);
    n = number(&p);
    if (w == 0 || h == 0 || w > MAP_MAX || h > MAP_MAX || n != w * h) {
        plat_print("BAD MAP LINE\n");
        goto out;
    }
    mw = w;
    mh = h;
    sprintf(text, "MAP %ux%u ", w, h);
    plat_print(text);
    /* the map bytes follow the line directly: w*h tile IDs, row by row from the top left */
    for (i = 0; i < n; ++i) {
        c = get_byte();
        if (c < 0)
            goto closed;
        map[i] = c;
        if ((i & 511) == 0)
            plat_print(".");
    }
    plat_print("\n");
    /* "START <tick-ms> <player 1-4> <token>": from the next byte on, binary frames */
    if (get_line(line, sizeof line) < 0)
        goto closed;
    if (strncmp(line, "START ", 6) != 0) {
        plat_print(line);
        plat_print("\n");
        goto out;
    }
    p = line + 6;
    n = number(&p);                                      /* the tick length in ms */
    ping_ticks = n >= 50 && n <= 5000 ? 5000 / n : 8;    /* PING after 5 s counted in TICKs */
    me = number(&p);
    for (i = 0; i < sizeof token - 1 && *p > ' '; ++i)   /* the token, kept for a reconnect */
        token[i] = *p++;
    token[i] = 0;
    tries = 0;
    result = play();
    goto out;
closed:
    plat_print("CONNECTION CLOSED\n");
    result = END_LOST;
out:
    network_close(spec);
    return result;
}

int main(void)
{
    unsigned char r;
    unsigned int t;

    if (!plat_init()) {
        plat_print("NO NETWORK DEVICE FOUND.\n");
        plat_wait_key();
        return 0;
    }
    /* reconnect loop: after a lost connection try again every 2 s, 30 times - about as long as
       the server holds the figure (60 s, decision 15). The token makes the server give back the
       same figure. After BYE the token is dropped: next time we are a new player. */
    for (;;) {
        r = session();
        if (r == END_LOST && tries < RECONNECTS) {
            ++tries;
            sprintf(text, "RECONNECTING (%u/30)...", tries);
            plat_text(23, 0, text, 40);
            t = plat_clock();
            while (plat_clock() - t < 2 * PLAT_HZ)
                ;
            continue;
        }
        tries = 0;
        if (r == END_QUIT)
            token[0] = 0;                               /* left on purpose: start as new */
        plat_text(23, 0, "PRESS A KEY TO CONNECT AGAIN", 40);
        plat_wait_key();
    }
}
