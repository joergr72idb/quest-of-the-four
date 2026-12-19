# Quest of the Four - Commodore Amiga client

C with vbcc, built with the Amiga kit (`development-kit-amiga-and-fujinet`: vbcc + NDK 3.2, FS-UAE,
FujiNet on the serial port). The network goes through the kit's `lib/fujinet`: fujinet-lib's calls
as FujiBus packets on the serial port to an RS232 FujiNet (FujiNet-PC in the emulator), so the shared
[`../common/quest_core.c`](../common/quest_core.c) runs unchanged. [`platform.c`](platform.c) holds
what is Amiga-specific.

See [Limitations](#limitations): the Amiga kit is not public yet.

![Quest of the Four on the Amiga](../../docs/screenshots/amiga.png)

## What you see

- Its own screen: 320x200 low resolution in 16 colours (4 bit planes), 40x25 cells of 8x8 pixels.
  The client writes the bytes into the bit planes itself.
- The map uses the Atari ST client's colour tiles (`tools/tiles2st.py` → `build/tiles.h`), the STE
  set: the STE and the Amiga both have 16 levels per colour channel, so the palette carries over
  exactly (only the bit order of the palette words differs).
- Text comes from the system font (topaz 8, `GfxBase->DefaultFont`).
- The server has four houses for four machines (`HOUSE_OF` in `server/game.py`); the Amiga is a
  guest: it takes the first free seat and appears there as house AMIGA (`guests` in the theme).

## Controls

- **Joystick in port 2** (the game port), fire = pact answers and radio messages, as on the other
  clients. **Cursor keys:** one step per press. **Q** quits.
- **Pacts and radio:** the keys `P Y N X 1-4` (see the [rules](../../docs/rules.md#pacts)).

## Build and run

Needs the Amiga kit next to this repository (`DEV=` for another place), set up once with its
`tools/setup-linux.sh`.

```sh
cd clients/amiga
make                                      # build/quest for the server 127.0.0.1:6540
make run                                  # play: server + 3 bots (unless one runs on 6540), FujiNet-PC,
                                          # FS-UAE in a window with the AROS ROM, quest starts by itself
make shot SHOT_MS=40000 KEYS='wait 25000ms; key LEFT; wait 700ms; key LEFT'
                                          # the same headless -> build/shot.png, build/shot.txt,
                                          # build/logs/server.log, build/logs/line.log (the FujiBus bytes)
make adf                                  # build/quest.adf: a bootable floppy for a real Amiga or a Gotek
```

The kit's `KICKSTART=/path/to/kick.rom` works too (your own ROM, never in git).

Only Kickstart 1.2+ calls (`OpenScreen`, `OpenWindow`, `LoadRGB4`, `DateStamp`), so it should run
on an A500 with Kickstart 1.3 as well as with AROS. The clock is `DateStamp` (50 ticks a second).

Tested in the emulator only (2026-12-19, FS-UAE with the AROS ROM): connect, map download, status,
messages, divider, walking with the cursor keys and with the joystick in port 2 (the kit's `joy` key
script command).

## A real Amiga

1. `make adf SERVER=<the server's address>` and write `build/quest.adf` to a floppy (or copy it to
   a Gotek), or copy `build/quest` to the Amiga's hard disk.
2. An RS232 FujiNet on the Amiga's serial port (19200 baud, 8N1).
3. Start `quest`.

Not tested on a real Amiga yet.

## Limitations

- **Others cannot build it yet:** the Amiga kit is private for now.
- `lib/fujinet` is GPL-3.0, like this repository.
- Not tested yet: a real Kickstart, a real Amiga.
