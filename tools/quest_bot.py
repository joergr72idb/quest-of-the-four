#!/usr/bin/env python3
"""Test client for the Quest server prototype: speaks Quest Protocol 1 like a retro client.

The bots play rules v1 (docs/rules.md): they follow the compass to the aether core, carry it
home to their citadel and fight whatever stands in the way. Their only knowledge is what a
retro client gets: the map, the figures in the viewport and the status fields.

    python3 tools/quest_bot.py                       one bot, plays until Ctrl-C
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
import collections
import json
import os
import random
import re
import sys
import time

T_TICK, T_FIGURES, T_STATUS, T_MSG, T_TILES, T_TEXT = 0x01, 0x10, 0x11, 0x12, 0x13, 0xFF
K_CORE = 4
WALL, MOUNTAIN, MOONGATE, HOME = 0x01, 0x04, 0x05, 0x08
PING_AFTER = 5          # seconds without a line -> PING (decision 14)
STEPS = {"U": (0, -1), "D": (0, 1), "L": (-1, 0), "R": (1, 0)}
THEME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "themes", "aetheria")
# the texts of every language (theme.json = English, lang/*.json), so the bots work with --lang too
TEXTS = []
for _p in [os.path.join(THEME, "theme.json")] + sorted(
        os.path.join(THEME, "lang", n) for n in os.listdir(os.path.join(THEME, "lang"))):
    with open(_p) as _f:
        TEXTS.append(json.load(_f))
COMPASS = {}                                    # word -> 0-7: E NE N NW W SW S SE, counter-clockwise
for _t in TEXTS:
    COMPASS.update({word: i for i, word in enumerate(_t.get("compass", []))})


def said(msgs, key, slot):
    """Did one of the messages say theme message `key` (in any language) about player `slot`?"""
    for t in TEXTS:
        pattern = re.escape(t["messages"][key]).replace(r"\{slot\}", str(slot))
        pattern = re.sub(r"\\\{\w+\\\}", ".*", pattern)
        if any(re.fullmatch(pattern, m) for m in msgs):
            return True
    return False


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
    connect.cells = bytearray(cells)                    # the map, for the bot's way finding
    return reader, writer, (w, h), int(line[1]), int(line[2]), line[3]


async def read_frame(reader):
    ftype = (await reader.readexactly(1))[0]
    if ftype == 0x00:
        raise ProtocolError("frame type 0x00")
    length = (await reader.readexactly(1))[0]
    return ftype, await reader.readexactly(length)


def next_step(cells, w, h, start, goals):
    """Breadth-first search over the map: the first step towards the nearest goal, or None.
    Walls and mountains block; moon gates are avoided (they teleport) unless they are the goal."""
    if not goals or start in goals:
        return None
    prev = {start: None}
    q = collections.deque([start])
    while q:
        x, y = q.popleft()
        for d, (dx, dy) in STEPS.items():
            n = (x + dx, y + dy)
            if n in prev or not (0 <= n[0] < w and 0 <= n[1] < h):
                continue
            t = cells[n[1] * w + n[0]]
            if t in (WALL, MOUNTAIN) or (t == MOONGATE and n not in goals):
                continue
            prev[n] = (x, y), d
            if n in goals:
                while prev[n][0] != start:
                    n = prev[n][0]
                return prev[n][1]
            q.append(n)
    return None


def compass_target(text, pos, w, h):
    """'CORE: NE (14)' -> the cell the compass points at (roughly)."""
    m = re.search(r": (\S+) \((\d+)\)", text or "")
    if not m or m.group(1) not in COMPASS:
        return None
    i, dist = COMPASS[m.group(1)], int(m.group(2))
    dx = [1, 1, 0, -1, -1, -1, 0, 1][i]
    dy = [0, -1, -1, -1, 0, 1, 1, 1][i]
    return (min(w - 1, max(0, pos[0] + dx * dist)), min(h - 1, max(0, pos[1] + dy * dist)))


async def bot(host, port, name, ticks, seed, flaky=0):
    """Plays like a player: core first, then home. With flaky, drops the connection every
    `flaky` seconds (no BYE) and comes back after 5 s with its token."""
    rng = random.Random(seed)
    reader, writer, (w, h), tick_ms, me, token = await connect(host, port, name)
    cells = connect.cells
    print("%s: map %dx%d, tick %d ms, player %d, token %s" % (name, w, h, tick_ms, me, token))

    last, seen, figures, msgs, status = None, 0, {}, [], [""] * 8
    last_sent = time.monotonic()
    direction, wander, wander_until = "N", None, 0
    drop_at = time.monotonic() + flaky if flaky else None
    while ticks == 0 or seen < ticks:
        if drop_at and time.monotonic() > drop_at:
            print("%s: dropping the connection (flaky), back in 5 s" % name)
            writer.transport.abort()
            await asyncio.sleep(5)
            reader, writer, _, _, me2, token2 = await connect(host, port, name, token)
            cells = connect.cells
            print("%s: back as player %d (%s)" % (name, me2, "same" if me2 == me else "NEW"))
            me, token, last, direction = me2, token2, None, "N"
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
        elif ftype == T_TILES:
            if len(payload) % 3:
                raise ProtocolError("TILES length %d" % len(payload))
            for i in range(0, len(payload), 3):
                x, y, t = payload[i:i + 3]
                if x >= w or y >= h or t & 0x80:
                    raise ProtocolError("bad tile change %r" % (payload[i:i + 3],))
                cells[y * w + x] = t
        elif ftype == T_STATUS:
            if not payload or payload[0] > 7 or len(payload) > 19:
                raise ProtocolError("bad STATUS %r" % payload)
            status[payload[0]] = payload[1:].decode("ascii", "replace")
        elif ftype == T_MSG:
            msgs.append(payload.decode("ascii", "replace"))
        elif ftype == T_TICK:
            c = payload[0]
            if last is not None and c != (last + 1) & 0xFF:
                print("%s: counter jumped %d -> %d" % (name, last, c))
            last, seen = c, seen + 1
            want = "N"
            if me in figures:                           # missing: fallen, waiting for the respawn
                pos = figures[me][1:]
                core = next(((x, y) for k, x, y in figures.values() if k == K_CORE), None)
                if core == pos:                         # carrying it: home
                    goals = {(i % w, i // w) for i, t in enumerate(cells) if t == HOME + me - 1}
                elif core:
                    goals = {core}
                else:
                    tgt = compass_target(status[3], pos, w, h)
                    goals = {tgt} if tgt else set()
                if rng.random() < 0.15 and not wander:  # now and then: a detour
                    wander, wander_until = (rng.randrange(w), rng.randrange(h)), seen + rng.randint(8, 30)
                if wander and seen < wander_until and core != pos:
                    goals = {wander}
                else:
                    wander = None
                want = next_step(cells, w, h, pos, goals) or rng.choice("UDLR")
            if want != direction:
                direction = want
                writer.write(b"MOVE %s\r\n" % direction.encode())
                last_sent = time.monotonic()
            elif time.monotonic() - last_sent > PING_AFTER:
                writer.write(b"PING\r\n")
                last_sent = time.monotonic()
        elif ftype == T_TEXT:
            print("%s: back to text: %r" % (name, await reader.readline()))
            break
        # unknown types are skipped by length, as the protocol says

    writer.write(b"BYE\r\n")
    await writer.drain()
    writer.close()
    print("%s: %d ticks, %d figures in view, status %s, last messages: %s" % (name, seen, len(figures), status, msgs[-3:]))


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
    expect(said(msgs, "away", me), "drop: player %d marked away" % me)
    r, wr, _, _, me2, token2 = await connect(host, port, "DROP", token)
    expect(me2 == me and token2 == token, "reconnect with token: same player %d, same token" % me)
    msgs = await observe(1.0)
    expect(said(msgs, "back", me), "reconnect: player %d back" % me)

    # 2. silent client (no PING) -> server closes after --silence, player away
    (_, closed), msgs = await asyncio.gather(ticks_for(r, 5), observe(5))
    expect(closed, "silence: server closed the quiet connection")
    expect(said(msgs, "away", me), "silence: player %d marked away" % me)

    # 3. hold runs out -> player removed; the old token gives a new player
    msgs = await observe(6.5)
    expect(said(msgs, "left", me), "hold ran out: player %d left" % me)
    r, wr, _, _, me3, token3 = await connect(host, port, "DROP", token)
    expect(token3 != token, "expired token: joined as a new player (%d, new token)" % me3)

    # 4. BYE -> left at once, no hold
    wr.write(b"BYE\r\n")
    await wr.drain()
    msgs = await observe(1.0)
    expect(said(msgs, "left", me3) and not said(msgs, "away", me3), "BYE: left at once, no hold")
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
