# Quest of the Four - TI-99/4A client (32K card, TIPI)

C client for the TI-99/4A with 32 KB of extra memory and a [TIPI](https://github.com/jedimatt42/tipi) (a Raspberry Pi
on the TI), on the shared core `../common/quest_core.c`. Built with the TI kit (`development-kit-ti99-4a-and-tipi`: GCC for
the TMS9900, libti99ALL, MAME, TIPI's service) and the network layer `fujinet-network-ti99-4a`, both next to this
repository. The program is about 12 KB in two EA5 files, `QUEST1` and `QUEST2`, with 6.7 KB of variables.

**Network:** there is no FujiNet for the TI, so `fujinet-network-ti99-4a` offers fujinet-lib's network calls on top of the
TIPI's TCP messages, as the CPC client does on the M4. With that library's plugin on the TIPI a lost connection is seen at
once; without it after 10 to 20 seconds. Both ways the client then reconnects and gets its hero back.

**Screen:** the video chip's bitmap mode. Map tiles and figures are patterns, each with its own colours, so a map cell is
two bytes. Text is 40 columns in the console's own 6-pixel font. 32 characters hold **16 of the 20 viewport columns**; at
the edges of the map the window follows the hero. Your own hero and your home floor are inverse.

**Input**

| | Joystick 1 | Keyboard |
|---|---|---|
| walk | hold a direction | FCTN + E, S, D, X (the arrow keys): one step, held down they repeat |
| fire | button | SPACE; with E, S, D or X it points at a house |
| pacts, radio | | P, Y, N, X, 1-4 |
| quit | | Q |

**ALPHA LOCK must be up** for the joystick: on the TI-99/4A it blocks "up" otherwise.

![The TI-99/4A client in MAME](../../docs/screenshots/ti99.png)

## Build and run

```sh
python3 server/quest_server.py      # in the root of this repository, first
cd clients/ti99
make                                # QUEST1 and QUEST2 for 127.0.0.1:6540
make SERVER=192.168.1.10            # another server; for a real TI: the server's LAN address
make run                            # MAME with a TIPI in a window, the game starts by itself
make shot KEYS='joy left; wait 500ms'   # without a window: last screen -> build/shot.png
```

On a real TI: build with `SERVER=`, copy both files to the TIPI's disk and type in TI BASIC:

```
CALL TIPI("TIPI.QUEST1")
```

## Limitations

- **Tested in the emulator only** (MAME, NTSC console, 2026-12-31), not on a real TI with a TIPI.
- **16 of 20 viewport columns**, see above.
- **Speed**, measured in MAME at the TI's real speed: 0.3 s for a tick in which every map cell changes; a tick is 0.45 s.
- **No house of its own**: the TI is a guest like the QL (`"TI99": "TEXAS"` in the theme) and takes the first free seat.
- The clock counts the video chip's pictures as 50 a second (PAL); on an NTSC console waiting times are a sixth shorter.
- No sound.
