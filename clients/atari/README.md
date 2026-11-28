# Atari XL/XE client (prototype)

C with cc65 + fujinet-lib, built with the Atari kit. The source is commented as an example for other clients: each part is tagged `[PROTOCOL]` (port it as it is) or `[ATARI]` (replace it); see [`docs/client-guide.md`](../../docs/client-guide.md) (`devkits/development-kit-atari-xl-and-fujinet`). Speaks Quest Protocol 1 ([`docs/protocol.md`](../../docs/protocol.md)) with the server prototype on TCP 6540.

- Loads the map once (up to 64×64 tile IDs, 4 KB), scrolls the 20×17 viewport itself (rows 0–16; status in rows 17–20, messages in 22–23), redraws once per `TICK` frame.
- Own characters generated from `themes/aetheria/tiles.txt` by `tools/tiles2atari.py` (`make THEME=...`): all tiles, the hero (with and without the core), orc, skeleton, dragon, the core. The text screen has one colour, so your own home floor is shown inverse instead of in the house colour.
- Rows 17-20 show the eight status fields the server sends (`STATUS` frame: HP, rune, compass to the core, moons, wins); rows 22-23 the messages.
- Each cell is two characters wide, so the viewport fills the 40 columns (decision 11 in [`docs/protocol.md`](../../docs/protocol.md); one character per cell was tried and dropped).
- Joystick 1 (held: keeps walking, `MOVE`) or CTRL+arrow keys (one step per press, `STEP`); **Q** quits.
- Pacts and radio messages ([rules](../../docs/rules.md#pacts)): keys `P Y N X 1-4` go to the server as `KEY <c>`; fire + direction as `FIRE <dir>`, fire alone as `FIRE`, fire held 3 s as `FIRE HOLD`. A traitor with a bounty is drawn with `!`, phantoms and the altar with their own characters. Your own figure is shown inverse.
- Disconnects (decisions 14–16): sends `PING` after 5 s without a line, treats 10 s without data as a lost connection, then reconnects by itself every 2 s for about a minute with the token from `START` and gets its figure back. A player who is away is shown as number + `z`.

![The client with rules v1](../../docs/screenshots/atari-rules.png)

In atari800 + FujiNet-PC, against the server prototype with two test bots.

## Build and run

The kit must be set up once (see its README: `tools/setup-linux.sh` or `tools/setup-macos.sh`). The Makefile finds it in `../../devkits/development-kit-atari-xl-and-fujinet` or next to this repo; `make DEV=/path/to/kit` points elsewhere.

```sh
python3 server/quest_server.py            # from the repo root, in its own terminal
cd clients/atari
make                                      # quest.xex for 127.0.0.1:6540
make run                                  # FujiNet-PC boots quest.xex in atari800 (joystick = cursor keys + Space)
make shot KEYS='wait 500; joy up 200; wait 100'   # headless, last frame -> build/shot.png
make SERVER=192.168.17.138                # for a real Atari: the server's LAN address
```

On a real Atari with FujiNet: copy `quest.xex` to the SD card (or a TNFS server) and boot it from drive slot 1.

`make run` and `make shot` use the kit's ports 9997/8000 and stop with the reason if they are taken (e.g. by the Blues BBS); `NETSIO_PORT=9996 WEB_PORT=8002` picks others.

Built with `-t atari`, not `-t atarixl`: fujinet-lib calls the OS SIO vector, which the atarixl runtime switches out.
