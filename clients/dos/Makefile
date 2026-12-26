# Quest of the Four - DOS client (IBM PC/AT, CGA, FujiNet on the serial port), C with Open Watcom
# and fujinet-lib for MS-DOS, built with the PC kit (development-kit-pc-and-fujinet next to this
# repo, or under devkits/).
#
#   make                       QUEST.EXE + quest.img (a 1.2 MB disk) for the server 127.0.0.1:6540
#   make SERVER=10.0.0.5       another server; for a real PC: the server's LAN address
#   make run                   the kit's IBM AT in a window with quest.img in B: (QUEST starts)
#   make shot KEYS='step 20000'      headless run in the kit, last screen -> build/shot.png
#
# On the PC: FUJINET.SYS loaded in CONFIG.SYS (the kit's boot disk does it), then QUEST.

KIT     := development-kit-pc-and-fujinet
DEV     ?= $(abspath $(if $(wildcard ../../devkits/$(KIT)/opt),../../devkits/$(KIT),../../../$(KIT)))
# the compiler: the kit's opt/watcom, or its source tree's release folder while it builds
WATCOM  ?= $(firstword $(wildcard $(DEV)/opt/watcom $(DEV)/src/ow2/rel))
FNLIB   ?= $(firstword $(wildcard $(DEV)/opt/fujinet-lib $(DEV)/src/fujinet-lib))
FNLIBA  := $(firstword $(wildcard $(FNLIB)/r2r/msdos/libfujinet.msdos.a $(FNLIB)/libfujinet.msdos.a))
FNINC   := $(firstword $(wildcard $(FNLIB)/include $(FNLIB)))
export WATCOM
export INCLUDE := $(WATCOM)/h
# Open Watcom host tools: Linux binl64/binl, macOS armo64 (Apple Silicon) / bino64 (Intel)
export PATH := $(WATCOM)/binl64:$(WATCOM)/binl:$(WATCOM)/armo64:$(WATCOM)/bino64:$(PATH)
# the tools by full path: macOS's make 3.81 runs simple commands with the old PATH
WBIN    := $(firstword $(wildcard $(WATCOM)/binl64 $(WATCOM)/armo64 $(WATCOM)/bino64 $(WATCOM)/binl))
WCC     := $(WBIN)/wcc
WLINK   := $(WBIN)/wlink

SERVER  ?= 127.0.0.1
PORT    ?= 6540
NAME    ?= IBMPC

# -0: 8086 code (runs on every PC); -ms: small model; -ox: optimise; -s: no stack checks
CFLAGS  := -q -0 -bt=dos -ms -ox -s -I$(FNINC) -I. -I../common \
           -DSERVER_HOST='"$(SERVER)"' -DSERVER_PORT='"$(PORT)"' -DPLAYER_NAME='"$(NAME)"'

KEYS    ?=

.PHONY: all run shot clean

all: quest.img

# the default server is compiled in: when it changes, delete the old binary
SERVER_ID := $(SERVER) $(PORT) $(NAME)
ifneq ($(shell cat build/server.txt 2>/dev/null),$(SERVER_ID))
$(shell mkdir -p build && echo "$(SERVER_ID)" > build/server.txt && rm -f build/QUEST.EXE quest.img)
endif

build/quest_core.obj: ../common/quest_core.c ../common/quest_platform.h platform.h build/server.txt
	$(WCC) $(CFLAGS) -fo=$@ $<

build/platform.obj: platform.c ../common/quest_platform.h platform.h
	$(WCC) $(CFLAGS) -fo=$@ $<

build/QUEST.EXE: build/quest_core.obj build/platform.obj $(FNLIBA)
	$(WLINK) OPTION quiet SYSTEM dos NAME $@ FILE build/quest_core.obj,build/platform.obj \
	      LIBRARY $(FNLIBA) OPTION map=build/quest.map

# a 1.2 MB disk (the AT's 5.25" high density) with QUEST.EXE and AUTORUN.BAT (the kit's boot
# disk calls it; on another PC type QUEST on that drive)
quest.img: build/QUEST.EXE
	rm -f $@
	printf 'QUEST\r\n' > build/AUTORUN.BAT
	mformat -C -f 1200 -v QUEST -i $@ ::
	mcopy -i $@ build/QUEST.EXE build/AUTORUN.BAT ::/

# SHOT_MS=ms: the AT runs that much emulated time more after the keys (the kits' common unit)
SHOT_MS ?=

run: quest.img
	$(MAKE) -C $(DEV) run PROGRAM=$(CURDIR)/quest.img

shot: quest.img
	$(MAKE) -C $(DEV) shot PROGRAM=$(CURDIR)/quest.img KEYS='$(KEYS)' $(if $(SHOT_MS),SHOT_MS=$(SHOT_MS))
	cp $(DEV)/build/shot.png $(DEV)/build/shot.txt build/

clean:
	rm -rf build quest.img
