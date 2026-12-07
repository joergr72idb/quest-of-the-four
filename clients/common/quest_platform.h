/* Quest of the Four - what each client provides to the shared core (quest_core.c).
 *
 * The core speaks Quest Protocol 1 (docs/protocol.md) through fujinet-lib's network calls:
 * FujiNet's fujinet-lib on the Atari, C64 and Apple II, fujinet-network-cpc on the CPC + M4.
 * Everything that differs per machine is behind these functions: screen, characters, colours,
 * keyboard, joystick and a clock. A new client needs a platform.c with them, a platform.h with
 * the defines below, and a Makefile. docs/client-guide.md explains the protocol behind it.
 *
 * platform.h defines:
 *   PLAT_ID        the platform in HELLO ("ATARI", "C64", "APPLE2", "CPC")
 *   PLAT_TITLE     the line under the title on the connect screen
 *   PLAT_HZ        how often plat_clock() counts per second
 *   PLAT_PETSCII   (C64 only) string literals are PETSCII: lines are converted on the wire
 *   PLAT_POLL_GAP  (optional) clock counts between two network polls, for slow buses (Atari: 2)
 *   SERVER_HOST, SERVER_PORT, PLAYER_NAME   the defaults, set by the Makefile
 *
 * Text: the core passes text as the compiler stores its literals (PETSCII on the C64, ASCII
 * elsewhere) or as the server sends it (ASCII); both are upper case. The platform shows both.
 */
#ifndef QUEST_PLATFORM_H
#define QUEST_PLATFORM_H

/* ---- the game's numbers (docs/protocol.md) ---------------------------------------------- */

#define MAP_MAX   64            /* the map is at most 64x64 (decision 8) */
#define VIEW_W    20            /* viewport in cells (decision 10) */
#define VIEW_H    17
#define VIEW_PX   10            /* where the player stands in the viewport (decision 12) */
#define VIEW_PY   8

/* tile IDs in the map (decision 17) */
#define TILE_GRASS    0x00
#define TILE_WALL     0x01
#define TILE_SWAMP    0x02
#define TILE_FOREST   0x03
#define TILE_MOUNTAIN 0x04
#define TILE_MOONGATE 0x05
#define TILE_SHRINE   0x06
#define TILE_ALTAR    0x07      /* the sealed core rests on it */
#define TILE_HOME     0x08      /* 0x08-0x0B: home floor of house 1-4 (decision 19) */
#define TILE_UNKNOWN  0x0F      /* the core passes any tile ID it does not know as this */

/* figure kinds in FIGURES; 0 = no figure in this cell */
#define K_NONE     0
#define K_PLAYER   1
#define K_ORC      2
#define K_AWAY     3            /* a player whose connection is gone (decision 15) */
#define K_CORE     4            /* the aether core (decision 18) */
#define K_SKELETON 5
#define K_DRAGON   6
#define K_BOUNTY   7            /* a player with a bounty on their head */
#define K_PHANTOM  8            /* an aether phantom */

/* flags for plat_cell() */
#define CELL_OWN   1            /* the figure is our hero, or the tile is our own home floor */
#define CELL_CORE  2            /* this hero carries the core */

/* keys from plat_key() */
#define QK_UP      1            /* 1-4: one step (STEP) */
#define QK_DOWN    2
#define QK_LEFT    3
#define QK_RIGHT   4
#define QK_QUIT    'Q'          /* and 'P', 'Y', 'N', 'X', '1'-'4' as themselves (ASCII) */

/* ---- what a platform provides ------------------------------------------------------------- */

unsigned char plat_init(void);      /* network device found (1) and screen set up (font, colours) */
unsigned int plat_clock(void);      /* counts up PLAT_HZ times per second (wraps) */

/* the connect screen: a scrolling text console */
void plat_clear(void);
void plat_print(const char *s);     /* '\n' starts a new line */
void plat_wait_key(void);

/* the game screen, 40x24: map in rows 0-16, status in 17-20, divider 21, messages 22-23 */
void plat_game_screen(void);        /* clear it for the game */
void plat_text(unsigned char row, unsigned char col, const char *s, unsigned char width);
                                    /* s, then blanks up to width characters */
void plat_divider(unsigned char row);
/* Optional, in platform.h: a fast way for the cells without a figure (nearly all of them when
   the map scrolls), where a function call per cell is too slow (cc65: 1 ms per call on the
   Atari). PLAT_ROW(row) is used once per viewport row, then PLAT_TILE(x, tile, flags) per cell
   of it, with the same meaning as plat_cell(row, x, tile, K_NONE, 0, flags). Without them the
   core calls plat_cell. */

void plat_cell(unsigned char row, unsigned char x, unsigned char tile,
               unsigned char kind, unsigned char id, unsigned char flags);
                                    /* map cell x (0-19) of a viewport row: screen columns 2x, 2x+1.
                                       A figure (kind != 0) is drawn instead of the tile; id = its
                                       player number for kinds 1, 3, 7. tile 0xFF = outside the map */

/* input, without waiting */
unsigned char plat_key(void);       /* 0, QK_UP..QK_RIGHT, QK_QUIT, 'P' 'Y' 'N' 'X' '1'-'4' */
unsigned char plat_stick(void);     /* 0 = centre, 1-4 = up, down, left, right */
unsigned char plat_fire(void);      /* 1 while the fire button is held */

#endif
