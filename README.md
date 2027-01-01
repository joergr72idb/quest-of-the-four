# Quest of the Four

> **Made with AI:** most of this project was built together with Claude, Anthropic's AI assistant:
> much of the code, the documentation and the texts. The idea, the testing and the decisions about
> what goes in are mine. If you'd rather not spend your time on AI-assisted work, that's completely
> fine - thanks for stopping by!

A 4-player network game for retro computers (Atari XL/XE, C64, CPC, Apple IIe, Atari ST, IBM PC/AT, Sinclair QL, ZX Spectrum, Commodore Amiga, TI-99/4A; PDP-11 and CP/M planned), built on `retro-game-battle` and the FujiNet/M4 devkits.

Status: playable prototype (2026-11-28). Server with rules v2 (everything from the concept paper's section 3: pacts, betrayal, bounty, radio messages, phantoms; plus the sealed core and the siege), clients for the Atari XL/XE, C64, Apple IIe and CPC (one shared C core, tested in the emulators; the Atari and CPC clients also on real hardware, 2026-12-06, the C64 client on 2026-12-14) the Atari ST (2026-12-07, Hatari, over a serial bridge, and since 2026-12-14 also over STinG, the TCP/IP stack for TOS: [`clients/atarist`](clients/atarist/README.md)), the IBM PC/AT with CGA (2026-12-08, 86Box, FujiNet on COM1, and since 2026-12-30 on a real ThinkPad: [`clients/dos`](clients/dos/README.md)), the Sinclair QL (2026-12-05, sQLux, through the network driver [fujinet-ql](https://github.com/joergr72idb/fujinet-ql): [`clients/ql`](clients/ql/README.md)), the ZX Spectrum 48K with a Spectranet (2026-12-08, Fuse: [`clients/zx`](clients/zx/README.md)), the Commodore Amiga (2026-12-19, FS-UAE, FujiNet on the serial port, with the Amiga kit: [`clients/amiga`](clients/amiga/README.md)) and the TI-99/4A with 32K and a TIPI (2026-12-31, MAME: [`clients/ti99`](clients/ti99/README.md)), Python bots, two browser screens.

**On real hardware:** an Atari 800XL with FujiNet, the client loaded from a TNFS server in the LAN, a Schneider CPC 6128 with an M4 board (the client uploaded through the M4's web interface), and a C64C with a self-built FujiNet IEC board (a LOLIN D32 Pro flashed with the image from the [C64 kit](https://github.com/joergr72idb/development-kit-c64-and-fujinet/blob/main/docs/hardware.md), `quest.d64` from the TNFS server), all playing against the server on another computer:

<img src="docs/screenshots/atari-800xl-real.jpg" width="32%" alt="Quest of the Four on a real Atari 800XL">
<img src="docs/screenshots/cpc6128-m4-real.jpg" width="32%" alt="Quest of the Four on a real Schneider CPC 6128 with an M4 board">
<img src="docs/screenshots/c64-real.jpg" width="32%" alt="Quest of the Four on a real C64C with a FujiNet IEC board">

**The first match with four real machines at once** (2026-12-30): an Atari 130XE (a SECAM model, so its colours are not the usual ones) and a C64, both with FujiNet, a CPC 6128 with an M4 board and an IBM ThinkPad 390E with FreeDOS and a self-built serial FujiNet (an ESP32-S3 board and a MAX3232 module on COM1). All four seats taken, more than 40 minutes in the same Aetheria:

<img src="docs/screenshots/four-atari.jpg" width="49%" alt="The Atari 130XE in the match of the four"> <img src="docs/screenshots/four-c64.jpg" width="49%" alt="The C64 in the match of the four">
<img src="docs/screenshots/four-cpc.jpg" width="49%" alt="The CPC 6128 in the match of the four"> <img src="docs/screenshots/four-thinkpad.jpg" width="49%" alt="The IBM ThinkPad 390E in the match of the four">

The cloth map and the chronicle during the match (photo of the server's screen): the dragon fell to the Atari, an orc to the PC, a skeleton to the CPC.

![Map and chronicle during the match](docs/screenshots/four-map.jpg)

| Atari XL/XE + FujiNet | C64 + FujiNet |
|---|---|
| ![Atari XL](docs/screenshots/atari.png) | ![C64](docs/screenshots/c64.png) |
| **Apple IIe + FujiNet** | **Schneider/Amstrad CPC + M4** |
| ![Apple IIe](docs/screenshots/apple2.png) | ![CPC](docs/screenshots/cpc.png) |
| **Atari ST (serial bridge)** | **IBM PC/AT, CGA** |
| ![Atari ST](docs/screenshots/atarist.png) | ![IBM PC/AT](docs/screenshots/dos.png) |
| **Sinclair QL** | **ZX Spectrum 48K + Spectranet** |
| ![Sinclair QL](docs/screenshots/ql.png) | ![ZX Spectrum](docs/screenshots/zx.png) |
| **Atari ST + STinG (TCP/IP for TOS)** | **Commodore Amiga + FujiNet (serial)** |
| ![Atari ST over STinG](docs/screenshots/atarist-sting.png) | ![Commodore Amiga](docs/screenshots/amiga.png) |
| **TI-99/4A + TIPI** | |
| ![TI-99/4A](docs/screenshots/ti99.png) | |

All ten in their emulators (atari800, VICE, FujiNet Go, CPCSyntaxError, Hatari, 86Box, sQLux, Fuse, FS-UAE, MAME) against the same server. And the two browser screens: the cloth map `/map` and the chronicle `/chronicle`, which plays every event as a pixel scene with sound:

![Cloth map](docs/screenshots/map-cloth.png)

![Chronicle](docs/screenshots/chronicle.png)

## What it is about

Four houses, four citadels: Atari in the north, Commodore in the south, Apple in the west, Amstrad in the east. The aether core rests sealed on an altar in the swamp in the middle. Defeat an orc, a skeleton and the dragon to earn their sigils and lift the seal, carry the core home under its burden while everybody hunts you, and hold it in your citadel until the siege is won. Make pacts (a win counts for both houses), break them (and carry a bounty), call your ally by radio, and hurry: after four minutes the aether phantoms rise. On the way: shrines that heal, and moon gates that move with the phases of the two moons Solis and Lunaris. All rules: [docs/rules.md](docs/rules.md).

## Playing

You need Python 3 (standard library only) and, for the Atari client, the Atari kit (see below; run `tools/setup-linux.sh` or `tools/setup-macos.sh` in the kit once).

```sh
git clone git@github.com:joergr72idb/quest-of-the-four.git && cd quest-of-the-four
python3 server/quest_server.py                 # terminal 1: the server (overview in the terminal, needs 64x46 characters)
python3 tools/quest_bot.py --bots 3            # terminal 2: three bots as opponents (optional)
cd clients/atari && make run                   # terminal 3: the Atari in atari800, joystick = cursor keys + Space
```

The other clients the same way: `make -C clients/c64 run` (VICE), `make -C clients/cpc run` (CPCSyntaxError, then `RUN"QUEST"`), and for the Apple IIe `make -C clients/apple2` builds `quest.po` for the FujiNet Go emulator. Each needs its kit set up once.

In the browser:

- http://127.0.0.1:8541/map: the cloth map with the war barometer, the champions and the moons
- http://127.0.0.1:8541/chronicle: the chronicle, shows each event as a pixel scene, with sound (click once). `?silent` leaves out the sound and the click (a silent screen); `?replay` plays the latest big event at once, `?replay=VICTORY` the latest of that type

In a LAN with several computers: start the server with `--web-host 0.0.0.0` (for the browser screens) and build the clients with `make SERVER=<server IP>` (the default is 127.0.0.1: server and emulator on the same computer). On a real Atari with FujiNet: copy `quest.xex` to the SD card and boot it.

Controls on the Atari: joystick (hold = keep walking) or CTRL+arrow keys (one step per press). Walking into an enemy attacks it, walking over the core picks it up. Pacts: `P` + `1`–`4`, `Y`/`N`, `X` to break, `1`–`4` radio messages; on the joystick fire + direction (the houses sit N/S/W/E), fire alone = yes, fire held 3 s = break. **Q** quits.

## What is in the repo

- `server/quest_server.py`: the server, Python standard library only. TCP 6540, 450 ms tick, 64×64 map, `--difficulty easy` for first games (`--size 33` for the fair arena). Shows the whole map in the terminal (`--no-view` for log lines), and `/map` and `/chronicle` in the browser (port 8541, `--web 0` turns them off). The war barometer is kept in `server/data/`. WebSocket (8540) is still missing.
- `server/game.py`: rules v2, all numbers in `RULES` and `GUARDIANS`.
- `themes/aetheria/`: the theme pack: `theme.json` (all texts), `tiles.txt` (the graphics as readable pixel grids, for the Atari and the browser).
- `clients/`: the retro clients in C. `common/` is the shared core (protocol and game flow, [README](clients/common/README.md)); [`atari/`](clients/atari/README.md), [`c64/`](clients/c64/README.md), [`apple2/`](clients/apple2/README.md) and [`cpc/`](clients/cpc/README.md) each add their `platform.c` (screen, font, joystick, keyboard) and are built with their kit (`make`, `make run`, `make shot`). The default server is 127.0.0.1:6540; `make SERVER=... PORT=...` builds for another.
- `tools/quest_bot.py`: bots in Python that play like a retro client. `--bots 3` three opponents, `--check --ticks 20` checks the protocol, `--test-disconnect` the handling of lost connections (start the server with `--silence 3 --hold 5` for it), `--flaky 45` makes one bot lose its connection every 45 s.
- `tools/tiles2atari.py`: turns `tiles.txt` into the Atari font.
- `tools/mini_client.py`: reference client for a terminal, Python standard library only. Shows the whole protocol without hardware details, as a template for your own client.

## Documents

- **Players' handout** (2 pages, A4): [English](docs/handout/quest-handout-en.pdf) · [Deutsch](docs/handout/quest-handout-de.pdf). Rebuilt from the theme and `RULES` with `python3 tools/make_handout.py`.
- **Setup guide for players** (VPN, emulators, clients; 2 pages, English and German): `python3 tools/make_setup_guide.py --server <address>` makes it for your server, into `docs/handout/` (not in git: it names your server's address). `tools/make_dist.sh <address>` builds the four client files to hand out into `dist/` (not in git: the Apple disk contains ProDOS).
- [docs/client-guide.md](docs/client-guide.md): **writing your own client**, step by step with a real byte dump of a session
- [docs/protocol.md](docs/protocol.md): Quest Protocol 1, draft with the decisions of 2026-11-28
- [docs/rules.md](docs/rules.md): rules v1
- [docs/concept-check-2026-11-26.md](docs/concept-check-2026-11-26.md): concept check against the GitHub code base (source: Claude Doc https://claude.ai/artifact/11uxuv8fNUb7JCU2iPndGG)
- [Concept paper, version 4 (2026-11-26, German)](docs/konzept-fassung-4-2026-11-26.pdf): story, rules, theme packs, privacy, fair setup. Where it contradicts the protocol, [`docs/protocol.md`](docs/protocol.md) wins.

## Toolchains for the clients

The clients are built with our own development kits. They are in the repo as `git subtree --squash`, so every checkout has everything:

| Platform | Kit in the repo | Repository | Toolchain | Emulator |
|---|---|---|---|---|
| Atari XL/XE + FujiNet | `devkits/development-kit-atari-xl-and-fujinet/` | [development-kit-atari-xl-and-fujinet](https://github.com/joergr72idb/development-kit-atari-xl-and-fujinet) | cc65 + fujinet-lib (FastBasic optional) | atari800 + FujiNet-PC |
| C64 + FujiNet | `devkits/development-kit-c64-and-fujinet/` | [development-kit-c64-and-fujinet](https://github.com/joergr72idb/development-kit-c64-and-fujinet) | cc65 + fujinet-lib | VICE (FujiNet fork) + FujiNet-PC |
| CPC + M4 | `devkits/development-kit-cpc-and-m4/` | [development-kit-cpc-and-m4](https://github.com/joergr72idb/development-kit-cpc-and-m4) | SDCC + RASM + iDSK | CPCSyntaxError with M4 |
| Apple IIe + FujiNet | `devkits/development-kit-apple2-and-fujinet/` | [development-kit-apple2-and-fujinet](https://github.com/joergr72idb/development-kit-apple2-and-fujinet) | cc65 + fujinet-lib, cadius | FujiNet Go Apple II |

On the CPC, the same network API as fujinet-lib comes from `lib/fujinet-network-cpc/` (subtree of [fujinet-network-cpc](https://github.com/joergr72idb/fujinet-network-cpc)), so the clients can share their network code.

### The ZX Spectrum: FujiNet's calls on the Spectranet

There is no FujiNet for the Spectrum, but there is the [Spectranet](https://github.com/spectrumero/spectranet): an Ethernet board with a W5100 chip and BSD-style sockets in its ROM. The ZX client uses it through **[fujinet-network-zx-spectrum](https://github.com/joergr72idb/fujinet-network-zx-spectrum)** (my layer), a small layer that offers fujinet-lib's network calls on top of the Spectranet's sockets, the way fujinet-network-cpc does on the CPC's M4:

| fujinet-lib call | on the Spectranet |
|---|---|
| `network_open("N1:TCP://host:port/", ...)` | `gethostbyname` + `socket` + `connect` (units N1-N4) |
| `network_open("N1:TCP://:port/", ...)` | `bind` + `listen`; `network_accept` and `network_status` for clients that come in |
| `network_read_nb`, `network_status` | `poll_fd` + `recv` into a buffer per unit |
| `network_write` | `send`, with fujinet-lib's line-ending translation |
| `network_close` | `sockclose` |

So `common/quest_core.c` is the same code on the Spectrum as on the FujiNet machines; only `clients/zx/platform.c` (screen, keys, clock) is the Spectrum's own. HTTP and JSON are not in the layer (Quest does not need them). The layer passes the same TCP tests as fujinet-network-cpc in Fuse. Finding why it did not at first turned up two bugs in Fuse's Spectranet emulation, which the ZX kit patches.

### The TI-99/4A: FujiNet's calls on the TIPI

There is no FujiNet for the TI either, but there is the [TIPI](https://github.com/jedimatt42/tipi): a Raspberry Pi as the TI's disk and network. **[fujinet-network-ti99-4a](https://github.com/joergr72idb/fujinet-network-ti99-4a)** (my layer) offers fujinet-lib's network calls on top of its TCP messages. The client is built with the [TI kit](https://github.com/joergr72idb/development-kit-ti99-4a-and-tipi); clone both next to this repository. Tested in MAME only so far, not on a real TI.

How to set up a kit is in its README. All kits run on Linux and macOS (the TI kit on Linux only so far), and `make shot` works headless.

When a kit changes, it is maintained in its own repo and pulled in here - at a tag, a tested set of
the kit (the Atari XL kit is at `v1.3`, the other three at `v1.1`; the tag's message lists the tool versions):

```sh
git subtree pull --prefix=devkits/<kit> https://github.com/joergr72idb/<kit>.git <tag> --squash
git subtree pull --prefix=lib/fujinet-network-cpc https://github.com/joergr72idb/fujinet-network-cpc.git main --squash
```

The DOS, QL and ZX clients use the kits [development-kit-pc-and-fujinet](https://github.com/joergr72idb/development-kit-pc-and-fujinet), [development-kit-ql-and-fujinet](https://github.com/joergr72idb/development-kit-ql-and-fujinet) and [development-kit-zx-spectrum-and-spectranet](https://github.com/joergr72idb/development-kit-zx-spectrum-and-spectranet) (public). The QL client also needs the network driver from [fujinet-ql](https://github.com/joergr72idb/fujinet-ql), the Spectrum client [fujinet-network-zx-spectrum](https://github.com/joergr72idb/fujinet-network-zx-spectrum): both public since 2026-12-27, my own experiments and not official FujiNet projects, tested in emulators only. Clone them next to this repository; the clients' READMEs list what is still missing. The Amiga client is built with the public Amiga kit [development-kit-amiga-and-fujinet](https://github.com/joergr72idb/development-kit-amiga-and-fujinet) (vbcc, FS-UAE, FujiNet on the serial port). They are guests in the server: a PC, QL, Spectrum, Amiga or TI takes a free seat and plays under its own name (`guests` in the theme). There are no kits yet for the PDP-11 and CP/M.

`retroworkbench.json` lists nine of the ten clients (the TI is not in it yet) for tools that build and test several machines at
once (the Retro Workbench format 0.1): per machine the client folder, `make`, the program file the
kit gets as `PROGRAM=`, and the shot length. `"disk": true` makes the workbench write a disk image of
every client after each good build, with the kit's `make disk`: `quest.atr`, `quest.d64`, `quest.dsk` and
the QL, ST and Amiga floppies in their `build/` folders (the Apple `.po`, the DOS `.img` and the ZX `.tap`
are images already). The Atari ST, QL and Amiga clients use their own `make shot`
(the serial bridge, the QL network driver, server and bots for the Amiga), the others the kit's. A test of all nine in one go:
**Verify all** in the workbench. It starts the server from `"server"` in this file when none runs, builds
and shoots every client one after another, and stops the server again (workbench newer than 0.1.2; with
an older one start the server yourself). The server runs with `--hold 1`, so a seat is free again
as soon as one client's shot ends.

## Thank you

A personal note: Quest of the Four stands on the shoulders of many people who share their work
for free. Without them none of the ten machines would say a word on the network. A big thank
you to all of you!

**The network**
- [FujiNet](https://github.com/FujiNetWIFI/fujinet-firmware): the network adapter for the Atari,
  the C64 and the Apple II, and FujiNet-PC, which the emulators use
- [fujinet-lib](https://github.com/FujiNetWIFI/fujinet-lib): the network calls in all clients
- [FujiNet Go for the Atari 800](https://github.com/FujiNetWIFI/fujinet-go-atari800-desktop) and
  [for the Apple II](https://github.com/FujiNetWIFI/fujinet-go-apple2-desktop): emulator and
  FujiNet in one, for the players at home
- [fujinet-rs232](https://github.com/FujiNetWIFI/fujinet-rs232): `FUJINET.SYS` and the FujiNet DOS tools for the PC client
- [STinG](https://github.com/th-otto/STinG) by Peter Rottengatter and Ronald Andersson (freeware), with
  TCP.STX by Christian Zietz, downloaded from [TheHulk](https://github.com/RetroLoft/thehulk) (RetroLoft),
  whose `CART_NET.STX` is the base of the kit's SLIP code: TCP/IP for the Atari ST client
- [M4 board](https://github.com/M4Duke/M4examples) by Duke: the CPC's network card
- [Spectranet](https://github.com/spectrumero/spectranet) by Dylan Smith: the Spectrum's network
  card, its ROM and its socket library
- [TIPI](https://github.com/jedimatt42/tipi) by Matthew Splett (jedimatt42) and others: the TI-99/4A's network and disk

**Compilers and tools**
- [cc65](https://github.com/cc65/cc65): the C compiler for the Atari, C64 and Apple II clients
- [SDCC](https://sdcc.sourceforge.net/): the C compiler for the CPC client
- [cadius](https://github.com/mach-kernel/cadius): the Apple II ProDOS disk
- [iDSK](https://github.com/cpcsdk/idsk): the CPC disk
- [z88dk](https://github.com/z88dk/z88dk): the C compiler for the ZX Spectrum client
- [amiga-gcc](https://codeberg.org/bebbo/amiga-gcc) by Stefan "Bebbo" Franke (GCC, binutils, libnix for AmigaOS): the Amiga client's C compiler
- [vbcc, vasm, vlink](http://www.compilers.de/vbcc.html) by Volker Barthelmann and Frank Wille: the Amiga client's other C compiler (`TOOLCHAIN=vbcc`)
- [NDK 3.2](https://aminet.net/package/dev/misc/NDK3.2) (Hyperion Entertainment): the AmigaOS headers
- [GCC and binutils for m68k-atari-mintelf](https://github.com/freemint) (FreeMiNT), with
  [mintlib, fdlibm and gemlib](https://tho-otto.de/crossmint.php) (Thorsten Otto's cross-MiNT packages) and
  [libcmini](https://github.com/freemint/libcmini): the Atari ST client's compiler and libraries
- [xtc68](https://codeberg.org/stronnag/xtc68) by Jonathan Hudson and contributors, and
  [C68 for QDOS](https://sinclairql.net/djw/c/index.html) by Dave Walker and the C68 team: the QL client's C compiler
- [qltools](https://github.com/NormanDunbar/qltools) by Giuseppe Zanetti, Richard Zidlicky, Jonathan Hudson,
  Norman Dunbar and others: the QL floppy
- [Open Watcom v2](https://github.com/open-watcom/open-watcom-v2) (the Open Watcom contributors): the DOS client's compiler
- [tms9900-gcc](https://github.com/mburkley/tms9900-gcc) by Mark Burkley, insomnia and others: GCC for the TI-99/4A client
- [libti99ALL](https://github.com/tursilion/libTi99All) by Tursi (Mike Brent): the TI client's C library

**Emulators**
- [atari800](https://github.com/atari800/atari800), with [AltirraOS](https://www.virtualdub.org/altirra.html) by Avery Lee as its free OS ROM: the Atari XL/XE
- [VICE](https://vice-emu.sourceforge.io/) and its FujiNet build [vice-fn](https://github.com/dillera/vice-fn): the C64
- [AppleWin](https://github.com/AppleWin/AppleWin), with FujiNet in [FujiNetWIFI/AppleWin](https://github.com/FujiNetWIFI/AppleWin): the Apple II;
  [ProDOS 8](https://github.com/ProDOS-8/ProDOS8-Releases) (the ProDOS 8 team) on its disk
- [CPCSyntaxError](https://github.com/WacKEDmaN/CPCSyntaxError): the CPC with the M4
- [Fuse](https://fuse-emulator.sourceforge.net/): the ZX Spectrum with the Spectranet
- [Hatari](https://hatari.tuxfamily.org/) with [EmuTOS](https://emutos.sourceforge.io/), the free TOS: the Atari ST
- [86Box](https://github.com/86Box/86Box) (the 86Box team, based on PCem; FujiNet's branch with its serial device) with
  [FreeDOS](https://www.freedos.org/): the IBM PC/AT
- [sQLux](https://github.com/SinclairQL/sQLux) by Graeme Gregory and contributors (based on uQLX by Richard Zidlicky),
  with the [Minerva](https://github.com/SinclairQL/sQLux/tree/master/roms) ROM by Laurence Reeves (released by TF Services)
  and Tony Tebby's Toolkit II: the Sinclair QL
- [FS-UAE](https://fs-uae.net/) (with the WinUAE/UAE core) and [AROS](https://aros.sourceforge.io/)'s free Kickstart replacement: the Amiga
- [MAME](https://www.mamedev.org/): the TI-99/4A with the TIPI

**My own groundwork**
- [retro-game-battle](https://github.com/joergr72idb/retro-game-battle) and
  [retro-tron-battle](https://github.com/joergr72idb/retro-tron-battle): where the protocol ideas come from
- [fujinet-network-cpc](https://github.com/joergr72idb/fujinet-network-cpc): fujinet-lib's calls on the CPC + M4
- [fujinet-network-zx-spectrum](https://github.com/joergr72idb/fujinet-network-zx-spectrum): fujinet-lib's calls on the ZX Spectrum + Spectranet
- [fujinet-network-ti99-4a](https://github.com/joergr72idb/fujinet-network-ti99-4a): fujinet-lib's calls on the TI-99/4A + TIPI
- [fujinet-ql](https://github.com/joergr72idb/fujinet-ql): a network driver for the Sinclair QL (emulator only)
- the four development kits: [Atari XL](https://github.com/joergr72idb/development-kit-atari-xl-and-fujinet),
  [C64](https://github.com/joergr72idb/development-kit-c64-and-fujinet),
  [Apple II](https://github.com/joergr72idb/development-kit-apple2-and-fujinet) and
  [CPC](https://github.com/joergr72idb/development-kit-cpc-and-m4)

Written with [Claude Code](https://claude.com/claude-code).

### Special thanks to Lord British

The moons, the moon gates, the shrines and a world you walk through one step at a time: this game
is a tribute to the role-playing games of my childhood. Lord British, your games were the best!
Thank you for all the nights in front of the screen.

— joergr72idb

## Running a server: keep it private

The server is made for a LAN or a VPN among friends, **not for the open internet**. It has no
accounts and no encryption: a seat is protected only by an optional PIN, sent in plain text,
and the browser screens (`/map`, `/chronicle`) have no login. Don't forward its ports (6540,
8541) on your router. To play with friends elsewhere, give them access to your network through
a VPN, as the setup guide describes.

## Licence

GPL-3.0-or-later, see [LICENSE](LICENSE). This covers the code and the theme packs (graphics
and texts in `themes/`), see [themes/aetheria/CREDITS.md](themes/aetheria/CREDITS.md).
