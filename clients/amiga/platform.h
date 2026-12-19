/* Quest of the Four - Commodore Amiga client: the platform part. Built with the Amiga kit
 * (development-kit-amiga-and-fujinet: vbcc + NDK 3.2, FS-UAE), network through the kit's
 * lib/fujinet: fujinet-lib's calls as FujiBus packets on the serial port to an RS232 FujiNet
 * (FujiNet-PC in the emulator). The shared part is ../common/quest_core.c, the interface
 * ../common/quest_platform.h.
 */
#define PLAT_ID     "AMIGA"
#define PLAT_TITLE  "AMIGA + FUJINET (SERIAL)"
#define PLAT_HZ     50          /* dos.library's DateStamp ticks */
#define PLAT_POLL_GAP 1         /* every status poll is a FujiBus round trip at 19200 baud */

#include "server.h"             /* SERVER_HOST, SERVER_PORT, PLAYER_NAME (written by the Makefile:
                                   vc hands -D options through a shell again, which eats quotes) */
