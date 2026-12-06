# Schneider/Amstrad CPC client

C with SDCC, built with the CPC kit (`devkits/development-kit-cpc-and-m4`) and the M4 board's network through [fujinet-network-cpc](../../lib/fujinet-network-cpc), which offers the same calls as fujinet-lib. The protocol and game flow are the shared [`../common/quest_core.c`](../common/quest_core.c); [`platform.c`](platform.c) holds what is CPC-specific, all through the firmware.

![The CPC client](../../docs/screenshots/cpc.png)

In CPCSyntaxError with M4 emulation, against the server with two test bots, after walking 15 cells east (2026-11-28).

## What you see

- Mode 1: 40 columns and 4 pens (black, bright white, green, bright yellow).
- The map uses the same characters as the Atari and C64 (`themes/aetheria/tiles.txt` → `tiles.h`), as user-defined characters `&C0`–`&DF`.
- Landscape is green and stone is white.
- Your own hero, your home floor, the core, shrines and the altar are yellow, house Amstrad's colour. Your own hero is inverse.

The firmware draws slowly, so the core redraws only the cells that changed. With that, the client kept up with the 600 ms tick of the time (the tick is 450 ms since) while walking (no `BEHIND` in the test).

## Controls

- **Joystick 0:** hold it to keep walking. **Cursor keys:** one step per press. In the emulator the cursor keys are joystick 0. **Q** quits.
- **Pacts and radio:** the keys `P Y N X 1-4`. Fire + direction points at a house (see the [rules](../../docs/rules.md#pacts)).
- The firmware would type X and Z for the joystick's fire buttons, and X would break your pact. `plat_init()` maps them to unused codes, as retro-game-battle's CPC client does.

## Build and run

```sh
cd clients/cpc
make                                      # QUEST.BIN + quest.dsk for the server 127.0.0.1:6540 (the same computer)
make run                                  # copies QUEST.BIN to the emulated M4's SD card, opens the emulator: RUN"QUEST"
make shot KEYS='wait 800; joy right 300'  # headless in real time, screenshot -> build/shot.png
```

On a real CPC with M4: copy `QUEST.BIN` to the M4's SD card and `RUN"QUEST"`.

On a real Schneider CPC 6128 with an M4 board (firmware 2.0.8) on 2026-12-06: connected and played (needs the CPC kit from 8c12d10 on, which counts the real M4's answer to the connect command correctly). Tested in the emulator (2026-11-28): connect, map, status, messages, joystick, `KEY P` + `KEY 2` (a pact offer), scrolling while walking. The kit's test tool sends the joystick as quick taps of the cursor keys, so the test log shows `MOVE R` / `MOVE N` alternating. A real joystick held down sends one `MOVE`.
