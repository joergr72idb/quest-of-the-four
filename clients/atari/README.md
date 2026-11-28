# Atari XL/XE client

C with cc65 + fujinet-lib, built with the Atari kit (`devkits/development-kit-atari-xl-and-fujinet`). It speaks Quest Protocol 1 ([`docs/protocol.md`](../../docs/protocol.md)) with the server on TCP 6540. The protocol and game flow are the shared [`../common/quest_core.c`](../common/quest_core.c); [`platform.c`](platform.c) holds what is Atari-specific: screen memory, the font, the joystick, the keyboard and the clock.

![The Atari client](../../docs/screenshots/atari.png)

In atari800 + FujiNet-PC, against the server with two test bots (rules v2).

## What you see

- The map's viewport is 20×17 cells, two characters per cell (rows 0–16).
- Below it are the eight status fields the server sends (rows 17–20) and the last two messages (rows 22–23).
- The map uses our own characters, generated from `themes/aetheria/tiles.txt` by `tools/tiles2atari.py` (`make THEME=...`).
- GRAPHICS 0 has one colour, so your own hero and home floor are drawn inverse.
- Other heroes show their player number. A traitor with a bounty shows `!` instead of the number, and a player whose connection dropped shows the number + `z`.

## Controls

- **Joystick 1:** hold it to keep walking (`MOVE`). **CTRL+arrow keys:** one step per press (`STEP`). **Q** quits.
- **Pacts and radio** ([rules](../../docs/rules.md#pacts)):
  - The keys `P Y N X 1-4` go to the server as `KEY <c>`.
  - Fire + direction goes as `FIRE <dir>`, fire alone as `FIRE`, and fire held 3 s as `FIRE HOLD`.
- **Lost connection:** the client reconnects by itself every 2 s for about a minute and gets its figure back.

## Build and run

The kit must be set up once (see its README: `tools/setup-linux.sh` or `tools/setup-macos.sh`). The Makefile finds it in `../../devkits/development-kit-atari-xl-and-fujinet` or next to this repo; `make DEV=/path/to/kit` points elsewhere.

```sh
python3 server/quest_server.py            # from the repo root, in its own terminal
cd clients/atari
make                                      # quest.xex for the server 192.168.17.158:6540 (this machine)
make run                                  # FujiNet-PC boots quest.xex in atari800 (joystick = cursor keys + Space)
make shot KEYS='wait 500; joy up 200'     # headless, last frame -> build/shot.png
make SERVER=10.0.0.5 PORT=6540            # another server
```

On a real Atari with FujiNet, copy `quest.xex` to the SD card (or a TNFS server) and boot it from drive slot 1.

`make run` and `make shot` use the kit's ports 9997/8000 and stop with the reason if they are taken (e.g. by the Blues BBS); `NETSIO_PORT=9996 WEB_PORT=8002` picks others.

Built with `-t atari`, not `-t atarixl`: fujinet-lib calls the OS SIO vector, which the atarixl runtime switches out.
