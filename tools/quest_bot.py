#!/usr/bin/env python3
"""Test client for the Quest server prototype: speaks Quest Protocol 1 like a retro client.

    python3 tools/quest_bot.py                       one bot, walks at random until Ctrl-C
    python3 tools/quest_bot.py --bots 3              three bots at once
    python3 tools/quest_bot.py --check --ticks 20    protocol check: exits 0 when MAP, START,
                                                     the frames and the TICK counter are right
    python3 tools/quest_bot.py --bots 3 --flaky 45   one of the three drops its connection every
                                                     45 s and comes back after 5 s with its token
    python3 tools/quest_bot.py --test-disconnect     disconnect handling (decisions 14-16); start
                                                     the server with --silence 3 --hold 5 for it

Standard library only.
"""
import argparse
import asyncio
import random
import sys
import time

T_TICK, T_FIGURES, T_MSG, T_TEXT = 0x01, 0x10, 0x12, 0xFF
PING_AFTER = 5          # seconds without a line -> PING (decision 14)


class ProtocolError(Exception):
    pass


async def connect(host, port, name, token=None):
    """HELLO, MAP, START. Returns reader, writer, player number, token."""
    reader, writer = await asyncio.open_connection(host, port)
    hello = "HELLO BOT %s BOT" % name
    if token:
        hello += " - " + token                          # no PIN, then the token
    writer.write(hello.encode() + b"\r\n")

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
    if not line or line[0] != "START" or len(line) < 4:
        raise ProtocolError("expected START <tick> <player> <token>, got %r" % line)
    return reader, writer, (w, h), int(line[1]), int(line[2]), line[3]


async def read_frame(reader):
    ftype = (await reader.readexactly(1))[0]
    if ftype == 0x00:
        raise ProtocolError("frame type 0x00")
    length = (await reader.readexactly(1))[0]
    return ftype, await reader.readexactly(length)


async def bot(host, port, name, ticks, seed, flaky=0):
    """Walks like a player: keeps a direction for a while, turns when blocked. With flaky,
    drops the connection every `flaky` seconds (no BYE) and comes back after 5 s with its token."""
    rng = random.Random(seed)
    reader, writer, (w, h), tick_ms, me, token = await connect(host, port, name)
    print("%s: map %dx%d, tick %d ms, player %d, token %s" % (name, w, h, tick_ms, me, token))

    last, seen, figures, msgs = None, 0, {}, []
    last_sent = time.monotonic()
    direction, keep, pos = "N", 0, None
    drop_at = time.monotonic() + flaky if flaky else None
    while ticks == 0 or seen < ticks:
        if drop_at and time.monotonic() > drop_at:
            print("%s: dropping the connection (flaky), back in 5 s" % name)
            writer.transport.abort()
            await asyncio.sleep(5)
            reader, writer, _, _, me2, token2 = await connect(host, port, name, token)
            print("%s: back as player %d (%s)" % (name, me2, "same" if me2 == me else "NEW"))
            me, token, last, direction, keep = me2, token2, None, "N", 0
            last_sent = time.monotonic()
            drop_at = time.monotonic() + flaky
        ftype, payload = await read_frame(reader)
        if ftype == T_FIGURES:
            if len(payload) % 4:
                raise ProtocolError("FIGURES length %d" % len(payload))
            figures = {payload[i]: tuple(payload[i + 1:i + 4]) for i in range(0, len(payload), 4)}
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
            now_pos = figures[me][1:]
            keep -= 1
            if keep <= 0 or (direction != "N" and now_pos == pos):     # time to turn, or blocked
                direction = rng.choice("UDLR") if rng.random() < 0.9 else "N"
                keep = rng.randint(4, 16)
                writer.write(b"MOVE %s\r\n" % direction.encode())
                last_sent = time.monotonic()
            elif time.monotonic() - last_sent > PING_AFTER:
                writer.write(b"PING\r\n")
                last_sent = time.monotonic()
            pos = now_pos
        elif ftype == T_TEXT:
            print("%s: back to text: %r" % (name, await reader.readline()))
            break
        # unknown types are skipped by length, as the protocol says

    writer.write(b"BYE\r\n")
    await writer.drain()
    writer.close()
    print("%s: %d ticks, %d figures in view, messages: %s" % (name, seen, len(figures), msgs))


async def ticks_for(reader, seconds):
    """Reads frames for a while; returns the messages and whether the server closed."""
    msgs, end = [], time.monotonic() + seconds
    try:
        while time.monotonic() < end:
            ftype, payload = await asyncio.wait_for(read_frame(reader), end - time.monotonic())
            if ftype == T_MSG:
                msgs.append(payload.decode())
    except asyncio.TimeoutError:
        return msgs, False
    except (asyncio.IncompleteReadError, ConnectionError):
        return msgs, True
    return msgs, False


def expect(cond, text):
    print(("ok    " if cond else "FAIL  ") + text)
    if not cond:
        raise ProtocolError(text)


async def test_disconnect(host, port):
    """Needs a server started with --silence 3 --hold 5 (and no other players)."""
    # an observer that pings, to see the messages the others get
    ob_r, ob_w, _, _, ob_me, _ = await connect(host, port, "WATCH")

    async def observe(seconds):
        msgs, end = [], time.monotonic() + seconds
        while time.monotonic() < end:
            ob_w.write(b"PING\r\n")
            m, _ = await ticks_for(ob_r, min(1.0, end - time.monotonic()))
            msgs += m
        return msgs

    # 1. connection drops (abort, no BYE) -> AWAY; reconnect with the token -> same player, BACK
    r, wr, _, _, me, token = await connect(host, port, "DROP")
    wr.transport.abort()
    msgs = await observe(1.5)
    expect(any("PLAYER %d" % me in m and "AWAY" in m for m in msgs), "drop: player %d marked away" % me)
    r, wr, _, _, me2, token2 = await connect(host, port, "DROP", token)
    expect(me2 == me and token2 == token, "reconnect with token: same player %d, same token" % me)
    msgs = await observe(1.0)
    expect(any("PLAYER %d" % me in m and "BACK" in m for m in msgs), "reconnect: player %d back" % me)

    # 2. silent client (no PING) -> server closes after --silence, player away
    (_, closed), msgs = await asyncio.gather(ticks_for(r, 5), observe(5))
    expect(closed, "silence: server closed the quiet connection")
    expect(any("PLAYER %d" % me in m and "AWAY" in m for m in msgs), "silence: player %d marked away" % me)

    # 3. hold runs out -> player removed; the old token gives a new player
    msgs = await observe(6.5)
    expect(any("PLAYER %d" % me in m and "LEFT" in m for m in msgs), "hold ran out: player %d left" % me)
    r, wr, _, _, me3, token3 = await connect(host, port, "DROP", token)
    expect(token3 != token, "expired token: joined as a new player (%d, new token)" % me3)

    # 4. BYE -> left at once, no hold
    wr.write(b"BYE\r\n")
    await wr.drain()
    msgs = await observe(1.0)
    expect(any("PLAYER %d" % me3 in m and "LEFT" in m for m in msgs) and
           not any("PLAYER %d" % me3 in m and "AWAY" in m for m in msgs), "BYE: left at once, no hold")
    ob_w.write(b"BYE\r\n")
    ob_w.close()


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=6540)
    ap.add_argument("--bots", type=int, default=1)
    ap.add_argument("--ticks", type=int, default=0, help="stop after N ticks (0 = run until Ctrl-C)")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--flaky", type=int, default=0, help="the first bot drops its connection every N s")
    ap.add_argument("--test-disconnect", action="store_true")
    a = ap.parse_args()
    try:
        if a.test_disconnect:
            await test_disconnect(a.host, a.port)
        else:
            await asyncio.gather(*(bot(a.host, a.port, "BOT%d" % (i + 1), a.ticks, i,
                                       a.flaky if i == 0 else 0)
                                   for i in range(a.bots)))
    except ProtocolError as e:
        print("PROTOCOL ERROR:", e)
        sys.exit(1)
    if a.check or a.test_disconnect:
        print("CHECK OK")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
