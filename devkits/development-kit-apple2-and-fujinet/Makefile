# Development kit for the Apple II + FujiNet: cc65 (C + ca65), fujinet-lib, cadius (ProDOS disk
# images), ProDOS 2.4.3 (boot disks) and FujiNet Go Apple II (AppleWin core + FujiNet built in).
# All tools live in opt/ (built by tools/setup-macos.sh or tools/setup-linux.sh).
#
#   make              the demo sample: build/demo.po (ProDOS boot disk with DEMO.SYSTEM)
#   SHOT_MS=ms        how long make shot runs, in milliseconds (the unit every kit understands)
#   make check        is the kit ready? tools, ROMs, system programs: ok / MISSING + the fix
#   make run DISK=path/to/disk.po   put a disk image on the emulated FujiNet's SD card, start the emulator
#   make run                        just start the emulator (it boots into FujiNet's CONFIG)
#   make shot DISK=disk.po KEYS='wait 300; type Hello; key RETURN'
#                                   headless run (no window): boots the disk straight away (no CONFIG),
#                                   types KEYS, after FRAMES frames (default 900 = 15 s) the screen ->
#                                   build/shot.png, the text screen -> build/shot.txt, FujiNet's log ->
#                                   build/shot.fujinet.log, the sound -> build/shot.wav. Without DISK it stays in CONFIG.
#   PROGRAM=disk.po                 the same as DISK=, for run, shot and mcp - the name every kit understands
#   make new DIR=../my-game   a new C project from template/: my-game/core/ (the program, shared by the
#                     kits) + my-game/platforms/apple2/ (this machine's layer + Makefile); NAME=name for the
#                     program (default: the folder's name). Another kit's make new adds its machine.
#   make disk PROGRAM=file          a ProDOS boot disk that starts the program by itself: IMAGE=path (default:
#                                   beside the program, .po); a .po as PROGRAM is copied, anything else goes
#                                   on as NAME.SYSTEM (a ProDOS system program, loaded at $2000)
#   make mcp [DISK=disk.po] [MCP_HIDDEN=1]
#                                   the machine for an AI agent: tools/a2_mcp.py (.mcp.json) drives and debugs
#                                   it through tools/a2ctl (FujiNet Go's debugger on build/mcp/a2.sock); boots
#                                   DISK (default build/demo.po) with labels from NAME.lbl next to it
#
# In CONFIG: host SD -> the image -> slot 1 -> ESC boots it.
# Ports: 1985 (emulator <-> FujiNet, SmartPort over SLIP) and 64001 (FujiNet web UI), 127.0.0.1 only.
#   make ports        can make shot start? fails while make run or make mcp (or another program)
#                     holds them, and says which

DEV     := $(CURDIR)
APP     := $(if $(filter Darwin,$(shell uname -s)),$(DEV)/opt/fngo/FujiNet Go Apple II.app/Contents/MacOS/FujiNet Go Apple II,$(DEV)/opt/fngo/fujinet-go-apple2-gnome)
# settings and data in build/, never in ~/.config or ~/.local/share
XDG_ENV := XDG_CONFIG_HOME=$(DEV)/build/xdg-config XDG_DATA_HOME=$(DEV)/build/xdg-data
SD      := $(DEV)/build/xdg-data/fujinet-go-apple2/fujinet/SD

# PROGRAM=image: the disk under the name all kits share (DISK= still works and wins)
PROGRAM ?=
ifneq ($(PROGRAM),)
ifeq ($(origin DISK),undefined)
DISK    := $(PROGRAM)
endif
endif

.PHONY: all run shot mcp ports clean check disk new versions

# ---- the demo sample: a ProDOS boot disk that starts DEMO.SYSTEM by itself (build/demo.po)
CL65    := $(DEV)/opt/cc65/bin/cl65
FNLIB   := $(DEV)/opt/fujinet-lib
FNLIBA  := $(wildcard $(FNLIB)/fujinet-apple2-*.lib)
CADIUS  := $(DEV)/opt/cadius/cadius
PRODOS  := $(DEV)/opt/prodos/PRODOS
BOOT    := $(DEV)/opt/prodos/bootblocks.bin
export CC65_HOME := $(DEV)/opt/cc65/share/cc65

all: build/demo.po

build/DEMO.SYSTEM: samples/demo.c samples/demo_fx.s
	mkdir -p build
	$(CL65) -t apple2enh -O -I $(FNLIB) -C apple2enh-system.cfg -m build/demo.map -Ln build/demo.lbl -o $@ \
	  samples/demo.c samples/demo_fx.s $(FNLIBA)

# cadius takes type and load address from the name suffix (#FF2000 = SYS at $2000) and writes no
# boot blocks: they come from the ProDOS 2.4.3 disk. The image contains ProDOS: never commit it.
build/demo.po: build/DEMO.SYSTEM $(PRODOS) $(BOOT)
	rm -rf $@ build/disk
	mkdir -p build/disk
	cp $(PRODOS) build/disk/PRODOS#FF0000
	cp build/DEMO.SYSTEM build/disk/DEMO.SYSTEM#FF2000
	$(CADIUS) CREATEVOLUME $@ DEMO 140KB --quiet
	$(CADIUS) ADDFILE $@ /DEMO build/disk/PRODOS#FF0000 --quiet
	$(CADIUS) ADDFILE $@ /DEMO build/disk/DEMO.SYSTEM#FF2000 --quiet
	dd if=$(BOOT) of=$@ bs=1024 count=1 conv=notrunc 2>/dev/null

# make check: is the kit ready? Every tool, ROM and system program the targets need: ok, MISSING
# (with the command that fixes it) or optional; it fails (make exits non-zero) when something required is missing
# make versions: what this kit has built on this computer, one "name: version" line per part
# (git checkouts in src/, versions in download names, tools from apt/brew) - for bug reports
versions:
	@tools/versions.sh 'fujinet-lib=head -5 opt/fujinet-lib/Changelog.md' 'ProDOS=ls opt/prodos | tr _ .'

check:
	@ok=1; \
	need() { if [ -n "$$1" ] && [ -e "$$1" ]; then printf 'ok        %s\n' "$$2"; else printf 'MISSING   %s - %s\n' "$$2" "$$3"; ok=0; fi; }; \
	cmd()  { if command -v "$$1" >/dev/null 2>&1; then printf 'ok        %s\n' "$$1"; else printf 'MISSING   %s - %s\n' "$$1" "$$2"; ok=0; fi; }; \
	may()  { if [ -e "$$1" ]; then printf 'ok        %s\n' "$$2"; else printf 'optional  %s - %s\n' "$$2" "$$3"; fi; }; \
	need '$(CL65)' 'cc65' 'tools/setup-linux.sh cc65 (macOS: tools/setup-macos.sh cc65)'; \
	need '$(firstword $(FNLIBA))' 'fujinet-lib' 'tools/setup-linux.sh fujinet-lib (macOS: tools/setup-macos.sh fujinet-lib)'; \
	need '$(CADIUS)' 'cadius' 'tools/setup-linux.sh cadius (macOS: tools/setup-macos.sh cadius)'; \
	need '$(PRODOS)' 'ProDOS' 'tools/setup-linux.sh prodos (macOS: tools/setup-macos.sh prodos)'; \
	need '$(BOOT)' 'ProDOS boot blocks' 'tools/setup-linux.sh prodos (macOS: tools/setup-macos.sh prodos)'; \
	need '$(APP)' 'FujiNet Go Apple II' 'tools/setup-linux.sh fngo (macOS: tools/setup-macos.sh fngo)'; \
	need '$(FNGO_B)/core/libapple2session.a' 'FujiNet Go session library (shot, mcp)' 'tools/setup-linux.sh fngo (macOS: tools/setup-macos.sh fngo)'; \
	cmd 'python3' 'sudo apt install python3 (macOS: brew install python3)'; \
	cmd '$(CXX)' 'sudo apt install build-essential (macOS: brew install Xcode command line tools), for shot and mcp'; \
	if pkg-config --exists sdl3 2>/dev/null; then printf 'ok        %s\n' 'SDL3 (pkg-config sdl3)'; else printf 'MISSING   %s - %s\n' 'SDL3 (pkg-config sdl3)' 'sudo apt install libsdl3-dev (macOS: brew install sdl3), for shot and mcp'; ok=0; fi; \
	if [ $$ok = 1 ]; then echo "the kit is ready"; else echo "the kit is NOT ready: see MISSING above"; exit 1; fi

clean:
	rm -rf build/DEMO.SYSTEM build/demo.po build/demo.map build/demo.lbl build/disk build/shot.* build/mcp

run:
	mkdir -p "$(SD)"
	$(if $(DISK),cp "$(DISK)" "$(SD)/")
	$(XDG_ENV) "$(APP)"

# ---- make shot: tools/a2shot.c on FujiNet Go's session library (built by the setup script in
# build/fngo), with its own settings and SD card in build/shot-config and build/shot-data, so `make
# run`'s CONFIG settings stay as they are. Ports 1985/64001 are fixed: not while `make run` is open.
FNGO_SRC  := $(DEV)/src/fujinet-go-apple2-desktop
FNGO_B    := $(DEV)/build/fngo
FNGO_LIBS := $(addprefix $(FNGO_B)/core/,libapple2session.a applewin-libretro/applewin_libretro.a \
             applewin-common2/libcommon2.a applewin-source/libappleii.a applewin-libyaml/libyaml.a \
             applewin-minizip/libminizip.a applewin-resource/libapple2roms.a applewin-libwindows/libwindows.a)
SDL3_LIBS ?= $(shell pkg-config --libs sdl3 2>/dev/null || echo -lSDL3)
FRAMES    ?= 900
# SHOT_MS=ms: how long make shot runs, in milliseconds - the unit all kits share; here
# 60 frames per second, counted from power-on (FRAMES= still works and wins)
SHOT_MS ?=
ifneq ($(SHOT_MS),)
ifneq ($(shell printf '%s' '$(SHOT_MS)' | grep -x '[0-9][0-9]*'),$(SHOT_MS))
$(error SHOT_MS=$(SHOT_MS): a number of milliseconds, e.g. SHOT_MS=5000)
endif
ifeq ($(origin FRAMES),file)
FRAMES := $(shell echo $$(( ($(SHOT_MS) * 60 + 500) / 1000 )))
endif
endif
KEYS      ?=
SHOT_DATA := $(DEV)/build/shot-data

build/a2shot: tools/a2shot.c $(FNGO_B)/core/libapple2session.a
	$(CXX) -O2 -x c -std=gnu11 -Wall -I $(FNGO_SRC)/core/include -c $< -o build/a2shot.o
	$(CXX) -o $@ build/a2shot.o $(FNGO_LIBS) -lz $(SDL3_LIBS) -lpthread -ldl

# make mcp: tools/a2ctl.c (the session with FujiNet Go's debugger on a Unix socket) for tools/a2_mcp.py
SDL3_CFLAGS ?= $(shell pkg-config --cflags sdl3 2>/dev/null)
build/a2ctl: tools/a2ctl.c $(FNGO_B)/core/libapple2session.a
	$(CXX) -O2 -x c -std=gnu11 -Wall -I $(FNGO_SRC)/core/include $(SDL3_CFLAGS) -c $< -o build/a2ctl.o
	$(CXX) -o $@ build/a2ctl.o $(FNGO_LIBS) -lz $(SDL3_LIBS) -lpthread -ldl

# make mcp [DISK=image] [LABELS=file.lbl] [MCP_HIDDEN=1]: the machine boots DISK (default the demo) from
# the SD card in build/mcp-data, with its own settings in build/mcp-config; socket build/mcp/a2.sock
MCP_DISK   = $(abspath $(or $(DISK),build/demo.po))
MCP_LABELS = $(abspath $(or $(LABELS),$(basename $(MCP_DISK)).lbl))
mcp: build/a2ctl
	mkdir -p "$(DEV)/build/mcp-data/fujinet/SD" build/mcp build/logs
	cp "$(MCP_DISK)" "$(DEV)/build/mcp-data/fujinet/SD/"
	printf '{"disk": "%s", "labels": "%s"}\n' "$(notdir $(MCP_DISK))" "$(MCP_LABELS)" > build/mcp/session.json
	$(if $(MCP_HIDDEN),,A2CTL_WINDOW=1) build/a2ctl $(DEV)/build/mcp-config $(DEV)/build/mcp-data \
	  $(FNGO_SRC)/tools/fujinet/work/out $(DEV)/build/mcp/a2.sock $(notdir $(MCP_DISK)) 2>&1 | tee build/logs/mcp.log

$(FNGO_B)/core/libapple2session.a:
	@echo "FujiNet Go's build is missing in build/fngo - run tools/setup-linux.sh fngo (or setup-macos.sh fngo)"; exit 1

# make ports: the two fixed ports make shot needs (tools/portcheck.py names who holds one)
ports:
	@python3 -I tools/portcheck.py 'tcp:1985:emulator <-> FujiNet (make run and make mcp hold it too)' \
	  'tcp:64001:FujiNet web UI'

shot: build/a2shot
	mkdir -p "$(SHOT_DATA)/fujinet/SD" build/logs
	$(if $(DISK),cp "$(DISK)" "$(SHOT_DATA)/fujinet/SD/")
	rm -f build/shot.png build/shot.txt build/shot.fujinet.log build/shot.wav
	build/a2shot $(DEV)/build/shot-config $(SHOT_DATA) $(FNGO_SRC)/tools/fujinet/work/out $(FRAMES) \
	  '$(KEYS)' $(DEV)/build/shot $(notdir $(DISK)) > build/logs/shot.log 2>&1 \
	  || { grep -a 'a2shot' build/logs/shot.log; exit 1; }
	@grep -a 'a2shot:' build/logs/shot.log | sed 's/^.*a2shot:/a2shot:/'
	@echo "screenshot: build/shot.png, text: build/shot.txt"

# make new: core/ only where a file is missing (a second kit keeps the project's own program);
# DIR and NAME only from the command line (WSL sets NAME in the environment: the computer's
# name; the QL kit has a DIR of its own)
NEW_MACHINE := apple2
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

# make disk: like build/demo.po - ProDOS, then the program as the first .SYSTEM file, which ProDOS
# starts by itself. Volume and file name from the program's name (capitals, letters and digits,
# starting with a letter, at most 15 characters: ProDOS's rules).
IMAGE     ?= $(basename $(PROGRAM)).po
PDNAME    := $(shell n='$(basename $(basename $(notdir $(PROGRAM))))'; printf '%s' "$$n" | tr a-z A-Z | tr -cd 'A-Z0-9' | sed 's/^[0-9]*//' | cut -c1-8)
disk:
	@[ -f '$(PROGRAM)' ] || { echo "make disk: PROGRAM=file is missing or does not exist"; exit 2; }
	@mkdir -p '$(dir $(IMAGE))'
	@if [ '$(suffix $(PROGRAM))' = .po ]; then [ '$(abspath $(PROGRAM))' = '$(abspath $(IMAGE))' ] || cp '$(PROGRAM)' '$(IMAGE)'; else \
	  [ -n '$(PDNAME)' ] || { echo "make disk: no ProDOS name in $(notdir $(PROGRAM))"; exit 2; }; \
	  rm -rf '$(IMAGE)' build/disk && mkdir -p build/disk && \
	  cp '$(PRODOS)' build/disk/PRODOS#FF0000 && cp '$(PROGRAM)' 'build/disk/$(PDNAME).SYSTEM#FF2000' && \
	  $(CADIUS) CREATEVOLUME '$(IMAGE)' '$(PDNAME)' 140KB --quiet >/dev/null && \
	  $(CADIUS) ADDFILE '$(IMAGE)' '/$(PDNAME)' build/disk/PRODOS#FF0000 --quiet >/dev/null && \
	  $(CADIUS) ADDFILE '$(IMAGE)' '/$(PDNAME)' 'build/disk/$(PDNAME).SYSTEM#FF2000' --quiet >/dev/null && \
	  dd if='$(BOOT)' of='$(IMAGE)' bs=1024 count=1 conv=notrunc 2>/dev/null && rm -rf build/disk; fi
	@echo "disk image: $(IMAGE)"
