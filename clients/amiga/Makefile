# Quest of the Four - Commodore Amiga client (C, GCC or vbcc), built with the Amiga kit
# (development-kit-amiga-and-fujinet: vbcc + NDK 3.2, FS-UAE, FujiNet-PC on the serial port;
# a checkout next to this repository). Network: the kit's lib/fujinet (FujiBus to an RS232 FujiNet).
#
#   make                              build/quest for the server 127.0.0.1:6540
#   make SERVER=10.0.0.5 PORT=6540    another server (FujiNet connects there)
#   make run                          play: server + 3 bots (unless one runs on 6540), FujiNet-PC,
#                                     FS-UAE in a window (AROS ROM), quest starts by itself
#   make shot SHOT_MS=40000 KEYS='...'   the same without a window -> build/shot.png, build/shot.txt
#   make adf                          build/quest.adf: a bootable floppy for a real Amiga (or a Gotek)
#
# A server already listening on 6540 (python3 server/quest_server.py) is used as it is.

KIT     := development-kit-amiga-and-fujinet
DEV     ?= $(abspath $(if $(wildcard ../../devkits/$(KIT)/opt),../../devkits/$(KIT),../../../$(KIT)))
# the kit's compiler: amiga-gcc when it is set up, else vbcc (TOOLCHAIN=gcc|vbcc picks one)
AMIGAGCC := $(DEV)/opt/amiga-gcc
VBCC    := $(DEV)/opt/vbcc
TOOLCHAIN ?= $(if $(wildcard $(AMIGAGCC)/bin/m68k-amigaos-gcc),gcc,vbcc)
export VBCC
export PATH := $(VBCC)/bin:$(PATH)
FNLIB   := $(DEV)/lib/fujinet

SERVER  ?= 127.0.0.1
PORT    ?= 6540
NAME    ?= AMIGA
THEME   ?= aetheria
SHOT_MS ?= 40000
KEYS    ?=

SRC     := ../common/quest_core.c platform.c $(FNLIB)/fujibus.c $(FNLIB)/fujinet-network.c
ifeq ($(TOOLCHAIN),gcc)
CC      := $(AMIGAGCC)/bin/m68k-amigaos-gcc
CFLAGS  := -noixemul -m68000 -O1 -Wall -I$(FNLIB) -I. -I../common -Ibuild
LDLIBS  :=
else
CC      := $(VBCC)/bin/vc
CFLAGS  := +aos68k -c99 -O1 -I$(DEV)/opt/ndk/Include_H -I$(FNLIB) -I. -I../common -Ibuild
LDLIBS  := -lamiga
endif

.PHONY: all run shot adf clean
.DELETE_ON_ERROR:

all: build/quest

# server, port and name are compiled in: vc hands -D options through a shell again, which eats the
# quotes, so they go into a header (build/server.h, included by platform.h)
SERVER_ID := $(SERVER) $(PORT) $(NAME)
ifneq ($(shell cat build/server.txt 2>/dev/null),$(SERVER_ID))
$(shell mkdir -p build && echo "$(SERVER_ID)" > build/server.txt && \
  printf '\043define SERVER_HOST "%s"\n\043define SERVER_PORT "%s"\n\043define PLAYER_NAME "%s"\n' \
  "$(SERVER)" "$(PORT)" "$(NAME)" > build/server.h && rm -f build/quest)
endif

build/tiles.h: ../../themes/$(THEME)/tiles.txt ../../themes/$(THEME)/theme.json ../../tools/tiles2st.py ../../server/tiles.py
	mkdir -p build
	python3 ../../tools/tiles2st.py ../../themes/$(THEME) > $@.tmp && mv $@.tmp $@

build/quest: $(SRC) platform.h ../common/quest_platform.h $(FNLIB)/fujinet-network.h build/tiles.h build/server.txt
	$(CC) $(CFLAGS) -o $@ $(SRC) $(LDLIBS)

run: build/quest
	RUN=1 DEV=$(DEV) ./shot.sh

shot: build/quest
	DEV=$(DEV) SHOT_MS=$(SHOT_MS) KEYS='$(KEYS)' ./shot.sh

adf: build/quest
	python3 $(DEV)/tools/mkadf.py build/quest.adf build/quest --name Quest

clean:
	rm -rf build
