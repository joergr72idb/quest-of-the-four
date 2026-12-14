# Quest of the Four - Atari ST client

C client for the Atari ST (520/1040 ST, STE; colour monitor, low resolution), on the shared core
`../common/quest_core.c`. Built with the Atari ST development kit
(`development-kit-atari-st-and-sting`: GCC for m68k-atari-mintelf, Hatari + EmuTOS) next to this
repository.

**Network:** the ST has no FujiNet. Two ways, same client, same core:

- **Serial bridge** (default, `make`): the client talks over the ST's **serial port** (RS-232, 19200
  baud 8N1, no handshake) to `tools/st_bridge.py` on a PC, which makes the TCP connection to the
  server. The bytes on the cable are small frames (open, data, close - see `fujinet-network.h`).
- **STinG** (`make NET=sting`, `network_sting.c`): the client uses STinG, the TCP/IP stack for TOS,
  through its API (DNS names work too). In Hatari STinG talks SLIP over the serial port to the
  Atari ST kit's SLIP bridge (`slipbridge`, libslirp). On a real ST any STinG setup works: the
  serial port to a PC, or another STinG network driver. STinG is Pure C code (16-bit arguments,
  may change d2/a2): every call goes through `stcall.S`.

**Screen:** 40x25 cells of 8x8 pixels in 16 colours. The theme's tiles get their own colours:
`tools/tiles2st.py` makes the palettes and the glyphs from `tiles.txt` and `theme.json`. It searches
the 10 free palette slots for the smallest visible error (CIELAB, weighted by screen area), keeping
each tile's contrast between ink and background. There are two palettes: the ST has 8 levels per
channel, the STE (TT, Falcon) 16; the client picks one from the `_MCH` cookie. Text uses the
system's 8x8 font.

**Input:** joystick in the joystick port (the IKBD's joystick reports), fire = pact answers and
radio messages like on the other clients; the keyboard's arrow keys walk one step per press;
Q quits, P/Y/N/X and 1-4 as on the other clients.

## Build and run

```sh
python3 server/quest_server.py                  # in the root of this repository, first
cd clients/atarist
make                                            # build/QUEST.TOS for 127.0.0.1:6540
make run                                        # the bridge + Hatari in a window, QUEST.TOS starts by itself
make shot SECONDS=25 KEYS='80 80 77'            # no window: screenshot -> build/shot.png (keys = ST scan codes)
```

**With STinG** (the kit needs STinG once: `tools/setup-linux.sh sting` in the kit):

```sh
make NET=sting                                  # build-sting/QUEST.TOS for 10.0.2.2:6540 (= this PC, seen from the ST)
make NET=sting run                              # the kit's SLIP bridge + Hatari booting STinG, QUEST.TOS starts by itself
make NET=sting shot SECONDS=40 KEYS='77 77'     # no window -> build-sting/shot.png
```

Drive C is then the kit's STinG disk (`AUTO\STING.PRG`, `STING\` with the kit's `SLIP.STX`) plus
`QUEST.TOS`. Tested 2026-12-14 in Hatari: join, map, status, walking with the arrow keys.

An STE: `make run MACHINE=ste TOS=.../etos256uk.img` (Hatari runs an STE only with a TOS that
reports 1.06 or newer; the kit's 192 KB EmuTOS reports 1.04).

In `make run` the cursor keys and right Ctrl are the joystick (Hatari `--joystick 1`).
`echo "hatari-shortcut screenshot" > build/hatari.fifo` saves a picture of the running window.

## A real ST

1. Copy `build/QUEST.TOS` to the ST (floppy, hard disk, SD adapter).
2. Connect the ST's serial port to the PC: a null-modem cable, or a USB-serial adapter with a null modem.
3. On the PC: `python3 tools/st_bridge.py --device /dev/ttyUSB0` (19200 baud).
4. Start `QUEST.TOS`. The server address is the one built in (`make SERVER=... PORT=...`), seen from the PC.

Not tested on a real ST yet (2026-12-07, emulator only: join, map, colours, walking with keys and joystick).

**With STinG on a real ST:** set up STinG (e.g. the kit's `build/stingdisk` on drive C, with the kit's
`slipbridge --tty /dev/ttyUSB0` on the PC), build with `make NET=sting SERVER=<server as the ST sees
it>` and copy `build-sting/QUEST.TOS`. Not tested on hardware yet.
