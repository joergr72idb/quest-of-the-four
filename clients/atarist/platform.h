/* Quest of the Four - Atari ST client: the platform part. Built with the Atari ST kit
 * (development-kit-atari-st-and-sting: m68k-atari-mintelf-gcc, Hatari + EmuTOS), network over the
 * serial port to tools/st_bridge.py (see fujinet-network.h). The shared part is
 * ../common/quest_core.c, the interface ../common/quest_platform.h.
 */
#define PLAT_ID     "ATARIST"
#ifndef PLAT_TITLE              /* another network part sets its own (fujinet-st: FUJINET) */
#define PLAT_TITLE  "ATARI ST (SERIAL BRIDGE)"
#endif
#define PLAT_HZ     50          /* the 200 Hz system timer / 4 */

#ifndef SERVER_HOST
#define SERVER_HOST "127.0.0.1"
#endif
#ifndef SERVER_PORT
#define SERVER_PORT "6540"
#endif
#ifndef PLAYER_NAME
#define PLAYER_NAME "ATARIST"
#endif
