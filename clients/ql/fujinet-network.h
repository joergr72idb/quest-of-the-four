/* Quest of the Four - QL client: fujinet-lib's network calls on the QL (the part the core uses).
 *
 * The QL has no fujinet-lib. These calls go through the QDOS device driver of fujinet-ql
 * (n1_-n8_, https://github.com/joergr72idb/fujinet-ql): network_open("N:TCP://host:port/")
 * opens the channel "n1_tcp://host:port/", and the rest are ordinary QDOS I/O calls on it. The
 * client never sees how the driver reaches FujiNet (phase 1: FujiBus over ser2, later the ROM port).
 *
 * C68 has no <stdint.h>: the fixed-size types the core uses are defined here (C68: short 16 bit,
 * long 32 bit).
 */
#ifndef FUJINET_NETWORK_H
#define FUJINET_NETWORK_H

typedef unsigned char uint8_t;
typedef signed char int8_t;
typedef unsigned short uint16_t;
typedef short int16_t;
typedef unsigned long uint32_t;
typedef long int32_t;

#define FN_ERR_OK       0x00
#define FN_ERR_IO_ERROR 0x01
#define FN_ERR_NO_DEVICE 0x05

#define OPEN_MODE_RW    0x0C
#define OPEN_TRANS_NONE 0x00

uint8_t network_init(void);
uint8_t network_open(const char *devicespec, uint8_t mode, uint8_t trans);
uint8_t network_close(const char *devicespec);
uint8_t network_status(const char *devicespec, uint16_t *bw, uint8_t *c, uint8_t *err);
int16_t network_read_nb(const char *devicespec, void *buf, uint16_t len);
uint8_t network_write(const char *devicespec, const void *buf, uint16_t len);

/* the frame clock of the driver (50 Hz on a PAL QL): counts while fndrv is linked */
unsigned long fn_ticks(void);

#endif
