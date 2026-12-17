# Quest of the Four - Sinclair QL client (C68), built with the QL kit
# (development-kit-ql-and-fujinet: xtc68 + C68, sQLux). Network through a QDOS driver n1_
# (fndrv + its helper job fnsrv, FujiNet-PC), not public yet: its folder is FNQL
#
#   make                              build/ql/quest for the server 127.0.0.1:6540
#   make SERVER=... PORT=... NAME=...
#   make run                          play: server + 3 bots, FujiNet-PC, the driver, sQLux in a window
#   make run LINE=rom / make shot LINE=rom
#                                     the same over the driver's other connection instead of ser2
#                                     (see the driver's README)
#   make shot                         headless match in the emulator: the driver's test setup
#                                     (FujiNet-PC, pty cable) + the driver + this client, against a
#                                     server you started (python3 server/quest_server.py)
#
# On the QL (WIN1_ = build/ql):
#   a=RESPR(2048): LBYTES win1_fndrv_bin,a: CALL a: EXEC win1_fnsrv: EXEC win1_quest

KIT     := development-kit-ql-and-fujinet
DEV     ?= $(abspath $(if $(wildcard ../../devkits/$(KIT)/opt),../../devkits/$(KIT),../../../$(KIT)))
FNQL    ?= $(abspath ../../../fujinet-ql)
QCC     := $(DEV)/opt/xtc68/bin/qcc
export PATH := $(DEV)/opt/xtc68/bin:$(PATH)
# SHOT_MS: how long make shot runs, in milliseconds (the kits' common unit: 50 emulated frames per
# second); FRAMES= still works and wins
SHOT_MS ?= 60000
FRAMES  ?= $(shell echo $$(( ($(SHOT_MS) * 50 + 500) / 1000 )))
KEYS    ?=

SERVER  ?= 127.0.0.1
PORT    ?= 6540
NAME    ?= QL
THEME   ?= aetheria
TILES   := ../../themes/$(THEME)/tiles.txt
OBJ     := build
QLDIR   := $(OBJ)/ql

CFLAGS  := -O -I. -I../common -I$(OBJ) \
           -DSERVER_HOST=\"$(SERVER)\" -DSERVER_PORT=\"$(PORT)\" -DPLAYER_NAME=\"$(NAME)\"

.PHONY: all run shot clean
.DELETE_ON_ERROR:

all: $(QLDIR)/quest

SERVER_ID := $(SERVER) $(PORT) $(NAME) $(THEME)
ifneq ($(shell cat $(OBJ)/server.txt 2>/dev/null),$(SERVER_ID))
$(shell mkdir -p $(OBJ) && echo "$(SERVER_ID)" > $(OBJ)/server.txt && rm -f $(QLDIR)/quest)
endif

$(OBJ)/tiles.h: $(TILES) ../../tools/tiles2atari.py ../../server/tiles.py
	mkdir -p $(OBJ)
	python3 ../../tools/tiles2atari.py $(TILES) > $@.tmp && mv $@.tmp $@

$(QLDIR)/quest: ../common/quest_core.c platform.c network.c platform.h fujinet-network.h \
                ../common/quest_platform.h $(OBJ)/tiles.h $(OBJ)/server.txt
	mkdir -p $(QLDIR)
	$(QCC) $(CFLAGS) -o $@ ../common/quest_core.c platform.c network.c

# the driver and its helper job from FNQL, next to the client on WIN1_
$(QLDIR)/fndrv_bin $(QLDIR)/fnsrv: FORCE
	$(MAKE) -s -C $(FNQL) ql
	cp $(FNQL)/build/ql/fndrv_bin $(FNQL)/build/ql/fnsrv $(FNQL)/build/ql/fnsrvp $(QLDIR)/

FORCE:

LINE    ?= ser2

run: $(QLDIR)/quest $(QLDIR)/fndrv_bin
	RUN=1 PORT=$(LINE) FNQL=$(FNQL) ./shot.sh

shot: $(QLDIR)/quest $(QLDIR)/fndrv_bin
	PORT=$(LINE) FNQL=$(FNQL) FRAMES=$(FRAMES) KEYS='$(KEYS)' ./shot.sh

clean:
	rm -rf $(OBJ)
