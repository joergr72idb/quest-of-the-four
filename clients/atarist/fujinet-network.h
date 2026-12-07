/* Quest of the Four - Atari ST client: fujinet-lib's network calls on the ST (the part the core uses).
 *
 * The ST has no FujiNet and the kit has no STinG yet. These calls go over the ST's serial port
 * (RS-232, 19200 baud, 8N1, no handshake) to tools/st_bridge.py on a PC, which makes the TCP
 * connection. In Hatari the serial port is a pseudo terminal; on a real ST it is a null-modem or
 * USB-serial cable. Later the same calls can sit on STinG's TCP API instead (docs/sting.md of the
 * Atari ST kit); the core never sees the difference.
 *
 * The bytes on the cable are frames, so open/close and the end of a connection are clear:
 *   ST -> PC:  'O' len "host:port"   open a TCP connection
 *              'D' len data          data (len 1-255)
 *              'C'                   close
 *   PC -> ST:  'K' / 'E'             the open worked / failed
 *              'D' len data          data from the server
 *              'X'                   the server closed the connection
 */
#ifndef FUJINET_NETWORK_H
#define FUJINET_NETWORK_H

#include <stdint.h>

#define FN_ERR_OK        0x00
#define FN_ERR_IO_ERROR  0x01
#define FN_ERR_NO_DEVICE 0x05

#define OPEN_MODE_RW     0x0C
#define OPEN_TRANS_NONE  0x00

uint8_t network_init(void);
uint8_t network_open(const char *devicespec, uint8_t mode, uint8_t trans);
uint8_t network_close(const char *devicespec);
uint8_t network_status(const char *devicespec, uint16_t *bw, uint8_t *c, uint8_t *err);
int16_t network_read_nb(const char *devicespec, void *buf, uint16_t len);
uint8_t network_write(const char *devicespec, const void *buf, uint16_t len);

void network_shutdown(void);        /* serial buffer back to TOS's own (at exit) */

#endif
