#!/usr/bin/env python3
"""Quest of the Four - server prototype (Quest Protocol 1, see docs/protocol.md).

Prototype only: one map with the four citadels (decisions 17-19), up to 4 players who can join
and leave any time (player n = house n, starts in its citadel), a few wandering guardians and the
aether core lying in the middle. No rules yet (no combat, HP, runes, pacts, portals). It is there
to try out the protocol and the clients.

    python3 server/quest_server.py                 TCP 6540, overview map in this terminal
    python3 server/quest_server.py --no-view       without the overview (log lines instead)
    python3 server/quest_server.py --port 6541 --tick 250 --seed 7

Standard library only. The WebSocket port 8540 is not in the prototype yet.
"""
import argparse
import asyncio
import json
import random
import secrets
import shutil
import sys
import time

# ---- protocol constants (docs/protocol.md) ----------------------------------------------

T_TICK = 0x01           # [counter]
T_FIGURES = 0x10        # prototype: n x [id][kind][x][y]
T_MSG = 0x12            # prototype: ASCII text, at most 38 bytes
T_TEXT = 0xFF           # back to text lines

KIND_PLAYER = 1
KIND_GUARDIAN = 2
KIND_AWAY = 3           # a player whose connection is gone, held for HOLD seconds (decision 15)
KIND_CORE = 4           # the aether core (decision 18)

SILENCE = 15            # seconds without a line from the client = gone (decision 14)
HOLD = 60               # seconds a gone player's figure is held for a reconnect (decision 15)

# tiles (decision 17)
GRASS, WALL, SWAMP, FOREST, MOUNTAIN, MOONGATE, SHRINE = range(7)
HOME = 0x08                                     # 0x08-0x0B: home floor of house 1-4 (decision 19)
BLOCKING = {WALL, MOUNTAIN}
SLOW = {SWAMP: 2}                               # ticks per cell

MAX_PLAYERS = 4
GUARDIANS = 8
VIEW_W, VIEW_H = 20, 17                 # decision 10
VIEW_PX, VIEW_PY = 10, 8                # decision 12
DIRS = {"U": (0, -1), "D": (0, 1), "L": (-1, 0), "R": (1, 0), "N": (0, 0)}


def frame(ftype, payload=b""):
    assert len(payload) <= 255
    return bytes([ftype, len(payload)]) + payload


# ---- the map ------------------------------------------------------------------------------

def make_map(w, h, rng):
    """Grass with forests and mountain ridges, a swamp in the middle, the four citadels in the
    north, south, west and east (house 1-4, gate facing the middle), two moon gates, shrines.
    Returns the map and the spawn of each house (just inside its gate)."""
    m = [[GRASS] * w for _ in range(h)]
    cx, cy = w // 2, h // 2

    def blob(tile, x0, y0, rx, ry):
        for y in range(max(1, y0 - ry - 1), min(h - 1, y0 + ry + 2)):
            for x in range(max(1, x0 - rx - 1), min(w - 1, x0 + rx + 2)):
                if ((x - x0) / max(rx, 0.5)) ** 2 + ((y - y0) / max(ry, 0.5)) ** 2 < 1.0 + rng.random() * 0.3:
                    m[y][x] = tile

    for _ in range(max(2, w * h // 300)):               # forests
        blob(FOREST, rng.randint(2, w - 3), rng.randint(2, h - 3), rng.randint(1, 4), rng.randint(1, 3))
    for _ in range(max(2, w * h // 250)):               # mountain ridges: short random walks
        x, y = rng.randint(2, w - 3), rng.randint(2, h - 3)
        dx, dy = rng.choice(((1, 0), (0, 1), (1, 1), (1, -1)))
        for _ in range(rng.randint(3, max(4, w // 4))):
            if 0 < x < w - 1 and 0 < y < h - 1:
                m[y][x] = MOUNTAIN
            x, y = x + dx + rng.randint(-1, 1) * (dy != 0), y + dy + rng.randint(-1, 1) * (dx != 0)
    blob(SWAMP, cx, cy, max(2, w // 9), max(2, h // 9))  # the swamp around the core
    for x in range(w):                                   # border: mountains
        m[0][x] = m[h - 1][x] = MOUNTAIN
    for y in range(h):
        m[y][0] = m[y][w - 1] = MOUNTAIN

    # citadels: house 1 north, 2 south, 3 west, 4 east; outer size cw x ch, gate towards the middle
    cw, ch = max(5, min(9, w // 6)), max(5, min(7, h // 8))
    cw += cw % 2 == 0
    spots = [(cx - cw // 2, 2), (cx - cw // 2, h - 2 - ch), (2, cy - ch // 2), (w - 2 - cw, cy - ch // 2)]
    gates = []
    for house, (x0, y0) in enumerate(spots, 1):
        for y in range(y0 - 1, y0 + ch + 1):             # clear a ring of grass around it
            for x in range(x0 - 1, x0 + cw + 1):
                if 0 < x < w - 1 and 0 < y < h - 1:
                    m[y][x] = GRASS
        for y in range(y0, y0 + ch):
            for x in range(x0, x0 + cw):
                edge = x in (x0, x0 + cw - 1) or y in (y0, y0 + ch - 1)
                m[y][x] = WALL if edge else HOME + house - 1
        gx, gy = {1: (x0 + cw // 2, y0 + ch - 1), 2: (x0 + cw // 2, y0),
                  3: (x0 + cw - 1, y0 + ch // 2), 4: (x0, y0 + ch // 2)}[house]
        m[gy][gx] = GRASS                                # the gate: a gap in the wall
        sx, sy = {1: (0, -1), 2: (0, 1), 3: (-1, 0), 4: (1, 0)}[house]
        gates.append((gx + sx, gy + sy))                 # the spawn: just inside the gate

        # a path from the gate to the middle, so no mountain cuts a house off
        x, y = gx, gy
        while (x, y) != (cx, cy):
            if m[y][x] in BLOCKING and not (x0 <= x < x0 + cw and y0 <= y < y0 + ch):
                m[y][x] = GRASS
            if abs(cx - x) > abs(cy - y):
                x += 1 if cx > x else -1
            else:
                y += 1 if cy > y else -1

    def free_cell():
        while True:
            x, y = rng.randint(2, w - 3), rng.randint(2, h - 3)
            if m[y][x] in (GRASS, FOREST) and abs(x - cx) + abs(y - cy) > 4:
                return x, y

    for tile, n in ((MOONGATE, 2), (SHRINE, max(2, w * h // 1000))):
        for _ in range(n):
            x, y = free_cell()
            m[y][x] = tile
    m[cy][cx] = SWAMP
    return m, gates


# ---- game state ---------------------------------------------------------------------------

class Figure:
    def __init__(self, fid, kind, x, y):
        self.id, self.kind, self.x, self.y = fid, kind, x, y


class Player:
    def __init__(self, slot, name, platform, writer, fig):
        self.slot, self.name, self.platform = slot, name, platform
        self.writer, self.fig = writer, fig
        self.token = secrets.token_hex(4).upper()      # for the reconnect (decision 16)
        self.away_since = None
        self.dir = "N"
        self.waited = 0                                 # ticks spent on a slow cell (swamp)
        self.msgs = []
        self.lines_this_tick = 0


class Game:
    def __init__(self, w, h, tick_ms, seed):
        self.rng = random.Random(seed)
        self.w, self.h, self.tick_ms = w, h, tick_ms
        self.map, gates = make_map(w, h, self.rng)
        self.map_bytes = bytes(c for row in self.map for c in row)
        self.players = {}                               # slot -> Player
        self.guardians = []
        self.counter = 0
        self.log = []
        self.echo = False                               # print log lines (no overview)
        self.spawns = gates                             # player n starts in the citadel of house n
        for i in range(GUARDIANS):
            x, y = self.random_free()
            self.guardians.append(Figure(MAX_PLAYERS + 1 + i, KIND_GUARDIAN, x, y))
        self.core = Figure(MAX_PLAYERS + GUARDIANS + 1, KIND_CORE, w // 2, h // 2)

    def note(self, text):
        line = time.strftime("%H:%M:%S ") + text
        self.log.append(line)
        del self.log[:-6]
        if self.echo:
            print(line, flush=True)

    def walkable(self, x, y):
        return 0 <= x < self.w and 0 <= y < self.h and self.map[y][x] not in BLOCKING

    def occupied(self, x, y):
        figs = [p.fig for p in self.players.values()] + self.guardians
        return any(f.x == x and f.y == y for f in figs)

    def free_near(self, x, y):
        for r in range(0, 10):
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if self.walkable(x + dx, y + dy):
                        return x + dx, y + dy
        raise RuntimeError("no free cell")

    def random_free(self):
        while True:
            x, y = self.rng.randint(1, self.w - 2), self.rng.randint(1, self.h - 2)
            if self.walkable(x, y) and not self.occupied(x, y) and self.map[y][x] < HOME:
                return x, y

    def join(self, name, platform, writer):
        free = [s for s in range(1, MAX_PLAYERS + 1) if s not in self.players]
        if not free:
            return None
        slot = free[0]
        x, y = self.spawns[slot - 1]
        if self.occupied(x, y):
            x, y = self.random_free()
        p = Player(slot, name, platform, writer, Figure(slot, KIND_PLAYER, x, y))
        self.players[slot] = p
        self.broadcast("%s (%s) IS PLAYER %d" % (name, platform, slot))
        self.note("join  P%d %s %s" % (slot, platform, name))
        return p

    def resume(self, token, writer):
        """A returning client: the player with this token gets the new connection."""
        for p in self.players.values():
            if p.token == token:
                was_away = p.away_since is not None
                if p.writer is not None:                # the old connection is still open
                    p.writer.close()
                p.writer, p.away_since, p.dir = writer, None, "N"
                p.fig.kind = KIND_PLAYER
                if was_away:
                    self.broadcast("PLAYER %d (%s) IS BACK" % (p.slot, p.name))
                self.note("back  P%d %s" % (p.slot, p.name))
                return p
        return None

    def away(self, p):
        p.writer, p.away_since, p.dir = None, time.monotonic(), "N"
        p.fig.kind = KIND_AWAY
        self.broadcast("PLAYER %d (%s) AWAY" % (p.slot, p.name))
        self.note("away  P%d %s" % (p.slot, p.name))

    def expire(self, hold):
        for p in list(self.players.values()):
            if p.away_since is not None and time.monotonic() - p.away_since > hold:
                self.leave(p)

    def leave(self, p):
        if self.players.get(p.slot) is p:
            del self.players[p.slot]
            self.broadcast("PLAYER %d (%s) LEFT" % (p.slot, p.name))
            self.note("leave P%d %s" % (p.slot, p.name))

    def broadcast(self, text):
        for p in self.players.values():
            p.msgs.append(text)

    def step(self):
        for p in self.players.values():
            dx, dy = DIRS[p.dir]
            nx, ny = p.fig.x + dx, p.fig.y + dy
            if (dx or dy) and self.walkable(nx, ny) and not self.occupied(nx, ny):
                p.waited += 1
                if p.waited >= SLOW.get(self.map[ny][nx], 1):    # swamp: 2 ticks per cell
                    p.fig.x, p.fig.y, p.waited = nx, ny, 0
            else:
                p.waited = 0
            p.lines_this_tick = 0
        if self.counter % 2 == 0:                       # guardians: half speed, random walk
            for g in self.guardians:
                dx, dy = self.rng.choice(list(DIRS.values()))
                nx, ny = g.x + dx, g.y + dy
                if self.walkable(nx, ny) and not self.occupied(nx, ny):
                    g.x, g.y = nx, ny
        self.counter = (self.counter + 1) & 0xFF

    def viewport(self, p):
        """The player's 20x17 viewport, same rules as the clients (decisions 10 and 12):
        player in cell 10, row 8, the viewport stops at the map edge."""
        ox = min(max(p.fig.x - VIEW_PX, 0), max(self.w - VIEW_W, 0))
        oy = min(max(p.fig.y - VIEW_PY, 0), max(self.h - VIEW_H, 0))
        return ox, oy

    def tick_bytes(self, p):
        # only the figures in this player's viewport (decision 13): no radar for modified clients
        ox, oy = self.viewport(p)
        figs = [f for f in [q.fig for q in self.players.values()] + self.guardians + [self.core]
                if ox <= f.x < ox + VIEW_W and oy <= f.y < oy + VIEW_H]
        out = frame(T_FIGURES, b"".join(bytes([f.id, f.kind, f.x, f.y]) for f in figs))
        for m in p.msgs:
            out += frame(T_MSG, m.encode("ascii", "replace")[:38])
        p.msgs.clear()
        return out + frame(T_TICK, bytes([self.counter]))


# ---- the overview in the terminal ---------------------------------------------------------

# house colours from the concept paper: Atari red, C64 blue, Apple green, CPC/QL yellow
PLAYER_RGB = {1: (230, 60, 60), 2: (70, 120, 240), 3: (60, 200, 60), 4: (240, 210, 40)}
TILE_RGB = {GRASS: (34, 52, 30), WALL: (170, 170, 170), SWAMP: (40, 80, 90), FOREST: (20, 100, 30),
            MOUNTAIN: (120, 95, 70), MOONGATE: (200, 200, 255), SHRINE: (255, 255, 255)}
TILE_RGB.update({HOME + i: tuple(v // 3 for v in PLAYER_RGB[i + 1]) for i in range(4)})
CORE_RGB = (255, 140, 0)
GUARD_RGB = (200, 60, 200)


def render(game, port):
    """Two map rows per terminal row (upper half block, fg = upper cell, bg = lower cell)."""
    colour = {}
    for y in range(game.h):
        for x in range(game.w):
            colour[x, y] = TILE_RGB.get(game.map[y][x], (255, 0, 0))
    for g in game.guardians:
        colour[g.x, g.y] = GUARD_RGB
    colour[game.core.x, game.core.y] = CORE_RGB
    for p in game.players.values():
        c = PLAYER_RGB[p.slot]
        colour[p.fig.x, p.fig.y] = c if p.away_since is None else tuple(v // 3 for v in c)

    out = ["\x1b[H\x1b[0mQUEST OF THE FOUR - server prototype   TCP %d   tick %d ms   counter %3d\x1b[K\n"
           % (port, game.tick_ms, game.counter)]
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
        r, g, b = PLAYER_RGB[slot]
        if p and p.away_since is not None:
            line = "P%d %-8s %-7s x %2d y %2d  AWAY %2d s" % (slot, p.name, p.platform, p.fig.x, p.fig.y,
                                                         time.monotonic() - p.away_since)
        elif p:
            line = "P%d %-8s %-7s x %2d y %2d  dir %s" % (slot, p.name, p.platform, p.fig.x, p.fig.y, p.dir)
        else:
            line = "P%d -" % slot
        out.append("\x1b[38;2;%d;%d;%dm█\x1b[0m %s\x1b[K\n" % (r, g, b, line))
    out.append("\x1b[K\n")
    for line in game.log[-6:]:
        out.append(line + "\x1b[K\n")
    out.append("\x1b[J")
    sys.stdout.write("".join(out))
    sys.stdout.flush()


# ---- the spectator page in the browser ----------------------------------------------------

WEB_PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Quest of the Four</title>
<style>
  :root { --bg:#111318; --panel:#1b1e25; --text:#d8dbe2; --dim:#8a8f9c; }
  body { margin:0; background:var(--bg); color:var(--text); font:14px/1.4 ui-monospace, Menlo, Consolas, monospace; }
  main { display:flex; flex-wrap:wrap; gap:16px; padding:16px; }
  canvas { background:#000; image-rendering:pixelated; max-width:100%; height:auto; border:1px solid #333; }
  aside { background:var(--panel); padding:12px 16px; min-width:300px; flex:1; border-radius:6px; }
  h1 { font-size:16px; margin:0 0 8px; } h2 { font-size:13px; color:var(--dim); margin:14px 0 6px; font-weight:normal; }
  .p { display:flex; gap:8px; align-items:center; } .sw { width:12px; height:12px; display:inline-block; }
  .away { color:var(--dim); } #log div { white-space:pre; color:var(--dim); } #status { color:var(--dim); }
</style></head><body><main>
<canvas id="c" width="640" height="640"></canvas>
<aside><h1>Quest of the Four</h1><div id="status">connecting...</div>
<h2>Players (frame = what the client sees: 20&times;17)</h2><div id="players"></div>
<h2>Log</h2><div id="log"></div></aside></main>
<script>
const PL = {1:"#e63c3c", 2:"#4678f0", 3:"#3cc83c", 4:"#f0d228"};   // house colours
const TILE = ["#22341e", "#aaaaaa", "#28505a", "#14641e", "#785f46", "#c8c8ff", "#ffffff", null,
              "#4d1414", "#182850", "#144314", "#504610"];
const c = document.getElementById("c"), g = c.getContext("2d");
let map = null, W = 0, H = 0, S = 10;
async function loadMap() {
  const m = await (await fetch("map")).json();
  W = m.w; H = m.h; map = m.cells; S = Math.floor(640 / Math.max(W, H));
  c.width = W * S; c.height = H * S;
}
function draw(st) {
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    g.fillStyle = TILE[map.charCodeAt(y * W + x) - 48] || "#f00"; g.fillRect(x * S, y * S, S, S);
  }
  const k = st.core;
  g.fillStyle = "#ff8c00"; g.beginPath();
  g.moveTo(k.x * S + S / 2, k.y * S); g.lineTo(k.x * S + S, k.y * S + S / 2);
  g.lineTo(k.x * S + S / 2, k.y * S + S); g.lineTo(k.x * S, k.y * S + S / 2); g.fill();
  for (const f of st.guardians) {
    g.fillStyle = "#c83cc8"; g.beginPath(); g.arc(f.x * S + S / 2, f.y * S + S / 2, S / 2 - 1, 0, 7); g.fill();
  }
  for (const p of st.players) {
    g.globalAlpha = p.away === null ? 1 : 0.35;
    g.strokeStyle = PL[p.slot]; g.lineWidth = 2;
    g.strokeRect(p.view[0] * S + 1, p.view[1] * S + 1, 20 * S - 2, 17 * S - 2);
    g.fillStyle = PL[p.slot]; g.fillRect(p.x * S, p.y * S, S, S);
    g.fillStyle = "#000"; g.font = "bold " + (S - 1) + "px monospace"; g.fillText(p.slot, p.x * S + S / 4, p.y * S + S - 2);
    g.globalAlpha = 1;
  }
  document.getElementById("status").textContent =
    "TCP " + st.port + " · tick " + st.tick + " ms · counter " + st.counter + " · map " + W + "\u00d7" + H;
  let h = "";
  for (let s = 1; s <= 4; s++) {
    const p = st.players.find(q => q.slot === s);
    const t = p ? (p.name + " (" + p.platform + ") x " + p.x + " y " + p.y +
                   (p.away === null ? " dir " + p.dir : " AWAY " + p.away + " s")) : "-";
    h += '<div class="p' + (p && p.away !== null ? " away" : "") + '"><span class="sw" style="background:' + PL[s] +
         '"></span>P' + s + " " + t.replace(/</g, "&lt;") + "</div>";
  }
  document.getElementById("players").innerHTML = h;
  document.getElementById("log").innerHTML = st.log.map(l => "<div>" + l.replace(/</g, "&lt;") + "</div>").join("");
}
async function loop() {
  try { if (!map) await loadMap(); draw(await (await fetch("state")).json()); }
  catch (e) { document.getElementById("status").textContent = "server not reachable"; map = null; }
  setTimeout(loop, 250);
}
loop();
</script></body></html>
"""


def web_state(game, port):
    now = time.monotonic()
    return {
        "port": port, "tick": game.tick_ms, "counter": game.counter,
        "guardians": [{"x": f.x, "y": f.y} for f in game.guardians],
        "core": {"x": game.core.x, "y": game.core.y},
        "players": [{"slot": p.slot, "name": p.name, "platform": p.platform, "x": p.fig.x, "y": p.fig.y,
                     "dir": p.dir, "view": list(game.viewport(p)),
                     "away": None if p.away_since is None else int(now - p.away_since)}
                    for p in sorted(game.players.values(), key=lambda p: p.slot)],
        "log": game.log[-8:],
    }


async def web_handle(game, port, reader, writer):
    """A tiny read-only HTTP server: / (the page), /map, /state. Spectators only."""
    try:
        request = (await asyncio.wait_for(reader.readline(), 5)).decode("latin-1").split()
        while (await asyncio.wait_for(reader.readline(), 5)) not in (b"\r\n", b"\n", b""):
            pass
        path = request[1] if len(request) > 1 else "/"
        if path == "/":
            body, ctype = WEB_PAGE.encode(), "text/html; charset=utf-8"
        elif path == "/map":
            body = json.dumps({"w": game.w, "h": game.h,
                               "cells": "".join(chr(48 + c) for c in game.map_bytes)}).encode()
            ctype = "application/json"
        elif path == "/state":
            body, ctype = json.dumps(web_state(game, port)).encode(), "application/json"
        else:
            writer.write(b"HTTP/1.0 404 Not Found\r\nContent-Length: 0\r\n\r\n")
            return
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
            writer.write(b"MAP %d %d %d\r\n" % (g.w, g.h, len(g.map_bytes)) + g.map_bytes)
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
                p.lines_this_tick += 1
                if p.lines_this_tick > 20:              # plausibility: a client sends a few per tick
                    self.log("flood P%d, disconnected" % p.slot)
                    break
                if not cmd:
                    continue
                if cmd[0] == "MOVE" and len(cmd) == 2 and cmd[1] in DIRS:
                    p.dir = cmd[1]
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
    ap.add_argument("--tick", type=int, default=250, help="tick length in ms")
    ap.add_argument("--size", type=int, default=64, help="map width and height (20-64; below 20 the four citadels do not fit)")
    ap.add_argument("--seed", type=int, default=4)
    ap.add_argument("--no-view", action="store_true", help="no overview map, log lines instead")
    ap.add_argument("--silence", type=int, default=SILENCE, help="seconds without a line = gone")
    ap.add_argument("--hold", type=int, default=HOLD, help="seconds a gone player is held")
    ap.add_argument("--web", type=int, default=8541, help="spectator page in the browser (0 = off)")
    ap.add_argument("--web-host", default="127.0.0.1", help="address for the spectator page")
    a = ap.parse_args()
    size = max(20, min(64, a.size))
    view = not a.no_view and sys.stdout.isatty()
    if view:
        cols, rows = shutil.get_terminal_size()
        if cols < size or rows < size // 2 + 14:
            print("terminal too small for the overview (%dx%d, needs %dx%d) - use --no-view"
                  % (cols, rows, size, size // 2 + 14))
            return
    game = Game(size, size, a.tick, a.seed)
    game.echo = not view
    srv = Server(game, view, a.port, a.silence, a.hold)
    server = await asyncio.start_server(srv.handle, "0.0.0.0", a.port)
    if a.web:
        await asyncio.start_server(lambda r, w: web_handle(game, a.port, r, w), a.web_host, a.web)
        game.note("spectator page http://%s:%d/" % (a.web_host, a.web))
    if view:
        sys.stdout.write("\x1b[?1049h\x1b[?25l")        # alternate screen, cursor off
    else:
        print("Quest of the Four server prototype on TCP %d, tick %d ms, map %dx%d"
              % (a.port, a.tick, size, size), flush=True)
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
