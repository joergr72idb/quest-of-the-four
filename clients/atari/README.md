# Atari XL/XE client (prototype)

C with cc65 + fujinet-lib, built with the Atari kit (`devkits/development-kit-atari-xl-and-fujinet`). Speaks Quest Protocol 1 ([`docs/protocol.md`](../../docs/protocol.md)) with the server prototype on TCP 6540.

- Loads the map once (up to 64×64 tile IDs, 4 KB), scrolls the 20×11 viewport itself, redraws once per `TICK` frame.
- Own characters for floor, wall, water, player and guardian (copied ROM font, `CHBAS`).
- **V** switches between the two layouts:
  - layout 1: one character per cell, 20 columns in the middle;
  - layout 2: two characters per cell, the full 40 columns.
- Joystick 1 or CTRL+arrow keys move; **Q** quits. Your own figure is shown inverse.

| Layout 2 (2 characters per cell) | Layout 1 (1 character per cell) |
|---|---|
| ![Layout 2](../../docs/screenshots/atari-layout2.png) | ![Layout 1](../../docs/screenshots/atari-layout1.png) |

Both at the same spot by the lake, in atari800 + FujiNet-PC, against the server prototype with two test bots.

## Build and run

The kit must be set up once (see its README: `tools/setup-linux.sh` or `tools/setup-macos.sh`). The Makefile finds it in `../../devkits/development-kit-atari-xl-and-fujinet` or next to this repo; `make DEV=/path/to/kit` points elsewhere.

```sh
python3 server/quest_server.py            # from the repo root, in its own terminal
cd clients/atari
make                                      # quest.xex for 127.0.0.1:6540
make run                                  # FujiNet-PC boots quest.xex in atari800 (joystick = cursor keys + Space)
make shot KEYS='wait 500; joy up 200; key V; wait 100'   # headless, last frame -> build/shot.png
make SERVER=192.168.17.138                # for a real Atari: the server's LAN address
```

On a real Atari with FujiNet: copy `quest.xex` to the SD card (or a TNFS server) and boot it from drive slot 1.

`make run` and `make shot` use the kit's ports 9997/8000 and stop with the reason if they are taken (e.g. by the Blues BBS); `NETSIO_PORT=9996 WEB_PORT=8002` picks others.

Built with `-t atari`, not `-t atarixl`: fujinet-lib calls the OS SIO vector, which the atarixl runtime switches out.
