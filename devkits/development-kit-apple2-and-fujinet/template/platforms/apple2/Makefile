# @NAME@ - Apple //e enhanced (cc65), made with `make new` of development-kit-apple2-and-fujinet.
#
#   make           @NAME@.po: a ProDOS disk that starts the program (the kit's make disk), from
#                  build/NAME.SYSTEM: the C files in ../../core/ together with platform.c
#   make run       the kit's emulator with the disk
#   make shot      a run without a window in the kit: build/shot.png + build/shot.txt
#                  (SHOT_MS=12000, KEYS='wait 7000ms; type AB; key RETURN')
#   make disk      the same: the program already is a disk image
#   make program   prints the program's path (for tools)
#   make clean
#
# The .po holds ProDOS, which states no licence: don't commit it (it is in .gitignore).
# The kit is looked for in ../../devkits/ and next to the project folder; or make DEV=/path/to/kit.

KIT     := development-kit-apple2-and-fujinet
NAME    := @NAME@
TOP     := $(abspath ../..)
DEV     ?= $(firstword $(wildcard $(TOP)/devkits/$(KIT) $(abspath $(TOP)/../$(KIT))))
ifeq ($(DEV),)
$(error the Apple II kit $(KIT) is neither in $(TOP)/devkits/ nor next to $(TOP): make DEV=/path/to/kit)
endif
CL65    := $(DEV)/opt/cc65/bin/cl65
export CC65_HOME := $(DEV)/opt/cc65/share/cc65
SHOT_MS ?= 12000
KEYS    ?=

CORE    := $(wildcard ../../core/*.c)
HDRS    := $(wildcard ../../core/*.h) platform.h
SYS     := build/$(shell printf %s '$(NAME)' | tr a-z A-Z | cut -c1-8).SYSTEM
PROG    := $(NAME).po

.PHONY: all run shot disk program clean
all: $(PROG)

$(SYS): $(CORE) platform.c $(HDRS)
	mkdir -p build
	$(CL65) -t apple2enh -O -C apple2enh-system.cfg -I . -I ../../core -m build/$(NAME).map -o $@ $(CORE) platform.c

$(PROG): $(SYS)
	$(MAKE) -s -C $(DEV) disk PROGRAM=$(CURDIR)/$(SYS) IMAGE=$(CURDIR)/$(PROG)

run: $(PROG)
	$(MAKE) -C $(DEV) run PROGRAM=$(CURDIR)/$(PROG)

shot: $(PROG)
	$(MAKE) -C $(DEV) shot PROGRAM=$(CURDIR)/$(PROG) SHOT_MS=$(SHOT_MS) KEYS='$(KEYS)'
	mkdir -p build && cp $(DEV)/build/shot.png $(DEV)/build/shot.txt build/

disk: $(PROG)

program:
	@echo $(CURDIR)/$(PROG)

clean:
	rm -rf build $(PROG) *.o ../../core/*.o
