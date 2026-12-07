/* Quest of the Four - Sinclair QL client: the platform part. Built with the QL kit (xtc68/C68),
 * network through fujinet-ql's QDOS driver n1_ (see fujinet-network.h, Makefile). The shared part
 * is ../common/quest_core.c, the interface ../common/quest_platform.h.
 */
#define PLAT_ID     "QL"
#define PLAT_TITLE  "SINCLAIR QL + FUJINET"
#define PLAT_HZ     50          /* fndrv's frame clock (PAL) */

#ifndef SERVER_HOST
#define SERVER_HOST "127.0.0.1"
#endif
#ifndef SERVER_PORT
#define SERVER_PORT "6540"
#endif
#ifndef PLAYER_NAME
#define PLAYER_NAME "QL"
#endif
