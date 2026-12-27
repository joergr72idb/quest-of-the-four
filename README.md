# Development Kit for the Apple II and FujiNet

> **Made with AI:** most of this project was built together with Claude, Anthropic's AI assistant:
> much of the code, the documentation and the texts. The idea, the testing and the decisions about
> what goes in are mine. If you'd rather not spend your time on AI-assisted work, that's completely
> fine - thanks for stopping by!

A self-contained toolchain for macOS and Linux for Apple II programs that use the FujiNet, tested in an emulator
with FujiNet built in. Everything is built into `opt/` inside this folder.

**Vibe coded:** this kit - the setup scripts, Makefiles, tools, samples and docs - was generated with
[Claude Code](https://claude.com/claude-code), Anthropic's AI coding assistant, from prompts; every commit
carries a `Co-Authored-By: Claude` line. The tools it builds are other people's work (see below).

| Tool | Version | What it is |
|---|---|---|
| [cc65](https://github.com/cc65/cc65) | V2.19 (git `eebf54af5`) | C compiler and ca65 assembler (`-t apple2enh`) |
| [fujinet-lib](https://github.com/FujiNetWIFI/fujinet-lib) | 5.1.1 | C library for the FujiNet (SmartPort) |
| [cadius](https://github.com/mach-kernel/cadius) | 1.4.5 | ProDOS disk images (`.po`) |
| [ProDOS](https://github.com/ProDOS-8/ProDOS8-Releases) | 2.4.3 | `PRODOS` + boot blocks for boot disks (no licence stated: never committed) |
| [FujiNet Go Apple II](https://github.com/FujiNetWIFI/fujinet-go-apple2-desktop) | 0.10.0 | Emulator (GPLv3): AppleWin core + FujiNet firmware in one app, boots into CONFIG |

## Setup and use

```sh
tools/setup-macos.sh                 # macOS: Homebrew packages + everything missing into opt/
tools/setup-linux.sh                 # Linux (Debian/Ubuntu): checks the apt packages, then the same
make                                 # the demo sample: build/demo.po (ProDOS boot disk)
make run DISK=path/to/disk.po        # put the disk on the emulated FujiNet's SD card, start the emulator
make shot DISK=disk.po KEYS='wait 400; type Hello; key RETURN'   # headless run, see below
make shot PROGRAM=/path/to/disk.po   # PROGRAM= = DISK=, the name all kits share
make ports                           # can make shot start? (1985/64001 must be free: not while make run or make mcp is open)
```

`PROGRAM=file` names the program for `run`, `shot` and `mcp` the same way in every kit (Atari, C64,
CPC and Apple II kits), for scripts and tools that drive several kits; here it is the same as `DISK=`
(if both are given, `DISK=` wins). Use an absolute path when the disk is not in the kit folder
(`make -C` changes into the kit first).

`make check` tells whether the kit is ready: every tool, ROM and system program the targets need,
as `ok`, `MISSING` (with the command that fixes it) or `optional`. It fails (make exits non-zero) when
something required is missing, so scripts and tools can test a kit before they use it.

`make versions` lists what the kit has really built on this computer, one `name: version` line
per part: the kit's own commit, every source checkout in `src/` with its tag or commit
(`(patched)` where the kit applies a patch), versions in download names, tools from the system's
packages. The setup builds pinned versions only; paste this list into a bug report.

Tags (`v1.0`, `v1.1`, ...) mark tested sets: the kit with exactly the tool versions its setup
pins, checked with `make check` and a shot. `git checkout v1.0` gives the kit as it was tested;
the tag's message lists the versions (`git show v1.0`). `main` may be newer and not tested yet.

`SHOT_MS=ms` sets how long `make shot` runs, in milliseconds, the same way in every kit (for scripts
and tools that drive several kits). Here it becomes frames from power-on: **60** per second. Each kit keeps its own
starting point, and `KEYS` keep their own syntax and units.

Linux needs these packages first (`setup-linux.sh` lists the missing ones and stops):
`sudo apt install build-essential git cmake ninja-build python3 libsdl3-dev libboost-dev zlib1g-dev libgtk-4-dev libadwaita-1-dev libssl-dev unzip curl`

On Linux the emulator is the GNOME frontend (`opt/fngo/fujinet-go-apple2-gnome`), on macOS the app.

In CONFIG: host **SD** → the image → drive slot **1** → **ESC** boots it.

A cc65 program for ProDOS: `cl65 -t apple2enh -C apple2enh-system.cfg` gives a SYS file; on a disk
with `PRODOS` and the ProDOS boot blocks, the first `*.SYSTEM` file starts by itself (see
`clients/apple2-tcp/Makefile` in [Retro Game Battle](https://github.com/joergr72idb/retro-game-battle)). Call `network_init()` before other fujinet-lib
network calls - on the Apple II it finds the network device on the SmartPort.

## Windows (WSL2) - not tested yet

The kit should run on Windows inside **WSL2** (a real Linux within Windows) with the Linux setup
above. Not tested yet - reports are welcome (GitHub issues).

1. In PowerShell as administrator: `wsl --install -d Ubuntu-26.04` (the kit is tested on Ubuntu
   26.04; older releases lack some packages), restart, create the Linux user.
2. In the Ubuntu window: clone the kit into the Linux home (`~/`), **not** under `/mnt/c/...` -
   that is slow and its file permissions break the build. Then follow the Linux steps above.
3. Emulator windows and sound come through WSLg (Windows 11, or Windows 10 with a current WSL:
   `wsl --update`). `make shot` needs no window.
4. Network: emulator, FujiNet-PC and internet work as on Linux. Connections *into* WSL from other
   machines on the LAN (e.g. a real computer to a server running in WSL) need mirrored networking -
   `%UserProfile%\.wslconfig`:
   ```
   [wsl2]
   networkingMode=mirrored
   ```
   then `wsl --shutdown`, and allow the port in the Windows firewall.

`tools/setup-linux.sh` recognizes WSL and prints these hints (it stops when the kit is under `/mnt/`).

## Headless runs: `make shot`

For checking a program without watching it (scripts, AI assistants): `make shot` runs the emulator
without a window, boots `DISK` straight away (CONFIG off, the disk in drive slot 1), types `KEYS` and
after `FRAMES` frames (default 900 = 15 s at 60 Hz) writes

- `build/shot.png` - the screen,
- `build/shot.txt` - the 40-column text screen as plain text (page 1, $0400),
- `build/shot.fujinet.log` - FujiNet's console output,
- `build/shot.wav` - the sound of the whole run (speaker and Mockingboard, 44.1 kHz stereo; e.g.
  `ffmpeg -i build/shot.wav -lavfi showspectrumpic=s=1200x500 spec.png` shows the notes).

`PEEK=addr:len` (hex address) prints that memory at the end of the run, with `PEEK_EVERY=N` also
every N frames while it runs - e.g. a program's frame counter or the state of its music player
(`PEEK=5AFB:1 make shot ...`; the addresses are in the program's map file).

Without `DISK` it stays in CONFIG. `KEYS`: commands separated by `;`, one after another from
power-on - `wait N` (frames, 60 a second; `wait Nms`: milliseconds), `type TEXT` (arrives as written,
upper and lower case; `\n` is RETURN), `key NAME [N]` (RETURN ENTER ESC TAB BACKSPACE DELETE UP DOWN
LEFT RIGHT SPACE, a character, `CTRL-x`), `joy DIR [N]` (the paddles as a joystick: left, right, up,
down, upleft, ..., center; `fire` = button 0), `button 0|1 [N]` (Open / Closed Apple), `reset [cold]`;
every `N` in frames or as `Nms`. The script is checked before the emulator starts. `wait`, `type`,
`key` and `joy` are the key script core: they mean the same in every kit (`wait 500ms` is half a
second everywhere).

It is `tools/a2shot.c`, a small program on FujiNet Go's own session library (built by the setup
script in `build/fngo`; the a2shot binary is GPL-3 like it). It has its own settings and SD card in
`build/shot-config` and `build/shot-data`, so `make run` keeps its CONFIG settings. The emulator's
ports are fixed, so it refuses while `make run` is open.

## Debugging with an AI agent (MCP)

`tools/a2_mcp.py` is an [MCP](https://modelcontextprotocol.io) server (stdio, Python standard
library only) that lets an AI agent such as Claude Code drive the emulated Enhanced Apple //e with
its built-in FujiNet and debug a program in it. FujiNet Go already has a complete 6502/65C02
debugger engine (its debugger windows use it); `make mcp` runs `tools/a2ctl.c`, a small program on
FujiNet Go's session library like `a2shot`, that keeps the machine running with the engine attached
and offers it on a Unix socket, `build/mcp/a2.sock` (owner only). No patch to FujiNet Go.

```sh
make mcp                         # the demo (build/demo.po, labels build/demo.lbl), in a window with sound
make mcp DISK=../myprog/x.po     # another ProDOS disk; labels from x.lbl next to it (or LABELS=)
make mcp MCP_HIDDEN=1            # no window
```

The window shows the screen and takes keys (F12 = Ctrl-Reset, Shift+F12 = power cycle). The machine
has its own settings and SD card in `build/mcp-config` and `build/mcp-data`. The kit's `.mcp.json`
registers the server as `apple2` for Claude Code started in this folder (it asks once whether to use
it). `make mcp` has to be running before the agent uses the tools; like `make shot` it refuses while
`make run` is open (the emulator's ports are fixed).

| Tools | |
|---|---|
| `screen_text`, `screenshot`, `type_text`, `press_key`, `joystick`, `button`, `run_frames`, `reset`, `quit` | the Apple II as a user sees it; the text screen in 40 or 80 columns (from the 80COL switch, inverse lower case and MouseText with ALTCHAR); keys as in `make shot`; 60 frames = 1 s |
| `registers`, `set_register`, `read_memory`, `write_memory`, `disassemble` | addresses and expressions as the debugger console reads them: `$C000`, labels (`_main`), `[addr]`/`{addr}`, bank prefixes (`aux:$0400`, `lc1:`, `rom:`); reads never trigger soft switches |
| `breakpoint`, `wait_for_stop`, `continue`, `pause`, `step`, `trace` | execute, read and write breakpoints (soft switches too: `$C030` = the speaker), with conditions (`a == $8D`, `value == 0`); `step` into / over / out; the instruction trace with cycles and scanline |
| `machine` | the soft switches, slots and memory map; the video mode; the FujiNet link (SmartPort requests, replies, timeouts, its devices); FujiNet's log |
| `start_program`, `load_labels`, `monitor` | power on with a disk and stop at `_main`; cc65's `-Ln` labels; any other command of the debugger console (`find`, `watch`, `print`, `save`, `scanline`, ...) |

A session (tested 2026-12-09 on Debian 13, with and without a window):

| Tool call | Answer |
|---|---|
| `start_program` with the demo | ProDOS booted from the FujiNet SD card, stopped at `_main` ($2511), 736 labels |
| `disassemble`, `step` over | `JSR $3BFC ; decsp1`, `JSR $3FCD ; _printf`; the JSR as one step |
| `step` out of `_main` | not back within 5 s (the demo's main loop) - paused in `_fx` code |
| `trace` on, `run_frames` 30, `trace` 4 | `STA $097F,X` etc. with cycle, scanline and registers |
| `machine` fujinet | link connected, 1372 requests / 1372 replies, units `FUJINET_DISK_48` ... `NETWORK` ... |
| boot without a disk, `breakpoint` read `$C010`, `press_key` DOWN | stopped where CONFIG clears the keyboard strobe |
| `press_key` TAB, `screen_text` | CONFIG switched from the host list to the SmartPort drives |

When the agent's connection ends, its breakpoints are deleted, the trace is switched off and a
stopped machine runs on.

## The demo (`samples/demo.c`, `samples/demo_fx.s`)

A small demoscene-style screen: a logo in a 3x5 block font with a rainbow running through it,
raster bars, a scroller in the same font with a rainbow, a 4-line info panel, a 3-voice tune on
the Mockingboard (melody, chord arpeggio, drums and bass sharing one voice) and the current
temperature in Celle, which the Apple II fetches itself through FujiNet (N:HTTPS + JSON from
open-meteo.com). It is the Apple II version of the Atari, C64 and CPC kits' demos, with the same
tune. `make` builds `build/demo.po`; `make run DISK=build/demo.po`, then in CONFIG pick it from
the SD card into slot 1 and boot (ESC). Or headless: `make shot DISK=build/demo.po FRAMES=1500`.

![The demo in FujiNet Go Apple II: rainbow logo with the temperature, raster bars, scroller, info panel](docs/demo.png)

How it works: the Apple II has no colour registers or raster interrupts, so the demo uses lo-res
graphics (40 x 40 colour blocks) with 4 text lines below (mixed mode) and draws every frame again
into the hidden page, which it shows at the next vertical blank (`$C019`). Per text row there are
only 4 possible bytes (letter or background, top and bottom block); a mask per column picks one.
The scroller rows are ring buffers, so a step costs a few bytes instead of a copy. Everything fits
into one frame: 60 frames per second. The music is the AY player of the CPC demo in 6502 code; the
Mockingboard in slot 4 gets the same registers on both chips.

An AI assistant (Claude Code) generated the demo from this prompt, after it had made the Atari, C64
and CPC demos; no code was written by hand. It checked the demo with `make shot`: screenshots, the
frame counter read 100 frames apart (`PEEK`, added for this) and the music player's state traced
every second (`PEEK_EVERY`), plus a spectrogram of the new `build/shot.wav`. It fixed what it found
there: the first version ran at 30 frames per second (faster drawing loops, the ring buffers), and a
register clobbered by a subroutine left the music player's start values random.

> now build the same demo for the apple II toolchain

## The same demo on four machines

The kits for the Atari XL, the C64, the CPC and the Apple II each have this demo as a sample: the same
tune and the temperature in Celle, fetched live over the network - each made with its own machine's means.

| [Atari XL + FujiNet](https://github.com/joergr72idb/development-kit-atari-xl-and-fujinet) | [C64 + FujiNet](https://github.com/joergr72idb/development-kit-c64-and-fujinet) |
|:---:|:---:|
| ![The demo on the Atari XL](docs/demos/atari.png) | ![The demo on the C64](docs/demos/c64.png) |
| display list interrupts, fine scrolling with HSCROL, POKEY | letters as holes in characters with a rainbow behind them, $D016, SID |
| **[CPC + M4](https://github.com/joergr72idb/development-kit-cpc-and-m4)** | **[Apple II + FujiNet](https://github.com/joergr72idb/development-kit-apple2-and-fujinet)** |
| ![The demo on the CPC](docs/demos/cpc.png) | ![The demo on the Apple II](docs/demos/apple2.png) |
| Gate Array colours on every scan line, counted to the microsecond, AY | lo-res drawn again every frame into the hidden page, Mockingboard |

## Notes

- The emulator keeps settings and data in `build/xdg-config` and `build/xdg-data` (`XDG_*`), not in
  the home folder. Its FujiNet SD card: `build/xdg-data/fujinet-go-apple2/fujinet/SD`.
- `make run` has no remote control: CONFIG and the program are driven by hand (or use `make shot`).
  FujiNet's log is `build/xdg-data/fujinet-go-apple2/fujinet/fujinet-console.log`.
- Ports 1985 and 64001 (127.0.0.1) - no conflict with the Atari (8000, UDP 9997), C64 (8001, 1541)
  and CPC (8765) kits or the game server (6502, 8080).
- FujiNet's own `autorun.po` boots without ProDOS: its boot block loads `CONFIG.SYSTEM` by name, so it
  can't be reused for other programs.
- Real hardware: [docs/base64a.md](docs/base64a.md) is a parts list and bring-up plan for a FujiNet
  on a Base 64A, an Apple II Plus clone (SmartPort via softSP + a Disk II controller). Not tested yet.

## A new project: `make new`

```sh
make new DIR=../my-game              # NAME=mygame for the program (default: the folder's name)
cd ../my-game/platforms/apple2 && make run
```

writes a small C project that builds, runs and shoots at once:

- `my-game/core/` - the program (`main.c`: says hello, counts keys until RETURN) and
  `retro_platform.h`, the calls it may use: `rp_init`, `rp_clear`, `rp_print`, `rp_key`,
  `rp_wait_key`, `rp_exit`. The rules for portable C on all the kits' compilers are in that file.
- `my-game/platforms/apple2/` - this machine's layer (`platform.c`, `platform.h`) and a `Makefile` with
  `make`, `make run`, `make shot`, `make disk`, `make clean` and `make program` (prints the program's path).

`core/` is the same in every kit with `make new`. Run `make new DIR=../my-game` in another kit (e.g.
`development-kit-atari-xl-and-fujinet`) and `platforms/atari-xl/` joins the project around the same core; files
already in `core/` are kept. The project's Makefiles find the kit in `my-game/devkits/` or next to
the project folder; from anywhere else: `make DEV=/path/to/this/kit`.

The program is a ProDOS boot disk (`NAME.po`, written by this kit's `make disk` from
`build/NAME.SYSTEM`); it holds ProDOS, which states no licence, so its `.gitignore` keeps it out of
git. The layer scrolls by hand (cc65's console goes back to the top line instead) and `rp_exit` waits
for a key before ProDOS clears the screen.

## Disk images: `make disk`

```sh
make disk PROGRAM=/path/to/GAME.SYSTEM             # -> /path/to/GAME.po     # IMAGE=path: somewhere else
```

A ProDOS boot disk like `build/demo.po`: ProDOS, then the program as `NAME.SYSTEM` (loaded at $2000), which ProDOS starts by itself (cadius). A `.po` as `PROGRAM` is copied. Tested: `build/DEMO.SYSTEM` -> a boot disk -> `make shot` runs the demo. The image contains ProDOS: never commit or publish it.
The Retro Workbench runs it after every good build when the project file says `"disk": true`.

## The kit for tools: `retrokit.json`

`retrokit.json` describes this kit for scripts and tools that drive several kits the same way
(format version 0.1): the machine and its screen, the languages and network library, the setup
script and its parts, the program formats and how a program is given (`PROGRAM=`), the commands
(`make check`, `make`, `make run`, `make shot`, `make mcp`, `make stop`), what a shot writes and how
long it runs (`SHOT_MS=`), the key script commands (with the core `wait Nms`, `type`, `key`, `joy`
that every kit understands), the MCP server and the ports. In a command, `{file}`, `{ms}` and
`{keys}` stand for the values a tool fills in. Every kit of the family has one in its top folder.

## The other kits

The same kind of kit - toolchain, emulator, headless `make shot` and an MCP server for AI agents - for other machines:

| Kit | Built on |
|---|---|
| [Atari 8-bit (XL/XE) and FujiNet](https://github.com/joergr72idb/development-kit-atari-xl-and-fujinet) | cc65, fujinet-lib, FastBasic, atari800 |
| [Commodore 64 and FujiNet](https://github.com/joergr72idb/development-kit-c64-and-fujinet) | cc65, fujinet-lib, VICE with FujiNet |
| [Amstrad CPC and the M4 board](https://github.com/joergr72idb/development-kit-cpc-and-m4) | SDCC, RASM, CPCSyntaxError with M4 |
| [Atari ST and STinG](https://github.com/joergr72idb/development-kit-atari-st-and-sting) | GCC (m68k-atari-mintelf), Hatari, EmuTOS |
| [IBM PC/AT and FujiNet](https://github.com/joergr72idb/development-kit-pc-and-fujinet) | Open Watcom, fujinet-lib, 86Box |
| [Sinclair QL (FujiNet planned)](https://github.com/joergr72idb/development-kit-ql-and-fujinet) | C68, GNU as, sQLux |
| [ZX Spectrum and the Spectranet](https://github.com/joergr72idb/development-kit-zx-spectrum-and-spectranet) | z88dk, Fuse |

## Built on the work of others

This kit is only glue: setup scripts that download and build other people's software at fixed
versions, plus Makefiles and settings that wire it together. Everything that does the real work
comes from these projects - used unmodified. **A warm thank you to all their maintainers and
contributors!**

- [cc65](https://github.com/cc65/cc65) - the C compiler and ca65 assembler
- [fujinet-lib](https://github.com/FujiNetWIFI/fujinet-lib) - the C library for the FujiNet
- [cadius](https://github.com/mach-kernel/cadius) - ProDOS disk images (originally by Brutal Deluxe)
- [ProDOS 8](https://github.com/ProDOS-8/ProDOS8-Releases) - ProDOS 2.4.3 for the boot disks (downloaded, never
  redistributed: the release repository states no licence)
- [FujiNet Go Apple II](https://github.com/FujiNetWIFI/fujinet-go-apple2-desktop) - the emulator, built on
  [AppleWin](https://github.com/AppleWin/AppleWin) ([FujiNet's AppleWin fork](https://github.com/FujiNetWIFI/AppleWin))
  with the [FujiNet firmware](https://github.com/FujiNetWIFI/fujinet-firmware) built in
- the [FujiNet project](https://fujinet.online) as a whole - the hardware this kit is about

**Underneath:** [Homebrew](https://github.com/Homebrew/brew) or Debian/Ubuntu packages, [SDL](https://github.com/libsdl-org/SDL),
[Boost](https://github.com/boostorg/boost), [CMake](https://github.com/Kitware/CMake) and
[Ninja](https://github.com/ninja-build/ninja).

## Build your own reference library

The manuals of the time - programmer's references, technical guides, ROM listings, the
datasheets of the chips - are the best source for registers, addresses, timings and ROM or
operating system calls: better than memory, and much better than an AI's guess. This repository
cannot ship them, because most are still under copyright. **Everyone has to build their own
library.** Many Apple II books and manuals are scanned on the Internet Archive
([archive.org](https://archive.org)); check the rights for each one before you download it.

Keep the PDFs next to the repositories, outside git, for example `../reference/<machine>/`, with a
text version of each (OCR, e.g. `ocrmypdf` and `pdftotext`) so that `grep` finds a register in
seconds. This repository's `CLAUDE.md` tells an AI agent to search that folder before it states a
hardware fact, and to name book and page; without the folder it says so instead of guessing.

## Licence

The kit's own files (scripts, samples, Makefile, tools): MIT, see [LICENSE](LICENSE). Each part it
builds keeps its own licence. fujinet-lib is GPL-3.0: keep that in mind when you give away a program linked with it.
