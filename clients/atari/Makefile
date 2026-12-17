# Quest of the Four - Atari XL/XE client prototype (C, cc65 + fujinet-lib), built with the Atari kit
# (devkits/development-kit-atari-xl-and-fujinet once its setup script has run there, otherwise a
# checkout of the kit next to this repo).
#
#   make                              quest.xex for the server 127.0.0.1:6540, the same computer
#   make THEME=aetheria               font from themes/<THEME>/tiles.txt (the default)
#   make SERVER=10.0.0.5              another server; for a real Atari: the server's LAN address
#   make run                          the kit's FujiNet-PC boots quest.xex, atari800 (joystick = cursor keys + Space)
#   make shot KEYS='wait 500; joy right 50'   headless run in the kit, last frame -> build/shot.png
#   make run NETSIO_PORT=9996 WEB_PORT=8002   other ports (default 9997/8000, as in the kit)
#   make PROFILE=1                    measuring build: loop passes, longest pass, redraw and network
#                                     time in frames, once a second at the right of the divider line
#   make PROFILE=1 OPT='-Oirs -DPF_FULL'   the same, every cell drawn again each tick (the load of
#                                     a scrolling step)
#   OPT=...                           cc65's optimisation (default -Oirs)
#   make config                       the kit's FujiNet-PC back to its CONFIG menu at boot
#
# Start the server first: python3 server/quest_server.py (from the root of this repository).
# make run / make shot stop with the reason when another FujiNet-PC or atari800 uses the ports
# (the kit's tools/check-ports), e.g. the Blues BBS's instance on 9997/8000.

KIT     := development-kit-atari-xl-and-fujinet
DEV     ?= $(abspath $(if $(wildcard ../../devkits/$(KIT)/opt),../../devkits/$(KIT),../../../$(KIT)))
CL65    := $(DEV)/opt/cc65/bin/cl65
FNLIB   := $(DEV)/opt/fujinet-lib
FNLIBA  := $(wildcard $(FNLIB)/fujinet-atari-*.lib)
FUJINET := $(DEV)/opt/fujinet-pc
NETSIO_PORT ?= 9997
WEB_PORT    ?= 8000
# SHOT_MS: how long make shot runs, in milliseconds (the kits' common unit); FRAMES= still works and wins
SHOT_MS ?= 18000
FRAMES  ?=
KEYS    ?=
export CC65_HOME := $(DEV)/opt/cc65/share/cc65

SERVER  ?= 127.0.0.1
PORT    ?= 6540
NAME    ?= ATARIXL
THEME   ?= aetheria
TILES   := ../../themes/$(THEME)/tiles.txt

# -t atari, not atarixl: fujinet-lib calls the OS SIO vector, which the atarixl runtime switches out
SRC     := ../common/quest_core.c platform.c
PROFILE ?= 0
OPT     ?= -Oirs

CFLAGS  := -t atari $(OPT) -I $(FNLIB) -I build -I . -I ../common \
           -DSERVER_HOST='"$(SERVER)"' -DSERVER_PORT='"$(PORT)"' -DPLAYER_NAME='"$(NAME)"' \
           $(if $(filter 1,$(PROFILE)),-DQUEST_PROFILE)

.PHONY: all run shot config clean

all: quest.xex

# the default server is compiled in: when it changes, delete the old binary
SERVER_ID := $(SERVER) $(PORT) $(NAME) $(THEME) $(PROFILE)
ifneq ($(shell cat build/server.txt 2>/dev/null),$(SERVER_ID))
$(shell mkdir -p build && echo "$(SERVER_ID)" > build/server.txt && rm -f quest.xex)
endif

quest.xex: $(SRC) platform.h ../common/quest_platform.h build/server.txt build/tiles.h
	$(CL65) $(CFLAGS) -m build/quest.map -o $@ $(SRC) $(FNLIBA)

# the font comes from the theme's tiles.txt (THEME=roma for another theme)
build/tiles.h: $(TILES) ../../tools/tiles2atari.py ../../server/tiles.py
	mkdir -p build
	python3 ../../tools/tiles2atari.py $(TILES) > $@.tmp && mv $@.tmp $@

# like a real Atari: the FujiNet boots the XEX itself
run: quest.xex
	-pkill -f "$(DEV)/opt/atari800/bin/[a]tari800"
	$(MAKE) -C $(DEV) stop
	sleep 1
	cp quest.xex $(FUJINET)/SD/quest.xex
	python3 -I fn_boot.py $(FUJINET)/fnconfig.ini /quest.xex
	$(MAKE) -C $(DEV) fujinet NETSIO_PORT=$(NETSIO_PORT) WEB_PORT=$(WEB_PORT)
	cd $(DEV) && $(DEV)/opt/atari800/bin/atari800 -config atari800.cfg -kbdjoy0 -no-kbdjoy1 -xl -netsio $(NETSIO_PORT)

shot: quest.xex
	$(MAKE) -C $(DEV) shot PROGRAM=$(abspath quest.xex) $(if $(FRAMES),FRAMES=$(FRAMES),SHOT_MS=$(SHOT_MS)) KEYS='$(KEYS)' \
	  NETSIO_PORT=$(NETSIO_PORT) WEB_PORT=$(WEB_PORT)
	mkdir -p build && cp $(DEV)/build/shot.png build/shot.png

config:
	$(MAKE) -C $(DEV) stop
	python3 -I fn_boot.py $(FUJINET)/fnconfig.ini --off

clean:
	rm -rf build quest.xex
