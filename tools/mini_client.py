#!/usr/bin/env python3
"""Quest of the Four - reference client for a terminal, in plain Python (no packages needed).

Shows the whole of Quest Protocol 1 without any machine specific code, as a template for clients
on other computers. It does what the C clients' shared core (clients/common/quest_core.c) does, in the same
order and with the same names, and draws the same 40x24 screen with the ASCII substitutes from
docs/protocol.md. The step by step walk through is docs/client-guide.md.

    python3 tools/mini_client.py                          play in this terminal (server on 127.0.0.1:6540)
    python3 tools/mini_client.py --host 192.168.17.138    another server
    python3 tools/mini_client.py --dump 40 --steps DDDRR  no terminal UI: one STEP per tick from
                                                          the list, after 40 ticks print the screen

Keys: arrow keys or W A S D = one step (STEP), Q = quit (BYE). Diplomacy (docs/rules.md):
P then 1-4 offers a pact, Y / N answers, X breaks it, 1-4 alone is a radio message to the ally;
all of them go to the server as KEY <c>. The terminal needs 40x24.
"""
import argparse
import select
import socket
import sys
import time

# ---- from docs/protocol.md ---------------------------------------------------------------

VIEW_W, VIEW_H = 20, 17         # viewport in cells (decision 10)
VIEW_PX, VIEW_PY = 10, 8        # where the player stands in it (decision 12)

T_TICK, T_FIGURES, T_STATUS, T_MSG, T_TILES, T_TEXT = 0x01, 0x10, 0x11, 0x12, 0x13, 0xFF

# tile ID -> two characters (each cell is two characters wide, decision 11); the ASCII
# substitutes from the tile table, doubled
TILE_ASCII = {0x00: "..", 0x01: "##", 0x02: "~~", 0x03: "TT", 0x04: "^^", 0x05: "OO",
              0x06: "++", 0x07: "%%", 0x08: "::", 0x09: "::", 0x0A: "::", 0x0B: "::"}
TILE_HOME = 0x08                # 0x08-0x0B: home floor of house 1-4 (decision 19)

K_PLAYER, K_ORC, K_AWAY, K_CORE, K_SKELETON, K_DRAGON, K_BOUNTY, K_PHANTOM = 1, 2, 3, 4, 5, 6, 7, 8
KIND_ASCII = {K_ORC: "oo", K_SKELETON: "ss", K_DRAGON: "DD", K_CORE: "<>", K_PHANTOM: "WW"}
DIPLOMACY = "PYNX1234"          # keys the server interprets (pact, answer, break, radio)

PING_AFTER = 5                  # seconds without a line of ours (decision 14)
SILENCE_LOST = 10               # seconds without a byte from the server = connection gone
RECONNECT_TRIES, RECONNECT_EVERY = 30, 2    # about as long as the server holds us (60 s)


class Lost(Exception):
    """The connection is gone: reconnect with the token."""


class Refused(Exception):
    """The server said no (ERR FULL, ...) or ended the match: don't retry by ourselves."""


# ---- the screen: 40x24 characters, like the screen memory of an 8-bit machine -----------------

class Screen:
    def __init__(self):
        self.chars = [[" "] * 40 for _ in range(24)]
        self.inverse = [[False] * 40 for _ in range(24)]

    def put(self, row, col, text, inverse=False):
        for i, ch in enumerate(text):
            if 0 <= col + i < 40:
                self.chars[row][col + i] = ch
                self.inverse[row][col + i] = inverse

    def clear_row(self, row):
        self.put(row, 0, " " * 40)

    def text(self):
        return "\n".join("".join(r).rstrip() for r in self.chars)


# ---- the client -------------------------------------------------------------------------------

class Client:
    def __init__(self, host, port, name):
        self.host, self.port, self.name = host, port, name
        self.token = None               # from START, sent back after a lost connection
        self.screen = Screen()

    # -- receiving: bytes come in pieces of any size, so everything goes through self.buf --

    def fill(self, timeout):
        """Waits up to `timeout` seconds for bytes and appends them to self.buf."""
        r, _, _ = select.select([self.sock], [], [], timeout)
        if r:
            data = self.sock.recv(4096)
            if not data:
                raise Lost("closed by the server")
            self.buf += data
            self.last_rx = time.monotonic()
        elif time.monotonic() - self.last_rx > SILENCE_LOST:
            raise Lost("server silent for %d s" % SILENCE_LOST)

    def get_line(self):
        """One text line (handshake). Lines end with CR LF; LF alone is fine too."""
        while b"\n" not in self.buf:
            self.fill(1)
        line, _, self.buf = self.buf.partition(b"\n")
        return line.rstrip(b"\r").decode("ascii", "replace")

    def get_bytes(self, n):
        while len(self.buf) < n:
            self.fill(1)
        data, self.buf = self.buf[:n], self.buf[n:]
        return data

    def send_line(self, text):
        self.sock.sendall(text.encode("ascii") + b"\r\n")
        self.last_tx = time.monotonic()

    # -- the handshake ------------------------------------------------------------------------

    def connect(self):
        self.sock = socket.create_connection((self.host, self.port), timeout=5)
        self.buf = b""
        self.last_rx = self.last_tx = time.monotonic()
        # HELLO <PLATFORM> <NAME> <VARIANT> [<PIN>|- [<TOKEN>]]
        hello = "HELLO PYTHON %s TERMINAL" % self.name
        if self.token:
            hello += " - " + self.token         # "-": no PIN, then the token
        self.send_line(hello)

        # MAP <w> <h> <bytes>, then exactly <bytes> tile IDs, row by row from the top left
        line = self.get_line()
        parts = line.split()
        if len(parts) != 4 or parts[0] != "MAP":
            raise Refused(line)                 # e.g. ERR FULL; the server closes
        self.w, self.h, n = int(parts[1]), int(parts[2]), int(parts[3])
        if not (1 <= self.w <= 64 and 1 <= self.h <= 64) or n != self.w * self.h:
            raise Refused("bad MAP line: " + line)
        self.map = bytearray(self.get_bytes(n))  # map[y * w + x]

        # START <tick-ms> <player 1-4> <token>; from the next byte on: binary frames
        parts = self.get_line().split()
        if len(parts) != 4 or parts[0] != "START":
            raise Refused(" ".join(parts))
        self.tick_ms, self.me, self.token = int(parts[1]), int(parts[2]), parts[3]

        self.figures = []                       # (id, kind, x, y) from the last FIGURES
        self.px = self.py = 0
        self.last_tick = None
        for r in range(24):
            self.screen.clear_row(r)
        self.screen.put(21, 0, "-" * 40)        # the divider

    # -- frames -------------------------------------------------------------------------------

    def frames(self):
        """Yields every complete frame [type][len][payload] in the buffer and keeps the rest.
        (The C clients take one byte at a time with a small state machine instead; both
        work. What matters: never assume a recv() holds exactly one frame.)"""
        while len(self.buf) >= 2:
            ftype, flen = self.buf[0], self.buf[1]
            if ftype == 0x00:                   # never sent: we are out of step
                raise Lost("out of step (type 0)")
            if len(self.buf) < 2 + flen:
                return                          # the rest of this frame is still on its way
            payload, self.buf = self.buf[2:2 + flen], self.buf[2 + flen:]
            yield ftype, payload

    def handle(self, ftype, payload):
        """One frame. Returns True for TICK: the picture of a tick is complete, redraw now."""
        if ftype == T_FIGURES:                  # the complete list every tick (decision 13)
            self.figures = [tuple(payload[i:i + 4]) for i in range(0, len(payload) - 3, 4)]
        elif ftype == T_STATUS:                 # [field 0-7][text], only on change
            field, text = payload[0], payload[1:19].decode("ascii", "replace")
            if field < 8:
                row, col = 17 + field // 2, (field % 2) * 20
                self.screen.put(row, col, text.ljust(20)[:20])
        elif ftype == T_TILES:                  # [x][y][tile] x n: moon gates move
            for i in range(0, len(payload) - 2, 3):
                x, y, tile = payload[i:i + 3]
                if x < self.w and y < self.h:
                    self.map[y * self.w + x] = tile
        elif ftype == T_MSG:                    # the last two messages, scrolling up
            self.screen.put(22, 0, "".join(self.screen.chars[23]))
            self.screen.clear_row(23)
            self.screen.put(23, 0, payload[:40].decode("ascii", "replace"))
        elif ftype == T_TICK:
            # the counter goes up by 1 per tick (wraps at 255); a jump = we fell behind
            if self.last_tick is not None and payload[0] != (self.last_tick + 1) & 0xFF:
                pass                            # the Atari shows "BEHIND n"; just go on
            self.last_tick = payload[0]
            self.draw()
            return True
        elif ftype == T_TEXT:
            raise Refused("the server ended the match")
        # unknown types: already skipped by their length
        return False

    # -- drawing: map + figures into rows 0-16 ------------------------------------------------

    def draw(self):
        core = None
        for fid, kind, x, y in self.figures:
            if fid == self.me:                  # missing while fallen: keep the old position
                self.px, self.py = x, y
            if kind == K_CORE:
                core = (x, y)
        # the viewport origin, clamped at the map edges (decision 12; the server uses the same)
        ox = 0 if self.w <= VIEW_W else min(max(self.px - VIEW_PX, 0), self.w - VIEW_W)
        oy = 0 if self.h <= VIEW_H else min(max(self.py - VIEW_PY, 0), self.h - VIEW_H)

        for vy in range(VIEW_H):
            self.screen.clear_row(vy)
            y = oy + vy
            if y >= self.h:
                continue
            for vx in range(min(VIEW_W, self.w - ox)):
                tile = self.map[y * self.w + ox + vx]
                own_home = tile == TILE_HOME + self.me - 1
                self.screen.put(vy, vx * 2, TILE_ASCII.get(tile, "??"), inverse=own_home)
        # figures over the map, the core first so a carrier stands on top of it
        for fid, kind, x, y in sorted(self.figures, key=lambda f: f[1] != K_CORE):
            if not (ox <= x < ox + VIEW_W and oy <= y < oy + VIEW_H):
                continue
            col, row = (x - ox) * 2, y - oy
            if kind in (K_PLAYER, K_BOUNTY):
                hero = "*" if core == (x, y) else "@"   # * = carries the core
                mark = "!" if kind == K_BOUNTY else str(fid)   # ! = a bounty on their head
                self.screen.put(row, col, hero + mark, inverse=fid == self.me)
            elif kind == K_AWAY:
                self.screen.put(row, col, str(fid) + "z")
            else:
                self.screen.put(row, col, KIND_ASCII.get(kind, "??"))

    # -- the game loop ------------------------------------------------------------------------

    def play(self, ui):
        while True:
            key = ui.key()
            if key == "Q":
                self.send_line("BYE")
                return
            if key in ("U", "D", "L", "R"):
                self.send_line("STEP " + key)   # a key press: exactly one step
            elif key and key in DIPLOMACY:
                self.send_line("KEY " + key)    # the server knows what it means
            elif time.monotonic() - self.last_tx > PING_AFTER:
                self.send_line("PING")          # still here (decision 14)

            self.fill(0.05)
            for ftype, payload in self.frames():
                if self.handle(ftype, payload):
                    if ui.tick(self.screen) is False:
                        return


# ---- user interfaces --------------------------------------------------------------------------

class CursesUI:
    def __init__(self, stdscr):
        import curses
        self.curses, self.win = curses, stdscr
        curses.curs_set(0)
        stdscr.nodelay(True)
        self.keys = {curses.KEY_UP: "U", curses.KEY_DOWN: "D", curses.KEY_LEFT: "L",
                     curses.KEY_RIGHT: "R", ord("w"): "U", ord("s"): "D", ord("a"): "L",
                     ord("d"): "R", ord("q"): "Q", ord("Q"): "Q"}
        self.keys.update({ord(c): c.upper() for c in DIPLOMACY.lower() + DIPLOMACY})

    def key(self):
        return self.keys.get(self.win.getch())

    def tick(self, screen):
        for r in range(24):
            for c in range(40):
                attr = self.curses.A_REVERSE if screen.inverse[r][c] else 0
                try:
                    self.win.addstr(r, c, screen.chars[r][c], attr)
                except self.curses.error:      # the bottom right corner, or a small terminal
                    pass
        self.win.refresh()

    def note(self, text):
        self.win.addstr(23, 0, text[:39].ljust(39))
        self.win.refresh()


class DumpUI:
    """For tests and for reading along: one STEP per tick from --steps, then print the screen."""

    def __init__(self, ticks, steps):
        self.ticks, self.steps, self.pending = ticks, list(steps.upper()), True

    def key(self):
        if self.pending and self.steps:
            self.pending = False
            return self.steps.pop(0)
        return None

    def tick(self, screen):
        self.pending = True
        self.ticks -= 1
        if self.ticks <= 0:
            print(screen.text())
            return False

    def note(self, text):
        print(text, file=sys.stderr)


def run(client, ui):
    """Connects, plays, and after a lost connection reconnects with the token (decision 16)."""
    tries = 0
    while True:
        try:
            client.connect()
            tries = 0
            client.play(ui)
            return
        except (Lost, OSError) as e:
            tries += 1
            if tries > RECONNECT_TRIES:
                ui.note("GIVING UP: %s" % e)
                return
            ui.note("LOST (%s), RECONNECTING %d/%d" % (e, tries, RECONNECT_TRIES))
            time.sleep(RECONNECT_EVERY)
        except Refused as e:
            ui.note(str(e))
            return
        finally:
            try:
                client.sock.close()
            except Exception:
                pass


def main():
    ap = argparse.ArgumentParser(description="Quest of the Four - reference terminal client")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=6540)
    ap.add_argument("--name", default="PYTHON")
    ap.add_argument("--dump", type=int, metavar="TICKS", help="no terminal UI: print the screen after TICKS ticks")
    ap.add_argument("--steps", default="", help="with --dump: one step per tick, e.g. DDDRR")
    a = ap.parse_args()
    client = Client(a.host, a.port, a.name.upper())
    if a.dump:
        run(client, DumpUI(a.dump, a.steps))
    else:
        import curses
        curses.wrapper(lambda stdscr: run(client, CursesUI(stdscr)))


if __name__ == "__main__":
    main()
