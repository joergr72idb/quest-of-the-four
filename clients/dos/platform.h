/* Quest of the Four - DOS client for the IBM PC/AT with CGA and a FujiNet on the serial port
 * (FUJINET.SYS from fujinet-rs232, fujinet-lib's MS-DOS network calls over INT F5): the platform
 * part. Built with the PC kit (Open Watcom, 8086 code, small model), see Makefile. The shared part
 * is ../common/quest_core.c, the interface ../common/quest_platform.h.
 */
#define PLAT_ID     "PC"
#define PLAT_TITLE  "IBM PC/AT CGA + FUJINET"
#define PLAT_HZ     18          /* the BIOS timer tick, 18.2 per second */

#ifndef SERVER_HOST
#define SERVER_HOST "127.0.0.1"
#endif
#ifndef SERVER_PORT
#define SERVER_PORT "6540"
#endif
#ifndef PLAYER_NAME
#define PLAYER_NAME "IBMPC"
#endif

/* the fast path for cells without a figure (see quest_platform.h): two character/colour words
   per tile from a table, straight into CGA memory */
extern unsigned short __far *plat_rowp;
extern unsigned short __far *plat_screen;
extern unsigned short plat_tl[16], plat_tr[16];
void plat_tile_slow(unsigned char x, unsigned char tile, unsigned char flags);
#define PLAT_ROW(row) (plat_rowp = plat_screen + (unsigned char)(row) * 40)
#define PLAT_TILE(x, tile, flags) do { \
        if ((tile) < 16 && !(flags)) { \
            plat_rowp[(x) << 1] = plat_tl[tile]; \
            plat_rowp[((x) << 1) + 1] = plat_tr[tile]; \
        } else \
            plat_tile_slow(x, tile, flags); \
    } while (0)
