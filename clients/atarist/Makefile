# Quest of the Four - Atari ST client (C, m68k-atari-mintelf-gcc), built with the Atari ST kit
# (development-kit-atari-st-and-sting: GCC, Hatari + EmuTOS; a checkout next to this repo).
# Network over the serial port to tools/st_bridge.py on a PC (see fujinet-network.h).
#
#   make                              build/QUEST.TOS for the server 127.0.0.1:6540
#   make SERVER=10.0.0.5 PORT=6540    another server (the bridge connects there - for a real ST the
#                                     server is seen from the PC that runs the bridge)
#   make run                          the bridge + Hatari in a window, QUEST.TOS starts by itself
#                                     (joystick = cursor keys + right Ctrl, or the keyboard's arrows)
#                                     (echo "hatari-shortcut screenshot" > build/hatari.fifo: a
#                                     screenshot of the window -> build/grab*.png)
#   make shot SECONDS=30 KEYS='...'   the same without a window, screenshot -> build/shot.png
#
# Start the server first: python3 server/quest_server.py (from the root of this repository).
# A real ST: copy build/QUEST.TOS to it, connect the serial port to the PC (null modem or
# USB-serial cable), run python3 tools/st_bridge.py --device /dev/ttyUSB0, start QUEST.TOS.

KIT     := development-kit-atari-st-and-sting
DEV     ?= $(abspath $(if $(wildcard ../../devkits/$(KIT)/opt),../../devkits/$(KIT),../../../$(KIT)))
CC      := $(DEV)/opt/cross/bin/m68k-atari-mintelf-gcc
STRIP   := $(DEV)/opt/cross/bin/m68k-atari-mintelf-strip

SERVER  ?= 127.0.0.1
PORT    ?= 6540
NAME    ?= ATARIST
THEME   ?= aetheria
SECONDS ?= 30
KEYS    ?=

OBJ     := build
DISK    := $(OBJ)/disk
LINE    := $(abspath $(OBJ))/st-serial
CFLAGS  := -O2 -Wall -m68000 -I. -I../common -I$(OBJ) \
           -DSERVER_HOST='"$(SERVER)"' -DSERVER_PORT='"$(PORT)"' -DPLAYER_NAME='"$(NAME)"'
SRC     := ../common/quest_core.c platform.c network.c
HATARI_LINE := --rs232-in $(LINE) --rs232-out $(LINE) --joystick 1

.PHONY: all run shot bridge clean
.DELETE_ON_ERROR:

all: $(DISK)/QUEST.TOS

SERVER_ID := $(SERVER) $(PORT) $(NAME) $(THEME)
ifneq ($(shell cat $(OBJ)/server.txt 2>/dev/null),$(SERVER_ID))
$(shell mkdir -p $(OBJ) && echo "$(SERVER_ID)" > $(OBJ)/server.txt && rm -f $(OBJ)/QUEST.TOS)
endif

$(OBJ)/tiles.h: ../../themes/$(THEME)/tiles.txt ../../themes/$(THEME)/theme.json ../../tools/tiles2st.py ../../server/tiles.py
	mkdir -p $(OBJ)
	python3 ../../tools/tiles2st.py ../../themes/$(THEME) > $@.tmp && mv $@.tmp $@

$(OBJ)/QUEST.TOS: $(SRC) platform.h fujinet-network.h ../common/quest_platform.h $(OBJ)/tiles.h $(OBJ)/server.txt
	$(CC) $(CFLAGS) -o $@ $(SRC)
	$(STRIP) $@

$(DISK)/QUEST.TOS: $(OBJ)/QUEST.TOS
	mkdir -p $(DISK)
	cp $< $@

# the bridge in the background (its log: build/bridge.log), until Hatari ends
run: all
	@python3 ../../tools/st_bridge.py --pty $(LINE) > $(OBJ)/bridge.log 2>&1 & \
	 bp=$$!; sleep 1; \
	 export STDISK=$(abspath $(DISK)) HATARI_EXTRA="$(HATARI_LINE)" \
	   HOME=$(DEV)/build/hatari/home XDG_CONFIG_HOME=$(DEV)/build/hatari/home/.config; \
	 hatari $$($(DEV)/tools/hatari-opts.sh) --cmd-fifo $(abspath $(OBJ))/hatari.fifo \
	     --screenshot-dir $(abspath $(OBJ)) --auto 'C:\QUEST.TOS'; \
	 kill $$bp

shot: all
	@python3 ../../tools/st_bridge.py --pty $(LINE) > $(OBJ)/bridge.log 2>&1 & \
	 bp=$$!; sleep 1; \
	 STDISK=$(abspath $(DISK)) HATARI_EXTRA="$(HATARI_LINE)" \
	   $(DEV)/tools/stshot.sh QUEST.TOS $(SECONDS) $(abspath $(OBJ))/shot.png "$(KEYS)"; \
	 kill $$bp; tail -3 $(OBJ)/bridge.log

clean:
	rm -f $(OBJ)/QUEST.TOS $(OBJ)/tiles.h $(OBJ)/server.txt $(DISK)/QUEST.TOS $(OBJ)/shot.png
