"""Quest of the Four - game state and rules v1 (docs/rules.md).

Everything the server decides lives here; quest_server.py only does the network, the terminal
overview and the web pages. Numbers are in RULES and GUARDIANS, texts in the theme
(themes/<id>/theme.json), so a theme pack never touches this file.

Rules v1, from the concept paper (Fassung 4, section 3): melee by bumping, HP, respawn,
guardians with runes, the aether core (pick up, burden, drop, deliver), shrines, moon gates and
the two moons. Not yet: pacts, radio messages, bounty, phantoms.
"""
import json
import math
import os
import random
import secrets
import time

# ---- protocol constants (docs/protocol.md) ----------------------------------------------

T_TICK = 0x01           # [counter]
T_FIGURES = 0x10        # n x [id][kind][x][y]
T_STATUS = 0x11         # [field 0-7][ASCII text, at most 18 bytes]
T_MSG = 0x12            # ASCII text, at most 40 bytes
T_TILES = 0x13          # n x [x][y][tile]
T_TEXT = 0xFF           # back to text lines

KIND_PLAYER = 1
KIND_ORC = 2
KIND_AWAY = 3           # a player whose connection is gone, held for HOLD seconds (decision 15)
KIND_CORE = 4           # the aether core (decision 18)
KIND_SKELETON = 5
KIND_DRAGON = 6

# tiles (decision 17)
GRASS, WALL, SWAMP, FOREST, MOUNTAIN, MOONGATE, SHRINE = range(7)
HOME = 0x08                                     # 0x08-0x0B: home floor of house 1-4 (decision 19)
BLOCKING = {WALL, MOUNTAIN}
SLOW = {SWAMP: 2}                               # ticks per cell

MAX_PLAYERS = 4
VIEW_W, VIEW_H = 20, 17                         # decision 10
VIEW_PX, VIEW_PY = 10, 8                        # decision 12
DIRS = {"U": (0, -1), "D": (0, 1), "L": (-1, 0), "R": (1, 0), "N": (0, 0)}

# ---- the numbers of rules v1 (docs/rules.md); durations in ticks --------------------------

RULES = {
    "hp": 20,               # hit points of a hero
    "damage": 3,            # a hero's blow
    "respawn": 5,           # ticks until a fallen hero is back in the citadel
    "rune": 20,             # ticks a rune lasts
    "burden": 4,            # the carrier of the core skips every 4th tick
    "moon_phase": 25,       # ticks per moon phase
    "full_moon_portal": 15, # ticks the third moon gate stays open
    "shrine_hp": 7,         # a shrine heals a hero with at most this many HP (a third)
    "shield": 10,           # ticks of SCHILD after a shrine
    "eclipse_view": (6, 5), # double new moon: figures only this far away (cells, x and y)
    "forest_view": 1,       # a hero in the forest is seen only from this close
    "guardian_respawn": 60, # ticks until a slain guardian comes back
    "chase": 5,             # guardians go for a hero this close
    "dragon_leash": 8,      # the dragon stays this close to the middle
    "round_pause": 40,      # ticks between a victory and the next round
}

# kind: (name in the theme, count on a 64x64 map, HP, damage, rune for the victor)
GUARDIANS = {
    KIND_ORC: ("orc", 5, 6, 2, "SPD"),
    KIND_SKELETON: ("skeleton", 3, 8, 3, "DEF"),
    KIND_DRAGON: ("dragon", 1, 16, 5, "BOTH"),
}

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def frame(ftype, payload=b""):
    assert len(payload) <= 255
    return bytes([ftype, len(payload)]) + payload


def load_theme(theme_id, lang=None):
    """themes/<id>/theme.json (English), with themes/<id>/lang/<lang>.json laid over it: a
    language file holds only the texts, each section replacing the same section of theme.json."""
    folder = os.path.join(ROOT, "themes", theme_id)
    with open(os.path.join(folder, "theme.json"), encoding="ascii") as f:
        theme = json.load(f)
    if lang and lang != "en":
        with open(os.path.join(folder, "lang", lang + ".json"), encoding="ascii") as f:
            for key, value in json.load(f).items():
                if isinstance(value, dict) and isinstance(theme.get(key), dict):
                    theme[key] = {**theme[key], **value}
                else:
                    theme[key] = value
    return theme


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
    spawns = []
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
        spawns.append((gx + sx, gy + sy))                # the spawn: just inside the gate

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
    return m, spawns


# ---- figures ------------------------------------------------------------------------------

class Figure:
    def __init__(self, fid, kind, x, y, hp=0):
        self.id, self.kind, self.x, self.y = fid, kind, x, y
        self.hp = self.hpmax = hp


class Guardian:
    def __init__(self, fid, kind, x, y):
        self.name, _, hp, self.damage, self.rune = GUARDIANS[kind]
        self.fig = Figure(fid, kind, x, y, hp)
        self.dead_until = 0


class Player:
    def __init__(self, slot, name, platform, writer, fig):
        self.slot, self.name, self.platform = slot, name, platform
        self.writer, self.fig = writer, fig
        self.token = secrets.token_hex(4).upper()      # for the reconnect (decision 16)
        self.away_since = None
        self.dir = "N"                                  # MOVE: held direction, N = stand
        self.step = None                                # STEP: one step at the next tick (a key press)
        self.msgs = []
        self.lines_this_tick = 0
        self.waited = 0                                 # ticks spent on a slow cell (swamp)
        self.dead_until = 0                             # tick of the respawn, 0 = alive
        self.rune, self.rune_until = None, 0
        self.sent = [None] * 8                          # status fields the client already has


# ---- the game -----------------------------------------------------------------------------

class Game:
    def __init__(self, w, h, tick_ms, seed, theme="aetheria", data_dir=None, lang=None):
        self.rng = random.Random(seed)
        self.w, self.h, self.tick_ms = w, h, tick_ms
        self.theme = load_theme(theme, lang)
        self.map, self.spawns = make_map(w, h, self.rng)
        self.players = {}                               # slot -> Player
        self.ticks = 0                                  # since the start; counter = ticks & 0xFF
        self.counter = 0
        self.log = []
        self.echo = False                               # print log lines (no overview)
        self.events, self.event_id = [], 0             # for /chronicle
        self.changes = []                               # tile changes of this tick
        self.round_end = None                           # tick of the next round after a victory
        self.round = 1
        self.tiles = {}                                 # tiles.txt of the theme, for the web pages
        self.eclipse = False
        self.solis = self.lunaris = 0

        self.data_file = os.path.join(data_dir, "barometer.json") if data_dir else None
        self.scores = {"wins": [0] * MAX_PLAYERS, "duels": [0] * MAX_PLAYERS}
        if self.data_file and os.path.exists(self.data_file):
            try:
                with open(self.data_file) as f:
                    self.scores.update(json.load(f))
            except (OSError, ValueError):
                pass

        self.gates = [(x, y) for y in range(h) for x in range(w) if self.map[y][x] == MOONGATE]
        self.under = {g: GRASS for g in self.gates}     # what lies under a moon gate
        self.third = None                               # (x, y, closes at tick) during full moon

        fid = MAX_PLAYERS + 1
        self.guardians = []
        for kind, (_, count, _, _, _) in GUARDIANS.items():
            for _ in range(max(1, round(count * w * h / 4096))):
                x, y = self.guardian_cell(kind)
                self.guardians.append(Guardian(fid, kind, x, y))
                fid += 1
        self.core = Figure(fid, KIND_CORE, w // 2, h // 2)
        self.carrier = None

    # ---- helpers ----

    def t(self, key, **kw):
        return self.theme["messages"][key].format(**kw)

    def house(self, slot):
        return self.theme["houses"][slot - 1]

    def note(self, text):
        line = time.strftime("%H:%M:%S ") + text
        self.log.append(line)
        del self.log[:-6]
        if self.echo:
            print(line, flush=True)

    def event(self, etype, text, slot=None, other=None):
        """For /chronicle. slot = the house it is about, other = the second party (a house
        number or a guardian name)."""
        self.event_id += 1
        self.events.append({"id": self.event_id, "type": etype, "text": text, "house": slot,
                            "other": other, "time": time.strftime("%H:%M:%S")})
        del self.events[:-100]

    def broadcast(self, text):
        for p in self.players.values():
            p.msgs.append(text)

    @property
    def map_bytes(self):
        return bytes(c for row in self.map for c in row)

    def set_tile(self, x, y, tile):
        self.map[y][x] = tile
        self.changes.append((x, y, tile))

    def walkable(self, x, y):
        return 0 <= x < self.w and 0 <= y < self.h and self.map[y][x] not in BLOCKING

    def alive_players(self):
        return [p for p in self.players.values() if not p.dead_until]

    def figure_at(self, x, y):
        """The player or guardian standing on (x, y), or None. The core does not block."""
        for p in self.alive_players():
            if p.fig.x == x and p.fig.y == y:
                return p
        for g in self.guardians:
            if not g.dead_until and g.fig.x == x and g.fig.y == y:
                return g
        return None

    def free_near(self, x, y, avoid_gates=True):
        for r in range(0, 12):
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    nx, ny = x + dx, y + dy
                    if self.walkable(nx, ny) and not self.figure_at(nx, ny) and \
                            not (avoid_gates and self.map[ny][nx] == MOONGATE):
                        return nx, ny
        return x, y

    def random_free(self, tiles=(GRASS, FOREST)):
        while True:
            x, y = self.rng.randint(1, self.w - 2), self.rng.randint(1, self.h - 2)
            if self.map[y][x] in tiles and not self.figure_at(x, y):
                return x, y

    def guardian_cell(self, kind):
        if kind == KIND_DRAGON:                         # the dragon guards the swamp
            cx, cy = self.w // 2, self.h // 2
            for _ in range(200):
                x, y = cx + self.rng.randint(-4, 4), cy + self.rng.randint(-4, 4)
                if self.walkable(x, y) and (x, y) != (cx, cy) and not self.figure_at(x, y):
                    return x, y
        return self.random_free()

    def core_pos(self):
        return (self.carrier.fig.x, self.carrier.fig.y) if self.carrier else (self.core.x, self.core.y)

    # ---- players come and go ----

    def join(self, name, platform, writer):
        free = [s for s in range(1, MAX_PLAYERS + 1) if s not in self.players]
        if not free:
            return None
        slot = free[0]
        x, y = self.free_near(*self.spawns[slot - 1])
        p = Player(slot, name, platform, writer, Figure(slot, KIND_PLAYER, x, y, RULES["hp"]))
        self.players[slot] = p
        self.broadcast(self.t("joined", name=name, slot=slot, house=self.house(slot)))
        self.event("PLAYER_JOINED", self.t("joined", name=name, slot=slot, house=self.house(slot)), slot)
        self.note("join  P%d %s %s" % (slot, platform, name))
        return p

    def resume(self, token, writer):
        """A returning client: the player with this token gets the new connection."""
        for p in self.players.values():
            if p.token == token:
                was_away = p.away_since is not None
                if p.writer is not None:                # the old connection is still open
                    p.writer.close()
                p.writer, p.away_since, p.dir, p.step = writer, None, "N", None
                p.fig.kind = KIND_PLAYER
                p.sent = [None] * 8                     # the new connection gets the whole status
                if was_away:
                    self.broadcast(self.t("back", name=p.name, slot=p.slot))
                self.note("back  P%d %s" % (p.slot, p.name))
                return p
        return None

    def away(self, p):
        p.writer, p.away_since, p.dir, p.step = None, time.monotonic(), "N", None
        p.fig.kind = KIND_AWAY
        self.broadcast(self.t("away", name=p.name, slot=p.slot))
        self.note("away  P%d %s" % (p.slot, p.name))

    def expire(self, hold):
        for p in list(self.players.values()):
            if p.away_since is not None and time.monotonic() - p.away_since > hold:
                self.leave(p)

    def leave(self, p):
        if self.players.get(p.slot) is p:
            if self.carrier is p:                       # the core stays where he stood
                self.drop_core(p)
            del self.players[p.slot]
            self.broadcast(self.t("left", name=p.name, slot=p.slot))
            self.note("leave P%d %s" % (p.slot, p.name))

    # ---- one tick ----

    def step(self):
        self.ticks += 1
        self.counter = self.ticks & 0xFF
        self.changes = []
        for p in self.players.values():
            p.lines_this_tick = 0
        if self.round_end is not None:                  # pause after a victory
            if self.ticks >= self.round_end:
                self.new_round()
            return
        self.moons()
        self.respawns()
        order = sorted(self.players.values(), key=lambda p: (p.slot - self.ticks) % MAX_PLAYERS)
        for p in order:                                 # a different player goes first each tick
            self.move_player(p)
        if self.ticks % 2 == 0:                         # guardians: half speed
            for g in self.guardians:
                self.move_guardian(g)
        for p in self.players.values():
            if p.rune and self.ticks >= p.rune_until:
                p.rune = None

    def move_player(self, p):
        # STEP (a key press) wins over MOVE (a held joystick) and is used up by one step
        d = p.step or p.dir
        if p.dead_until or p.away_since is not None or d == "N" or self.round_end:
            p.waited, p.step = 0, None
            return
        if self.carrier is p and self.ticks % RULES["burden"] == 0:
            return                                      # the burden of the core (a STEP waits)
        if p.step:
            self.try_step(p, d)
            if not p.waited:                            # done, unless half way into the swamp
                p.step = None
            return
        for _ in range(2 if p.rune in ("SPD", "BOTH") else 1):
            if not self.try_step(p, d) or self.round_end:
                break

    def try_step(self, p, d):
        dx, dy = DIRS[d]
        nx, ny = p.fig.x + dx, p.fig.y + dy
        if not self.walkable(nx, ny):
            p.waited = 0
            return False
        other = self.figure_at(nx, ny)
        if other is not None:                           # bumping into someone is an attack
            self.attack(p, other)
            p.waited = 0
            return False
        p.waited += 1
        if p.waited < SLOW.get(self.map[ny][nx], 1):    # swamp: 2 ticks per cell
            return False
        p.waited = 0
        p.fig.x, p.fig.y = nx, ny
        self.arrive(p)
        return True

    def arrive(self, p):
        x, y = p.fig.x, p.fig.y
        tile = self.map[y][x]
        if self.carrier is None and (x, y) == (self.core.x, self.core.y):
            self.carrier = p
            self.broadcast(self.t("core_taken", name=p.name))
            p.msgs.append(self.t("burden"))
            self.event("CORE_TAKEN", self.t("core_taken", name=p.name), p.slot)
        if self.carrier is p and tile == HOME + p.slot - 1:
            self.victory(p)
            return
        if tile == MOONGATE:
            self.warp(p)
        elif tile == SHRINE and p.fig.hp <= RULES["shrine_hp"]:
            p.fig.hp = p.fig.hpmax
            if p.rune not in ("DEF", "BOTH"):
                p.rune, p.rune_until = "DEF", self.ticks + RULES["shield"]
            p.msgs.append(self.t("shrine"))
            self.event("SHRINE", self.t("shrine_event", name=p.name), p.slot)

    def warp(self, p):
        gates = self.gates + ([self.third[:2]] if self.third else [])
        here = (p.fig.x, p.fig.y)
        if here not in gates or len(gates) < 2:
            return
        tx, ty = gates[(gates.index(here) + 1) % len(gates)]
        p.fig.x, p.fig.y = self.free_near(tx, ty)
        self.broadcast(self.t("warp", name=p.name))
        self.event("PORTAL_WARP", self.t("warp", name=p.name), p.slot)

    def attack(self, attacker, target):
        if isinstance(target, Player) and target.away_since is not None:
            return                                      # a hero who is away is protected
        dmg = RULES["damage"] if isinstance(attacker, Player) else attacker.damage
        rune = target.rune if isinstance(target, Player) else None
        if rune in ("DEF", "BOTH"):
            dmg = max(1, dmg // 2)
        target.fig.hp -= dmg
        if target.fig.hp <= 0:
            self.fall(target, attacker)

    def fall(self, target, by):
        if isinstance(target, Guardian):
            target.dead_until = self.ticks + RULES["guardian_respawn"]
            gname = self.theme["guardians"][target.name]
            if isinstance(by, Player):
                rune = target.rune
                if by.rune and by.rune != rune and by.rune != "BOTH":
                    rune = "BOTH"
                by.rune, by.rune_until = rune, self.ticks + RULES["rune"]
                by.msgs.append(self.t("rune", guardian=gname, rune=self.theme["runes"][target.rune]))
                self.event("GUARDIAN_SLAIN", self.t("slain", guardian=gname, name=by.name), by.slot, target.name)
            return
        # a hero falls
        if self.carrier is target:
            self.drop_core(target)
        target.dead_until = self.ticks + RULES["respawn"]
        target.dir, target.step, target.rune = "N", None, None
        target.msgs.append(self.t("fallen", n=RULES["respawn"]))
        if isinstance(by, Player):
            self.scores["duels"][by.slot - 1] += 1
            self.save_scores()
            self.broadcast(self.t("duel", winner=by.name, loser=target.name))
            self.event("PVP_DUEL", self.t("duel", winner=by.name, loser=target.name), by.slot, target.slot)
        else:
            gname = self.theme["guardians"][by.name]
            self.broadcast(self.t("killed", guardian=gname, name=target.name))
            self.event("HERO_FALLEN", self.t("killed", guardian=gname, name=target.name), target.slot, by.name)

    def drop_core(self, p):
        self.core.x, self.core.y = p.fig.x, p.fig.y
        self.carrier = None
        self.broadcast(self.t("core_dropped"))
        self.event("CORE_DROPPED", self.t("core_dropped"), p.slot)

    def victory(self, p):
        self.scores["wins"][p.slot - 1] += 1
        self.save_scores()
        text = self.t("victory", house=self.house(p.slot), name=p.name)
        self.broadcast(text)
        self.event("VICTORY", text, p.slot)
        self.note("win   P%d %s" % (p.slot, p.name))
        self.round_end = self.ticks + RULES["round_pause"]

    def new_round(self):
        self.round_end = None
        self.round += 1
        self.carrier = None
        self.core.x, self.core.y = self.w // 2, self.h // 2
        for p in self.players.values():
            p.dead_until, p.rune, p.waited, p.dir, p.step = 0, None, 0, "N", None
            p.fig.hp = p.fig.hpmax
            p.fig.x, p.fig.y = -1, -1                   # off the map while the others are placed
        for p in self.players.values():
            p.fig.x, p.fig.y = self.free_near(*self.spawns[p.slot - 1])
        for g in self.guardians:
            g.dead_until = 0
            g.fig.hp = g.fig.hpmax
            g.fig.x, g.fig.y = -1, -1
        for g in self.guardians:
            g.fig.x, g.fig.y = self.guardian_cell(g.fig.kind)
        self.broadcast(self.t("new_round"))
        self.event("ROUND_START", self.t("new_round"))

    def respawns(self):
        for p in self.players.values():
            if p.dead_until and self.ticks >= p.dead_until:
                p.dead_until = 0
                p.fig.hp = p.fig.hpmax
                p.fig.x, p.fig.y = -1, -1
                p.fig.x, p.fig.y = self.free_near(*self.spawns[p.slot - 1])
                p.msgs.append(self.t("back_home"))
        for g in self.guardians:
            if g.dead_until and self.ticks >= g.dead_until:
                g.dead_until = 0
                g.fig.hp = g.fig.hpmax
                g.fig.x, g.fig.y = self.guardian_cell(g.fig.kind)

    def move_guardian(self, g):
        if g.dead_until:
            return
        cx, cy = self.w // 2, self.h // 2
        leash = RULES["dragon_leash"] if g.fig.kind == KIND_DRAGON else None
        target, best = None, RULES["chase"] + 1
        for p in self.alive_players():
            if p.away_since is not None or self.map[p.fig.y][p.fig.x] >= HOME:
                continue                                # away, or safe in a citadel
            d = max(abs(p.fig.x - g.fig.x), abs(p.fig.y - g.fig.y))
            if leash and max(abs(p.fig.x - cx), abs(p.fig.y - cy)) > leash:
                continue
            if d < best:
                target, best = p, d
        if target and abs(target.fig.x - g.fig.x) + abs(target.fig.y - g.fig.y) == 1:
            self.attack(g, target)
            return
        moves = list(DIRS.values())
        self.rng.shuffle(moves)
        if target:                                      # towards the hero first
            moves.sort(key=lambda d: abs(target.fig.x - g.fig.x - d[0]) + abs(target.fig.y - g.fig.y - d[1]))
        for dx, dy in moves:
            nx, ny = g.fig.x + dx, g.fig.y + dy
            if not (dx or dy):
                if target:
                    continue
                return                                  # wandering: standing still is fine
            if (self.walkable(nx, ny) and self.map[ny][nx] < HOME and self.map[ny][nx] != MOONGATE
                    and not self.figure_at(nx, ny) and (nx, ny) != (self.core.x, self.core.y)
                    and not (leash and max(abs(nx - cx), abs(ny - cy)) > leash)):
                g.fig.x, g.fig.y = nx, ny
                return

    # ---- the two moons ----

    def moons(self):
        phase_ticks = RULES["moon_phase"]
        if self.third and self.ticks >= self.third[2]:  # the third gate closes
            x, y, _ = self.third
            self.set_tile(x, y, self.under.pop((x, y), SWAMP))
            self.third = None
        if self.ticks % phase_ticks:
            return
        step = self.ticks // phase_ticks
        self.solis = (0, 1, 2, 1)[step % 4]             # NEU, HALB, VOLL, HALB
        self.lunaris = step % 3                         # NEU, HALB, VOLL
        # the two moon gates move to new places
        new = []
        for x, y in self.gates:
            self.set_tile(x, y, self.under.pop((x, y), GRASS))
        for _ in self.gates:
            while True:
                x, y = self.random_free()
                if (x, y) not in new and abs(x - self.w // 2) + abs(y - self.h // 2) > 4:
                    break
            self.under[(x, y)] = self.map[y][x]
            self.set_tile(x, y, MOONGATE)
            new.append((x, y))
        self.gates = new
        self.eclipse = self.solis == 0 and self.lunaris == 0
        if self.solis == 2 and self.lunaris == 2 and not self.third:
            x, y = self.free_near(self.w // 2 + 2, self.h // 2)
            self.under[(x, y)] = self.map[y][x]
            self.set_tile(x, y, MOONGATE)
            self.third = (x, y, self.ticks + RULES["full_moon_portal"])
            self.broadcast(self.t("full_moon"))
            self.event("FULL_MOON", self.t("full_moon"))
        elif self.eclipse:
            self.broadcast(self.t("eclipse"))
            self.event("ECLIPSE", self.t("eclipse"))
        else:
            self.broadcast(self.t("gates_move"))

    # ---- what a client gets ----

    def viewport(self, p):
        """The player's 20x17 viewport, same rules as the clients (decisions 10 and 12):
        player in cell 10, row 8, the viewport stops at the map edge."""
        ox = min(max(p.fig.x - VIEW_PX, 0), max(self.w - VIEW_W, 0))
        oy = min(max(p.fig.y - VIEW_PY, 0), max(self.h - VIEW_H, 0))
        return ox, oy

    def visible(self, p, f):
        """Decision 13 plus the rules: forest hides heroes, the eclipse shrinks the view."""
        if f is p.fig:
            return True
        dx, dy = abs(f.x - p.fig.x), abs(f.y - p.fig.y)
        if self.eclipse and (dx > RULES["eclipse_view"][0] or dy > RULES["eclipse_view"][1]):
            return False
        if f.kind in (KIND_PLAYER, KIND_AWAY) and self.map[f.y][f.x] == FOREST \
                and max(dx, dy) > RULES["forest_view"]:
            return False
        return True

    def figures(self):
        figs = [self.core]
        if self.carrier:
            self.core.x, self.core.y = self.carrier.fig.x, self.carrier.fig.y
        figs += [p.fig for p in self.alive_players()]
        figs += [g.fig for g in self.guardians if not g.dead_until]
        return figs

    def status(self, p):
        s, th = self.theme["status"], self.theme
        f = p.fig
        if p.dead_until:
            hp = "%s: %d" % (s["dead"], p.dead_until - self.ticks)
        else:
            hp = "%s: %d/%d" % (s["hp"], f.hp, f.hpmax)
        if p.rune:
            rune = "%s: %s %d" % (s["rune"], th["runes"][p.rune], p.rune_until - self.ticks)
        else:
            rune = "%s: -" % s["rune"]
        if self.carrier is p:
            core = "%s: %s" % (s["core"], s["you"])
        else:
            cx, cy = self.core_pos()
            dx, dy = cx - f.x, cy - f.y
            if dx == 0 and dy == 0:
                core = "%s: %s" % (s["core"], s["here"])
            else:
                i = int(round(math.atan2(-dy, dx) / (math.pi / 4))) % 8
                core = "%s: %s (%d)" % (s["core"], th["compass"][i], max(abs(dx), abs(dy)))
        phases = th["phases"]
        last = s["round_end"] if self.round_end else "X %d Y %d" % (f.x, f.y)
        if self.eclipse and not self.round_end:
            last = s["eclipse"]
        fields = ["%s: %s" % (s["hero"], self.house(p.slot)), hp, rune, core,
                  "%s: %s" % (s["solis"], phases[self.solis]),
                  "%s: %s" % (s["lunaris"], phases[self.lunaris]),
                  "%s: %d" % (s["wins"], self.scores["wins"][p.slot - 1]), last]
        return [x[:18] for x in fields]

    def tick_bytes(self, p):
        out = b""
        for i in range(0, len(self.changes), 85):       # 85 x 3 bytes fit in one frame
            out += frame(T_TILES, b"".join(bytes(c) for c in self.changes[i:i + 85]))
        # only the figures in this player's viewport (decision 13): no radar for modified clients
        ox, oy = self.viewport(p)
        figs = [f for f in self.figures()
                if ox <= f.x < ox + VIEW_W and oy <= f.y < oy + VIEW_H and self.visible(p, f)]
        out += frame(T_FIGURES, b"".join(bytes([f.id, f.kind, f.x, f.y]) for f in figs))
        for i, text in enumerate(self.status(p)):
            if p.sent[i] != text:
                out += frame(T_STATUS, bytes([i]) + text.encode("ascii", "replace"))
                p.sent[i] = text
        for m in p.msgs:
            out += frame(T_MSG, m.encode("ascii", "replace")[:40])
        p.msgs.clear()
        return out + frame(T_TICK, bytes([self.counter]))

    def save_scores(self):
        if not self.data_file:
            return
        try:
            os.makedirs(os.path.dirname(self.data_file), exist_ok=True)
            with open(self.data_file + ".tmp", "w") as f:
                json.dump(self.scores, f)
            os.replace(self.data_file + ".tmp", self.data_file)
        except OSError:
            pass

    # ---- for the web pages ----

    def web_state(self, port):
        now = time.monotonic()
        cx, cy = self.core_pos()
        return {
            "port": port, "tick": self.tick_ms, "counter": self.counter, "round": self.round,
            "round_end": self.round_end is not None, "eclipse": self.eclipse,
            "solis": self.theme["phases"][self.solis], "lunaris": self.theme["phases"][self.lunaris],
            "houses": self.theme["houses"], "scores": self.scores,
            "core": {"x": cx, "y": cy, "carrier": self.carrier.slot if self.carrier else None},
            "guardians": [{"x": g.fig.x, "y": g.fig.y, "kind": g.name, "hp": g.fig.hp, "hpmax": g.fig.hpmax}
                          for g in self.guardians if not g.dead_until],
            "players": [{"slot": p.slot, "name": p.name, "platform": p.platform, "house": self.house(p.slot),
                         "x": p.fig.x, "y": p.fig.y, "hp": p.fig.hp, "hpmax": p.fig.hpmax,
                         "dir": p.dir, "view": list(self.viewport(p)), "dead": bool(p.dead_until),
                         "rune": self.theme["runes"][p.rune] if p.rune else None,
                         "away": None if p.away_since is None else int(now - p.away_since)}
                        for p in sorted(self.players.values(), key=lambda p: p.slot)],
            "log": self.log[-8:],
            "last_event": self.event_id,
        }
