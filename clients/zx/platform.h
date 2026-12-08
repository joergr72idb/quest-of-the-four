/* Quest of the Four - ZX Spectrum 48K client (Spectranet): the platform part.
 * The network calls are the same as on the FujiNet machines: fujinet-network-zx-spectrum provides
 * fujinet-lib's network functions on the Spectranet. Built with z88dk (sccz80), the ZX Spectrum
 * kit and fujinet-network-zx-spectrum, see Makefile. The shared part is ../common/quest_core.c, the
 * interface ../common/quest_platform.h.
 */
#define PLAT_ID     "ZX"
#define PLAT_TITLE  "ZX SPECTRUM + SPECTRANET"
#define PLAT_HZ     50          /* the ROM's frame counter FRAMES, one per interrupt */

#ifndef SERVER_HOST
#define SERVER_HOST "127.0.0.1"
#endif
#ifndef SERVER_PORT
#define SERVER_PORT "6540"
#endif
#ifndef PLAYER_NAME
#define PLAYER_NAME "ZX"
#endif
