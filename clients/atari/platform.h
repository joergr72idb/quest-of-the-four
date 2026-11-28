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
