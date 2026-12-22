# Development kit for the Amstrad/Schneider CPC + M4 board: SDCC (C), RASM (assembler), iDSK (disc
# images), CPCSyntaxError (emulator with M4 incl. WiFi through the Mac's network) and lib/m4 (our
# own M4 library: HTTP into memory, TCP sockets, DNS). Tools in opt/
# (built by tools/setup-macos.sh or tools/setup-linux.sh).
#
#   make              build the samples: build/HELLOC.BIN, HELLOA.BIN, HELLO.BAS, DEMO.BIN + build/samples.dsk,
#                     and copy them onto the emulated M4's SD card (m4sd/)
#   make www          local test web server for the network samples (127.0.0.1:8765, samples/www)
#   SHOT_MS=ms        how long make shot runs, in milliseconds (the unit every kit understands)
#   make check        is the kit ready? tools, ROMs, system programs: ok / MISSING + the fix
#   make run          the emulator in a window, M4 on, SD card = m4sd/ (then: RUN"HELLOC")
#   make shot CMD='RUN"HELLOC"' KEYS='wait 100; key SPACE'   run without a visible window in real time,
#                     keys from KEYS (tools/cpcshot.py, the emulator's command API on API_PORT), FRAMES frames
#                     after CMD (default 600 = 12 s), screenshot in build/shot.png, text screen in
#                     build/shot.txt (tools/cpctext.py, for tests)
#   make fastshot CMD='RUN"HELLOC"'   the emulator's own headless mode: as fast as it can (not real
#                     time - network timing differs), no KEYS, screenshot in build/shot.png, sound in build/shot.wav
#   make mcp          the emulator in a window with its MCP server on 127.0.0.1:MCP_PORT (6129) and the
#                     command API on API_PORT, M4 on, test web server started: for AI agents (breakpoints,
#                     memory, registers, screen). SYM=build/fnhello.sym gives the debugger the C names;
#                     MCP_HIDDEN=1 hides the window. See README, "Debugging with an AI agent (MCP)"
#   PROGRAM=path      a program of your own (.BIN or .BAS, AMSDOS name of at most 8 characters) for run,
#                     shot, fastshot and mcp: copied onto the M4 SD card (m4sd/, name in capitals), and shot/
#                     fastshot type RUN"NAME" unless CMD is given - the name every kit understands
#   make disk         PROGRAM as a disc image: IMAGE=path (default: beside the program, .dsk), one file
#                     (RUN"NAME" from the disc); a .dsk as PROGRAM is copied
#   make new DIR=../my-game   a new C project from template/: my-game/core/ (the program, shared by the
#                     kits) + my-game/platforms/cpc/ (this machine's layer + Makefile); NAME=name for the
#                     program (default: the folder's name). Another kit's make new adds its machine.
#   make stop         stops this kit's emulators (make run, make mcp) and the test web server
#   make ports        can make shot start? fails when another program holds its ports (the command
#                     API, which make mcp holds too, and the test web server), and says which
#   make fujinet      optional: build/FNHELLO.BIN with fujinet-network-cpc (FujiNet's fujinet-lib
#                     network API on the M4; fetch it first: tools/setup-linux.sh|setup-macos.sh fujinet)

DEV       := $(CURDIR)
UNAME     := $(shell uname -s)
# SDCC: Homebrew's on macOS, the one on PATH (apt) on Linux
SDCC      := $(if $(filter Darwin,$(UNAME)),$(shell brew --prefix sdcc 2>/dev/null)/bin/sdcc,$(shell command -v sdcc 2>/dev/null))
SDASZ80   := $(dir $(SDCC))sdasz80
RASM      := $(DEV)/opt/rasm/rasm
IDSK      := $(DEV)/opt/idsk/iDSK
CPCSE     := $(DEV)/opt/cpcse
M4SD      := $(DEV)/m4sd
WWW_PORT  ?= 8765
FRAMES    ?= 600
# SHOT_MS=ms: how long make shot runs, in milliseconds - the unit all kits share; here
# 50 frames per second, counted from the moment CMD is typed (FRAMES= still works and wins)
SHOT_MS ?=
ifneq ($(SHOT_MS),)
ifneq ($(shell printf '%s' '$(SHOT_MS)' | grep -x '[0-9][0-9]*'),$(SHOT_MS))
$(error SHOT_MS=$(SHOT_MS): a number of milliseconds, e.g. SHOT_MS=5000)
endif
ifeq ($(origin FRAMES),file)
FRAMES := $(shell echo $$(( ($(SHOT_MS) * 50 + 500) / 1000 )))
endif
endif
CMD       ?= RUN"HELLOC"
# PROGRAM=file: see above; the copy on the SD card gets the name in capitals (AMSDOS)
PROGRAM   ?=
PROG_FILE := $(shell printf '%s' '$(notdir $(PROGRAM))' | tr a-z A-Z)
PROG_NAME := $(basename $(PROG_FILE))
ifneq ($(PROGRAM),)
ifeq ($(origin CMD),file)
CMD       := RUN"$(PROG_NAME)"
endif
endif
# fujinet-network-cpc (optional, GPL-3.0-or-later): fetched by the setup script's "fujinet" part,
# or point it at your own copy
FNCPC     ?= $(DEV)/src/fujinet-network-cpc

CFLAGS    := -mz80 -I lib/cpc -I lib/m4 --opt-code-size
# crt0 starts at &4000 (a JP to init), the code right after it
LDFLAGS   := -mz80 --no-std-crt0 --code-loc 0x4010 --data-loc 0

# the emulator: settings in build/cpcse-home (never next to the program or in the home folder)
CPCSE_ENV := CPCSE_HOME=$(DEV)/build/cpcse-home

OBJ       := build/obj

.PHONY: all sd www run shot fastshot mcp stop ports clean fujinet fncheck program check disk new versions

all: build/HELLOC.BIN build/HELLOA.BIN build/HELLO.BAS build/DEMO.BIN build/samples.dsk sd

$(OBJ)/crt0.rel: lib/cpc/crt0.s | $(OBJ)
	$(SDASZ80) -o $@ $<

$(OBJ)/%.rel: lib/cpc/%.c lib/cpc/cpc.h | $(OBJ)
	$(SDCC) $(CFLAGS) -c -o $@ $<

$(OBJ)/%.rel: lib/m4/%.c lib/m4/m4.h | $(OBJ)
	$(SDCC) $(CFLAGS) -c -o $@ $<

$(OBJ)/hello.rel: samples/hello.c lib/cpc/cpc.h lib/m4/m4.h | $(OBJ)
	$(SDCC) $(CFLAGS) -c -o $@ $<

# crt0 has to come first: its JP is the program's entry at &4000
build/HELLOC.BIN: $(OBJ)/crt0.rel $(OBJ)/hello.rel $(OBJ)/cpc.rel $(OBJ)/m4.rel
	$(SDCC) $(LDFLAGS) -o build/hello.ihx $^
	python3 -I tools/cpcbin.py build/hello.ihx $@

# the demo: C (network, screen), demo_fx.s (interrupts, colours, music) and the raster routine,
# generated with its timing counted in microseconds (RASTER_DELAY: from the interrupt to line 0)
RASTER_DELAY ?= 1010
build/demo_raster.s: samples/demo_raster.py Makefile | $(OBJ)
	python3 -I $< $(RASTER_DELAY) > $@

$(OBJ)/demo_raster.rel: build/demo_raster.s
	$(SDASZ80) -o $@ $<

$(OBJ)/demo_fx.rel: samples/demo_fx.s | $(OBJ)
	$(SDASZ80) -o $@ $<

$(OBJ)/demo.rel: samples/demo.c lib/cpc/cpc.h lib/m4/m4.h | $(OBJ)
	$(SDCC) $(CFLAGS) -c -o $@ $<

build/DEMO.BIN: $(OBJ)/crt0.rel $(OBJ)/demo.rel $(OBJ)/demo_fx.rel $(OBJ)/demo_raster.rel $(OBJ)/cpc.rel $(OBJ)/m4.rel
	$(SDCC) $(LDFLAGS) -o build/demo.ihx $^
	python3 -I tools/cpcbin.py build/demo.ihx $@

# optional: the fujinet-network sample, compiled with the library's sources
FN_CFLAGS := $(CFLAGS) -I $(FNCPC)/include

fncheck:
	@[ -f $(FNCPC)/src/fujinet-network.c ] || { echo "fujinet-network-cpc not found in $(FNCPC):"; \
	  echo "  run tools/setup-linux.sh fujinet (or tools/setup-macos.sh fujinet)"; exit 1; }

$(OBJ)/fujinet-network.rel: $(FNCPC)/src/fujinet-network.c $(FNCPC)/include/fujinet-network.h | $(OBJ)
	$(SDCC) $(FN_CFLAGS) -c -o $@ $<

$(OBJ)/fnhello.rel: samples/fnhello.c $(FNCPC)/include/fujinet-network.h lib/cpc/cpc.h | $(OBJ)
	$(SDCC) $(FN_CFLAGS) -c -o $@ $<

build/FNHELLO.BIN: $(OBJ)/crt0.rel $(OBJ)/fnhello.rel $(OBJ)/fujinet-network.rel $(OBJ)/m4.rel $(OBJ)/cpc.rel
	$(SDCC) $(LDFLAGS) -o build/fnhello.ihx $^
	python3 -I tools/cpcbin.py build/fnhello.ihx $@

fujinet: fncheck build/FNHELLO.BIN
	mkdir -p $(M4SD)
	cp build/FNHELLO.BIN $(M4SD)/

build/HELLOA.BIN: samples/hello.asm | $(OBJ)
	cd build && $(RASM) -o hello ../$< > logs/rasm.log 2>&1 || { cat logs/rasm.log; exit 1; }

# ASCII BASIC: LOAD/RUN on the CPC tokenizes it
build/HELLO.BAS: samples/hello.bas | $(OBJ)
	cp $< $@

build/samples.dsk: build/HELLOC.BIN build/HELLOA.BIN build/HELLO.BAS build/DEMO.BIN
	rm -f $@
	$(IDSK) $@ -n > /dev/null
	$(IDSK) $@ -i build/HELLOC.BIN > /dev/null      # one file per call; the header is kept
	$(IDSK) $@ -i build/HELLOA.BIN > /dev/null
	$(IDSK) $@ -i build/DEMO.BIN > /dev/null
	$(IDSK) $@ -i build/HELLO.BAS -t 0 > /dev/null

$(OBJ):
	mkdir -p $@ build/logs build/cpcse-home

sd: build/HELLOC.BIN build/HELLOA.BIN build/HELLO.BAS build/DEMO.BIN
	mkdir -p $(M4SD)
	cp $^ $(M4SD)/

# local web server for the samples, only on 127.0.0.1
# WWW_PROC: anchored at the first word (python3, or Homebrew's .../Python on macOS), so pgrep/pkill find the
# server and never the recipe shell, whose command line contains the same text
WWW_PROC  = ^[^ ]*[Pp]ython[^ ]* -m http.server $(WWW_PORT) --bind 127.0.0.1 --directory $(DEV)/samples/www
www: | $(OBJ)
	@pgrep -f "$(WWW_PROC)" >/dev/null || \
	  ( nohup python3 -m http.server $(WWW_PORT) --bind 127.0.0.1 --directory $(DEV)/samples/www \
	    >> build/logs/www.log 2>&1 & sleep 1 )

# M4 on, its SD card = m4sd/, PC key layout (each key types its character) - set once, the
# emulator keeps its own settings in build/cpcse-home/cpcse.ini after that
build/cpcse-home/cpcse.ini: | $(OBJ)
	printf 'm4=1\nm4net=1\nm4folder=%s\nkeymapping=pc\n' "$(M4SD)" > $@

# PROGRAM=file onto the SD card (nothing to do without PROGRAM)
program: | $(OBJ)
ifneq ($(PROGRAM),)
	@test -f '$(PROGRAM)' || { echo "PROGRAM=$(PROGRAM): no such file"; exit 1; }
	@case '$(suffix $(PROG_FILE))' in .BIN|.BAS) ;; *) echo "PROGRAM=$(PROGRAM): only .BIN or .BAS files"; exit 1;; esac
	@test $$(printf '%s' '$(PROG_NAME)' | wc -c) -le 8 || { echo "PROGRAM=$(PROGRAM): AMSDOS names have at most 8 characters"; exit 1; }
	mkdir -p $(M4SD)
	cp '$(PROGRAM)' $(M4SD)/$(PROG_FILE)
endif

run: all program www build/cpcse-home/cpcse.ini
	cd $(CPCSE) && $(CPCSE_ENV) ./cpcse --roms $(CPCSE)/roms

# real time with a hidden window, driven through the emulator's command API (tools/cpcshot.py)
KEYS      ?=
API_PORT  ?= 6128
# shot and fastshot clean up after themselves: a test web server they started is stopped at the end
# (one that was running before keeps running), also when the run fails.
# the text screen of a shot: build/shot.png against the OS ROM's font (tools/cpctext.py)
FONT_ROM := $(CPCSE)/roms/Amstrad CPC 6128 OS (1985)(Amstrad).bin
SHOT_TEXT = python3 -I tools/cpctext.py build/shot.png '$(FONT_ROM)' build/shot.txt
WWW_WAS = was=$$(pgrep -f "$(WWW_PROC)" >/dev/null && echo 1); $(MAKE) -s www WWW_PORT=$(WWW_PORT) || exit 1
WWW_END = rc=$$?; [ -n "$$was" ] || pkill -f "$(WWW_PROC)" || true; exit $$rc
shot: all program build/cpcse-home/cpcse.ini | $(OBJ)
	rm -f build/shot.png build/shot.txt
	@$(WWW_WAS); \
	echo "cpcshot.py $(API_PORT) $(FRAMES) '$(CMD)\n' ..."; \
	python3 -I tools/cpcshot.py $(API_PORT) $(FRAMES) '$(CMD)\n' '$(KEYS)' $(DEV)/build/shot.png -- \
	  sh -c 'cd $(CPCSE) && exec env $(CPCSE_ENV) ./cpcse --roms $(CPCSE)/roms "$$@"' cpcse \
	  && $(SHOT_TEXT) && echo "text screen: build/shot.txt"; \
	$(WWW_END)

# for AI agents: the emulator's own MCP server (Streamable HTTP, http://127.0.0.1:MCP_PORT/mcp) and command
# API; the window stays visible so you can watch (MCP_HIDDEN=1: hidden, as in make shot)
MCP_PORT   ?= 6129
MCP_HIDDEN ?=
SYM        ?=
mcp: all program www build/cpcse-home/cpcse.ini $(if $(SYM),$(SYM))
	cd $(CPCSE) && $(CPCSE_ENV) $(if $(MCP_HIDDEN),CPCSE_HIDDEN_WINDOW=1) ./cpcse --roms $(CPCSE)/roms \
	  --mcp=$(MCP_PORT) --api=$(API_PORT) $(if $(SYM),--symbols $(abspath $(SYM)))

# the C programs' symbols for the debugger: SDCC's .noi -> name EQU &addr
build/%.sym: build/%.noi
	python3 -I tools/noi2sym.py $< $@

# headless and as fast as it can: the shot mode finds its ROMs only in the current folder, hence the cd
fastshot: all program | $(OBJ)
	rm -f build/shot.png build/shot.txt
	@$(WWW_WAS); \
	(cd $(CPCSE) && $(CPCSE_ENV) ./cpcse --shot $(DEV)/build/shot.bmp --model cpc6128 \
	  --frames $(FRAMES) --m4 $(M4SD) --type '$(CMD)\n' --wav $(DEV)/build/shot.wav > $(DEV)/build/logs/shot.log 2>&1); \
	$(WWW_END)
	$(if $(filter Darwin,$(UNAME)),sips -s format png build/shot.bmp --out build/shot.png > /dev/null,python3 -I tools/bmp2png.py build/shot.bmp build/shot.png)
	@$(SHOT_TEXT)
	@echo "screenshot: build/shot.png, text screen: build/shot.txt"

# this kit's emulators (make run, make mcp, a shot's): their command line starts with the program
# and holds the kit's own ROM folder, so another CPCSyntaxError stays, and so do shells whose
# command line only names it (a running shot's); [.] keeps it from matching this recipe's shell
CPCSE_PROC = ^[.]/cpcse --roms $(CPCSE)/roms
# make ports: the ports make shot listens on, free or held by this kit's own test web server (the
# shot uses that one again); tools/portcheck.py names the program that holds one
ports:
	@python3 -I tools/portcheck.py --own '$(WWW_PROC)' \
	  'tcp:$(API_PORT):emulator command API of make shot (make mcp holds it too)' \
	  'tcp:$(WWW_PORT):test web server'

stop:
	@pkill -f "$(CPCSE_PROC)" && echo "stopped this kit's emulator" || true
	@pkill -f "$(WWW_PROC)" || true

# make check: is the kit ready? Every tool, ROM and system program the targets need: ok, MISSING
# (with the command that fixes it) or optional; it fails (make exits non-zero) when something required is missing
# make versions: what this kit has built on this computer, one "name: version" line per part
# (git checkouts in src/, versions in download names, tools from apt/brew) - for bug reports
versions:
	@tools/versions.sh 'SDCC=$(SDCC) --version'

check:
	@ok=1; \
	need() { if [ -n "$$1" ] && [ -e "$$1" ]; then printf 'ok        %s\n' "$$2"; else printf 'MISSING   %s - %s\n' "$$2" "$$3"; ok=0; fi; }; \
	cmd()  { if command -v "$$1" >/dev/null 2>&1; then printf 'ok        %s\n' "$$1"; else printf 'MISSING   %s - %s\n' "$$1" "$$2"; ok=0; fi; }; \
	may()  { if [ -e "$$1" ]; then printf 'ok        %s\n' "$$2"; else printf 'optional  %s - %s\n' "$$2" "$$3"; fi; }; \
	tested() { v=$$($$2 2>/dev/null | grep -oE '[0-9]+\.[0-9]+(\.[0-9]+)?' | head -1); [ -n "$$v" ] || return 0; \
	  if [ "$$v" = "$$3" ]; then printf 'ok        %s %s (the tested version)\n' "$$1" "$$v"; \
	  else printf 'note      %s %s here, the kit was tested with %s: builds and shots may differ\n' "$$1" "$$v" "$$3"; fi; }; \
	need '$(SDCC)' 'SDCC' 'sudo apt install sdcc (macOS: brew install sdcc)'; \
	tested 'SDCC' '$(SDCC) --version' '4.5.0'; \
	need '$(RASM)' 'RASM' 'tools/setup-linux.sh rasm (macOS: tools/setup-macos.sh rasm)'; \
	need '$(IDSK)' 'iDSK' 'tools/setup-linux.sh idsk (macOS: tools/setup-macos.sh idsk)'; \
	need '$(CPCSE)/cpcse' 'CPCSyntaxError' 'tools/setup-linux.sh cpcse (macOS: tools/setup-macos.sh cpcse)'; \
	need '$(FONT_ROM)' 'the 6128 OS ROM (font for build/shot.txt)' 'tools/setup-linux.sh cpcse (macOS: tools/setup-macos.sh cpcse)'; \
	cmd 'python3' 'sudo apt install python3 (macOS: brew install python3)'; \
	may '$(FNCPC)/include' 'fujinet-network-cpc (make fujinet)' 'not there: tools/setup-linux.sh fujinet (macOS: tools/setup-macos.sh fujinet)'; \
	if [ $$ok = 1 ]; then echo "the kit is ready"; else echo "the kit is NOT ready: see MISSING above"; exit 1; fi

clean:
	rm -rf build/obj build/*.BIN build/*.BAS build/*.dsk build/*.ihx build/*.map build/*.lk build/*.noi build/*.sym build/shot.* build/demo_raster.s

# make new: core/ only where a file is missing (a second kit keeps the project's own program);
# DIR and NAME only from the command line (WSL sets NAME in the environment: the computer's
# name; the QL kit has a DIR of its own)
NEW_MACHINE := cpc
NEW_NAME     = $(shell printf %s '$(if $(filter command line,$(origin NAME)),$(NAME),$(notdir $(abspath $(DIR))))' | tr A-Z a-z | tr -cd a-z0-9)
new:
	@[ '$(origin DIR)' = 'command line' ] || { echo 'usage: make new DIR=../my-game [NAME=mygame]'; exit 2; }
	@[ ! -e '$(DIR)/platforms/$(NEW_MACHINE)' ] || { echo '$(DIR)/platforms/$(NEW_MACHINE) exists already'; exit 1; }
	@n='$(NEW_NAME)'; n=$${n:-hello}; t='$(DIR)/platforms/$(NEW_MACHINE)'; \
	mkdir -p '$(DIR)/core' "$$t" || exit 1; \
	for f in template/core/*; do \
	    if [ -e '$(DIR)/core/'$${f##*/} ]; then echo "$(DIR)/core/$${f##*/} is there already: kept"; \
	    else cp "$$f" '$(DIR)/core/' || exit 1; fi; done; \
	for f in template/platforms/$(NEW_MACHINE)/* template/platforms/$(NEW_MACHINE)/.gitignore; do \
	    sed "s/@NAME@/$$n/g" "$$f" > "$$t/$${f##*/}" || exit 1; done; \
	echo "$$t: $$n for the $(NEW_MACHINE) - next: cd $$t && make run"; \
	case '$(abspath $(DIR))' in '$(abspath ..)'/*) ;; *) \
	    echo "(the project is not next to this kit: build there with make DEV=$(CURDIR))";; esac

# make disk: the program on a .dsk of its own (DATA format), for a real drive, a Gotek or a
# FujiNet. The file keeps its AMSDOS header (the kit's tools/cpcbin.py writes one for .BIN files),
# so RUN"NAME" knows where to load and start it. The name: 8.3, in capitals.
IMAGE     ?= $(basename $(PROGRAM)).dsk
disk:
	@[ -f '$(PROGRAM)' ] || { echo "make disk: PROGRAM=file is missing or does not exist"; exit 2; }
	@[ $$(printf '%s' '$(basename $(PROG_FILE))' | wc -c) -le 8 ] || { echo "make disk: $(PROG_FILE): AMSDOS names have at most 8 characters"; exit 2; }
	@mkdir -p '$(dir $(IMAGE))'
	@if [ '$(suffix $(PROGRAM))' = .dsk ]; then [ '$(abspath $(PROGRAM))' = '$(abspath $(IMAGE))' ] || cp '$(PROGRAM)' '$(IMAGE)'; else \
	  rm -rf '$(IMAGE)' build/disk && mkdir -p build/disk && cp '$(PROGRAM)' 'build/disk/$(PROG_FILE)' && \
	  $(IDSK) '$(IMAGE)' -n >/dev/null 2>&1 && $(IDSK) '$(IMAGE)' -i 'build/disk/$(PROG_FILE)' >/dev/null 2>&1 && rm -rf build/disk; fi
	@echo "disk image: $(IMAGE)"
