# Quest Protocol 1

Status: **draft**. Decided (2026-11-28): the basic approach, tick length, ports, the layout of the binary frames, the map format, the viewport, the cell width, the player's position, which figures the server sends, lost connections, the tile list and the input for pacts and radio messages. This file is the source of truth for the protocol, not the code of any client.

If you want to write a client: [`client-guide.md`](client-guide.md) explains the protocol step by step, with a real byte dump.

The name is deliberately not "Protocol 2". In `retro-game-battle`, "Protocol 2" is already the HTTP polling on port 8080.

## Decisions (2026-11-28)

| # | Question | Decision | Reason |
|---|---|---|---|
| 1 | Own protocol, or extend Protocol 1 of `retro-game-battle`? | **Own protocol** with its own specification in this repo | In `retro-game-battle` the clients only control, the server draws. In Quest every client draws its own 40×24 screen. On top of that: 4 players instead of 2, and keyboard commands. |
| 2 | Framing | **Text handshake, then binary** | Handshake, lobby and end of the game as text lines like in Protocol 1, testable with telnet. Game state as binary frames, because at 9600 baud every byte counts. |
| 3 | What does the server send per tick? | **The map once, then only figures** | The client gets the map once per match and scrolls by itself. Per tick only the figures, status bar and messages come. |
| 4 | Anti-bot in the protocol | **Only `HELLO` in v1**, protection on the server | Rate limits, IP bans and plausibility checks on the server. `CHALLENGE`/`AUTH` with CRC16 would only stop beginners when the source is open. A handshake can come later as its own protocol version. |
| 5 | Tick length | **450 ms by default** (revised 2026-11-28: first 250 ms, then 600 ms), **the server announces it in `START`** | 250 ms was what the clients can do (measured in `retro-game-battle`: all four TCP clients keep up with it). But the game played too fast for a tribute to the classic tile RPGs, where every step is a decision, so rules v2 went to 600 ms. In the first four-client demo that felt sluggish, so 450 ms is the compromise: still turn-like, more responsive. At 9600 baud a 450 ms tick leaves about 430 bytes; about 110 are needed. Clients follow the `TICK` frames, so the server can use any length (`--tick`). |
| 6 | Ports | **TCP 6540** for the retro clients, **8540** for WebSocket. Both can be set on the server; the clients default to 6540, which can be changed | 6502 is already used three times (`retro-game-battle`, Retro Tron Battle, Blues BBS), 6503–6520, 6602, 8000/8001, 8080, 8765 and 9997/9998 by tests and emulators. 6540/8540 is used by none of our projects, so Quest can run on the same machine as the others, e.g. at the fair. |
| 7 | Binary frames | **Header `[type][length]`, little-endian, no checksum, a `TICK` frame at the end of each tick** | See [Binary frames](#binary-frames). |
| 8 | Map size | **At most 64×64; width and height are in the `MAP` line** | 4 KB fit into every client next to fujinet-lib or the M4 lib, and take about 4 s at 9600 baud. Smaller maps work without changing the clients. |
| 9 | Content of a map cell | **A tile ID; each client chooses its own character and colour** | The only thing all seven platforms share is printable ASCII. With tile IDs, the C64, Atari and CPC use their own fonts, the Apple IIe MouseText, and the terminals an ASCII substitute from this specification. |
| 10 | Viewport | **20×17 cells** (changed 2026-11-28, was 20×11). On 40×24 screens: map in rows 0–16, status bar in rows 17–20 (two fields of at most 18 characters per row), divider in row 21, messages in rows 22–23 | The concept paper (version 4) draws 22×22 with one character per cell and the status bar on the right. With 20×11 a player saw only 5 rows up and down, and in the prototype the rows below the viewport stayed almost empty. 20×17 keeps the look of decision 11 and shows 340 cells (22×22: 484, 20×11: 220). Because the map comes once, every client scrolls its viewport itself; the protocol does not transmit a viewport. The concept's condition `x < 22 && y < 22` becomes `x < 20 && y < 17`. The eclipse radius (concept: 14×14) is set with the rules. |
| 11 | Characters per cell | **2 characters wide**; the viewport fills the 40 columns | Compared in the Atari prototype ([1 character](screenshots/atari-layout1.png), [2 characters](screenshots/atari-layout2.png)): with 2 characters the cells are roughly square, guardians get a two-part shape and players a figure plus number. Below the viewport there are 7 rows for status bar and messages (decision 10). Only concerns clients with 40 columns; the protocol does not change. |
| 12 | Player position in the viewport | **Cell 10 of 0–19, row 8 of 0–16**; at the map edge the viewport stops | 20 cells have no middle: cell 10 is half a cell right of it (screen columns 20–21), with 10 cells visible to the left and 9 to the right. Row 8 is the true middle (8 rows above, 8 below). A 19-cell viewport would have a true middle but would change decision 10. Stopping at the edge means: the screen is always full of map, and the player moves away from the middle there. Only concerns the clients; the protocol does not change. |
| 13 | Which figures the server sends | **Only those in the player's viewport** | The server knows the map and the positions and computes each player's viewport by the same rules as the client (decisions 10 and 12). The clients are open source; if the server sent all figures, a modified client could show every player and guardian on the map, an advantage for the bounty and diplomacy. It also saves bytes. The clients don't change: `FIGURES` is the complete list every tick anyway, a missing figure is simply not visible. Whether allies see each other comes with the rules, as its own frame. |
| 14 | How the server notices a lost connection | **`PING` after 5 s without a line of its own; after 30 s of silence the client counts as gone** (15 s until 2026-11-28) | Clients send `MOVE` only on change, so a player standing still is silent. A silent WLAN dropout often reaches TCP only after minutes, and on the QL, PDP-11 and CP/M the bridge keeps the connection even when the computer is off. The other way round, for the client: 20 s without a byte from the server (which sends every tick) means the connection is gone. Both were doubled after the first demo: an emulator on a busy PC, or a VPN, can stall for 10-20 s, and that should not cost the seat. |
| 15 | What happens to the figure | **Held for 60 s, then removed**; `BYE` removes it at once | The figure stays where it is and is marked as away; if the player comes back in time, they play on. How "protected" looks in the game comes with the rules. Whoever leaves with `BYE` wants to leave: no hold. |
| 16 | How a returning player is recognised | **Token from `START`**, sent back in `HELLO` when reconnecting | Name and platform are not unique (two `ATARIXL`s). The client keeps the token in RAM; it is only lost when the program restarts. An expired or unknown token means: a new player. |
| 17 | Tiles (tile list) | **0x00 grass, 0x01 citadel wall, 0x02 swamp, 0x03 forest, 0x04 mountain, 0x05 moon gate, 0x06 shrine, 0x07 altar, 0x08–0x0B home floor of houses 1–4** (see [Tiles](#tiles)) | The terrain list from the concept paper (version 4, section 3), without the aether core (decision 18) and with the home floor added (decision 19). The prototype's deep water is dropped: the mountains already block, and every tile costs its own character on every platform. 0x07 was free until the altar of the sealed core came with rules v2 (2026-11-28). |
| 18 | Aether core: tile or figure? | **Figure**, `FIGURES` kind 4 | The core is carried and drops to the ground at 0 HP. As a figure it moves with its carrier without changing map cells. Like every figure it is visible only in your own viewport (decision 13); the compass in the status bar shows its direction. When carried, it has the same position as the carrier. |
| 19 | How do you recognise your own citadel? | **A "home floor" tile per house** (0x08 + house − 1) | The clients draw the floor in the house colour (Atari red, C64 blue, Apple green, CPC/QL yellow), terminals with `:`. The core is delivered as soon as its carrier stands on the home floor of their house. The gate is a gap in the wall, not a tile of its own. |
| 20 | Input for pacts and radio messages | **`KEY <c>` for the keys `P Y N X 1-4`, `FIRE [<dir>\|HOLD]` for the joystick button; the server decides what they mean** | The concept paper wants single keys (`P` + house, `Y`/`N`, `X`, `1`–`4`) and "0 bytes of extra code in the client". A client can't know what `1` means (a house after `P`, otherwise a radio message), so it sends the key and the server, which knows the state, decides. Joystick players get the same with the fire button: the houses sit north, south, west and east, so fire + direction points at a house (pact offer, or with an ally a radio message); fire alone answers yes; fire held 3 s breaks the pact. Messages and the status bar carry the results: **no new frame types** were needed. |
| 21 | Which house a player belongs to | **The platform in `HELLO` picks the house**: `ATARI` → 1 Atari, `C64` → 2 Commodore, `APPLE2` → 3 Apple, `CPC` → 4 Amstrad | It is a contest between the home computers, so each machine plays for its own house. If that house is taken (a second Atari, or a seat still held for a lost connection), the player gets the next free house instead of being turned away. Other platforms (bots, `PYTHON`) take the first free house. Decided 2026-11-29; before, every player got the first free seat. |

## Map

```
MAP <w> <h> <bytes>
```

- `w` and `h` are 1 to 64. `bytes` is always `w × h`; if not, the client aborts.
- Directly after the end of the line come `bytes` bytes of map data, row by row from the top left: byte `y × w + x` is the cell (x, y), with x and y counting from 0.
- Each byte is a **tile ID**, not a character. The client decides what a tile looks like.
- Bit 7 is reserved and always 0 in v1. That leaves 128 tile IDs.
- A client that does not know a tile ID shows `?`.
- When a cell changes during the game, the new tile ID comes in a `TILES` frame.

### Tiles

Set in decision 17. For each tile the specification defines an ASCII substitute. The terminals (PDP-11, CP/M) use it, and every other client can start with it before it has its own graphics. What a tile does in the game is decided by the server alone; the "Effect" column is only for orientation, the rules are in [`rules.md`](rules.md).

| ID | Tile | ASCII substitute | Walkable | Effect |
|---|---|---|---|---|
| 0x00 | Grass / plain | `.` | yes | 1 tick per cell |
| 0x01 | Citadel wall | `#` | no | surrounds the 4 home castles, one gate (gap) each |
| 0x02 | Swamp | `~` | yes | 2 ticks per cell |
| 0x03 | Forest | `T` | yes | hides players (fog of war) |
| 0x04 | Mountain | `^` | no | forms passes and narrows |
| 0x05 | Moon gate | `O` | yes | teleports to the next gate |
| 0x06 | Shrine | `+` | yes | Blessing of the Architect (heals) |
| 0x07 | Altar | `%` | yes | the sealed core rests on it ([rules](rules.md#the-sealed-core)); becomes swamp when the seal breaks |
| 0x08–0x0B | Home floor of house 1–4 | `:` | yes | where the core must be delivered; colour of the house |
| 0x0C–0x7F | free | | | |

Moon gates change their position during the game, and at a double full moon a third gate opens; the altar turns into swamp when the seal breaks, and back at the start of a round. These are changes of single map cells (`TILES` frame).

Figures (players, guardians, the aether core) are not tiles. They come in their own frame (`FIGURES`) and are drawn over the map.

## Lost connections

```
Client -> server:
    HELLO <PLATFORM> <NAME> <VARIANT> [<PIN>|- [<TOKEN>]]   with the token when reconnecting; without a PIN, - stands in its place
    PING                                                    after 5 s without a line of its own

Server -> client:
    START <tick-ms> <player> <token>                        token: 8 characters 0-9/A-F
```

| What happens | Server | The other players see |
|---|---|---|
| 30 s without a line from the client, or TCP closed | the figure is held, the connection closed | a message (text from the theme, Aetheria: `SPIELER n (NAME) IST WEG`), the figure as away (`FIGURES` kind 3) |
| The client comes back within 60 s with its token | gets the same figure and the same token; `MAP` and `START` are sent again | `SPIELER n (NAME) IST ZURUECK` |
| The client logs in with the token while the old connection is still open (it noticed the drop first) | the new connection takes over, the old one is closed | nothing |
| 60 s without a return | the figure is removed, the seat is free | `SPIELER n (NAME) IST GEGANGEN` |
| The client sends `BYE` | the figure is removed at once, no hold | `SPIELER n (NAME) IST GEGANGEN` |
| Token unknown or expired | like a new player | `NAME IST SPIELER n (HAUS ...)` |

After a lost connection the client reconnects by itself (the C clients: every 2 s, up to 30 times, so about as long as the server holds the figure). The times can be set on the server (`--silence`, `--hold`); the values here are the defaults.

## Binary frames

Every frame has a two-byte header, followed by the payload:

```
+-------+---------+----------------------+
| type  | length  | payload              |
| 1 byte| 1 byte  | 0..255 bytes         |
+-------+---------+----------------------+
```

- **`length`** counts only the payload, not the header. So a frame is at most 257 bytes long. About 110 bytes are needed per tick.
- **Unknown types** are skipped by the client using `length`. That is why new frame types don't break old clients.
- **Byte order:** values with more than one byte (e.g. HP, points) are little-endian, the way the 6502, Z80 and PDP-11 store them. Only the QL client (68008) swaps the bytes.
- **No checksum.** Over TCP, TCP itself protects the data. On the QL, PDP-11 and CP/M the serial line to the bridge must be 8-bit clean and use RTS/CTS. XON/XOFF is forbidden, because the bytes 0x11 and 0x13 would vanish from the data.
- **Out of step:** without a sync byte, a client cannot find its way back into the stream after a read error. If it notices (an unexpected counter in `TICK`, type 0x00), it drops the connection and reconnects.

### Types

| Type | Name | Length | Content |
|---|---|---|---|
| 0x00 | invalid | – | never sent; a client that reads 0x00 as a type is out of step |
| 0x01 | `TICK` | 1 | tick counter 0–255 (wraps). Comes after all frames of a tick; only then does the client redraw. If the counter jumps by more than 1, the client has fallen behind |
| 0x02–0x0F | reserved | | for more control frames |
| 0x10 | `FIGURES` | 4·n | the figures in the player's viewport (decision 13), each `[id][kind][x][y]`. The complete list every tick; a missing figure is not visible |
| 0x11 | `STATUS` | 1–19 | `[field 0–7][text]`: one field of the status bar, ASCII, at most 18 characters. Only on change. On 40×24 screens field n goes to row 17 + n/2, column 0 or 20 ([rules](rules.md#status-bar)) |
| 0x12 | `MSG` | 1–40 | a message, ASCII, at most 40 characters, for the message rows |
| 0x13 | `TILES` | 3·n | changed map cells, each `[x][y][tile]` (moving moon gates). Sent to all players regardless of their viewport, so every client keeps an up-to-date map |
| 0x14–0x7F | game frames | | free; pacts and radio messages need none (decision 20) |
| 0x80–0xFE | reserved | | for later protocol versions |
| 0xFF | `TEXT` | 0 | text lines again from the next byte on (e.g. `END`) |

### Example of a tick

```
.. game frames of this tick ..
01 01 2A        TICK, length 1, counter 42 -> redraw now
```

## In the prototype (provisional)

The prototype (`server/quest_server.py`, `clients/`, `tools/quest_bot.py`) already needs a few messages that are not decided yet. They apply only until the rules are settled:

| Message | Direction | Content |
|---|---|---|
| `START <tick-ms> <player> <token>` | server → client | tick length, your own player number 1–4 and the token (decision 16) |
| `MOVE <U\|D\|L\|R\|N>` | client → server | for the joystick, only on change; the server moves the figure one step per tick until `N` |
| `STEP <U\|D\|L\|R>` | client → server | for keys: exactly one step at the next tick (since 2026-11-28). `MOVE D` immediately followed by `MOVE N` would usually arrive within the same tick and move nothing. If a `STEP` is pending, it takes precedence over `MOVE` in that tick |
| `KEY <P\|Y\|N\|X\|1\|2\|3\|4>` | client → server | a diplomacy key (decision 20): `P` then `1`–`4` offers a pact, `Y`/`N` answers, `X` breaks it, `1`–`4` alone is a radio message to the ally |
| `FIRE`, `FIRE <U\|D\|L\|R>`, `FIRE HOLD` | client → server | the joystick button (decision 20): alone = yes to an offer; with a direction = the house there (U Atari, D Commodore, L Apple, R Amstrad) gets a pact offer, or with an ally a radio message (U 1, R 2, D 3, L 4); held 3 s without a direction = break the pact. While fire is held the stick does not walk |
| `PING` | client → server | after 5 s without a line of its own (decision 14) |
| `BYE` | client → server | end the connection |
| `ERR FULL`, `ERR EXPECTED HELLO` | server → client | the server closes the connection afterwards |

Figure kinds in `FIGURES`: 1 = player, 2 = orc, 3 = player away, 4 = aether core (decision 18), 5 = skeleton, 6 = dragon, 7 = player with a bounty (shown with `!`), 8 = aether phantom (`W`). When a player carries the core, the core has the same position. Figure IDs: 1–4 the players, then the guardians, the core, the phantoms.

Also in the prototype: no lobby (whoever comes plays at once, up to 4 players), player n belongs to house n and starts in its citadel (house 1 north, 2 south, 3 west, 4 east); the platform picks the house (decision 21), rules v2 from [`rules.md`](rules.md).

## Byte budget at 9600 baud

9600 baud is about 960 bytes/s. With the 450 ms tick that leaves about 430 bytes per tick (with the old 250 ms tick, 240).

| Transfer | Size (assumed) | Time at 9600 baud |
|---|---|---|
| Map once per match, at most 64×64 cells of 1 byte | at most 4096 bytes | at most about 4.3 s, once before `START` |
| Figures per tick: at most 4 players + 8 guardians of 4 bytes, only those in the viewport | at most 48 bytes | at most about 50 ms |
| Status bar and messages, only on change | under 60 bytes | about 60 ms |
| Frame headers (2 bytes per frame) and `TICK` (3 bytes) | about 10 bytes | about 10 ms |

For comparison, the variants from the concept would have cost about 2 s (full frame) or 1 s (scroll delta) per step.

The cost: the client needs RAM for the map (4 KB at 64×64) and its own scroll and drawing routines.

## Flow (sketch)

```
Client -> server, TCP 6540 (text lines, ended with CR or LF):
    HELLO <PLATFORM> <NAME> <VARIANT> [PIN [TOKEN]]   as in Protocol 1 of retro-game-battle, token see Lost connections

Server -> client (text lines):
    WAIT ...                                    lobby, until 4 seats are taken (not in the prototype yet)
    MAP <w> <h> <bytes>                         followed by <bytes> bytes of tile IDs, see Map
    START <tick-ms> ...                         tick length in ms (default 600); binary frames from here on

Server -> client (binary, after START):
    <type> <length> <payload>                   game frames of a tick
    01 01 <counter>                             TICK: end of the tick, draw now
    ...
    FF 00                                       TEXT: text lines again from here

Server -> client (text lines):
    END ...                                     (not in the prototype yet)
```

The client's input (movement, pacts, radio messages) will probably stay text lines. They are short and rare.

## Still open

- Serial-to-TCP bridge for the QL, PDP-11 and CP/M (does everything fit through 9600 baud?)
- Whether the WebSocket connection (port 8540) carries the same frames
