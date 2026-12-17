# Plan: FujiNet on a Base 64A (Apple II Plus clone)

Status: plan (2026-12-12). The Base 64A runs, still without cards: step 1 done (2026-12-15).

The Base 64A is a Taiwanese Apple II Plus clone (6502, 48K + 16K "extra RAM", slots 1-7,
modified II Plus ROM with a tiny assembler). For the FujiNet it counts as an Apple II Plus: it
has **no SmartPort**, so the SmartPort has to come from cards.

Sources: the Base 64A user's manual (chapters 2-4 and 6) and the FujiNet *Getting Started*
guide for the Apple II, chapter 2 "Which Apple Do You Have?". Both are in the local reference
library, not in this repo.

## Parts

### Needed

| # | Part | Notes |
|---|------|-------|
| 1 | **FujiNet for the Apple II** (FujiApple) | 20-pin IDC connector, DB-19 adapter, IDC20 ribbon cable. Which one you use depends on the controller (part 3). |
| 2 | **softSP card**: A2Pico2Lite with the softSP firmware (first choice) | Shows the Apple a Grappler+ with the DIYSP V6 firmware. Alternatives: KBOOHK softSP card, or a softSP EPROM (v6 or newer) in a Super Serial Card or Grappler+. Only softSP also gives **Disk II emulation**. |
| 3 | **Disk II-compatible 5.25" controller card**, slot 6 | The FujiNet plugs into this card's disk connector. The softSP firmware expects it in slot 6. |
| 4 | **Jumper E1 ("RAM switch") on** | Switches on the extra 16K at $D000-$FFFF (two $D000 banks, soft switches $C080-$C08B as on a language card). That makes the Base a 64K machine, which ProDOS 2.4.3 (booted by CONFIG) needs. |
| 5 | **2.4 GHz WiFi** | No 5 GHz. A mixed 2.4/5 GHz network under one name can cause trouble: give 2.4 GHz its own name. |
| 6 | **Display** | The manual says a PAL TV needs the **PALCARD**. A composite monitor works without it. |

### Optional

- A microSD card (FAT32) for a disk library inside the FujiNet. Without one, the disks come
  from a TNFS server on the LAN.
- A **USB-C power supply** for the FujiNet (see risk 1). Plan for it from the start.

### Other SmartPort options (not chosen)

- **Liron-type card** (Apple Liron, A2Heaven Liron Reborn, open-source SmartDiskII): SmartPort
  drives only, no Disk II emulation, DB-19 or IDC20. Needs no separate controller.
- **Yellowstone** (Big Mess o' Wires): serves FujiNet disks over IDC20, but handles the disks
  itself, so it **cannot reach** the FujiNet's network, printer, modem or CP/M devices. Not
  suitable here.

## A2Pico2Lite notes

- The FujiNet guide names "an A2Pico running softSP" without a variant. The A2Pico README lists
  softSP as needing no SD card, WiFi or Ethernet, which are the parts the Lite leaves out.
  **Checked 2026-12-13:** the softSP release `softSP_2026-10-24.uf2` is one file for all cards.
  It holds an RP2040 image (original A2Pico) and an RP2350 image (UF2 family IDs e48bff56 and
  e48bff59). The A2Pico library has supported the Lite since 2026-03-26. Since 2026-10-23, the day
  before that release, it builds a single binary for all A2Pico2 variants: at start-up it tells the
  Lite from the chip package (QFN-60 = Pico 2 module). So this file should run on the
  A2Pico2Lite. Not yet tried on a real card.
- **Flash it outside the Apple.** For the Lite, the A2Pico README says the card must not be in
  a slot while flashing (hold BOOTSEL, connect USB, copy the .uf2 to the RP2350 drive).
- **Slot 7** is recommended by the softSP author: the firmware then makes a II Plus boot from
  softSP at power-on (cold start only, not after a software reboot). Otherwise: Ctrl-Reset and
  `PR#7` (or the slot used).
- The plain Lite resets fully on every Ctrl-Reset (the "Lite W" has an extra gate so it
  doesn't). This should not matter for softSP.
- A Pico 2 draws very little power, which leaves more of the slot budget for the FujiNet.

Links: https://github.com/oliverschmidt/softsp and https://github.com/oliverschmidt/a2pico

## Planned layout

| Slot | Card |
|------|------|
| 6 | Disk II controller, FujiNet on its disk connector (IDC20 ribbon or DB-19 adapter) |
| 7 | A2Pico2Lite with softSP |
| 0 | not usable on the Base (no peripheral address range) |

## Risks to test on the Base

1. **Power budget.** The Base manual allows **500 mA on +5 V for all cards together**. The
   FujiNet takes its power from the disk port, so it draws from that budget, and ESP32 WiFi has
   current peaks. If you see resets or WiFi drops, power the FujiNet through USB-C.
2. **Ctrl-Reset with the extra RAM on.** The manual warns that with the extra RAM enabled and no
   monitor copied into it, the machine hangs and even Reset doesn't help (a real language card
   switches back to ROM on Reset). ProDOS normally sets this up itself, but test Ctrl-Reset
   inside ProDOS early.
3. **ROM compatibility.** The Base ROM is a modified II Plus ROM. softSP, its slot-7 autostart
   and ProDOS call ROM routines; neither document says they work on the Base.
4. **Bus timing.** The A2Pico2Lite connects to the slot directly, without transceivers. The Base
   is built like a II Plus, so no trouble is expected, but there's no report of it running on a
   Base.
5. **Ribbon cable.** Check the IDC20 alignment twice before power-on: a cable offset by one row or
   column can damage the FujiNet. Always power off before plugging anything into the disk port.

## Bring-up order

1. **Done 2026-12-15.** Base alone: power on, self-test (manual appendix C), check the video output.
   `TEST` at the `]` prompt, then a key per step: ROM 01-06, sound, pattern, colour and RAM bits 0-7
   all OK (BASE 64A User's Manual, appendix C, PDF p. 169).
2. Set jumper E1, check the extra RAM with the monitor example in manual section 6-2-3.
3. Disk II controller in slot 6 with a real drive or a known disk, if one is available.
4. Flash the A2Pico2Lite outside the Apple, put it in slot 7.
5. FujiNet on the controller's disk connector, USB-C power ready. Power on: CONFIG should boot
   (or Ctrl-Reset, `PR#7`).
6. CONFIG on a II Plus keyboard: I/J/K/M move the cursor, T is Tab, ESC switches between upper and
   lower case (for the WiFi password).
7. Boot ProDOS 2.4.3 from the FujiNet, test Ctrl-Reset (risk 2), then a program from this kit.
