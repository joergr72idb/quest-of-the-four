/* Quest of the Four - Atari ST client: fujinet-lib's network calls over the serial port to
 * tools/st_bridge.py (frames: see fujinet-network.h). GCC (m68k-atari-mintelf), TOS calls.
 *
 * Receiving: TOS's RS-232 interrupt fills a ring buffer (Iorec). Its own is 256 bytes - the map
 * (up to 4 KB) arrives in one go, so the client gives it a 16 KB buffer. network_status() parses
 * what has arrived: data frames into rx[], 'X' ends the connection.
 */
#include <string.h>
#include <osbind.h>
#include "fujinet-network.h"

#define AUX       1                     /* BIOS device: the serial port */
#define BAUD_19200 0                    /* Rsconf speed code */

static char sbuf[16384];                /* our RS-232 receive buffer */
static _IOREC *io;                      /* TOS's record for it */
static char *old_buf;
static short old_size, old_low, old_high;

static unsigned char rx[1024];          /* received payload, not yet handed out */
static uint16_t have, pos;
static uint8_t connected;

/* frame parser state: what the next byte from the PC is */
enum { F_TYPE, F_LEN, F_DATA };
static unsigned char fstate, flen;
static char reply;                      /* 'K' or 'E' after an open */

static int aux_ready(void)
{
    return Bconstat(AUX) != 0;
}

static unsigned char aux_get(void)
{
    return (unsigned char)Bconin(AUX);
}

static void aux_put(unsigned char c)
{
    Bconout(AUX, c);
}

uint8_t network_init(void)
{
    Rsconf(BAUD_19200, 0, -1, -1, -1, -1);          /* 19200 baud, no handshake, 8N1 */
    io = Iorec(0);
    old_buf = io->ibuf;
    old_size = io->ibufsiz;
    old_low = io->ibuflow;
    old_high = io->ibufhi;
    io->ibufsiz = sizeof sbuf;          /* while the head == tail nothing is read: safe to swap */
    io->ibuflow = sizeof sbuf / 4;
    io->ibufhi = sizeof sbuf / 4 * 3;
    io->ibufhd = io->ibuftl = 0;
    io->ibuf = sbuf;
    return FN_ERR_OK;
}

void network_shutdown(void)
{
    if (io && io->ibuf == sbuf) {
        io->ibuf = old_buf;
        io->ibufsiz = old_size;
        io->ibuflow = old_low;
        io->ibufhi = old_high;
        io->ibufhd = io->ibuftl = 0;
    }
}

/* takes whatever has arrived on the cable and sorts it: data into rx[], replies, end */
static void poll(void)
{
    unsigned char c;

    if (pos >= have)                    /* everything handed out: start at the front again */
        have = pos = 0;
    else if (have == sizeof rx) {       /* full: move the rest to the front */
        memmove(rx, rx + pos, have - pos);
        have -= pos;
        pos = 0;
    }
    while (aux_ready() && have < sizeof rx) {
        c = aux_get();
        switch (fstate) {
        case F_TYPE:
            if (c == 'D')
                fstate = F_LEN;
            else if (c == 'K' || c == 'E')
                reply = (char)c;
            else if (c == 'X')
                connected = 0;
            break;                      /* anything else: out of step, skip it */
        case F_LEN:
            flen = c;
            fstate = flen ? F_DATA : F_TYPE;
            break;
        case F_DATA:
            rx[have++] = c;
            if (--flen == 0)
                fstate = F_TYPE;
            break;
        }
    }
}

static unsigned long hz200(void)        /* the 200 Hz system timer; the client runs in supervisor mode */
{
    return *(volatile unsigned long *)0x4BA;
}

/* "N:TCP://host:port/" -> 'O' frame "host:port", then wait up to 10 s for the bridge's answer */
uint8_t network_open(const char *devicespec, uint8_t mode, uint8_t trans)
{
    const char *p = strstr(devicespec, "://");
    unsigned char n, i;
    unsigned long t;

    (void)mode;
    (void)trans;
    if (!p)
        return FN_ERR_IO_ERROR;
    p += 3;
    n = (unsigned char)strcspn(p, "/");
    have = pos = 0;
    fstate = F_TYPE;
    reply = 0;
    connected = 0;
    while (aux_ready())                 /* leftovers of an older connection */
        aux_get();
    aux_put('O');
    aux_put(n);
    for (i = 0; i < n; ++i)
        aux_put((unsigned char)p[i]);
    for (t = hz200(); !reply && hz200() - t < 2000; )
        poll();
    if (reply != 'K')
        return FN_ERR_IO_ERROR;
    connected = 1;
    return FN_ERR_OK;
}

uint8_t network_close(const char *devicespec)
{
    (void)devicespec;
    aux_put('C');
    connected = 0;
    return FN_ERR_OK;
}

uint8_t network_status(const char *devicespec, uint16_t *bw, uint8_t *c, uint8_t *err)
{
    (void)devicespec;
    poll();
    *bw = have - pos;
    *c = connected || have > pos;       /* what arrived before the end still counts */
    *err = 0;
    return FN_ERR_OK;
}

int16_t network_read_nb(const char *devicespec, void *dst, uint16_t len)
{
    uint16_t n = have - pos;

    (void)devicespec;
    if (n > len)
        n = len;
    memcpy(dst, rx + pos, n);
    pos += n;
    return (int16_t)n;
}

uint8_t network_write(const char *devicespec, const void *src, uint16_t len)
{
    const unsigned char *s = src;
    unsigned char n;

    (void)devicespec;
    if (!connected)
        return FN_ERR_IO_ERROR;
    while (len) {
        n = len > 255 ? 255 : (unsigned char)len;
        aux_put('D');
        aux_put(n);
        len -= n;
        while (n--)
            aux_put(*s++);
    }
    return FN_ERR_OK;
}
