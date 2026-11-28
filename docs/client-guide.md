# Writing your own client

As of 2026-11-28, Quest Protocol 1 (draft). This guide explains step by step what a client has to do, with a real recording of a session. [`protocol.md`](protocol.md) is binding; where this guide says something else, the protocol wins. A client does **not** need to know the rules of the game: the server decides everything and sends finished texts.

Code to read along with, built with the same names and in the same order:

| File | What | Read it for |
|---|---|---|
| [`clients/common/quest_core.c`](../clients/common/quest_core.c) | the shared core of the four retro clients (Atari, C64, Apple II, CPC), C, about 500 lines with comments | the protocol in C on an 8-bit machine: everything except screen, keys and joystick |
| [`clients/common/quest_platform.h`](../clients/common/quest_platform.h) and `clients/<machine>/platform.c` | what each machine adds: screen, characters, colours, joystick, keyboard, clock | a new port: write one more `platform.c` ([how](../clients/common/README.md#a-client-for-another-machine)) |
| [`tools/mini_client.py`](../tools/mini_client.py) | terminal client in Python, about 350 lines, standard library only | the protocol without hardware details, and for trying things out |

## What a client needs

- A **TCP connection**: FujiNet (Atari, C64, Apple II), M4 (CPC) or a serial-to-TCP bridge (QL, PDP-11, CP/M).
- About **4.5 KB of RAM** for the game state: the map (at most 64×64 = 4096 bytes), 256 bytes for one frame, a few bytes for figures and the token.
- A text screen with **40×24** characters (other sizes work; only the layout changes).
- A clock with a resolution of about 1/50 s for `PING` and for noticing a lost connection.

### Network code: the same on four platforms

`quest_core.c` uses only six network functions: `network_init`, `network_open`, `network_status`, `network_read_nb`, `network_write`, `network_close`. They exist with the same names and parameters

- on the Atari, C64 and Apple II in fujinet-lib (in the devkits, see the [README](../README.md#toolchains-for-the-clients)),
- on the CPC with M4 in [`lib/fujinet-network-cpc/`](../lib/fujinet-network-cpc/include/fujinet-network.h).

So on these four machines the core is used unchanged: all four clients compile the same `quest_core.c`. What each one adds is its `platform.c`: screen, font, joystick, keyboard and a clock, 200 to 330 lines each.

## The flow in seven steps

```
 1  TCP connection to <server>:6540
 2  send:      HELLO <PLATFORM> <NAME> <VARIANT>\r\n   (the platform picks the house, see below)
 3  receive:   MAP <w> <h> <bytes>\r\n   followed by <bytes> bytes of map
 4  receive:   START <tick-ms> <player> <token>\r\n
 5  binary from here on: read frames [type][length][payload], redraw on TICK
 6  in between, send: MOVE / STEP on input, PING after 5 s of quiet
 7  on a lost connection: reconnect, with the token in HELLO
```

## A real recording

This is what a session looks like, recorded on 2026-11-28 against the server prototype with a 20×20 map (`--size 20`), still with the old 250 ms tick and the rules v1 status bar (since rules v2 field 4 shows both moons and field 5 the sigils; the bytes work the same way). The client logged in as `HELLO PYTHON DEMO TEST`.

```
Server -> client, text:
4D 41 50 20 32 30 20 32 30 20 34 30 30 0D 0A      "MAP 20 20 400" CR LF
04 04 04 04 04 04 04 04 04 04 04 04 04 04 04 ...   400 bytes of map: first row = 20x mountain (0x04)
53 54 41 52 54 20 32 35 30 20 31 20 41 38 ...      "START 250 1 A8E46FD5" CR LF
                                                   tick 250 ms, we are player 1, token A8E46FD5
Server -> client, binary from here on:
10 14  08 04 0A 0A  01 01 0A 05  05 02 0E 0E  06 05 07 02  07 06 09 08
       FIGURES, 20 bytes = 5 figures [id][kind][x][y]:
       id 8 core (4) at (10,10)    id 1 player (1) at (10,5) = us
       id 5 orc (2) at (14,14)     id 6 skeleton (5) at (7,2)   id 7 dragon (6) at (9,8)
11 0C  00 48 45 52 4F 3A 20 41 54 41 52 49     STATUS field 0: "HERO: ATARI"
11 0A  01 48 50 3A 20 32 30 2F 32 30           STATUS field 1: "HP: 20/20"
11 08  02 52 55 4E 45 3A 20 2D                 STATUS field 2: "RUNE: -"
11 0C  03 43 4F 52 45 3A 20 53 20 28 35 29     STATUS field 3: "CORE: S (5)"
   ... fields 4-7 ...
12 1E  44 45 4D 4F 20 49 53 20 50 4C ...       MSG: "DEMO IS PLAYER 1 (HOUSE ATARI)"
01 01  04                                      TICK 4: draw now
10 14  ...                                     FIGURES of the next tick
01 01  05                                      TICK 5
                                               (the client sends "MOVE D" CR LF)
   ...
10 14  08 04 0A 0A  01 01 0A 06  ...           we now stand at (10,6)
11 0C  03 43 4F 52 45 3A 20 53 20 28 34 29     STATUS field 3: "CORE: S (4)", only what changes
11 09  07 58 20 31 30 20 59 20 36              STATUS field 7: "X 10 Y 6"
01 01  08                                      TICK 8
```

You can look at it yourself with `nc` (or `telnet`) while the server is running:

```sh
printf 'HELLO TEST ME TEST\r\n' | timeout 2 nc 127.0.0.1 6540 | xxd | head -40
```

## Steps 1–4: the handshake

Up to `START` everything is text; lines end with CR LF. A client should take LF as the end of a line and drop CR, then both work.

**`HELLO <PLATFORM> <NAME> <VARIANT> [<PIN>|- [<TOKEN>]]`**

| Field | Example | Meaning |
|---|---|---|
| PLATFORM | `ATARI`, `C64`, `CPC`, `APPLE2` | what the client is built for (shows in the log and to the others) |
| NAME | `ATARIXL` | player name, one word, upper case |
| VARIANT | `ATARI` | free, e.g. the hardware variant |
| PIN | `-` | unused in v1; if a token follows, it must be `-` |
| TOKEN | `A8E46FD5` | only when reconnecting: the token from the last `START` |

**Possible answers:**

| Line | What to do |
|---|---|
| `MAP <w> <h> <bytes>` | `w` and `h` are 1–64, `bytes` = `w × h`, otherwise abort. Exactly `bytes` bytes of map follow directly after the LF. Byte `y × w + x` is the cell (x, y). Keep the whole map in RAM. |
| `START <tick-ms> <player> <token>` | comes after the map. Remember the player number 1–4 and the token. The player number is your house: `ATARI` gets 1, `C64` 2, `APPLE2` 3, `CPC` 4 (decision 21 in protocol.md); if that house is taken, or for any other platform, the next free one. A client for a new machine sends its own platform name and takes whatever house it is given. Frames start with the next byte. `tick-ms` is for information only: the client follows the `TICK` frames, not a clock of its own. |
| `ERR FULL` | four players are already there. The server closes the connection. Don't retry by yourself. |
| `ERR EXPECTED HELLO` | the first line was not a valid `HELLO`. |

Depending on the connection, the map can arrive in many small pieces; at 9600 baud 4 KB take about 4 s. A progress indicator helps while waiting (the Atari shows a dot every 512 bytes).

## Step 5: reading frames

After `START` only frames come:

```
[type: 1 byte][length: 1 byte][payload: length bytes]
```

**The most important rule: TCP knows no frame boundaries.** One read can return half a frame, three frames, or the end of one and the start of the next. So a client must never assume that a read holds exactly one frame. Two ways that both work:

1. **Byte by byte with a state machine** (`quest_core.c`, function `play()`): saves RAM and needs no buffer handling.

   ```
   state 0: type = byte;    if type == 0x00: out of step -> reconnect
            state = 1
   state 1: length = byte;  pos = 0
            state = (length == 0) ? done : 2
   state 2: payload[pos++] = byte
            if pos == length: done
   done:    handle the frame, state = 0
   ```

2. **Collect a buffer, take out whole frames** (`mini_client.py`, method `frames()`): a frame is there only once the buffer holds at least `2 + length` bytes; the rest stays for next time.

**Unknown types** are simply skipped by their length. That way new frame types (pacts, radio messages, ...) don't break old clients. This is a must, not a nice-to-have.

**Type 0x00** is never sent by the server. A client that reads 0x00 as a type has lost count and can't find its way back into the stream (there is no sync byte). Then: drop the connection and reconnect with the token.

### The frames one by one

| Type | Name | Payload | What the client does |
|---|---|---|---|
| 0x10 | `FIGURES` | `[id][kind][x][y]` × n | **Replace** the figure list, don't add to it. It is complete every tick and holds only what is visible in your own viewport. What is missing is not visible. |
| 0x11 | `STATUS` | `[field 0–7][text, at most 18 characters]` | Write the text in its place: field n in row 17 + n/2, column 0 (even n) or 20 (odd n). Only sent on change; everything else stays. Clear the field's 20 columns first. |
| 0x12 | `MSG` | text, at most 40 characters | Scroll the message rows 22–23 up by one, write the text into row 23. |
| 0x13 | `TILES` | `[x][y][tile]` × n | Change the cells in your copy of the map (the moon gates wander). Sent to everyone, even if the cell is not in your viewport. |
| 0x01 | `TICK` | `[counter]` | End of the tick: redraw **now**. The counter goes up by 1 (0 follows 255). If it jumps further, the client has fallen behind; the Atari then shows `BEHIND n` and carries on. |
| 0xFF | `TEXT` | – | text lines again from now on (end of the game). Not used in the prototype yet. |

Texts in `STATUS` and `MSG` are printable upper-case ASCII; the German texts (`--lang de`) write umlauts as `AE`, `OE`, `UE` (`ZURUECK`). The C64 has to convert them to screen codes (`scr()` in `clients/c64/platform.c`), the Atari to its internal codes (`internal()` in `clients/atari/platform.c`).

**Figure IDs and kinds:**

| ID | | Kind | |
|---|---|---|---|
| 1–4 | the players; ID = player number, your own figure is the one with ID = `player` from `START` | 1 | player |
| from 5 | guardians | 2 | orc |
| the last | the aether core | 3 | player away (connection lost) |
| | | 4 | aether core |
| | | 5 | skeleton |
| | | 6 | dragon |
| | | 7 | player with a bounty on their head: draw `!` instead of the number |
| | | 8 | aether phantom |

The client draws an unknown kind with a substitute character; it does not abort.

## Drawing

Redraw only on `TICK`, never in between: only then are the figures, status and map changes of a tick complete.

**1. Where am I?** Look for your own figure in `FIGURES` (ID = your player number). If it is missing, the hero has fallen and waits for the respawn: keep the last position.

**2. Compute the viewport.** The viewport is 20×17 cells; the player stands in cell 10, row 8. At the map edge the viewport stops:

```
ox = px - 10, at least 0, at most w - 20   (if w <= 20: ox = 0)
oy = py - 8,  at least 0, at most h - 17   (if h <= 17: oy = 0)
```

Use exactly this calculation: the server computes the same viewport to decide which figures to send. A client that computes it differently misses figures at the edge that are actually in its picture.

**3. Draw the map.** Each cell is two characters wide; 20 cells fill 40 columns. The client decides which characters a tile gets (decision 9). To start with, the ASCII substitutes from [`protocol.md`](protocol.md#tiles), doubled, are enough:

| ID | Tile | ASCII | | ID | Tile | ASCII |
|---|---|---|---|---|---|---|
| 0x00 | grass | `..` | | 0x05 | moon gate | `OO` |
| 0x01 | wall | `##` | | 0x06 | shrine | `++` |
| | | | | 0x07 | altar (the sealed core) | `%%` |
| 0x02 | swamp | `~~` | | 0x08–0x0B | home floor of house 1–4 | `::` |
| 0x03 | forest | `TT` | | other | unknown | `??` |
| 0x04 | mountain | `^^` | | | | |

Highlight your own home floor (0x08 + player number − 1): in colour, or inverse as on the Atari. That is where the core has to go.

**4. Figures on top.** First the core, then the others, so a carrier stands on top of the core (a carried core has the same position as its carrier). Players as figure + number (`@1`; carrying the core: `*1`), your own figure highlighted, a player who is away as number + `z`.

Your own graphics: the theme's tiles are in [`themes/aetheria/tiles.txt`](../themes/aetheria/tiles.txt) as readable pixel grids, 8 rows each, `X` = foreground, `o` = second colour, `.` = background, 8 or 16 pixels wide. 16-pixel tiles become two characters (left, right). [`tools/tiles2atari.py`](../tools/tiles2atari.py) turns them into the Atari font; for the C64, CPC and Apple II the script can serve as a template (reading the file is done by [`server/tiles.py`](../server/tiles.py)).

## Step 6: sending input

All the client sends are short text lines with CR LF:

| Line | When | What happens |
|---|---|---|
| `MOVE <U\|D\|L\|R>` | the joystick is pushed in a direction | the hero takes one step in that direction every tick until `MOVE N` comes |
| `MOVE N` | the joystick is let go | stand still |
| `STEP <U\|D\|L\|R>` | a key was pressed | exactly one step at the next tick |
| `KEY <c>` | one of the keys `P Y N X 1 2 3 4` was pressed | the server decides what it means: pact offer (`P` then `1`–`4`), yes/no, break, radio message |
| `FIRE` | the fire button was let go without a direction | yes to a pact offer |
| `FIRE <U\|D\|L\|R>` | fire held and the stick pushed | points at a house: pact offer, or with an ally a radio message |
| `FIRE HOLD` | fire held for 3 s without a direction | break the pact |
| `PING` | nothing sent for 5 s | nothing; only shows that the client is still there |
| `BYE` | the player quits | the figure disappears at once, no hold |

Walking into an enemy or a guardian attacks it; there is no separate command for that. While fire is held, the stick does not walk: the client sends `MOVE N` (if it was walking) and then `FIRE <dir>` once.

The client never needs to know what a key means in the game. That is decision 20: it keeps the clients small, and new rules need no client changes. What happened comes back as messages and status fields.

**Send `MOVE` only on change**, not on every pass of the main loop. The server treats more than 20 lines per tick as a flood and drops the connection.

**Why `STEP` for keys?** Most machines have no reliable "key released". If a client sends `MOVE D` on a key press and `MOVE N` right after it, both nearly always arrive within the same tick and the hero doesn't move at all (that was the case in the Atari client until 2026-11-28). The server keeps a `STEP` until the next tick. Holding a key with key repeat then simply gives several steps.

## Step 7: lost connections

| | Client | Server |
|---|---|---|
| after 5 s without a line of its own | sends `PING` | |
| after 20 s without a byte from the server | the connection counts as gone (the server sends every tick, 450 ms, otherwise) | |
| after 30 s without a line from the client | | the figure counts as away and is held for 60 s |
| after a lost connection | reconnect every 2 s, up to 30 times; append `- <TOKEN>` to `HELLO` | recognises the token, gives back the same figure, sends `MAP` and `START` again |
| after `BYE` | forget the token: next time you are a new player | the figure is gone at once |

The token is only valid while the server holds the figure. An expired or unknown token is not an error: the client simply becomes a new player.

## Testing your own client

Everything runs on one machine, with nothing but Python 3:

```sh
python3 server/quest_server.py --port 6549 --size 20 --web 0 --no-view   # your own test server, small map
python3 tools/mini_client.py --port 6549                                # for comparison: the reference client
python3 tools/mini_client.py --port 6549 --dump 30 --steps DDDRR        # without a terminal UI: the screen after 30 ticks
python3 tools/quest_bot.py --port 6549 --bots 2                         # opponents
python3 tools/quest_bot.py --port 6549 --check --ticks 20               # checks the server's protocol
```

Useful server options: `--log-input` (logs every line a client sends: the quickest way to see that your keys and joystick arrive), `--size 20` (smallest map, everything close), `--seed N` (another map), `--tick 1000` (slower, to read along), `--silence 3 --hold 5` (test lost connections quickly), `--data <folder>` (a war barometer of its own, so the test doesn't touch the real one), `--lang de` (German texts, to check your client copes with other texts).

What a new client should handle before it joins a game:

- [ ] handshake, map in arbitrarily small pieces, `START`
- [ ] frames that arrive split across two reads
- [ ] skip unknown frame types, unknown tiles as `??`
- [ ] viewport at the map edge: walk into all four corners
- [ ] `STATUS` and `MSG` in the right place, without leftovers of old texts
- [ ] `MOVE` only on change, `STEP` per key press, `PING` after 5 s
- [ ] stop and restart the server: the client reconnects by itself
- [ ] `ERR FULL`: start a fifth client; it shows the message and does not retry forever

## Where things are in the C clients

| Step | In `quest_core.c` | From `platform.c` |
|---|---|---|
| connect, handshake, map | `session()`, `get_line()`, `get_byte()`, `number()` | `plat_print()` for the connect screen |
| fetch bytes | `fill()` (fujinet-lib calls) | `plat_clock()` for the silence check |
| send | `send_line()` (PETSCII to ASCII on the C64) | – |
| read frames, input | `play()` | `plat_key()`, `plat_stick()`, `plat_fire()` |
| draw | `draw()`: the viewport, figures over tiles, only changed cells | `plat_cell()` draws one map cell |
| status and messages | `status_field()`, `message()` | `plat_text()`, `plat_divider()` |
| reconnect | `main()` | `plat_clock()` for the 2 s wait |

## What is coming

The protocol is a draft. Settled are the handshake, the map format, the frame layout and the frames above. Pacts and radio messages needed no new frames (decision 20); later rules may bring new frame types (0x14–0x7F) and new commands from the client. A client that skips unknown frames keeps working with newer servers; it just can't do the new things. Changes are in [`protocol.md`](protocol.md) and in the git history.

If you build a client: please put it in its own folder under `clients/<platform>/`, with a README like [`clients/atari/README.md`](../clients/atari/README.md).
