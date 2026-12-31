# Quest of the Four - TI-99/4A client (32K card, TIPI), C with GCC for the TMS9900, built with the TI kit
# (development-kit-ti99-4a-and-tipi: GCC, libti99ALL, MAME, TIPI's service) and fujinet-network-ti99-4a
# (fujinet-lib's network calls on the TIPI), both next to this repository.
#
#   make                              QUEST1 (+ QUEST2 ...) for the server 127.0.0.1:6540, the same computer
#   make SERVER=192.168.1.5           another server; for a real TI: the server's LAN address
#   make run                          the kit's MAME in a window with a TIPI, the game started
#   make shot KEYS='key RIGHT; wait 500ms' SHOT_MS=15000   no window, last screen -> build/shot.png/.txt
#
# On the TI: copy all QUEST files to the TIPI's disk, then in TI BASIC: CALL TIPI("TIPI.QUEST1")

DEV     ?= $(abspath ../../../development-kit-ti99-4a-and-tipi)
FNTI    ?= $(abspath ../../../fujinet-network-ti99-4a)

SERVER  ?= 127.0.0.1
PORT    ?= 6540
NAME    ?= TI99
THEME   ?= aetheria
TILES   := ../../themes/$(THEME)/tiles.txt
SHOT_MS ?= 15000
KEYS    ?=
CFLAGS  ?=

OBJ     := build
SRC     := ../common/quest_core.c platform.c $(FNTI)/src/fujinet-network.c

.PHONY: all run shot clean
.DELETE_ON_ERROR:

all: QUEST1

# the default server is compiled in: when it changes, build again
SERVER_ID := $(SERVER) $(PORT) $(NAME) $(THEME) $(CFLAGS)
ifneq ($(shell cat $(OBJ)/server.txt 2>/dev/null),$(SERVER_ID))
$(shell mkdir -p $(OBJ) && echo "$(SERVER_ID)" > $(OBJ)/server.txt && rm -f QUEST[1-9])
endif

# the tiles come from the theme's tiles.txt: the same 8x8 bitmaps as on the Atari
$(OBJ)/tiles.h: $(TILES) ../../tools/tiles2atari.py ../../server/tiles.py
	mkdir -p $(OBJ)
	python3 ../../tools/tiles2atari.py $(TILES) > $@.tmp && mv $@.tmp $@

# one connection: FN_UNITS=1 saves 800 bytes of the 8 KB for variables
QUEST1: $(SRC) platform.h libc/stdio.h ../common/quest_platform.h $(FNTI)/include/fujinet-network.h \
        $(OBJ)/tiles.h $(OBJ)/server.txt
	rm -f QUEST[1-9]
	$(DEV)/tools/ticc.sh $(OBJ)/QUEST1 "QUEST OF THE FOUR" $(SRC) -Ilibc -I. -I../common -I$(OBJ) -I$(FNTI)/include \
	    -DFN_UNITS=1 '-DSERVER_HOST="$(SERVER)"' '-DSERVER_PORT="$(PORT)"' '-DPLAYER_NAME="$(NAME)"' $(CFLAGS)
	cp $(OBJ)/QUEST[1-9] .

run: QUEST1
	TIPI=1 $(DEV)/tools/ti.sh run $(CURDIR)/QUEST1

shot: QUEST1
	TIPI=1 $(DEV)/tools/ti.sh shot $(CURDIR)/QUEST1 '$(KEYS)' $(SHOT_MS)
	cp $(DEV)/build/shot.png $(DEV)/build/shot.txt $(OBJ)/

clean:
	rm -rf $(OBJ) QUEST[1-9]
