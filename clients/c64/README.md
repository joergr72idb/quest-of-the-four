# C64 client

C with cc65 + fujinet-lib (≥ 5.1.1), built with the C64 kit (`devkits/development-kit-c64-and-fujinet`). The FujiNet is network device 16 on the IEC bus. The protocol and game flow are the shared [`../common/quest_core.c`](../common/quest_core.c); [`platform.c`](platform.c) holds what is C64-specific.

![The C64 client](../../docs/screenshots/c64.png)

In VICE + FujiNet-PC, against the server with two test bots (2026-11-28).

## What you see

- The same map characters as on the Atari (`themes/aetheria/tiles.txt` → `tiles.h`), in a RAM copy of the character ROM.
- Unlike the Atari, every cell has its own colour: green grass, cyan moon gates, yellow shrines, a purple altar, and every house's home floor and heroes in the house colour (Atari red, Commodore blue, Apple green, Amstrad yellow).
- Your own hero and home floor are inverse as well.

How the memory is laid out:

- The program is linked below `$C000` (`__HIMEM__`), and the VIC looks at bank 3: the screen is at `$C000` and the font at `$C800`.
- The C stack lives under the BASIC ROM, which cc65 switches off. That is why `plat_init()` puts `$01` back to the value it had after reading the character ROM.

## Controls

- **Joystick in port 2:** hold it to keep walking. **Cursor keys:** one step per press. **Q** quits.
- **Pacts and radio:** the keys `P Y N X 1-4`. Fire + direction points at a house, fire alone accepts an offer, and fire held 3 s breaks the pact (see the [rules](../../docs/rules.md#pacts)).

## Build and run

```sh
cd clients/c64
make                                      # quest.prg + quest.d64 for the server 127.0.0.1:6540 (the same computer)
make run                                  # the kit's VICE + FujiNet-PC with quest.prg
make shot KEYS='wait 900; joy down 60'    # headless, last frame -> build/shot.png, text -> build/shot.txt
```

On a real C64 with FujiNet: mount `quest.d64` in slot 1 (drive 8), switch the C64 off and on, then `LOAD"QUEST",8` and `RUN` (the FujiNet keeps the disk mounted; the ← key in CONFIG did not boot it on real hardware). In the text dump of `make shot` the letters come out in lower case; that is the dump tool reading the other C64 character set. The picture is right.

Tested in the emulator (2026-11-28): connect, map, status, messages, held joystick, cursor keys as `STEP`, fire + direction (a pact was made), `KEY`. On real hardware (2026-12-14): a C64C with a self-built FujiNet IEC board (LOLIN D32 Pro, image and guide in the [C64 kit](https://github.com/joergr72idb/development-kit-c64-and-fujinet/blob/main/docs/hardware.md)), `quest.d64` from a TNFS server in the LAN: connected, map loaded, played against three bots.
