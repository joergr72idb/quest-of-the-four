# The shared part of the retro clients

`quest_core.c` is the protocol and game flow of all four clients (`../atari`, `../c64`, `../apple2`, `../cpc`):

- **Connecting:** `HELLO`, the map, `START`.
- **The match:** the frame parser, figures, the status bar, messages and the map with its viewport.
- **Input:** `MOVE`/`STEP`/`KEY`/`FIRE`.
- **Keeping the connection:** `PING`, and reconnecting with the token.

It uses fujinet-lib's network calls (`network_init`, `network_open`, `network_status`, `network_read_nb`, `network_write`, `network_close`):

- **Atari, C64, Apple II:** FujiNet's [fujinet-lib](https://github.com/FujiNetWIFI/fujinet-lib), from each kit.
- **CPC + M4:** [fujinet-network-cpc](https://github.com/joergr72idb/fujinet-network-cpc) (in this repo: `lib/fujinet-network-cpc`), the same calls on the M4.

Everything that differs per machine is in each client's `platform.c` and `platform.h`: screen, characters, colours, joystick, keyboard and a clock. The interface is [`quest_platform.h`](quest_platform.h), with a comment on every function. Each client's Makefile compiles `quest_core.c` together with its own `platform.c`.

| Client | Screen | Map graphics | Colours |
|---|---|---|---|
| [Atari XL/XE](../atari) | GRAPHICS 0, screen memory | the theme's tiles in a RAM font (`tiles.txt` → `tiles.h`) | one; your own hero and home floor inverse |
| [C64](../c64) | screen at `$C000`, VIC bank 3 | the same `tiles.h`, plus inverse copies | colour RAM: every tile and every house in its own colour |
| [Apple IIe](../apple2) | 40-column text page 1 | ASCII substitutes from the protocol, MouseText for walls, altar, divider | none; your own hero and home floor inverse |
| [CPC](../cpc) | mode 1 through the firmware | the same `tiles.h` as user-defined characters | 4 pens: black, white, green, yellow |

## A client for another machine

You need a `platform.c` and a `platform.h` with the functions and defines from `quest_platform.h`, and a Makefile. Start with the ASCII substitutes, as the Apple II does: every function has a working model in the four clients here. [docs/client-guide.md](../../docs/client-guide.md) explains the protocol behind the core, step by step.

Things the four ports ran into, so you don't have to:

- **The clock.** The core needs a clock for `PING`, for noticing a dead connection, and for holding fire. The Apple II has no timer, so it counts vertical blanks while it polls, and that clock runs slow when the program is busy. For that reason the core also sends `PING` after a set number of `TICK` frames.
- **The C64:** cc65 stores string literals in PETSCII. The core converts lines on the wire (`PLAT_PETSCII`), and `scr()` in the C64's `platform.c` shows both PETSCII and ASCII.
- **The C64's memory port `$01`:** after reading the character ROM, put `$01` back to the value it had, not to the KERNAL's `$37`. cc65's startup switches the BASIC ROM off, and the C stack lives in the RAM below it.
- **The CPC:** the firmware types X and Z for the joystick's fire buttons, and X would break your pact. `plat_init()` maps them to unused codes.
- **Slow buses:** on the Atari every poll of the FujiNet is an SIO transaction of about 18 ms. `PLAT_POLL_GAP` in its `platform.h` makes the core ask at most every 2 frames, which leaves more time for input and drawing.
- **Slow screens:** the core remembers what each map cell shows and only redraws the ones that changed. With that, the CPC kept up with the 600 ms tick of the time while scrolling (the tick is 450 ms since).
