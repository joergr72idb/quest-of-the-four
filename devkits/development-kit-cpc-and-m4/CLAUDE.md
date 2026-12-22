# CLAUDE.md - Development kit for the CPC and the M4 board

Toolchain only - real programs live in their own project folders and point `DEV` here.

- Everything is built by `tools/setup-macos.sh` / `tools/setup-linux.sh` (keep their pinned versions in step) into
  `opt/` (sources `src/`, logs `build/logs/`). SDCC is the Homebrew one (macOS) or the apt one (Linux).
  CPCSyntaxError is pinned (`CPCSE_TAG`): it changes almost daily - update on purpose and retest.
- The emulator stores its settings next to the program unless `CPCSE_HOME` is set: always run it with
  `CPCSE_HOME=build/cpcse-home` (the Makefile does).
- `make shot` (since 2026-11-16) = real time: `CPCSE_HIDDEN_WINDOW=1` + `--api=API_PORT` (6128), driven by
  tools/cpcshot.py (JSON lines: `type` with wait=1, `key` = 4 frames down/4 up, `frames N`, `screenshot`, `quit`).
  Cursor keys/Ctrl reach the program as joystick 0 (joystick emulation on in cpcse.ini). Tested with HELLOC, a
  restart + `PRINT 6*7`, and RGB's CPC client vs server + bot (moves arrived). The old headless `--shot` run is
  `make fastshot`: it runs unthrottled (~2x real time), which broke a network match timed in frames.
- Never run `cpcse` without `CPCSE_HOME` (it writes settings next to the program); `cpcse --help` is no option -
  it starts the GUI. Options are in src/gui/main.cpp, the API in docs/external-debugging.md.
- Headless `--shot` (`make fastshot`) ignores `--roms` and looks for `roms/` in the current folder: run it from
  `opt/cpcse` with absolute paths. Check results by reading `build/shot.png` (macOS converts with `sips`,
  Linux with `tools/bmp2png.py`). Typing (`--type`) needs ~600 frames before the result is on screen;
  fewer and the text never appears.
- Don't put `\` before `&` in `CMD` - it reaches the CPC literally.
- Sound: only the headless mode records (`--wav`/`--record` are read in main.cpp's `--shot` path; the GUI ignores
  them) - `make fastshot` writes build/shot.wav. The AY output has a DC offset (no coupling capacitor), so a
  spectrogram shows a band from 0 Hz: not a bug in the tune (2026-11-17).
- Screenshots go through a smoothing filter: edges between colours blend over a few pixels (2026-12-17: white on
  black stays sharp, bright green and mode 2 yellow blend 1-2 columns; mode 2 glyphs start at column 63, mode 1
  matches at 64). To check raster
  timing, decode the PNG and compare border (x=20, x=750) with the screen (x=66, x=700) line by line; a screen line
  is 2 PNG rows, screen line 0 is PNG row 78, 1 us = 16 PNG pixels.
- samples/demo: the raster routine is generated (samples/demo_raster.py -> build/demo_raster.s) with the timing in
  NOPs (OUTI 5, LDI 5, ADD HL 3, LD rr,nn 3, EXX 1). `RASTER_DELAY` 1010 puts the colour writes into the
  horizontal blank (checked with a moving test pattern, 2026-11-17). `--dumpram file` (headless) dumps the RAM;
  the demo's frame counter rose 100 in 100 frames: 50 fps.
- `RUN"X"` of a binary resets the firmware, and the CPC restarts when the program returns: samples wait
  for a key. `LOAD` of a binary into &4000 needs `MEMORY &3FFF` first (else "Memory full").
- SDCC: `crt0.s` must be the first object (its JP at &4000 is the entry); `--code-loc 0x4010`.
  Since 2026-11-17 crt0 clears `_DATA` and sets its own 1 KB stack (`_STACK`, last area): the firmware's stack
  (SP &BFC8 in main, &BF00-&BFFF) overflowed into firmware RAM - fujinet-network-cpc's test failed depending on
  where its data was (painted: everything down to &BF00 used). HIMEM with the M4 ROM is &A5F7: code + data +
  stack must end below it (map: s__STACK + l__STACK). The stack must stay above &4000 (lower ROM). Checked:
  HELLOC, FNHELLO, DEMO with RUN. `MEMORY &3FFF:LOAD"HELLOC":CALL &4000` restarts HELLOC after its key
  instead of returning to BASIC - old crt0 too, not looked into yet.
  `tools/cpcbin.py` turns the .ihx into an AMSDOS binary. iDSK takes one `-i` per call.
- **Real M4 vs CPCSyntaxError (2026-12-06, firmware 2.0.8 on a real 6128):** C_NETCONNECT answers **1** on a
  real M4 (the socket number) where the emulator answers 0: only 0xFF is a refusal (`m4_connect` fixed; Quest of
  the Four's CPC client then connected and played). Status right after the connect was already 0 on both.
- M4 protocol details verified against Duke's examples and the emulator source: sizes and ports are
  little-endian, IP addresses last octet first, the socket table updates by itself (poll it).
  `|HTTPGET`/`|HTTPMEM` are not emulated by the "1984" emulator - CPCSyntaxError does them.
- `m4_listen` (2026-11-17): C_NETBIND (ip 0 = all) + C_NETLISTEN + C_NETACCEPT, as Duke's tcpserv.s - the socket
  becomes the connection, listening stops (CPCSyntaxError closes the listening fd on accept and binds to 127.0.0.1
  unless its LAN option is on). Tested through fujinet-network-cpc's T5 (two clients one after the other); not
  yet on a real M4.
- `build/shot.txt` (2026-12-17, shot + fastshot): tools/cpctext.py matches 8x8 cells of build/shot.png against the
  6128 OS ROM font at &3800 (`FONT_ROM`; checked in the ROM file: 'A', 'g'), brightness split per cell (middle of
  each pixel), exact or nearest within 4 pixels, both polarities; mode + column offset searched (60-68, most exact
  matches). ~1 s. Tested: HELLOC, Quest client (green line), BASIC MODE 0/1/2, PEN/PAPER swapped, pens 2/3.
  Typed CMDs need ~8 frames a key before the shot: a short SHOT_MS shoots half-typed screens.
- Test server: `make www` (127.0.0.1:8765, samples/www). `make shot`/`fastshot` start it inside the recipe and stop
  it at the end unless it ran before (WWW_WAS/WWW_END, 2026-12-17; tested: own, kept, failing). `build/logs/www.log` shows the requests that
  arrived - a quick way to verify network code without the screen.
- Optional fujinet-network-cpc (GPL-3, our own repo): setup part `fujinet` clones it at `FNCPC_REV` into
  `src/fujinet-network-cpc` (not in the default run - the kit stays MIT); `make fujinet` builds
  samples/fnhello.c -> FNHELLO.BIN. Test: `make shot CMD='RUN"FNHELLO"' FRAMES=600`
  (two GET /hello.txt in www.log). Bump `FNCPC_REV` in both setup scripts together. Last bump 2026-11-17 to
  c7592dd (+ TCP server, translation, JSON; needs this kit's `m4_listen` and crt0 stack): FNHELLO checked as above on Debian 13.
- macOS: `setup-macos.sh` applies `tools/patches/cpcse-hidden-window-no-vsync.patch` (2026-11-16): with
  `CPCSE_HIDDEN_WINDOW` SDL3's Cocoa swap waited forever for a refresh of the hidden window - `make shot` timed
  out on the first API call. Check the patch still applies when bumping `CPCSE_TAG`. Never `cp` over a signed
  binary that ran before (macOS kills the new one, exit 137): `rm` first.
- **MCP (2026-12-09):** CPCSyntaxError v0.16.0 has its own MCP server (`--mcp`, Streamable HTTP
  127.0.0.1:6129/mcp, 23 tools, src/gui/devserver.cpp, docs/external-debugging.md). `make mcp` starts it with
  `--api`, M4, test server; `SYM=` loads a symbol file (`build/%.sym` from SDCC's .noi via tools/noi2sym.py:
  `name EQU &addr`, the emulator's format). `.mcp.json` registers it as `cpcse` through tools/cpc_mcp.py (2026-12-17): a stdio bridge (stdlib only) that POSTs
  each JSON-RPC line to the emulator and prints its reply - all eight kits speak stdio MCP now
  (one transport for tools that drive several kits). The emulator has no sessions and answers plain JSON (202 for notifications); without it the bridge answers
  initialize itself and every other request with "start make mcp". Tool arguments: `addr` (not
  address), `timeout_ms`; `type_text` wait=false when a breakpoint will hit (with wait=true it answers with an error when the
  machine stops, per the docs - not tested).
  SDCC (sdcccall 1) passes the first 16-bit argument in HL: checked at `_network_open` (HL -> the URL).
  Decided with the user: no own MCP server for now (the kit add-on `make mcp` instead).
- `retrokit.json` (2026-12-17) describes the kit for tools that drive several kits (format 0.1, see README):
  keep it in step when targets, variables, ports, outputs, key commands or the MCP server change.
- `make new` (2026-12-22): `template/core/` is a copy of the Retro Workbench's `template/core/` (its `tools/sync-template.sh` writes it, its unit test checks it): change it there, not here. `template/platforms/*/` is this kit's own.

## Reference library (local, never in git)

- Before stating registers, addresses, timings or ROM/BIOS/OS calls, search the private reference
  library first: `cd ../reference && _tools/find.sh PATTERN cpc` (CPC books). Name the source with book
  and PDF page (e.g. "Programmierlexikon für den Atari ST p.90"). The text is OCR: check hex values
  and tables on the PDF page itself. If the library is missing (another computer) or has nothing,
  say so instead of guessing.
