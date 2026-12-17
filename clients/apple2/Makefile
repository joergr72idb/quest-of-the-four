# Quest of the Four - Apple II client (C, cc65 + fujinet-lib), built with the Apple II kit
# (devkits/development-kit-apple2-and-fujinet once its setup script has run there, otherwise a
# checkout of the kit next to this repo).
#
#   make                              QUEST.SYSTEM + quest.po for the server 127.0.0.1:6540, the same computer
#   make SERVER=127.0.0.1             only this machine; for a real Apple II: the server's LAN address
#   make shot KEYS='wait 900; joy up 60'   headless run in the kit, last frame -> build/shot.png
#
# quest.po is a ProDOS boot disk: ProDOS starts QUEST.SYSTEM by itself. It contains ProDOS, which
# has no licence statement: never commit it (it is in .gitignore).

KIT     := development-kit-apple2-and-fujinet
DEV     ?= $(abspath $(if $(wildcard ../../devkits/$(KIT)/opt),../../devkits/$(KIT),../../../$(KIT)))
CL65    := $(DEV)/opt/cc65/bin/cl65
FNLIB   := $(DEV)/opt/fujinet-lib
FNLIBA  := $(wildcard $(FNLIB)/fujinet-apple2-*.lib)
CADIUS  := $(DEV)/opt/cadius/cadius
PRODOS  := $(DEV)/opt/prodos/PRODOS
BOOT    := $(DEV)/opt/prodos/bootblocks.bin
# SHOT_MS: how long make shot runs, in milliseconds (the kits' common unit); FRAMES= still works and wins
SHOT_MS ?= 30000
FRAMES  ?=
KEYS    ?=
export CC65_HOME := $(DEV)/opt/cc65/share/cc65

SERVER  ?= 127.0.0.1
PORT    ?= 6540
NAME    ?= APPLE2

SRC     := ../common/quest_core.c platform.c

# apple2enh: an Apple //e enhanced or later (lower case, arrow keys, MouseText); a ProDOS SYS file
CFLAGS  := -t apple2enh -O -I $(FNLIB) -I . -I ../common \
           -DSERVER_HOST='"$(SERVER)"' -DSERVER_PORT='"$(PORT)"' -DPLAYER_NAME='"$(NAME)"'

.PHONY: all shot clean

all: quest.po

# the default server is compiled in: when it changes, delete the old binary
SERVER_ID := $(SERVER) $(PORT) $(NAME)
ifneq ($(shell cat build/server.txt 2>/dev/null),$(SERVER_ID))
$(shell mkdir -p build && echo "$(SERVER_ID)" > build/server.txt && rm -f build/QUEST.SYSTEM quest.po)
endif

build/QUEST.SYSTEM: $(SRC) platform.h ../common/quest_platform.h build/server.txt
	$(CL65) $(CFLAGS) -C apple2enh-system.cfg -m build/quest.map -o $@ $(SRC) $(FNLIBA)

# ProDOS boot disk: PRODOS first, then the first .SYSTEM file starts by itself. cadius takes the
# file type and load address from the name suffix (#FF2000 = SYS at $2000) and writes no boot
# blocks: they come from the kit's ProDOS disk (blocks 0-1).
quest.po: build/QUEST.SYSTEM $(PRODOS) $(BOOT)
	rm -rf $@ build/disk
	mkdir -p build/disk
	cp $(PRODOS) build/disk/PRODOS#FF0000
	cp build/QUEST.SYSTEM build/disk/QUEST.SYSTEM#FF2000
	$(CADIUS) CREATEVOLUME $@ QUEST 140KB --quiet
	$(CADIUS) ADDFILE $@ /QUEST build/disk/PRODOS#FF0000 --quiet
	$(CADIUS) ADDFILE $@ /QUEST build/disk/QUEST.SYSTEM#FF2000 --quiet
	dd if=$(BOOT) of=$@ bs=1024 count=1 conv=notrunc 2>/dev/null

shot: quest.po
	$(MAKE) -C $(DEV) shot PROGRAM=$(CURDIR)/quest.po $(if $(FRAMES),FRAMES=$(FRAMES),SHOT_MS=$(SHOT_MS)) KEYS='$(KEYS)'
	mkdir -p build && cp $(DEV)/build/shot.png $(DEV)/build/shot.txt build/

clean:
	rm -rf build quest.po
