#!/usr/bin/env python3
"""Serial bridge for the Atari ST client: TCP connections for an ST on a serial line.

The ST client (clients/atarist) has no TCP/IP of its own yet: it sends frames over RS-232 and
this program makes the TCP connections (frames: clients/atarist/fujinet-network.h).

    python3 tools/st_bridge.py --pty build/st-serial      Hatari: makes a pseudo terminal and a link
                                                          to it; start Hatari with --rs232-in/out on it
    python3 tools/st_bridge.py --device /dev/ttyUSB0      a real ST (null-modem/USB-serial cable,
                                                          19200 8N1, no handshake)

Only TCP; the ST asks for host:port itself (the client's SERVER/PORT). One connection at a time.
"""
import argparse
import os
import select
import socket
import sys
import termios
import time
import tty


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def open_line(args):
    if args.pty:
        master, slave = os.openpty()
        tty.setraw(slave)                       # 8-bit clean: no echo, no CR/LF changes
        tty.setraw(master)
        path = os.ttyname(slave)
        try:
            os.unlink(args.pty)
        except FileNotFoundError:
            pass
        os.symlink(path, args.pty)
        log("pseudo terminal %s, link %s" % (path, args.pty))
        return master, slave                     # keep the slave open: Hatari may close and reopen
    fd = os.open(args.device, os.O_RDWR | os.O_NOCTTY)
    tty.setraw(fd)
    attrs = termios.tcgetattr(fd)
    speed = getattr(termios, "B%d" % args.baud)
    attrs[4] = attrs[5] = speed
    attrs[2] &= ~termios.CRTSCTS
    attrs[2] |= termios.CLOCAL | termios.CREAD
    termios.tcsetattr(fd, termios.TCSANOW, attrs)
    log("serial %s at %d baud" % (args.device, args.baud))
    return fd, None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--pty", help="make a pseudo terminal, link it here (for Hatari)")
    g.add_argument("--device", help="a real serial port, e.g. /dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=19200)
    args = ap.parse_args()

    line, keep = open_line(args)
    sock = None
    state, ftype, need, buf = "type", None, 0, bytearray()

    def to_st(data):
        os.write(line, bytes(data))

    def close_tcp(reason):
        nonlocal sock
        if sock:
            sock.close()
            sock = None
            log("closed:", reason)

    while True:
        fds = [line] + ([sock] if sock else [])
        ready, _, _ = select.select(fds, [], [], 1.0)
        if line in ready:
            try:
                data = os.read(line, 4096)
            except OSError:                     # pty: nobody on the other side right now
                time.sleep(0.2)
                continue
            for c in data:
                if state == "type":
                    if c in (ord("O"), ord("D")):
                        ftype, state = chr(c), "len"
                    elif c == ord("C"):
                        close_tcp("by the ST")
                    # anything else: out of step, skip
                elif state == "len":
                    need, buf = c, bytearray()
                    state = "data" if need else "type"
                else:
                    buf.append(c)
                    if len(buf) == need:
                        state = "type"
                        if ftype == "O":
                            close_tcp("new open")
                            host, _, port = buf.decode("latin-1").rpartition(":")
                            try:
                                sock = socket.create_connection((host, int(port)), timeout=5)
                                sock.setblocking(False)
                                to_st(b"K")
                                log("open %s:%s" % (host, port))
                            except (OSError, ValueError) as e:
                                sock = None
                                to_st(b"E")
                                log("open %s failed: %s" % (buf.decode("latin-1"), e))
                        elif sock:
                            try:
                                sock.sendall(buf)
                            except OSError as e:
                                close_tcp(e)
                                to_st(b"X")
        if sock and sock in ready:
            try:
                data = sock.recv(4096)
            except BlockingIOError:
                data = None
            except OSError as e:
                data = b""
                log("recv:", e)
            if data == b"":
                close_tcp("by the server")
                to_st(b"X")
            elif data:
                for i in range(0, len(data), 255):
                    part = data[i:i + 255]
                    to_st(bytes([ord("D"), len(part)]) + part)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
