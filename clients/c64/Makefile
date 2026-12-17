# Quest of the Four - C64 client (C, cc65 + fujinet-lib), built with the C64 kit
# (devkits/development-kit-c64-and-fujinet once its setup script has run there, otherwise a
# checkout of the kit next to this repo).
#
#   make                              quest.prg + quest.d64 for the server 127.0.0.1:6540, the same computer
#   make SERVER=127.0.0.1             only this machine; for a real C64: the server's LAN address
#   make run                          the kit's VICE + FujiNet-PC with quest.prg (joystick in port 2)
#   make shot KEYS='wait 900; joy up 50'   headless run in the kit, last frame -> build/shot.png
#
# On the C64: LOAD"QUEST",8 and RUN (or autostart in VICE).

KIT     := development-kit-c64-and-fujinet
DEV     ?= $(abspath $(if $(wildcard ../../devkits/$(KIT)/opt),../../devkits/$(KIT),../../../$(KIT)))
CL65    := $(DEV)/opt/cc65/bin/cl65
FNLIB   := $(DEV)/opt/fujinet-lib
FNLIBA  := $(wildcard $(FNLIB)/fujinet-c64-*.lib)
C1541   := $(DEV)/opt/vice/bin/c1541
# SHOT_MS: how long make shot runs, in milliseconds (the kits' common unit); FRAMES= still works and wins
SHOT_MS ?= 30000
FRAMES  ?=
KEYS    ?=
export CC65_HOME := $(DEV)/opt/cc65/share/cc65

SERVER  ?= 127.0.0.1
PORT    ?= 6540
NAME    ?= C64
THEME   ?= aetheria
TILES   := ../../themes/$(THEME)/tiles.txt

SRC     := ../common/quest_core.c platform.c

# the program stays below $C000: screen and font live at $C000-$CFFF (VIC bank 3)
CFLAGS  := -t c64 -O -I $(FNLIB) -I build -I . -I ../common -Wl -D,__HIMEM__=0xC000 \
           -DSERVER_HOST='"$(SERVER)"' -DSERVER_PORT='"$(PORT)"' -DPLAYER_NAME='"$(NAME)"'

.PHONY: all run shot clean

all: quest.prg quest.d64

# the default server is compiled in: when it changes, delete the old binary
SERVER_ID := $(SERVER) $(PORT) $(NAME) $(THEME)
ifneq ($(shell cat build/server.txt 2>/dev/null),$(SERVER_ID))
$(shell mkdir -p build && echo "$(SERVER_ID)" > build/server.txt && rm -f quest.prg quest.d64)
endif

quest.prg: $(SRC) platform.h ../common/quest_platform.h build/server.txt build/tiles.h
	$(CL65) $(CFLAGS) -m build/quest.map -o $@ $(SRC) $(FNLIBA)

# the font comes from the theme's tiles.txt: the same 8x8 bitmaps as on the Atari
build/tiles.h: $(TILES) ../../tools/tiles2atari.py ../../server/tiles.py
	mkdir -p build
	python3 ../../tools/tiles2atari.py $(TILES) > $@.tmp && mv $@.tmp $@

quest.d64: quest.prg
	rm -f $@
	$(C1541) -silent -format "quest,01" d64 $@ -write quest.prg quest > /dev/null 2>&1

run: quest.prg
	$(MAKE) -C $(DEV) run PROGRAM=$(CURDIR)/quest.prg

shot: quest.prg
	$(MAKE) -C $(DEV) shot PROGRAM=$(CURDIR)/quest.prg $(if $(FRAMES),FRAMES=$(FRAMES),SHOT_MS=$(SHOT_MS)) KEYS='$(KEYS)'
	mkdir -p build && cp $(DEV)/build/shot.png $(DEV)/build/shot.txt build/

clean:
	rm -rf build quest.prg quest.d64
