/* Quest of the Four - C64 client (FujiNet on the IEC bus, network device 16): the platform part.
 * Built with the C64 kit (cc65 + fujinet-lib >= 5.1.1), see Makefile. The shared part is
 * ../common/quest_core.c, the interface ../common/quest_platform.h.
 */
#define PLAT_ID     "C64"
#define PLAT_TITLE  "C64 + FUJINET"
#define PLAT_HZ     60          /* the KERNAL's jiffy clock */
#define PLAT_PETSCII            /* cc65 stores string literals in PETSCII */

#ifndef SERVER_HOST
#define SERVER_HOST "127.0.0.1"
#endif
#ifndef SERVER_PORT
#define SERVER_PORT "6540"
#endif
#ifndef PLAYER_NAME
#define PLAYER_NAME "C64"
#endif
