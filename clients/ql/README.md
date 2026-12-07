# Sinclair QL client

C with C68, built with the QL kit ([development-kit-ql-and-fujinet](https://github.com/joergr72idb/development-kit-ql-and-fujinet): xtc68 + C68, sQLux). The network goes through the QDOS device driver of [fujinet-ql](https://github.com/joergr72idb/fujinet-ql) (`n1_`–`n8_`): [`fujinet-network.h`](fujinet-network.h) and [`network.c`](network.c) offer fujinet-lib's calls on top of it, so the shared [`../common/quest_core.c`](../common/quest_core.c) runs unchanged. [`platform.c`](platform.c) holds what is QL-specific.

FujiNet for the QL is being built emulator first (phase 1: FujiBus over ser2 to FujiNet-PC; the real interface is planned for the ROM port). See [Limitations](#limitations): fujinet-ql and the QL kit are not public yet.

## What you see

- Mode 4 (512×256, black, red, green, white). The game is a 480×250 window at 16,3 with `CSIZE 2,0`: 12×10 pixels per character, 40×24 like the other clients, plus a spare row so that text in the last column of row 23 never scrolls the window.
- The map uses the same tiles as the Atari, C64 and CPC (`themes/aetheria/tiles.txt` → `tiles.h`), widened from 8 to 12 pixels and drawn straight into screen memory: a map cell is 24 pixels, three whole words per line.
- Landscape is green, stone is white, the dragon, the core, the altar and other houses' home floors are red.
- The QL has no yellow: your own hero and your home floor are white, house QL's colour. Your own hero is inverse.
- The server has four houses for four machines (`HOUSE_OF` in `server/game.py`); the QL is a guest: it takes the first free seat and appears there as house SINCLAIR (`guests` in the theme).

## Controls

- **Cursor keys:** hold to keep walking (`KEYROW`); every press is also one step. **SPACE** is fire. **Q** quits.
- **Pacts and radio:** the keys `P Y N X 1-4`. SPACE + a cursor key points at a house (see the [rules](../../docs/rules.md#pacts)).

## Build and run

Needs the QL kit and fujinet-ql next to this repo (`DEV=`, `FNQL=` for other places), and FujiNet-PC built once (`fujinet-ql/tools/fujinet-pc.sh build`).

```sh
cd clients/ql
make                                      # build/ql/quest for the server 127.0.0.1:6540
make run                                  # play: server + 3 bots, FujiNet-PC, the driver, sQLux in a window
make shot KEYS='wait 650; shot game; key RIGHT; wait 60; shot moved'
                                          # headless match: server + 3 bots (unless one is already
                                          # running on 6540), FujiNet-PC, the driver, sQLux
                                          # -> build/shot-*.png, build/logs/server.log
```

On the QL, with `build/ql` as `WIN1_` (the shot does exactly this):

```basic
a=RESPR(2048): LBYTES win1_fndrv_bin,a: CALL a
EXEC win1_fnsrv
EXEC_W win1_quest
```

`fndrv` (from version 2) also counts the 50 Hz poll interrupts: that is the client's clock.

Tested in the emulator only (2026-12-05): connect, map download, status, messages, divider, walking (`STEP R`, `MOVE R`/`MOVE N` from a held key), `KEY X`, `FIRE`. The map (4 KB) takes about 7 s: ser2 at 9600 baud is the limit of phase 1.

## Limitations

- **Others cannot build it yet**: it needs [fujinet-ql](https://github.com/joergr72idb/fujinet-ql)
  (the QDOS driver `fndrv` and the helper job `fnsrv`) and the QL kit, and both repositories are
  private for now. The links above only work for people with access.
- **Emulator only** (sQLux, 2026-12-05). There is no FujiNet hardware for the QL yet: phase 1 runs
  FujiBus over the QL's ser2 to FujiNet-PC, the real interface (ROM port) is still being designed.
- **Slow network**: ser2 at 9600 baud. The map (4 KB) takes about 7 s, and busy moments in the game
  (many figures moving) arrive later than on the other clients.
- **Four colours**: mode 4 has black, red, green and white only. Houses are told apart by their
  number, not their colour; the QL has no yellow, so your own hero and home floor are white.
- **No house of its own**: like every guest it needs a free seat, so it cannot join when four
  machines already play.
- **The screenshot** in the main README is from before the guest names: it still says AMSTRAD
  (the seat it took) instead of SINCLAIR.
