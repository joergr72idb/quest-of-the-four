#!/usr/bin/env python3
"""Quest of the Four - server prototype (Quest Protocol 1, see docs/protocol.md).

One map with the four citadels, up to 4 players who can join and leave any time (player n =
house n, starts in its citadel), guardians and the aether core. The rules (rules v2, see
docs/rules.md) are in game.py, the texts in themes/<id>/theme.json.

    python3 server/quest_server.py                 TCP 6540, overview map in this terminal
    python3 server/quest_server.py --no-view       without the overview (log lines instead)
    python3 server/quest_server.py --port 6541 --tick 300 --seed 7 --size 33 --lang de

Browser screens (--web, default 8541): /map (the cloth map) and /chronicle (events with sound).
Standard library only. The WebSocket port 8540 is not in the prototype yet.
"""
import argparse
import asyncio
import json
import os
import shutil
import sys
import time
from urllib.parse import urlparse, parse_qs

from game import (Game, DIRS, MAX_PLAYERS, GRASS, WALL, SWAMP, FOREST, MOUNTAIN, MOONGATE, SHRINE,
                  ALTAR, HOME, ROOT, RULES, DIFFICULTY, set_difficulty)
import tiles as tilesfile

SILENCE = 30            # seconds without a line from the client = gone (decision 14, was 15 until 2026-11-28)
HOLD = 60               # seconds a gone player's figure is held for a reconnect (decision 15)
WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")


# ---- the overview in the terminal ---------------------------------------------------------

def hex_rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def render(game, port):
    """Two map rows per terminal row (upper half block, fg = upper cell, bg = lower cell)."""
    houses = [hex_rgb(c) for c in game.theme["house_colours"]]
    tile_rgb = {GRASS: (34, 52, 30), WALL: (170, 170, 170), SWAMP: (40, 80, 90), FOREST: (20, 100, 30),
                MOUNTAIN: (120, 95, 70), MOONGATE: (200, 200, 255), SHRINE: (255, 255, 255),
                ALTAR: (150, 140, 190)}
    tile_rgb.update({HOME + i: tuple(v // 3 for v in houses[i]) for i in range(4)})
    guard_rgb = {"orc": (120, 190, 60), "skeleton": (230, 230, 220), "dragon": (200, 50, 30)}
    colour = {}
    for y in range(game.h):
        for x in range(game.w):
            colour[x, y] = tile_rgb.get(game.map[y][x], (255, 0, 0))
    colour[game.core_pos()] = (255, 140, 0)
    for g in game.guardians:
        if not g.dead_until:
            colour[g.fig.x, g.fig.y] = guard_rgb[g.name]
    for ph in game.phantoms:
        colour[ph.fig.x, ph.fig.y] = (180, 200, 240)
    for p in game.alive_players():
        c = houses[p.slot - 1]
        colour[p.fig.x, p.fig.y] = c if p.away_since is None else tuple(v // 3 for v in c)

    out = ["\x1b[H\x1b[0mQUEST OF THE FOUR   TCP %d   tick %d ms   round %d   counter %3d\x1b[K\n"
           % (port, game.tick_ms, game.round, game.counter)]
    for y in range(0, game.h, 2):
        row = []
        for x in range(game.w):
            u = colour[x, y]
            d = colour.get((x, y + 1), (0, 0, 0))
            row.append("\x1b[38;2;%d;%d;%dm\x1b[48;2;%d;%d;%dm▀" % (u + d))
        out.append("".join(row) + "\x1b[0m\x1b[K\n")
    out.append("\x1b[K\n")
    for slot in range(1, MAX_PLAYERS + 1):
        p = game.players.get(slot)
        r, g, b = houses[slot - 1]
        if p and p.away_since is not None:
            line = "P%d %-8s %-7s AWAY %2d s" % (slot, p.name, p.platform, time.monotonic() - p.away_since)
        elif p:
            line = "P%d %-8s %-7s x %2d y %2d  HP %2d%s%s" % (
                slot, p.name, p.platform, p.fig.x, p.fig.y, p.fig.hp,
                "  FALLEN" if p.dead_until else "", "  CORE" if game.carrier is p else "")
            line += "  sigils %d" % len(p.sigils) + ("  ally P%d" % p.ally if p.ally else "") + \
                ("  BOUNTY" if p.bounty_until > game.ticks else "")
        else:
            line = "P%d -" % slot
        out.append("\x1b[38;2;%d;%d;%dm█\x1b[0m %s   wins %d\x1b[K\n" % (r, g, b, line, game.scores["wins"][slot - 1]))
    out.append("\x1b[K\n")
    for line in game.log[-6:]:
        out.append(line + "\x1b[K\n")
    out.append("\x1b[J")
    sys.stdout.write("".join(out))
    sys.stdout.flush()


# ---- the browser screens ------------------------------------------------------------------

STATIC = {"/": "map.html", "/map": "map.html", "/chronicle": "chronicle.html", "/common.js": "common.js"}
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8"}


async def web_handle(game, port, reader, writer):
    """A tiny read-only HTTP server: the pages and their JSON. Spectators only."""
    try:
        request = (await asyncio.wait_for(reader.readline(), 5)).decode("latin-1").split()
        while (await asyncio.wait_for(reader.readline(), 5)) not in (b"\r\n", b"\n", b""):
            pass
        url = urlparse(request[1] if len(request) > 1 else "/")
        path, body, ctype = url.path, None, "application/json"
        if path in STATIC:
            name = STATIC[path]
            with open(os.path.join(WEB_DIR, name), "rb") as f:
                body = f.read()
            ctype = TYPES[os.path.splitext(name)[1]]
        elif path == "/api/map":
            body = {"w": game.w, "h": game.h, "cells": list(game.map_bytes)}
        elif path == "/api/state":
            body = game.web_state(port)
        elif path == "/api/theme":
            body = game.theme
        elif path == "/api/tiles":
            body = game.tiles
        elif path == "/api/events":
            since = int(parse_qs(url.query).get("since", ["0"])[0] or 0)
            body = [e for e in game.events if e["id"] > since]
        if body is None:
            writer.write(b"HTTP/1.0 404 Not Found\r\nContent-Length: 0\r\n\r\n")
            return
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        writer.write(b"HTTP/1.0 200 OK\r\nContent-Type: %s\r\nContent-Length: %d\r\n"
                     b"Cache-Control: no-store\r\n\r\n" % (ctype.encode(), len(body)) + body)
        await writer.drain()
    except Exception:
        pass
    finally:
        writer.close()


# ---- network ------------------------------------------------------------------------------

class Server:
    def __init__(self, game, view, port, silence=SILENCE, hold=HOLD):
        self.game, self.view, self.port = game, view, port
        self.silence, self.hold = silence, hold
        self.log_input = False

    def log(self, text):
        self.game.note(text)

    async def handle(self, reader, writer):
        peer = writer.get_extra_info("peername")
        p, bye = None, False
        try:
            line = await asyncio.wait_for(reader.readline(), 30)
            # HELLO <PLATFORM> <NAME> <VARIANT> [PIN|-] [TOKEN]
            parts = line.decode("ascii", "replace").strip().split()
            if len(parts) < 3 or parts[0] != "HELLO":
                writer.write(b"ERR EXPECTED HELLO\r\n")
                return
            platform, name = parts[1][:8], parts[2][:8]
            if len(parts) >= 6:
                p = self.game.resume(parts[5].upper(), writer)
            if p is None:                               # new, or the token has run out
                p = self.game.join(name, platform, writer)
            if p is None:
                writer.write(b"ERR FULL\r\n")
                self.log("full  %s %s from %s" % (platform, name, peer))
                return
            g = self.game
            mb = g.map_bytes
            writer.write(b"MAP %d %d %d\r\n" % (g.w, g.h, len(mb)) + mb)
            writer.write(b"START %d %d %s\r\n" % (g.tick_ms, p.slot, p.token.encode()))
            await writer.drain()
            while True:
                try:
                    line = await asyncio.wait_for(reader.readline(), self.silence)
                except asyncio.TimeoutError:            # no line, not even PING (decision 14)
                    self.log("quiet P%d for %d s" % (p.slot, self.silence))
                    break
                if not line or p.writer is not writer:  # closed, or taken over by a reconnect
                    break
                cmd = line.decode("ascii", "replace").strip().upper().split()
                if self.log_input:                      # for testing a client: what it sends
                    self.log("P%d> %s" % (p.slot, " ".join(cmd)))
                p.lines_this_tick += 1
                if p.lines_this_tick > 20:              # plausibility: a client sends a few per tick
                    self.log("flood P%d, disconnected" % p.slot)
                    break
                if not cmd:
                    continue
                if cmd[0] == "MOVE" and len(cmd) == 2 and cmd[1] in DIRS:
                    p.dir = cmd[1]
                    if cmd[1] != "N":                   # a tap shorter than a tick (MOVE U, then
                        p.step = cmd[1]                 # MOVE N before the tick) still makes one step
                elif cmd[0] == "STEP" and len(cmd) == 2 and cmd[1] in DIRS and cmd[1] != "N":
                    p.step = cmd[1]                     # one step at the next tick (keyboards)
                elif cmd[0] in ("KEY", "FIRE") and len(cmd) <= 2:
                    self.game.command(p, cmd[0], cmd[1] if len(cmd) == 2 else "")   # pacts, radio
                elif cmd[0] == "BYE":
                    bye = True
                    break
                # PING and anything else: only shows that the client is there
        except (asyncio.TimeoutError, ConnectionError, OSError):
            pass
        finally:
            if p and p.writer is writer:                # not if a reconnect has taken over
                if bye:
                    self.game.leave(p)                  # left on purpose: no hold
                else:
                    self.game.away(p)
            try:
                writer.close()
            except Exception:
                pass

    async def ticker(self):
        g = self.game
        nxt = time.monotonic()
        while True:
            nxt += g.tick_ms / 1000.0
            await asyncio.sleep(max(0.0, nxt - time.monotonic()))
            g.step()
            g.expire(self.hold)
            for p in list(g.players.values()):
                if p.writer is None:                    # away
                    continue
                try:
                    if p.writer.transport.get_write_buffer_size() > 4096:
                        continue                        # a slow client skips ticks (counter jumps)
                    p.writer.write(g.tick_bytes(p))
                except Exception:
                    pass
            if self.view:
                render(g, self.port)


async def main():
    ap = argparse.ArgumentParser(description="Quest of the Four - server prototype")
    ap.add_argument("--port", type=int, default=6540)
    ap.add_argument("--tick", type=int, default=RULES["tick_ms"], help="tick length in ms")
    ap.add_argument("--size", type=int, default=64, help="map width and height (20-64; below 20 the four citadels do not fit)")
    ap.add_argument("--seed", type=int, default=4)
    ap.add_argument("--theme", default="aetheria", help="theme pack in themes/")
    ap.add_argument("--difficulty", default="normal", choices=sorted(DIFFICULTY),
                    help="easy: two sigils, weaker guardians, kinder healing (docs/rules.md)")
    ap.add_argument("--lang", default="en", help="language of the game texts: en, or a file in themes/<theme>/lang/ (de)")
    ap.add_argument("--data", default=os.path.join(ROOT, "server", "data"),
                    help="folder for the war barometer (wins per house)")
    ap.add_argument("--no-view", action="store_true", help="no overview map, log lines instead")
    ap.add_argument("--silence", type=int, default=SILENCE, help="seconds without a line = gone")
    ap.add_argument("--hold", type=int, default=HOLD, help="seconds a gone player is held")
    ap.add_argument("--web", type=int, default=8541, help="browser screens /map and /chronicle (0 = off)")
    ap.add_argument("--web-host", default="127.0.0.1", help="address for the browser screens")
    ap.add_argument("--log-input", action="store_true", help="log every line the clients send (to test a client)")
    a = ap.parse_args()
    size = max(20, min(64, a.size))
    view = not a.no_view and sys.stdout.isatty()
    if view:
        cols, rows = shutil.get_terminal_size()
        if cols < size or rows < size // 2 + 14:
            print("terminal too small for the overview (%dx%d, needs %dx%d) - use --no-view"
                  % (cols, rows, size, size // 2 + 14))
            return
    set_difficulty(a.difficulty)
    game = Game(size, size, a.tick, a.seed, a.theme, a.data, a.lang)
    game.tiles = tilesfile.parse(os.path.join(ROOT, "themes", a.theme, "tiles.txt"))
    game.echo = not view
    srv = Server(game, view, a.port, a.silence, a.hold)
    srv.log_input = a.log_input
    server = await asyncio.start_server(srv.handle, "0.0.0.0", a.port)
    if a.web:
        await asyncio.start_server(lambda r, w: web_handle(game, a.port, r, w), a.web_host, a.web)
        game.note("map http://%s:%d/map  chronicle http://%s:%d/chronicle" % (a.web_host, a.web, a.web_host, a.web))
    if view:
        sys.stdout.write("\x1b[?1049h\x1b[?25l")        # alternate screen, cursor off
    else:
        print("Quest of the Four server prototype on TCP %d, tick %d ms, map %dx%d, difficulty %s"
              % (a.port, a.tick, size, size, a.difficulty), flush=True)
    try:
        async with server:
            await asyncio.gather(server.serve_forever(), srv.ticker())
    finally:
        if view:
            sys.stdout.write("\x1b[0m\x1b[?25h\x1b[?1049l")
            sys.stdout.flush()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
