# Development Kit for the Amstrad/Schneider CPC and the M4 Board

> **Made with AI:** most of this project was built together with Claude, Anthropic's AI assistant:
> much of the code, the documentation and the texts. The idea, the testing and the decisions about
> what goes in are mine. If you'd rather not spend your time on AI-assisted work, that's completely
> fine - thanks for stopping by!

A self-contained toolchain for macOS and Linux for CPC programs that use the M4 board's network, tested in an
emulator whose M4 reaches the internet through the computer's network. Everything is built into `opt/` inside this
folder; nothing is installed system-wide except a few Homebrew or apt packages.

**Vibe coded:** this kit - the setup scripts, Makefiles, tools, samples and docs - was generated with
[Claude Code](https://claude.com/claude-code), Anthropic's AI coding assistant, from prompts; every commit
carries a `Co-Authored-By: Claude` line. The tools it builds are other people's work (see below).

| Tool | Version | What it is |
|---|---|---|
| [SDCC](https://sdcc.sourceforge.net/) | 4.6.0 (Homebrew) / 4.5.0 (apt) | C compiler for the Z80 |
| [RASM](https://github.com/EdouardBERGE/rasm) | 3.3.3 | Z80 assembler, writes AMSDOS files directly |
| [iDSK](https://github.com/cpcsdk/idsk) | 0.20 | Creates `.dsk` disc images |
| [CPCSyntaxError](https://github.com/WacKEDmaN/CPCSyntaxError) | 0.16.0 | Emulator (MIT) with M4 board: SD card = a Mac folder, WiFi = the Mac's network, `\|HTTPGET`/`\|HTTPMEM`, TCP sockets. Includes the CPC ROMs and Duke's M4 ROM |
| `lib/m4` | ours | C library for the M4: HTTP into memory, TCP client and server sockets, DNS |
| `lib/cpc` | ours | SDCC startup code (`crt0.s`), `printf` and keyboard through the CPC firmware |
| [fujinet-network-cpc](https://github.com/joergr72idb/fujinet-network-cpc) | c7592dd, **optional** | FujiNet's fujinet-lib network API (`network_open`, `network_read`, ... TCP client and server, HTTP, JSON) on the M4. GPL-3.0-or-later |

```
sdcc / rasm ──► build/*.BIN (AMSDOS header) ──► m4sd/ (the emulated M4's SD card) + build/samples.dsk
                                                  │
CPCSyntaxError (CPC 6128 + M4) ── M4 WiFi = the Mac's network ──► test server 127.0.0.1:8765 / internet
```

## Setup

```sh
tools/setup-macos.sh           # macOS: Homebrew packages + builds everything missing into opt/
tools/setup-linux.sh           # Linux (Debian/Ubuntu): checks the apt packages, then the same
tools/setup-linux.sh cpcse     # rebuild single parts: rasm idsk cpcse
tools/setup-linux.sh fujinet   # optional: fetch fujinet-network-cpc into src/ (also setup-macos.sh fujinet)
```

Linux needs these packages first (`setup-linux.sh` lists the missing ones and stops):
`sudo apt install build-essential git cmake ninja-build libsdl2-dev libgl-dev sdcc`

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

## Use

```sh
make                           # samples -> build/ and the SD card m4sd/, plus build/samples.dsk
make www                       # test web server for the network samples (127.0.0.1:8765, samples/www)
make run                       # emulator window, CPC 6128 with M4 (starts the test server too)
make shot CMD='RUN"HELLOC"'    # run without a visible window: build/shot.png + build/shot.txt (FRAMES=600)
make shot CMD='RUN"HELLOC"' KEYS='wait 300; key SPACE; type PRINT 6*7\n'
make fastshot CMD='RUN"HELLOC"'   # the emulator's own headless mode: faster than real time, no KEYS,
                               # the sound of the run in build/shot.wav
make mcp                       # emulator window with its MCP server for AI agents (see below)
make stop                      # stops this kit's emulators (run, mcp) and the test web server
make ports                     # can make shot start? names the program that holds its ports
make fujinet                   # optional: build/FNHELLO.BIN with fujinet-network-cpc, onto the SD card
make shot PROGRAM=/path/to/game.bin   # your own program: onto the SD card, shot types RUN"GAME"
```

`PROGRAM=file` names the program for `run`, `shot` and `mcp` the same way in every kit (the Atari, C64 and CPC kits so far), for scripts and tools that drive several kits; here a `.BIN` or `.BAS` file (AMSDOS name of at most 8 characters) is copied onto the M4 SD card
`m4sd/` with its name in capitals, and `shot`/`fastshot` type `RUN"NAME"` unless `CMD=` is given.
`make run` only copies it: type `RUN"NAME"` yourself. Use an absolute path when the program is not
in the kit folder (`make -C` changes into the kit first).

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
and tools that drive several kits). Here it becomes frames from the moment `CMD` (or `RUN"NAME"`) is typed: 50 per second. Each kit keeps its own
starting point, and `KEYS` keep their own syntax and units.

On the CPC (the M4's SD card is the current drive):

```
RUN"HELLOC"                              C: M4 version, HTTP download into memory, TCP socket
MEMORY &3FFF:LOAD"HELLOA":CALL &4000     assembler: prints a line, back to BASIC after a key
RUN"HELLO.BAS"                           BASIC: |NETSTAT and |HTTPMEM (the game clients' pattern)
RUN"FNHELLO"                             C with fujinet-network (after make fujinet): HTTP GET + TCP
RUN"DEMO"                                the demo (below); it runs until you reset the CPC
```

`RUN` of a binary resets the firmware: the CPC restarts when the program ends. To return to
BASIC, reserve the memory and `CALL` it: `MEMORY &3FFF:LOAD"NAME":CALL &4000`. (Open: a C program
started like that - HELLOC - began again after its key instead of returning; seen 2026-11-17 with
the old and the new `crt0.s` alike. `RUN` is fine.)

**Memory for C programs:** code, data and stack go from &4000 up and must end below HIMEM, which
is **&A5F7** with the M4 ROM (`PRINT HEX$(HIMEM)`). `crt0.s` gives the program its own stack of
1 KB after its data (since 2026-11-17): the firmware's stack has only about 200 bytes left when
`main` starts, and deeper C code ran into the firmware's RAM below &BF00. The end is in the
linker's map: `s__STACK` + `l__STACK` (e.g. `build/hello.map`). Data below &4000
(`--data-loc`) does not work with it: the stack has to stay above &4000.

`make shot` is for checking a program without watching it (scripts, AI assistants): the emulator
runs in real time with a hidden window and its command API on `127.0.0.1:API_PORT` (default 6128),
`tools/cpcshot.py` types `CMD`, then `KEYS`, and after `FRAMES` frames (counted from `CMD`, 50 = 1 s)
saves `build/shot.png`. `KEYS`: commands separated by `;` - `wait N` (frames; `wait Nms`: milliseconds), `type TEXT` (`\n` =
ENTER), `key NAME` (RETURN SPACE ESC DEL COPY TAB UP DOWN LEFT RIGHT F0-F9, a letter or digit, or an
emulator key code such as `ControlLeft`), `joy DIR [N]` (up, down, left, right, fire: taps of the
cursor keys and Ctrl, which the emulator's joystick emulation turns into joystick 0; `N` in frames or
as `Nms`). `wait`, `type`, `key` and `joy` are the key script core: they mean the same in every kit
(`wait 500ms` is half a second everywhere). It needs a
desktop session (the window is hidden, not absent). `make fastshot` uses the emulator's own `--shot`
mode instead: no window at all, but as fast as it can, so a network program sees other timing.
It also records the sound of the run to `build/shot.wav` (the emulator's `--wav`; it only works in
this mode). E.g. `ffmpeg -i build/shot.wav -lavfi showspectrumpic=s=1200x500 spec.png` shows the
notes without listening.

Both also write `build/shot.txt`, the text screen as plain text. The CPC keeps no text in memory, so
`tools/cpctext.py` reads it from the screenshot: each character cell is compared with the font of
the CPC's firmware ROM, in mode 0, 1 or 2 (whichever fits), also inverse text and any pen. Characters
a program redefined (`SYMBOL`) or drew itself come out as `#`. Plain ASCII as in the other kits.

`make shot` and `make fastshot` clean up after themselves: the test web server they start is stopped
at the end (also when the run fails); one that was running before keeps running.

## Debugging with an AI agent (MCP)

CPCSyntaxError has its own [MCP](https://modelcontextprotocol.io) server. `make mcp` starts the
emulator with it (and with the command API, the M4 and the test web server), so an AI agent such as
Claude Code can load and run programs, type, set breakpoints, step, read memory and registers,
disassemble and take screenshots while you watch the window.

```sh
make fujinet                                # or your own program
make mcp SYM=build/fnhello.sym              # C names for the debugger; MCP_HIDDEN=1: no window
```

| Setting | Default | |
|---|---|---|
| `MCP_PORT` | 6129 | the MCP server: `http://127.0.0.1:6129/mcp` (Streamable HTTP) |
| `API_PORT` | 6128 | the command API (`opt/cpcse/cpcse-ctl`) |
| `SYM` | | a symbol file; `build/NAME.sym` is made from SDCC's `build/NAME.noi` (`tools/noi2sym.py`) |
| `MCP_HIDDEN` | | `1`: the window is hidden, as in `make shot` |

The kit's `.mcp.json` registers it as `cpcse` for Claude Code started in this folder (it asks once
whether to use it), through `tools/cpc_mcp.py`: a small stdio bridge to the emulator's HTTP server, so
this kit speaks MCP over stdio like the other kits. It starts without the emulator and asks for
`make mcp` until the emulator runs (`CPC_MCP_URL=http://127.0.0.1:PORT/mcp` with another `MCP_PORT`).
Elsewhere: `claude mcp add cpcse -- python3 /path/to/kit/tools/cpc_mcp.py`, or straight to the emulator:
`claude mcp add --transport http cpcse http://127.0.0.1:6129/mcp`.
The emulator has to be running (`make mcp`) before the agent uses the tools. Both servers listen on
127.0.0.1 only.

A session that stops in fujinet-network-cpc's `network_open` and looks at its URL (tested
2026-12-09 on Debian 13):

| Tool call | Answer |
|---|---|
| `breakpoint` action=add addr=`_network_open` | breakpoint at &59CF |
| `type_text` text=`RUN"FNHELLO\n` wait=false | |
| `wait_for_stop` | `Breakpoint at &59CF` |
| `get_registers` | HL = &41F4: SDCC passes the first argument in HL (DE for the second) |
| `read_memory` addr=`0x41F4` | `N1:HTTP://127.0.0.1:8765/hello.txt` |
| `breakpoint` action=clear, `resume`, `run_frames` 300, `screenshot` | the finished FNHELLO screen |

Set breakpoints before `type_text` and give it `wait=false`: with `wait=true` it answers with an error
as soon as the breakpoint stops the machine. `build/logs/www.log` shows the HTTP requests that reached the
test server. `api_command` command=`quit` closes the emulator.

## The demo (`samples/demo.c`, `demo_fx.s`, `demo_raster.py`)

A small demoscene-style screen: a big logo in the firmware font (doubled) with a rainbow running
through it, raster bars over the whole width including the border, an info panel, a scroller with a
rainbow, a 3-voice AY tune (melody, chord arpeggio, drums and bass sharing one voice) and the
current temperature in Celle, which the CPC fetches itself through the M4 (HTTP + JSON from
open-meteo.com - the M4 has no HTTPS, open-meteo answers plain HTTP too). It is the CPC version
of the Atari and C64 kits' demos, with the same tune. `make run`, then `RUN"DEMO"`.

![The demo in CPCSyntaxError: rainbow logo with the temperature, raster bars, info panel, scroller](docs/demo.png)

How it works: all colours change through the Gate Array on every scan line, from a table of 4 bytes
per line (pen, colour, pen, colour). The CPC has no bad lines, and every Z80 instruction takes a
whole number of microseconds, so `demo_raster.py` generates the raster routine as 201 unrolled
lines of exactly 64 µs, timing counted, not measured. The spare time on each line shifts the
scroller by a byte (LDI), so the frame's remaining time is enough for the music and the next
frame's colours. The routine starts from the Gate Array interrupt at line 294 (HALT, then a fixed
delay: `RASTER_DELAY` in the Makefile), which puts the colour writes into the horizontal blank.

An AI assistant (Claude Code) generated the demo from this prompt, after it had made the Atari and
C64 demos; no code was written by hand. It checked the demo in the kit's loops (`make shot`
screenshots, a fixed and a moving test pattern decoded line by line, the RAM dumped 100 frames
apart to confirm the full 50 frames per second, and a spectrogram of the `make fastshot` sound)
and fixed what it found there. One bug: a step of 3 instead of 2 in the routine that clears the bar
areas overwrote the table's pen bytes. The timing was right the first time.

> now build the same demo for the cpc toolchain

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

## The M4 library (`lib/m4/m4.h`)

```c
m4_init();                                         /* find the M4 ROM: 0 = ok */
n = m4_http_get("http://host:port/path", buf, max); /* like |HTTPMEM, up to 16 KB */
m4_dns("example.com", ip);                         /* ip = {a, b, c, d} */
s = m4_socket(); m4_connect(s, ip, port);          /* TCP client, sockets 1-4 */
m4_send(s, data, len); n = m4_recv(s, buf, max);   /* recv: 0 = nothing yet, -1 = closed */
m4_close(s);
s = m4_socket(); m4_listen(s, port);               /* TCP server: one client; status M4_ACCEPTING */
                                                   /* until it comes, then s is that connection */
```

It follows Duke's documented command interface ([m4info.txt](http://www.spinpoint.org/cpc/m4info.txt)):
command bytes to port `&FE00`, a write to `&FC00` starts the command, the answer is read from the
M4 ROM (pointer at `&FF02`, socket table at `&FF06`). The M4 keeps IP addresses last octet first;
the library takes and returns them in normal order.

## Optional: the FujiNet network API (`fujinet-network-cpc`)

For programs that should also run on the Atari, C64 or Apple II with a FujiNet:
[fujinet-network-cpc](https://github.com/joergr72idb/fujinet-network-cpc) offers the network calls of
FujiNet's fujinet-lib on top of `lib/m4`, so the same network code builds for all of them.

```c
network_init();
network_open("N1:HTTP://127.0.0.1:8765/hello.txt", OPEN_MODE_HTTP_GET, OPEN_TRANS_NONE);
network_status("N1:", &waiting, &connected, &err);   /* err 136 = end of data */
n = network_read_nb("N1:", buf, waiting);
network_close("N1:");
```

`tools/setup-linux.sh fujinet` (or `setup-macos.sh fujinet`) clones it at the tested commit into
`src/fujinet-network-cpc`; `make fujinet` builds the sample `samples/fnhello.c`. In your own program:
compile `$(DEV)/src/fujinet-network-cpc/src/fujinet-network.c` with
`-I $(DEV)/src/fujinet-network-cpc/include -I $(DEV)/lib/m4` and link it with `m4.rel` (add
`-DFN_NO_HTTP` if you only need TCP: about 5.5 KB smaller). What works and what doesn't (no HTTPS,
UDP or listening yet) is in its README.

It is not part of the default setup because of its licence: the kit is MIT, the library is
**GPL-3.0-or-later** (as fujinet-lib, so one program can use both). A program linking it is GPL-3
too; `lib/m4` alone stays MIT.

## Notes

- **Test server vs. real hardware:** the samples fetch from `127.0.0.1:8765`, the Mac running the
  emulator. On a real CPC + M4, use the Mac's LAN address instead.
- **Keyboard:** the kit starts the emulator with the PC key layout (each Mac key types its character).
  Joystick emulation is on: the cursor keys, Ctrl and Alt are the joystick until you switch it off
  in the emulator (Input menu).
- The emulator keeps its settings in `build/cpcse-home` (`CPCSE_HOME`), never in the home folder.
- **Ports:** test server 127.0.0.1:8765 only. The Atari kit (8000, UDP 9997) and the C64 kit
  (8001, TCP 1541) can run at the same time.
- CPCSyntaxError's licence is MIT; its `roms/` are Amstrad's firmware (free for emulators) and
  Duke's M4 ROM (included with his permission). The other M4 C libraries found
  (M4sockslib, cpc-sdcc) have no licence, so `lib/m4` is written from the documentation instead.

## Programs built with this kit

- [Retro Game Battle](https://github.com/joergr72idb/retro-game-battle) - its CPC client uses
  fujinet-network-cpc and shares its protocol code with the Atari, C64 and Apple II clients

- [cpc-telnet](https://github.com/joergr72idb/cpc-telnet) - a telnet client for the CPC with the M4 board,
  made for the [Berlin Blues BBS](https://github.com/joergr72idb/atari-fujinet-berlin-blues-bbs): 40 or 80 columns, ANSI
  cursor sequences, writes the session to a text file on the SD card or a disc

## A new project: `make new`

```sh
make new DIR=../my-game              # NAME=mygame for the program (default: the folder's name)
cd ../my-game/platforms/cpc && make run
```

writes a small C project that builds, runs and shoots at once:

- `my-game/core/` - the program (`main.c`: says hello, counts keys until RETURN) and
  `retro_platform.h`, the calls it may use: `rp_init`, `rp_clear`, `rp_print`, `rp_key`,
  `rp_wait_key`, `rp_exit`. The rules for portable C on all the kits' compilers are in that file.
- `my-game/platforms/cpc/` - this machine's layer (`platform.c`, `platform.h`) and a `Makefile` with
  `make`, `make run`, `make shot`, `make disk`, `make clean` and `make program` (prints the program's path).

`core/` is the same in every kit with `make new`. Run `make new DIR=../my-game` in another kit (e.g.
`development-kit-c64-and-fujinet`) and `platforms/c64/` joins the project around the same core; files
already in `core/` are kept. The project's Makefiles find the kit in `my-game/devkits/` or next to
the project folder; from anywhere else: `make DEV=/path/to/this/kit`.

A program started with `RUN"NAME"` restarts the CPC when it returns, so `rp_exit` waits for a key
first. The layer drops the joystick's moves (the firmware types them as keys); its fire buttons
type X and Z.

## Disk images: `make disk`

```sh
make disk PROGRAM=/path/to/GAME.BIN                # -> /path/to/GAME.dsk     # IMAGE=path: somewhere else
```

One file on a new DATA-format `.dsk` (iDSK), with its AMSDOS header (the kit's `tools/cpcbin.py` writes one), name 8.3 in capitals. With the M4 the SD card is the default drive: `|DISC` first, then `RUN"GAME`. Tested: CPCSyntaxError with the disc in drive A (its API's `load` command) runs `DEMO.BIN` from it.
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
| [Apple II and FujiNet](https://github.com/joergr72idb/development-kit-apple2-and-fujinet) | cc65, fujinet-lib, FujiNet Go Apple II |
| [Atari ST and STinG](https://github.com/joergr72idb/development-kit-atari-st-and-sting) | GCC (m68k-atari-mintelf), Hatari, EmuTOS |
| [IBM PC/AT and FujiNet](https://github.com/joergr72idb/development-kit-pc-and-fujinet) | Open Watcom, fujinet-lib, 86Box |
| [Sinclair QL (FujiNet planned)](https://github.com/joergr72idb/development-kit-ql-and-fujinet) | C68, GNU as, sQLux |
| [ZX Spectrum and the Spectranet](https://github.com/joergr72idb/development-kit-zx-spectrum-and-spectranet) | z88dk, Fuse |

## Built on the work of others

This kit is only glue: setup scripts that download and build other people's software at fixed
versions, plus Makefiles and settings that wire it together. Everything that does the real work
comes from these projects - used unmodified. **A warm thank you to all their maintainers and
contributors!**

- [SDCC](https://sdcc.sourceforge.net/) ([sources](https://sourceforge.net/projects/sdcc/)) - the C compiler for the Z80
- [RASM](https://github.com/EdouardBERGE/rasm) by Edouard Berge - the Z80 assembler
- [iDSK](https://github.com/cpcsdk/idsk) - CPC disc images
- [CPCSyntaxError](https://github.com/WacKEDmaN/CPCSyntaxError) - the emulator with M4 board emulation (sockets,
  `|HTTPGET`/`|HTTPMEM`, SD card); it brings Amstrad's CPC firmware (free for emulators) and Duke's M4 ROM
- the [M4 board](http://www.spinpoint.org/) by [Duke](https://github.com/M4Duke) - the hardware this kit is
  about; our `lib/m4` is written from his documented command interface
  ([m4info.txt](http://www.spinpoint.org/cpc/m4info.txt))

**Underneath:** [Homebrew](https://github.com/Homebrew/brew) or Debian/Ubuntu packages, [SDL](https://github.com/libsdl-org/SDL),
[CMake](https://github.com/Kitware/CMake) and [Ninja](https://github.com/ninja-build/ninja).

## Build your own reference library

The manuals of the time - programmer's references, technical guides, ROM listings, the
datasheets of the chips - are the best source for registers, addresses, timings and ROM or
operating system calls: better than memory, and much better than an AI's guess. This repository
cannot ship them, because most are still under copyright. **Everyone has to build their own
library.** Many CPC books and manuals are scanned on the Internet Archive
([archive.org](https://archive.org)); check the rights for each one before you download it.

Keep the PDFs next to the repositories, outside git, for example `../reference/<machine>/`, with a
text version of each (OCR, e.g. `ocrmypdf` and `pdftotext`) so that `grep` finds a register in
seconds. This repository's `CLAUDE.md` tells an AI agent to search that folder before it states a
hardware fact, and to name book and page; without the folder it says so instead of guessing.
