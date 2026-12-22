# Quest of the Four - Schneider/Amstrad CPC client (C, SDCC), built with the CPC kit
# (devkits/development-kit-cpc-and-m4: SDCC, lib/cpc, lib/m4, tools/cpcbin.py, iDSK) and
# fujinet-network-cpc (../../lib/fujinet-network-cpc: fujinet-lib's network calls on the M4).
#
#   make                              QUEST.BIN + quest.dsk for the server 127.0.0.1:6540, the same computer
#   make SERVER=127.0.0.1             only this machine; for a real CPC: the server's LAN address
#   make sd                           copy QUEST.BIN onto the kit's emulated M4 SD card
#   make run                          the kit's emulator with the M4 (then: RUN"QUEST")
#   make shot KEYS='wait 300; joy up 30'   headless run in the kit (real time), screenshot -> build/shot.png
#   make NET=fujinet FUJINET_LIB=<.lib> FUJINET_INC=<dir>
#                                     experimental: for a FujiNet board on the expansion port instead
#                                     of the M4 - fujinet-lib built for the CPC with SDCC (the lib)
#                                     and its include/ folder. Built into build/fujinet/.
#
# On the CPC: RUN"QUEST"

KIT     := development-kit-cpc-and-m4
DEV     ?= $(abspath $(if $(wildcard ../../devkits/$(KIT)/opt),../../devkits/$(KIT),../../../$(KIT)))
FNCPC   ?= $(abspath ../../lib/fujinet-network-cpc)
NET     ?= m4
SDCC    := $(if $(filter Darwin,$(shell uname -s)),$(shell brew --prefix sdcc 2>/dev/null)/bin/sdcc,$(shell command -v sdcc 2>/dev/null))
SDASZ80 := $(dir $(SDCC))sdasz80
IDSK    := $(DEV)/opt/idsk/iDSK
# SHOT_MS: how long make shot runs, in milliseconds (the kits' common unit); FRAMES= still works and wins
SHOT_MS ?= 30000
FRAMES  ?=
KEYS    ?=

SERVER  ?= 127.0.0.1
PORT    ?= 6540
NAME    ?= CPC
THEME   ?= aetheria
TILES   := ../../themes/$(THEME)/tiles.txt

# -DFN_NO_HTTP: the client only needs TCP - fujinet-network-cpc without HTTP
ifeq ($(NET),fujinet)
ifeq ($(FUJINET_LIB),)
$(error NET=fujinet needs FUJINET_LIB=<fujinet-lib for the CPC, .lib> and FUJINET_INC=<its include folder>)
endif
NETINC  := -I $(FUJINET_INC) -D__CPC__ -DQUEST_FUJINET
NETOBJ  := $(FUJINET_LIB)
NETHDR  := $(FUJINET_INC)/fujinet-network.h
OBJ     := build/fujinet
BIN     := $(OBJ)/QUEST.BIN
DSK     := $(OBJ)/quest.dsk
else
# FN_RXBUF=128: the receive buffer per socket (4 x 256 by default); Quest reads at most 128 at a time
NETINC  := -I $(DEV)/lib/m4 -I $(FNCPC)/include -DFN_RXBUF=128
NETOBJ   = $(OBJ)/fujinet-network.rel $(OBJ)/m4.rel
NETHDR  := $(FNCPC)/include/fujinet-network.h
OBJ     := build
BIN     := QUEST.BIN
DSK     := quest.dsk
endif
# --max-allocs-per-node 50000: SDCC tries harder (default 3000), about 850 bytes less code; it keeps
# the program below 90 % of the RAM up to HIMEM (the Retro Workbench's memory check)
CFLAGS  := -mz80 --opt-code-size --max-allocs-per-node 50000 -I $(DEV)/lib/cpc $(NETINC) \
           -I $(OBJ) -I . -I ../common -DFN_NO_HTTP \
           -DSERVER_HOST='"$(SERVER)"' -DSERVER_PORT='"$(PORT)"' -DPLAYER_NAME='"$(NAME)"'
LDFLAGS := -mz80 --no-std-crt0 --code-loc 0x4010 --data-loc 0

.PHONY: all sd run shot clean

all: $(BIN) $(DSK)

# the default server is compiled in: when it changes, delete what depends on it
SERVER_ID := $(SERVER) $(PORT) $(NAME) $(THEME) $(NET)
ifneq ($(shell cat $(OBJ)/server.txt 2>/dev/null),$(SERVER_ID))
$(shell mkdir -p $(OBJ) && echo "$(SERVER_ID)" > $(OBJ)/server.txt && rm -f $(OBJ)/quest_core.rel $(OBJ)/platform.rel $(BIN) $(DSK))
endif

# the font comes from the theme's tiles.txt: the same 8x8 bitmaps as on the Atari
$(OBJ)/tiles.h: $(TILES) ../../tools/tiles2atari.py ../../server/tiles.py | $(OBJ)
	python3 ../../tools/tiles2atari.py $(TILES) > $@.tmp && mv $@.tmp $@

$(OBJ)/crt0.rel: $(DEV)/lib/cpc/crt0.s | $(OBJ)
	$(SDASZ80) -o $@ $<

$(OBJ)/cpc.rel: $(DEV)/lib/cpc/cpc.c | $(OBJ)
	$(SDCC) $(CFLAGS) -c -o $@ $<

$(OBJ)/m4.rel: $(DEV)/lib/m4/m4.c | $(OBJ)
	$(SDCC) $(CFLAGS) -c -o $@ $<

$(OBJ)/fujinet-network.rel: $(FNCPC)/src/fujinet-network.c $(FNCPC)/include/fujinet-network.h Makefile | $(OBJ)
	$(SDCC) $(CFLAGS) -c -o $@ $<

HDR     := platform.h ../common/quest_platform.h $(NETHDR)

$(OBJ)/quest_core.rel: ../common/quest_core.c $(HDR) $(OBJ)/server.txt | $(OBJ)
	$(SDCC) $(CFLAGS) -c -o $@ $<

$(OBJ)/platform.rel: platform.c $(HDR) $(OBJ)/tiles.h | $(OBJ)
	$(SDCC) $(CFLAGS) -c -o $@ $<

# crt0 first: its JP at &4000 is the entry
$(BIN): $(OBJ)/crt0.rel $(OBJ)/quest_core.rel $(OBJ)/platform.rel $(OBJ)/cpc.rel $(NETOBJ)
	$(SDCC) $(LDFLAGS) -o $(OBJ)/quest.ihx $^
	python3 -I $(DEV)/tools/cpcbin.py $(OBJ)/quest.ihx $@

$(DSK): $(BIN)
	rm -f $@
	$(IDSK) $@ -n > /dev/null
	$(IDSK) $@ -i $(BIN) > /dev/null

sd: QUEST.BIN
	cp QUEST.BIN $(DEV)/m4sd/

run: QUEST.BIN
	$(MAKE) -C $(DEV) run PROGRAM=$(CURDIR)/QUEST.BIN

shot: QUEST.BIN
	$(MAKE) -C $(DEV) shot PROGRAM=$(CURDIR)/QUEST.BIN $(if $(FRAMES),FRAMES=$(FRAMES),SHOT_MS=$(SHOT_MS)) KEYS='$(KEYS)'
	mkdir -p build && cp $(DEV)/build/shot.png build/

$(OBJ):
	mkdir -p $@

clean:
	rm -rf $(OBJ) QUEST.BIN quest.dsk
