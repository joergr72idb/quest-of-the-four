/* Quest of the Four - Apple II client (FujiNet on the SmartPort): the platform part.
 * Apple //e enhanced or later; a ProDOS SYS program (QUEST.SYSTEM) that starts by itself from
 * the boot disk. Built with the Apple II kit (cc65 + fujinet-lib >= 5.1.1), see Makefile.
 * The shared part is ../common/quest_core.c, the interface ../common/quest_platform.h.
 */
#define PLAT_ID     "APPLE2"
#define PLAT_TITLE  "APPLE //E + FUJINET"
#define PLAT_HZ     60          /* vertical blanks, counted while polling (see plat_clock) */

#ifndef SERVER_HOST
#define SERVER_HOST "127.0.0.1"
#endif
#ifndef SERVER_PORT
#define SERVER_PORT "6540"
#endif
#ifndef PLAYER_NAME
#define PLAYER_NAME "APPLE2"
#endif
