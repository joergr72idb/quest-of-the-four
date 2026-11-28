# Quest of the Four - Schneider/Amstrad CPC client (C, SDCC), built with the CPC kit
# (devkits/development-kit-cpc-and-m4: SDCC, lib/cpc, lib/m4, tools/cpcbin.py, iDSK) and
# fujinet-network-cpc (../../lib/fujinet-network-cpc: fujinet-lib's network calls on the M4).
#
#   make                              QUEST.BIN + quest.dsk for the server 127.0.0.1:6540, the same computer
#   make SERVER=127.0.0.1             only this machine; for a real CPC: the server's LAN address
#   make sd                           copy QUEST.BIN onto the kit's emulated M4 SD card
#   make run                          the kit's emulator with the M4 (then: RUN"QUEST")
#   make shot KEYS='wait 300; joy up 30'   headless run in the kit (real time), screenshot -> build/shot.png
#
# On the CPC: RUN"QUEST"

KIT     := development-kit-cpc-and-m4
DEV     ?= $(abspath $(if $(wildcard ../../devkits/$(KIT)/opt),../../devkits/$(KIT),../../../$(KIT)))
FNCPC   ?= $(abspath ../../lib/fujinet-network-cpc)
SDCC    := $(if $(filter Darwin,$(shell uname -s)),$(shell brew --prefix sdcc 2>/dev/null)/bin/sdcc,$(shell command -v sdcc 2>/dev/null))
SDASZ80 := $(dir $(SDCC))sdasz80
IDSK    := $(DEV)/opt/idsk/iDSK
FRAMES  ?= 1500
KEYS    ?=

SERVER  ?= 127.0.0.1
PORT    ?= 6540
NAME    ?= CPC
THEME   ?= aetheria
TILES   := ../../themes/$(THEME)/tiles.txt

# -DFN_NO_HTTP: the client only needs TCP - fujinet-network-cpc without HTTP
CFLAGS  := -mz80 --opt-code-size -I $(DEV)/lib/cpc -I $(DEV)/lib/m4 -I $(FNCPC)/include \
           -I build -I . -I ../common -DFN_NO_HTTP \
           -DSERVER_HOST='"$(SERVER)"' -DSERVER_PORT='"$(PORT)"' -DPLAYER_NAME='"$(NAME)"'
LDFLAGS := -mz80 --no-std-crt0 --code-loc 0x4010 --data-loc 0
OBJ     := build

.PHONY: all sd run shot clean

all: QUEST.BIN quest.dsk

# the default server is compiled in: when it changes, delete what depends on it
SERVER_ID := $(SERVER) $(PORT) $(NAME) $(THEME)
ifneq ($(shell cat $(OBJ)/server.txt 2>/dev/null),$(SERVER_ID))
$(shell mkdir -p $(OBJ) && echo "$(SERVER_ID)" > $(OBJ)/server.txt && rm -f $(OBJ)/quest_core.rel $(OBJ)/platform.rel QUEST.BIN quest.dsk)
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

HDR     := platform.h ../common/quest_platform.h $(FNCPC)/include/fujinet-network.h

$(OBJ)/quest_core.rel: ../common/quest_core.c $(HDR) $(OBJ)/server.txt | $(OBJ)
	$(SDCC) $(CFLAGS) -c -o $@ $<

$(OBJ)/platform.rel: platform.c $(HDR) $(OBJ)/tiles.h | $(OBJ)
	$(SDCC) $(CFLAGS) -c -o $@ $<

# crt0 first: its JP at &4000 is the entry
QUEST.BIN: $(OBJ)/crt0.rel $(OBJ)/quest_core.rel $(OBJ)/platform.rel $(OBJ)/fujinet-network.rel $(OBJ)/cpc.rel $(OBJ)/m4.rel
	$(SDCC) $(LDFLAGS) -o $(OBJ)/quest.ihx $^
	python3 -I $(DEV)/tools/cpcbin.py $(OBJ)/quest.ihx $@

quest.dsk: QUEST.BIN
	rm -f $@
	$(IDSK) $@ -n > /dev/null
	$(IDSK) $@ -i QUEST.BIN > /dev/null

sd: QUEST.BIN
	cp QUEST.BIN $(DEV)/m4sd/

run: sd
	$(MAKE) -C $(DEV) run

shot: sd
	$(MAKE) -C $(DEV) shot CMD='RUN"QUEST"' FRAMES=$(FRAMES) KEYS='$(KEYS)'
	mkdir -p build && cp $(DEV)/build/shot.png build/

$(OBJ):
	mkdir -p $@

clean:
	rm -rf $(OBJ) QUEST.BIN quest.dsk
