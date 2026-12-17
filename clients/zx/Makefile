# Quest of the Four - ZX Spectrum 48K client (Spectranet), C with z88dk (sccz80), built with the
# ZX Spectrum kit (development-kit-zx-spectrum-and-spectranet: z88dk, the Spectranet libraries,
# Fuse) and fujinet-network-zx-spectrum (fujinet-lib's network calls on the Spectranet), both next to this
# repo or under devkits/ and lib/.
#
#   make                              quest.tap for the server 127.0.0.1:6540, the same computer
#   make SERVER=192.168.1.5           another server; for a real Spectrum: the server's LAN address
#   make run                          the kit's Fuse in a window, 48K + Spectranet, quest.tap loaded
#   make shot KEYS='wait 200; key 8' SHOT_MS=12000   no window, last screen -> build/shot.png/.txt
#
# On the Spectrum (with the Spectranet configured): LOAD "" and play the tape - or put quest.tap
# on a TNFS server and load it through the Spectranet.

KIT     := development-kit-zx-spectrum-and-spectranet
DEV     ?= $(abspath $(if $(wildcard ../../devkits/$(KIT)/opt),../../devkits/$(KIT),../../../$(KIT)))
FNZX    ?= $(abspath $(if $(wildcard ../../lib/fujinet-network-zx-spectrum/src),../../lib/fujinet-network-zx-spectrum,../../../fujinet-network-zx-spectrum))
export PATH := $(DEV)/opt/z88dk/bin:$(PATH)
export ZCCCFG := $(DEV)/opt/z88dk/lib/config/

SERVER  ?= 127.0.0.1
PORT    ?= 6540
NAME    ?= ZX
THEME   ?= aetheria
TILES   := ../../themes/$(THEME)/tiles.txt
# SHOT_MS: how long make shot runs, in milliseconds (the kits' common unit: 50 frames per second
# after the tape has loaded); FRAMES= still works and wins
SHOT_MS ?= 12000
FRAMES  ?= $(shell echo $$(( ($(SHOT_MS) * 50 + 500) / 1000 )))
KEYS    ?=

OBJ     := build
ZCC     := zcc +zx -vn -O2 -I$(FNZX)/include -I$(CURDIR) -I$(CURDIR)/../common -I$(CURDIR)/$(OBJ) \
           -DSERVER_HOST='"$(SERVER)"' -DSERVER_PORT='"$(PORT)"' -DPLAYER_NAME='"$(NAME)"'
NETLIBS := -lndos -llibsocket -llibspectranet

.PHONY: all run shot clean

all: quest.tap

# the default server is compiled in: when it changes, delete what depends on it
SERVER_ID := $(SERVER) $(PORT) $(NAME) $(THEME)
ifneq ($(shell cat $(OBJ)/server.txt 2>/dev/null),$(SERVER_ID))
$(shell mkdir -p $(OBJ) && echo "$(SERVER_ID)" > $(OBJ)/server.txt && rm -f $(OBJ)/*.o quest.tap)
endif

# the tiles come from the theme's tiles.txt: the same 8x8 bitmaps as on the Atari
$(OBJ)/tiles.h: $(TILES) ../../tools/tiles2atari.py ../../server/tiles.py | $(OBJ)
	python3 ../../tools/tiles2atari.py $(TILES) > $@.tmp && mv $@.tmp $@

HDR := platform.h ../common/quest_platform.h $(FNZX)/include/fujinet-network.h

$(OBJ)/quest_core.o: ../common/quest_core.c $(HDR) $(OBJ)/server.txt | $(OBJ)
	$(ZCC) -c -o $@ ../common/quest_core.c

$(OBJ)/platform.o: platform.c $(HDR) $(OBJ)/tiles.h | $(OBJ)
	$(ZCC) -c -o $@ platform.c

$(OBJ)/fujinet-network.o: $(FNZX)/src/fujinet-network.c $(FNZX)/include/fujinet-network.h | $(OBJ)
	$(ZCC) -c -o $@ $(FNZX)/src/fujinet-network.c

quest.tap: $(OBJ)/quest_core.o $(OBJ)/platform.o $(OBJ)/fujinet-network.o
	cd $(OBJ) && $(ZCC) quest_core.o platform.o fujinet-network.o $(NETLIBS) -create-app -o quest -m
	cp $(OBJ)/quest.tap $@

run: quest.tap
	$(DEV)/tools/zx.sh run quest.tap

shot: quest.tap
	$(DEV)/tools/zx.sh shot quest.tap '$(KEYS)' $(FRAMES)
	mkdir -p $(OBJ) && cp $(DEV)/build/shot.png $(DEV)/build/shot.txt $(OBJ)/

$(OBJ):
	mkdir -p $@

clean:
	rm -rf $(OBJ) quest.tap
