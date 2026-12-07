"""Quest of the Four - game state and rules v2 (docs/rules.md).

Everything the server decides lives here; quest_server.py only does the network, the terminal
overview and the web pages. Numbers are in RULES and GUARDIANS, texts in the theme
(themes/<id>/theme.json), so a theme pack never touches this file.

Rules v1, from the concept paper (version 4, section 3): melee by bumping, HP, respawn,
guardians with runes, the aether core (pick up, burden, drop, deliver), shrines, moon gates and
the two moons.
Rules v2 (2026-11-28): a slower tick with a hit chance, the sealed core (sigils from all three
guardian kinds), the siege (hold the core at home), pacts with betrayal and bounty, radio
messages, and the aether phantoms.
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
KIND_BOUNTY = 7         # a player with a bounty on their head (broke a pact)
KIND_PHANTOM = 8        # an aether phantom

# tiles (decision 17)
GRASS, WALL, SWAMP, FOREST, MOUNTAIN, MOONGATE, SHRINE, ALTAR = range(8)
HOME = 0x08                                     # 0x08-0x0B: home floor of house 1-4 (decision 19)
BLOCKING = {WALL, MOUNTAIN}
SLOW = {SWAMP: 2}                               # ticks per cell

MAX_PLAYERS = 4
# Each machine plays for its own house (decision 21): the platform from HELLO picks the seat.
# Machines not listed here (bots, the Python client) take the first free house.
HOUSE_OF = {"ATARI": 1, "C64": 2, "C128": 2, "APPLE2": 3, "CPC": 4}
VIEW_W, VIEW_H = 20, 17                         # decision 10
VIEW_PX, VIEW_PY = 10, 8                        # decision 12
DIRS = {"U": (0, -1), "D": (0, 1), "L": (-1, 0), "R": (1, 0), "N": (0, 0)}
# fire + direction points at a house: they sit in the north, south, west and east
FIRE_HOUSE = {"U": 1, "D": 2, "L": 3, "R": 4}
# with an ally, fire + direction sends a radio message instead
FIRE_RADIO = {"U": 1, "R": 2, "D": 3, "L": 4}

# ---- the numbers (docs/rules.md); durations in ticks --------------------------------------

RULES = {
    "tick_ms": 450,         # default tick length (decision 5, revised 2026-11-28: 250 -> 600 -> 450)
    "hp": 20,               # hit points of a hero
    "damage": 3,            # a hero's blow
    "hit": 70,              # chance of a hero's blow to hit, in percent
    "guardian_hit": 70,     # the same for guardians and phantoms
    "respawn": 5,           # ticks until a fallen hero is back in the citadel
    "rune": 20,             # ticks a rune lasts
    "burden": 4,            # the carrier of the core skips every 4th tick
    "moon_phase": 25,       # ticks per moon phase
    "full_moon_portal": 15, # ticks the third moon gate stays open
    "shrine_hp": 7,         # a shrine heals a hero with at most this many HP (a third)
    "shrine_cooldown": 0,   # ticks before the same hero can be healed again
    "shield": 10,           # ticks of SHIELD after a shrine
    "eclipse_view": (6, 5), # double new moon: figures only this far away (cells, x and y)
    "forest_view": 1,       # a hero in the forest is seen only from this close
    "guardian_respawn": 60, # ticks until a slain guardian comes back
    "chase": 5,             # guardians go for a hero this close
    "dragon_leash": 8,      # the dragon stays this close to the middle
    "round_pause": 20,      # ticks between a victory and the next round
    "sigils": 3,            # different guardian kinds a hero must defeat to lift the seal
    "share_sigils": False,  # allies count their sigils together
    "hold": 25,             # ticks the carrier must hold the core on their home floor
    "pact_offer": 15,       # ticks a pact offer waits for an answer
    "pick_house": 10,       # ticks after P to type the house number
    "bounty": 30,           # ticks a traitor carries the bounty
    "radio_gap": 2,         # ticks between two radio messages of one hero
    "phantoms_after": 533,  # ticks of a round until the aether phantoms rise (4 min at 450 ms)
    "phantoms": 2,          # how many
    "phantom_damage": 4,
    "phantom_rest": 3,      # phantoms rest every 3rd tick: a bit slower than the carrier
}

# --difficulty: what each level changes in RULES (docs/rules.md, difficulty)
DIFFICULTY = {
    "normal": {},
    "easy": {
        "sigils": 2,            # any two guardian kinds: the dragon becomes optional
        "share_sigils": True,   # an ally's sigils count too
        "chase": 3,             # guardians notice you later
        "guardian_hit": 50,     # and miss more often
        "guardian_respawn": 90, # and stay away longer
        "shrine_hp": 99,        # shrines heal at any HP ...
        "shrine_cooldown": 20,  # ... once per 20 ticks per hero
        "respawn": 3,           # a fallen hero is back sooner
    },
}


def set_difficulty(name):
    """Changes RULES for the whole server (one game per server)."""
    RULES.update(DIFFICULTY[name])
    RULES["difficulty"] = name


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
    """Grass with forests and mountain ridges, a swamp in the middle with the altar of the core,
    the four citadels in the north, south, west and east (house 1-4, gate facing the middle), two
    moon gates, shrines. Returns the map and the spawn of each house (just inside its gate)."""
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
    m[cy][cx] = ALTAR                                    # the sealed core rests here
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


class Phantom:
    """An aether phantom: cannot be harmed, hunts the carrier of the core."""
    name = "phantom"

    def __init__(self, fid, x, y):
        self.fig = Figure(fid, KIND_PHANTOM, x, y)
        self.damage = RULES["phantom_damage"]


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
        self.sigils = set()                             # guardian kinds defeated this round
        self.ally = None                                # slot of the house we have a pact with
        self.pick_house_until = 0                       # after P: the next digit is a house
        self.bounty_until = 0                           # broke a pact: hunted until this tick
        self.last_radio = -99
        self.shrine_ready = 0                           # tick from which a shrine heals us again
        self.sent = [None] * 8                          # status fields the client already has


# ---- the game -----------------------------------------------------------------------------

class Game:
    def __init__(self, w, h, tick_ms, seed, theme="aetheria", data_dir=None, lang=None):
        self.rng = random.Random(seed)
        self.w, self.h, self.tick_ms = w, h, tick_ms
        self.cx, self.cy = w // 2, h // 2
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
        self.round_start = 0
        self.tiles = {}                                 # tiles.txt of the theme, for the web pages
        self.eclipse = False
        self.solis = self.lunaris = 0
        self.moon_open = False                          # the double full moon opened the seal
        self.offers = {}                                # target slot -> (from slot, until tick)
        self.hold = None                                # (slot, tick of the victory): the siege
        self.phantoms = []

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
        self.core = Figure(fid, KIND_CORE, self.cx, self.cy)
        self.carrier = None
        self.phantom_ids = range(fid + 1, fid + 1 + RULES["phantoms"])

    # ---- helpers ----

    def t(self, key, **kw):
        return self.theme["messages"][key].format(**kw)

    def house(self, slot):
        # a guest machine (no house of its own, see HOUSE_OF) sits in a free seat under its own name:
        # theme "guests", e.g. a QL in Amstrad's seat is house SINCLAIR while it plays there
        p = self.players.get(slot)
        if p is not None:
            guest = self.theme.get("guests", {}).get(p.platform.upper())
            if guest:
                return guest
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
        """The player, guardian or phantom standing on (x, y), or None. The core does not block."""
        for p in self.alive_players():
            if p.fig.x == x and p.fig.y == y:
                return p
        for g in self.guardians:
            if not g.dead_until and g.fig.x == x and g.fig.y == y:
                return g
        for ph in self.phantoms:
            if ph.fig.x == x and ph.fig.y == y:
                return ph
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
            for _ in range(200):
                x, y = self.cx + self.rng.randint(-4, 4), self.cy + self.rng.randint(-4, 4)
                if self.walkable(x, y) and (x, y) != (self.cx, self.cy) and not self.figure_at(x, y):
                    return x, y
        return self.random_free()

    def core_pos(self):
        return (self.carrier.fig.x, self.carrier.fig.y) if self.carrier else (self.core.x, self.core.y)

    def sealed(self):
        """The core still rests on its altar, and the seal holds."""
        return self.map[self.cy][self.cx] == ALTAR and self.carrier is None \
            and (self.core.x, self.core.y) == (self.cx, self.cy)

    def open_seal(self):
        if self.map[self.cy][self.cx] == ALTAR:
            self.set_tile(self.cx, self.cy, SWAMP)

    def compass(self, f, x, y):
        """Direction and distance from figure f to (x, y): 'NE (14)', or None if f is there."""
        dx, dy = x - f.x, y - f.y
        if dx == 0 and dy == 0:
            return None
        i = int(round(math.atan2(-dy, dx) / (math.pi / 4))) % 8
        return "%s (%d)" % (self.theme["compass"][i], max(abs(dx), abs(dy)))

    def player_kind(self, p):
        """The figure kind a player is sent as: away, with a bounty, or a plain player."""
        if p.away_since is not None:
            p.fig.kind = KIND_AWAY
        elif p.bounty_until > self.ticks:
            p.fig.kind = KIND_BOUNTY
        else:
            p.fig.kind = KIND_PLAYER

    def sigils_of(self, p):
        """The sigils that count for p: their own, and on the easy level their ally's too."""
        if RULES["share_sigils"] and p.ally and p.ally in self.players:
            return p.sigils | self.players[p.ally].sigils
        return p.sigils

    def allies(self, a, b):
        return isinstance(a, Player) and isinstance(b, Player) and a.ally == b.slot

    # ---- players come and go ----

    def join(self, name, platform, writer):
        free = [s for s in range(1, MAX_PLAYERS + 1) if s not in self.players]
        if not free:
            return None
        # its own house if that is free; if not (a second Atari, or the seat is still held for
        # one whose connection is gone), the next free house, so nobody is turned away
        slot = HOUSE_OF.get(platform.upper(), free[0])
        if slot not in free:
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
                self.player_kind(p)
                p.sent = [None] * 8                     # the new connection gets the whole status
                if was_away:
                    self.broadcast(self.t("back", name=p.name, slot=p.slot))
                self.note("back  P%d %s" % (p.slot, p.name))
                return p
        return None

    def away(self, p):
        p.writer, p.away_since, p.dir, p.step = None, time.monotonic(), "N", None
        self.player_kind(p)
        self.broadcast(self.t("away", name=p.name, slot=p.slot))
        self.note("away  P%d %s" % (p.slot, p.name))

    def expire(self, hold):
        for p in list(self.players.values()):
            if p.away_since is not None and time.monotonic() - p.away_since > hold:
                self.leave(p)

    def leave(self, p):
        if self.players.get(p.slot) is p:
            if self.carrier is p:                       # the core stays where they stood
                self.drop_core(p)
            ally = self.players.get(p.ally) if p.ally else None
            if ally:
                ally.ally = None
                ally.msgs.append(self.t("pact_ended", house=self.house(p.slot)))
            self.offers = {t: o for t, o in self.offers.items() if p.slot not in (t, o[0])}
            del self.players[p.slot]
            self.broadcast(self.t("left", name=p.name, slot=p.slot))
            self.note("leave P%d %s" % (p.slot, p.name))

    # ---- diplomacy: pacts, betrayal, radio messages ----

    def command(self, p, cmd, arg):
        """KEY <c> (keyboard) and FIRE [<dir>|HOLD] (joystick), see docs/protocol.md."""
        if cmd == "KEY":
            if arg == "P":
                p.pick_house_until = self.ticks + RULES["pick_house"]
                p.msgs.append(self.t("pact_which"))
            elif arg in "1234" and len(arg) == 1:
                if p.pick_house_until and p.pick_house_until >= self.ticks:
                    p.pick_house_until = 0
                    self.offer(p, int(arg))
                else:
                    self.radio(p, int(arg))
            elif arg == "Y":
                self.answer(p, True)
            elif arg == "N":
                self.answer(p, False)
            elif arg == "X":
                self.break_pact(p)
        elif cmd == "FIRE":
            if arg == "":
                self.answer(p, True)
            elif arg == "HOLD":
                self.break_pact(p)
            elif arg in FIRE_HOUSE:
                if p.ally:
                    self.radio(p, FIRE_RADIO[arg])
                elif FIRE_HOUSE[arg] != p.slot:
                    self.offer(p, FIRE_HOUSE[arg])

    def offer(self, p, slot):
        q = self.players.get(slot)
        if slot == p.slot:
            return
        if q is None:
            p.msgs.append(self.t("pact_nobody", house=self.house(slot)))
        elif p.ally:
            p.msgs.append(self.t("pact_have"))
        elif q.ally:
            p.msgs.append(self.t("pact_taken", house=self.house(slot)))
        else:
            self.offers[slot] = (p.slot, self.ticks + RULES["pact_offer"])
            q.msgs.append(self.t("pact_offer", house=self.house(p.slot)))
            p.msgs.append(self.t("pact_sent", house=self.house(slot)))

    def answer(self, q, yes):
        o = self.offers.pop(q.slot, None)
        if not o:
            return
        p = self.players.get(o[0])
        if not p or p.ally or q.ally:
            return
        if not yes:
            p.msgs.append(self.t("pact_refused", house=self.house(q.slot)))
            q.msgs.append(self.t("pact_you_refused", house=self.house(p.slot)))
            return
        p.ally, q.ally = q.slot, p.slot
        self.offers.pop(p.slot, None)
        text = self.t("pact_made", a=self.house(p.slot), b=self.house(q.slot))
        self.broadcast(text)
        self.event("PACT", text, p.slot, q.slot)
        self.note("pact  P%d + P%d" % (p.slot, q.slot))

    def break_pact(self, p):
        q = self.players.get(p.ally) if p.ally else None
        if not p.ally:
            return
        p.ally = None
        if q:
            q.ally = None
        p.bounty_until = self.ticks + RULES["bounty"]
        self.player_kind(p)
        text = self.t("betrayal", house=self.house(p.slot))
        self.broadcast(text)
        self.broadcast(self.t("bounty", name=p.name))
        self.event("BETRAYAL", text, p.slot, q.slot if q else None)
        self.note("break P%d" % p.slot)

    def radio(self, p, n):
        if not p.ally:
            p.msgs.append(self.t("radio_noally"))
            return
        if self.ticks - p.last_radio < RULES["radio_gap"]:
            return
        p.last_radio = self.ticks
        text = "[%s] %s" % (self.house(p.slot), self.theme["radio"][n - 1])
        p.msgs.append(text)
        q = self.players.get(p.ally)
        if q:
            q.msgs.append(text)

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
        if not self.phantoms and self.ticks - self.round_start >= RULES["phantoms_after"]:
            self.phantoms_rise()
        order = sorted(self.players.values(), key=lambda p: (p.slot - self.ticks) % MAX_PLAYERS)
        for p in order:                                 # a different player goes first each tick
            self.move_player(p)
            if self.round_end:
                return
        if self.ticks % 2 == 0:                         # guardians: half speed
            for g in self.guardians:
                self.move_guardian(g)
        if self.ticks % RULES["phantom_rest"]:
            for ph in self.phantoms:
                self.move_phantom(ph)
        self.siege()
        for p in self.players.values():
            if p.rune and self.ticks >= p.rune_until:
                p.rune = None
            if p.bounty_until and self.ticks >= p.bounty_until:
                p.bounty_until = 0
                self.player_kind(p)
        for target, (frm, until) in list(self.offers.items()):
            if self.ticks > until:
                del self.offers[target]
                if frm in self.players:
                    self.players[frm].msgs.append(self.t("pact_expired", house=self.house(target)))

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
            if not self.allies(p, other):               # ... unless it is your ally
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
            if self.sealed():
                if len(self.sigils_of(p)) >= RULES["sigils"]:
                    self.open_seal()
                    text = self.t("seal_broken", name=p.name)
                    self.broadcast(text)
                    self.event("SEAL_OPEN", text, p.slot)
                else:
                    p.msgs.append(self.t("sealed", n=len(self.sigils_of(p)), of=RULES["sigils"]))
            if not self.sealed():
                self.carrier = p
                self.broadcast(self.t("core_taken", name=p.name))
                p.msgs.append(self.t("burden"))
                self.event("CORE_TAKEN", self.t("core_taken", name=p.name), p.slot)
        if self.carrier is p and tile == HOME + p.slot - 1 and not self.hold:
            self.hold = (p.slot, self.ticks + RULES["hold"])
            text = self.t("siege", house=self.house(p.slot), n=RULES["hold"])
            self.broadcast(text)
            self.event("SIEGE", text, p.slot)
        if tile == MOONGATE:
            self.warp(p)
        elif tile == SHRINE and p.fig.hp <= RULES["shrine_hp"] and p.fig.hp < p.fig.hpmax \
                and self.ticks >= p.shrine_ready:
            p.shrine_ready = self.ticks + RULES["shrine_cooldown"]
            p.fig.hp = p.fig.hpmax
            if p.rune not in ("DEF", "BOTH"):
                p.rune, p.rune_until = "DEF", self.ticks + RULES["shield"]
            p.msgs.append(self.t("shrine"))
            self.event("SHRINE", self.t("shrine_event", name=p.name), p.slot)

    def siege(self):
        """The carrier must hold the core on their home floor for RULES['hold'] ticks."""
        if not self.hold:
            return
        slot, until = self.hold
        c = self.carrier
        if c is None or c.slot != slot or self.map[c.fig.y][c.fig.x] != HOME + slot - 1:
            self.hold = None
            self.broadcast(self.t("siege_broken", house=self.house(slot)))
        elif self.ticks >= until:
            self.victory(c)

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
        if isinstance(target, Phantom):
            if isinstance(attacker, Player):
                attacker.msgs.append(self.t("phantom_immune"))
            return
        if self.rng.randrange(100) >= RULES["hit" if isinstance(attacker, Player) else "guardian_hit"]:
            if isinstance(attacker, Player):
                attacker.msgs.append(self.t("missed"))
            return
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
                if target.fig.kind not in by.sigils:
                    by.sigils.add(target.fig.kind)
                    by.msgs.append(self.t("sigil", guardian=gname, n=len(by.sigils), of=RULES["sigils"]))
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
            if target.bounty_until > self.ticks:        # the bounty: both runes for the hunter
                target.bounty_until = 0
                self.player_kind(target)
                by.rune, by.rune_until = "BOTH", self.ticks + RULES["rune"]
                text = self.t("bounty_claimed", name=by.name, traitor=target.name)
                self.broadcast(text)
                self.event("BOUNTY", text, by.slot, target.slot)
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
        """The siege held: the carrier's house wins, and with it their ally's house."""
        winners = [p.slot] + ([p.ally] if p.ally else [])
        for slot in winners:
            self.scores["wins"][slot - 1] += 1
        self.save_scores()
        if p.ally:
            text = self.t("victory_pact", a=self.house(p.slot), b=self.house(p.ally))
        else:
            text = self.t("victory", house=self.house(p.slot), name=p.name)
        self.broadcast(text)
        self.event("VICTORY", text, p.slot, p.ally)
        self.note("win   P%s %s" % ("+P".join(map(str, winners)), p.name))
        self.round_end = self.ticks + RULES["round_pause"]
        self.hold = None

    def new_round(self):
        self.round_end = None
        self.round += 1
        self.round_start = self.ticks
        self.carrier = None
        self.hold = None
        self.phantoms = []
        self.offers = {}
        self.core.x, self.core.y = self.cx, self.cy
        if self.map[self.cy][self.cx] != ALTAR:
            self.set_tile(self.cx, self.cy, ALTAR)      # sealed again
        self.moon_open = False
        for p in self.players.values():
            p.dead_until, p.rune, p.waited, p.dir, p.step = 0, None, 0, "N", None
            p.sigils, p.ally, p.bounty_until, p.pick_house_until, p.shrine_ready = set(), None, 0, 0, 0
            self.player_kind(p)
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
        leash = RULES["dragon_leash"] if g.fig.kind == KIND_DRAGON else None
        target, best = None, RULES["chase"] + 1
        for p in self.alive_players():
            if p.away_since is not None or self.map[p.fig.y][p.fig.x] >= HOME:
                continue                                # away, or safe in a citadel
            d = max(abs(p.fig.x - g.fig.x), abs(p.fig.y - g.fig.y))
            if leash and max(abs(p.fig.x - self.cx), abs(p.fig.y - self.cy)) > leash:
                continue
            if d < best:
                target, best = p, d
        if target and abs(target.fig.x - g.fig.x) + abs(target.fig.y - g.fig.y) == 1:
            self.attack(g, target)
            return
        self.walk_towards(g.fig, target.fig if target else None, leash)

    def walk_towards(self, f, target, leash=None):
        """One step for a guardian or phantom: towards target, or wandering without one. Never
        into a citadel, onto a moon gate or onto the core."""
        moves = list(DIRS.values())
        self.rng.shuffle(moves)
        if target:
            moves.sort(key=lambda d: abs(target.x - f.x - d[0]) + abs(target.y - f.y - d[1]))
        for dx, dy in moves:
            nx, ny = f.x + dx, f.y + dy
            if not (dx or dy):
                if target:
                    continue
                return                                  # wandering: standing still is fine
            if (self.walkable(nx, ny) and self.map[ny][nx] < HOME and self.map[ny][nx] != MOONGATE
                    and not self.figure_at(nx, ny) and (nx, ny) != (self.core.x, self.core.y)
                    and not (leash and max(abs(nx - self.cx), abs(ny - self.cy)) > leash)):
                f.x, f.y = nx, ny
                return

    # ---- the aether phantoms ----

    def phantoms_rise(self):
        """Sudden death: the seal breaks, and phantoms hunt the carrier of the core."""
        self.open_seal()
        cx, cy = self.core_pos()
        for fid in self.phantom_ids:
            for _ in range(200):
                x, y = self.random_free()
                if max(abs(x - cx), abs(y - cy)) >= 10 and self.map[y][x] < HOME:
                    break
            self.phantoms.append(Phantom(fid, x, y))
        text = self.t("phantoms")
        self.broadcast(text)
        self.event("PHANTOMS", text)
        self.note("phantoms rise")

    def move_phantom(self, ph):
        c = self.carrier
        if c and abs(c.fig.x - ph.fig.x) + abs(c.fig.y - ph.fig.y) == 1 \
                and self.map[c.fig.y][c.fig.x] < HOME and c.away_since is None:
            self.attack(ph, c)
            return
        target = c.fig if c else self.core              # the core lies free: they gather round it
        if not c and max(abs(self.core.x - ph.fig.x), abs(self.core.y - ph.fig.y)) <= 2:
            return
        self.walk_towards(ph.fig, target)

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
        self.solis = (0, 1, 2, 1)[step % 4]             # NEW, HALF, FULL, HALF
        self.lunaris = step % 3                         # NEW, HALF, FULL
        if self.moon_open:                              # the full moon is over: the seal closes
            self.moon_open = False
            if self.carrier is None and (self.core.x, self.core.y) == (self.cx, self.cy) \
                    and not self.phantoms and self.map[self.cy][self.cx] != ALTAR:
                self.set_tile(self.cx, self.cy, ALTAR)
                self.broadcast(self.t("seal_closes"))
        # the two moon gates move to new places
        new = []
        for x, y in self.gates:
            self.set_tile(x, y, self.under.pop((x, y), GRASS))
        for _ in self.gates:
            while True:
                x, y = self.random_free()
                if (x, y) not in new and abs(x - self.cx) + abs(y - self.cy) > 4:
                    break
            self.under[(x, y)] = self.map[y][x]
            self.set_tile(x, y, MOONGATE)
            new.append((x, y))
        self.gates = new
        self.eclipse = self.solis == 0 and self.lunaris == 0
        if self.solis == 2 and self.lunaris == 2 and not self.third:
            x, y = self.free_near(self.cx + 2, self.cy)
            self.under[(x, y)] = self.map[y][x]
            self.set_tile(x, y, MOONGATE)
            self.third = (x, y, self.ticks + RULES["full_moon_portal"])
            self.broadcast(self.t("full_moon"))
            self.event("FULL_MOON", self.t("full_moon"))
            if self.sealed():                           # the full moon opens the seal for a while
                self.open_seal()
                self.moon_open = True
                self.broadcast(self.t("seal_moon"))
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
        """Decision 13 plus the rules: forest hides heroes, the eclipse shrinks the view. An ally
        is always visible inside the viewport."""
        if f is p.fig or (p.ally and f.id == p.ally):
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
        figs += [ph.fig for ph in self.phantoms]
        return figs

    def status(self, p):
        """The eight status fields (docs/rules.md, status bar), at most 18 characters each."""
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
            core = "%s: %s" % (s["core"], self.compass(f, *self.core_pos()) or s["here"])
        phases = th["phases"]
        if self.eclipse:
            moons = "%s: %s" % (s["moons"], s["eclipse"])
        else:
            moons = "%s: %s/%s" % (s["moons"], phases[self.solis], phases[self.lunaris])
        if self.sealed():
            have = self.sigils_of(p)
            letters = [th["guardians"][GUARDIANS[k][0]][0] if k in have else "-" for k in GUARDIANS]
            seal = "%s: %s" % (s["sigils"], " ".join(letters))
        else:
            seal = "%s: %s" % (s["seal"], s["open"])
        if self.round_end:
            last = s["round_end"]
        elif self.hold:
            last = "%s: %s %d" % (s["hold"], self.house(self.hold[0]), max(0, self.hold[1] - self.ticks))
        elif p.bounty_until > self.ticks:
            last = "%s %d" % (s["bounty"], p.bounty_until - self.ticks)
        elif p.ally and p.ally in self.players:
            q = self.players[p.ally]
            where = s["dead"] if q.dead_until else (self.compass(f, q.fig.x, q.fig.y) or s["here"])
            last = "%s: %s" % (s["ally"], where)
        elif self.phantoms:
            last = s["phantoms"]
        else:
            last = "X %d Y %d" % (f.x, f.y)
        fields = ["%s: %s" % (s["hero"], self.house(p.slot)), hp, rune, core, moons, seal,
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
        th = self.theme
        return {
            "port": port, "tick": self.tick_ms, "counter": self.counter, "round": self.round,
            "round_end": self.round_end is not None, "eclipse": self.eclipse,
            "solis": th["phases"][self.solis], "lunaris": th["phases"][self.lunaris],
            "houses": th["houses"], "scores": self.scores,
            "core": {"x": cx, "y": cy, "carrier": self.carrier.slot if self.carrier else None,
                     "sealed": self.sealed()},
            "hold": {"house": self.hold[0], "left": max(0, self.hold[1] - self.ticks)} if self.hold else None,
            "guardians": [{"x": g.fig.x, "y": g.fig.y, "kind": g.name, "hp": g.fig.hp, "hpmax": g.fig.hpmax}
                          for g in self.guardians if not g.dead_until],
            "phantoms": [{"x": ph.fig.x, "y": ph.fig.y} for ph in self.phantoms],
            "pacts": sorted({tuple(sorted((p.slot, p.ally))) for p in self.players.values() if p.ally}),
            "players": [{"slot": p.slot, "name": p.name, "platform": p.platform, "house": self.house(p.slot),
                         "x": p.fig.x, "y": p.fig.y, "hp": p.fig.hp, "hpmax": p.fig.hpmax,
                         "dir": p.dir, "view": list(self.viewport(p)), "dead": bool(p.dead_until),
                         "rune": th["runes"][p.rune] if p.rune else None,
                         "sigils": [th["guardians"][GUARDIANS[k][0]] for k in GUARDIANS if k in p.sigils],
                         "ally": p.ally, "bounty": p.bounty_until > self.ticks,
                         "away": None if p.away_since is None else int(now - p.away_since)}
                        for p in sorted(self.players.values(), key=lambda p: p.slot)],
            "log": self.log[-8:],
            "last_event": self.event_id,
        }
