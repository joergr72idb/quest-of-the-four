/* Quest of the Four - Atari XL/XE client (FujiNet on SIO): the platform part.
 * Built with the Atari kit (cc65 + fujinet-lib), see Makefile. The shared part is
 * ../common/quest_core.c, the interface ../common/quest_platform.h.
 */
#define PLAT_ID     "ATARI"
#define PLAT_TITLE  "ATARI XL/XE + FUJINET"
#define PLAT_HZ     50          /* RTCLOK, PAL (60 on NTSC: the waits get a bit shorter) */
#define PLAT_POLL_GAP 2         /* ask the FujiNet for new bytes at most every 2 frames (40 ms):
                                   every SIO poll costs about 18 ms of the Atari's time */

#ifndef SERVER_HOST
#define SERVER_HOST "127.0.0.1"
#endif
#ifndef SERVER_PORT
#define SERVER_PORT "6540"
#endif
#ifndef PLAYER_NAME
#define PLAYER_NAME "ATARIXL"
#endif

/* the fast path for cells without a figure (see quest_platform.h): two screen codes per tile
   from tables, bit 7 (inverse) for our own home floor (flags = CELL_OWN = 1) */
extern unsigned char *plat_rowp;
extern unsigned char *plat_screen;
extern unsigned char plat_tl[256], plat_tr[256];
#define PLAT_ROW(row) (plat_rowp = plat_screen + (unsigned char)(row) * 40)
#define PLAT_TILE(x, tile, flags) do { \
        unsigned char *q_ = plat_rowp + ((x) << 1); \
        q_[0] = plat_tl[tile] | ((flags) << 7); \
        q_[1] = plat_tr[tile] | ((flags) << 7); \
    } while (0)
