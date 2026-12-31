/* Quest of the Four - TI-99/4A client (32K card, TIPI): the platform part.
 * The network calls are the same as on the FujiNet machines: fujinet-network-ti99-4a provides
 * fujinet-lib's network functions on the TIPI. Built with GCC for the TMS9900 and the TI kit, see Makefile.
 * The shared part is ../common/quest_core.c, the interface ../common/quest_platform.h.
 */
#define PLAT_ID     "TI99"
#define PLAT_TITLE  "TI-99/4A + TIPI"
#define PLAT_HZ     50          /* the video chip's interrupt: 50 on a PAL console, 60 on an NTSC one */

/* the core's hooks for drawing the map: the keys are looked at in between (platform.c) */
void plat_row(unsigned char row);
void plat_tile(unsigned char x, unsigned char tile, unsigned char flags);
#define PLAT_ROW(row)               plat_row(row)
#define PLAT_TILE(x, tile, flags)   plat_tile(x, tile, flags)

#ifndef SERVER_HOST
#define SERVER_HOST "127.0.0.1"
#endif
#ifndef SERVER_PORT
#define SERVER_PORT "6540"
#endif
#ifndef PLAYER_NAME
#define PLAYER_NAME "TI99"
#endif
