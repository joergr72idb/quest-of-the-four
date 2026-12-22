# @NAME@ - Schneider/Amstrad CPC (SDCC, the firmware through the kit's lib/cpc), made with
# `make new` of development-kit-cpc-and-m4.
#
#   make           the program (@NAME@ in capitals, at most 8 characters, .BIN): the C files in
#                  ../../core/ together with platform.c
#   make run       the kit's emulator (CPCSyntaxError) with the program
#   make shot      a run without a window in the kit: build/shot.png + build/shot.txt
#                  (SHOT_MS=10000, KEYS='wait 6000ms; type AB; key RETURN')
#   make disk      the program on a .dsk (same name) for a real CPC (the kit's make disk)
#   make program   prints the program's path (for tools)
#   make clean
#
# The kit is looked for in ../../devkits/ and next to the project folder; or make DEV=/path/to/kit.

KIT     := development-kit-cpc-and-m4
NAME    := @NAME@
TOP     := $(abspath ../..)
DEV     ?= $(firstword $(wildcard $(TOP)/devkits/$(KIT) $(abspath $(TOP)/../$(KIT))))
ifeq ($(DEV),)
$(error the CPC kit $(KIT) is neither in $(TOP)/devkits/ nor next to $(TOP): make DEV=/path/to/kit)
endif
SDCC    := $(if $(filter Darwin,$(shell uname -s)),$(shell brew --prefix sdcc 2>/dev/null)/bin/sdcc,$(shell command -v sdcc 2>/dev/null))
SDASZ80 := $(dir $(SDCC))sdasz80
SHOT_MS ?= 10000
KEYS    ?=

PROG    := $(shell printf %s '$(NAME)' | tr a-z A-Z | cut -c1-8).BIN
CFLAGS  := -mz80 --opt-code-size -I $(DEV)/lib/cpc -I . -I ../../core
LDFLAGS := -mz80 --no-std-crt0 --code-loc 0x4010 --data-loc 0
CORE    := $(wildcard ../../core/*.c)
HDRS    := $(wildcard ../../core/*.h) platform.h $(DEV)/lib/cpc/cpc.h
# crt0 has to come first: its JP is the program's entry at &4000
OBJS    := build/crt0.rel $(patsubst ../../core/%.c,build/core_%.rel,$(CORE)) build/platform.rel build/cpc.rel

.PHONY: all run shot disk program clean
all: $(PROG)

build:
	mkdir -p $@
build/crt0.rel: $(DEV)/lib/cpc/crt0.s | build
	$(SDASZ80) -o $@ $<
build/cpc.rel: $(DEV)/lib/cpc/cpc.c $(HDRS) | build
	$(SDCC) $(CFLAGS) -c -o $@ $<
build/core_%.rel: ../../core/%.c $(HDRS) | build
	$(SDCC) $(CFLAGS) -c -o $@ $<
build/platform.rel: platform.c $(HDRS) | build
	$(SDCC) $(CFLAGS) -c -o $@ $<

$(PROG): $(OBJS)
	$(SDCC) $(LDFLAGS) -o build/$(NAME).ihx $^
	python3 -I $(DEV)/tools/cpcbin.py build/$(NAME).ihx $@

run: $(PROG)
	$(MAKE) -C $(DEV) run PROGRAM=$(CURDIR)/$(PROG)

shot: $(PROG)
	$(MAKE) -C $(DEV) shot PROGRAM=$(CURDIR)/$(PROG) SHOT_MS=$(SHOT_MS) KEYS='$(KEYS)'
	mkdir -p build && cp $(DEV)/build/shot.png $(DEV)/build/shot.txt build/

disk: $(PROG)
	$(MAKE) -C $(DEV) disk PROGRAM=$(CURDIR)/$(PROG) IMAGE=$(CURDIR)/$(PROG:.BIN=.dsk)

program:
	@echo $(CURDIR)/$(PROG)

clean:
	rm -rf build $(PROG) $(PROG:.BIN=.dsk)
