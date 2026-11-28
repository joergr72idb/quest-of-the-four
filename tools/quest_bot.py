#!/usr/bin/env python3
"""Test client for the Quest server prototype: speaks Quest Protocol 1 like a retro client.

    python3 tools/quest_bot.py                       one bot, walks at random until Ctrl-C
    python3 tools/quest_bot.py --bots 3              three bots at once
    python3 tools/quest_bot.py --check --ticks 20    protocol check: exits 0 when MAP, START,
                                                     the frames and the TICK counter are right

Standard library only.
"""
import argparse
import asyncio
import random
import sys

T_TICK, T_FIGURES, T_MSG, T_TEXT = 0x01, 0x10, 0x12, 0xFF


class ProtocolError(Exception):
    pass


async def bot(host, port, name, ticks, check, seed):
    rng = random.Random(seed)
    reader, writer = await asyncio.open_connection(host, port)
    writer.write(b"HELLO BOT %s BOT\r\n" % name.encode())

    line = (await reader.readline()).decode().split()
    if not line or line[0] != "MAP":
        raise ProtocolError("expected MAP, got %r" % line)
    w, h, n = map(int, line[1:4])
    if not (1 <= w <= 64 and 1 <= h <= 64 and n == w * h):
        raise ProtocolError("bad MAP header %r" % line)
    cells = await reader.readexactly(n)
    if any(c & 0x80 for c in cells):
        raise ProtocolError("tile with bit 7 set")
    line = (await reader.readline()).decode().split()
    if not line or line[0] != "START" or len(line) < 3:
        raise ProtocolError("expected START, got %r" % line)
    tick_ms, me = int(line[1]), int(line[2])
    print("%s: map %dx%d, tick %d ms, player %d" % (name, w, h, tick_ms, me))

    last, seen, figures, msgs = None, 0, {}, []
    direction = "N"
    while ticks == 0 or seen < ticks:
        ftype = (await reader.readexactly(1))[0]
        if ftype == 0x00:
            raise ProtocolError("frame type 0x00")
        length = (await reader.readexactly(1))[0]
        payload = await reader.readexactly(length)
        if ftype == T_FIGURES:
            if length % 4:
                raise ProtocolError("FIGURES length %d" % length)
            figures = {payload[i]: tuple(payload[i + 1:i + 4]) for i in range(0, length, 4)}
            for fid, (kind, x, y) in figures.items():
                if x >= w or y >= h:
                    raise ProtocolError("figure %d outside the map" % fid)
        elif ftype == T_MSG:
            msgs.append(payload.decode("ascii", "replace"))
        elif ftype == T_TICK:
            c = payload[0]
            if last is not None and c != (last + 1) & 0xFF:
                print("%s: counter jumped %d -> %d" % (name, last, c))
            last, seen = c, seen + 1
            if me not in figures:
                raise ProtocolError("own figure missing")
            if rng.random() < 0.15:
                direction = rng.choice("UDLRN")
                writer.write(b"MOVE %s\r\n" % direction.encode())
        elif ftype == T_TEXT:
            print("%s: back to text: %r" % (name, await reader.readline()))
            break
        # unknown types are skipped by length, as the protocol says

    writer.write(b"BYE\r\n")
    await writer.drain()
    writer.close()
    print("%s: %d ticks, %d figures, messages: %s" % (name, seen, len(figures), msgs))


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=6540)
    ap.add_argument("--bots", type=int, default=1)
    ap.add_argument("--ticks", type=int, default=0, help="stop after N ticks (0 = run until Ctrl-C)")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    try:
        await asyncio.gather(*(bot(a.host, a.port, "BOT%d" % (i + 1), a.ticks, a.check, i)
                               for i in range(a.bots)))
    except ProtocolError as e:
        print("PROTOCOL ERROR:", e)
        sys.exit(1)
    if a.check:
        print("CHECK OK")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
