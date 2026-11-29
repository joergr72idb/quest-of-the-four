/* Quest of the Four - Schneider/Amstrad CPC client (M4 board): the platform part.
 * The network calls are the same as on the FujiNet machines: fujinet-network-cpc provides
 * fujinet-lib's network functions on the M4. Built with SDCC, the CPC kit and
 * fujinet-network-cpc (../../lib/fujinet-network-cpc), see Makefile. The shared part is
 * ../common/quest_core.c, the interface ../common/quest_platform.h.
 */
#define PLAT_ID     "CPC"
#ifdef QUEST_FUJINET
#define PLAT_TITLE  "SCHNEIDER CPC + FUJINET"    /* make NET=fujinet: a FujiNet board */
#else
#define PLAT_TITLE  "SCHNEIDER CPC + M4"
#endif
#define PLAT_HZ     50          /* KL TIME PLEASE (300 per second) / 6 */

#ifndef SERVER_HOST
#define SERVER_HOST "127.0.0.1"
#endif
#ifndef SERVER_PORT
#define SERVER_PORT "6540"
#endif
#ifndef PLAYER_NAME
#define PLAYER_NAME "CPC"
#endif
