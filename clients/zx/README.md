# Quest of the Four - ZX Spectrum client (48K, Spectranet)

C client for the ZX Spectrum 48K and later models, on the shared core `../common/quest_core.c`.
Built with the Spectrum kit (`development-kit-zx-spectrum-and-spectranet`: z88dk, Fuse with the
Spectranet emulated) and the network layer [fujinet-network-zx-spectrum](https://github.com/joergr72idb/fujinet-network-zx-spectrum) next to this repository. The
program is about 24 KB and loads from tape (`quest.tap`) to $8000.

**Network:** a Spectranet board (W5100 Ethernet). There is no FujiNet for the Spectrum, so
`fujinet-network-zx-spectrum` offers fujinet-lib's network calls (`network_open`, `network_read_nb`, ...)
on top of the Spectranet's socket API, as `fujinet-network-cpc` does on the M4. The core stays
the same as on the FujiNet machines. The Spectranet must be configured (IP, gateway, DNS) in its
NMI menu; the kit does this for the emulator.

**Screen:** the bitmap. Text uses a 6-pixel font made at start from the ROM font, so 40 columns
fit as on the other clients. A map cell is 8x8 pixels with its own attribute colours, so the
Spectrum shows **16 of the 20 viewport columns**: 32 character columns are not enough
for 20 cells of two characters. The 16 columns follow your hero, so it stays in the picture at the
left and right edge of the map too. Your own hero and your home floor are drawn inverse.

**Input:** cursor keys 5-8 (with or without CAPS SHIFT) walk one step; Q quits; P/Y/N/X and
1-4 as on the other clients. A Kempston joystick is used if one answers (fire = its button).
Without one, SPACE is fire: while SPACE is held, the cursor keys give the direction to fire at
instead of walking.

![The ZX Spectrum client in Fuse](../../docs/screenshots/zx.png)

## Build and run

```sh
python3 server/quest_server.py      # in the root of this repository, first
cd clients/zx
make                                # quest.tap for 127.0.0.1:6540
make SERVER=192.168.1.10            # another server; for a real Spectrum: the server's LAN address
make run                            # Fuse with the Spectranet in a window, the tape loads by itself
make shot KEYS='key 8; wait 40'     # without a window: last screen -> build/shot.png
```

On a real Spectrum: load `quest.tap` from tape or a tape-image loader (DivMMC and the like). The
Spectranet can also load from a TNFS server; that path is not tried yet.

## Limitations

- **Tested in the emulator only** (Fuse 1.6.0 with the kit's patch, 48K + Spectranet, 2026-12-08):
  connect, map, walking, status, messages, against the server with three bots. Not yet on a real
  Spectrum with a real Spectranet.
- **16 of 20 viewport columns**: four columns of the server's view are not shown, normally two on
  each side.
- **Two colours per 8x8 cell** (the Spectrum's attributes): every map cell is one glyph with one
  ink and one paper colour, so a hero standing on a tile hides the tile's colour.
- **No house of its own**: the Spectrum is a guest like the QL (`"ZX": "SINCLAIR"` in the theme)
  and takes the first free seat.
- **The Kempston is untested**, and so is the Spectrum 128/+2/+3 (they should work in 48K mode).
- **Keys step one at a time**, at the ROM's key repeat rate.
