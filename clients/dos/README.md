# Quest of the Four - DOS client (IBM PC/AT, CGA, FujiNet on the serial port)

C client for DOS PCs, on the shared core `../common/quest_core.c`. Built with the PC kit
([development-kit-pc-and-fujinet](https://github.com/joergr72idb/development-kit-pc-and-fujinet): Open Watcom v2, fujinet-lib for MS-DOS, 86Box as an IBM AT
with FujiNet-PC) next to this repository. The code is 8086 code in the small model (12 KB), so it
runs on any PC from the 8088 up.

**Network:** a FujiNet with the RS232 firmware on COM1 and its DOS driver `FUJINET.SYS` (from
FujiNet's fujinet-rs232) in CONFIG.SYS. fujinet-lib's network calls go to the driver over INT F5.
The kit's boot disk loads the driver.

**Screen:** CGA's 40x25 colour text mode. The client turns blinking off, so all 16 colours can be
backgrounds, and writes straight into video memory (B800:0000). A map cell is two characters from
the PC character set (code page 437) on the tile's background colour: grass tufts, grey stone, trees,
mountains with snow, ( ) moon gates, the shrine's house symbol, home floors in the house colour (your
own one denser and white). Heroes are faces in their house colour with their number (yours
inverse), the core a diamond.

**Input:** the arrow keys walk one step per press; Q or Esc quits; P/Y/N/X and 1-4 as on the other
clients. A joystick on the game port is used if one answers at the start (fire = button A).

![The DOS client on the emulated IBM AT](../../docs/screenshots/dos.png)

## Build and run

```sh
python3 server/quest_server.py      # in the root of this repository, first
cd clients/dos
make                                # build/QUEST.EXE + quest.img (1.2 MB disk) for 127.0.0.1:6540
make SERVER=192.168.1.10            # another server; for a real PC: the server's LAN address
make run                            # the kit's IBM AT in a window, QUEST starts by itself
make shot KEYS='step 40000'         # without a window: last screen -> build/shot.png + shot.txt
```

`quest.img` has an `AUTORUN.BAT` that the kit's boot disk calls. On another PC: load
`FUJINET.SYS` in CONFIG.SYS (see the kit's README), copy `QUEST.EXE` and start it.

## Limitations

- **One real PC so far**: an IBM ThinkPad 390E (Pentium II, FreeDOS, 2026-12-30) with a self-built serial FujiNet at
  115200 baud, a full match against three other real machines. Before that in 86Box (IBM AT 5170, 286 at 8 MHz, CGA,
  FreeDOS 1.4). No real 8088, 286 or CGA card yet.
- **FUJINET.SYS needed a fix on that ThinkPad**: its serial port receives a garbled echo of the PC's own command in
  front of FujiNet's answer, and the driver (fujinet-rs232, revision 590bdb9) stumbles over it. The fix is not published yet.
  Other PCs may not have this.
- **The joystick is untested**: 86Box had none configured. The reading (port 201h, centre
  measured at the start) is simple and may need tuning on a real game port.
- **CGA text mode only**: no MDA/Hercules (monochrome), no EGA/VGA modes. EGA and VGA cards show
  CGA text modes too, so they should work, but only CGA was tested.
- **No house of its own**: the server has four houses for four machines. The PC is a guest: it
  takes the first free seat and appears there as house IBM PC (`guests` in the theme). With four
  machines already playing, there is no seat for it.
- **Fixed colours**: the tile colours are a hand-made table in `platform.c`, not taken from the
  theme like on the Atari ST, so another theme keeps these colours.
- **Serial speed**: the driver runs at 115200 baud. An original AT has a 16450 UART without a
  FIFO, where bytes can get lost at that speed; then use a lower `FUJI_BPS` (and the same speed on
  the FujiNet). 86Box emulates a 16550A, which hides this.
- **The clock** is the BIOS timer, 18.2 ticks a second (`PLAT_HZ 18`): coarser than the 50/60 Hz
  of the other clients, so the client's timing (network polls, timeouts) is a little rougher.
- **Keys step one at a time**: holding an arrow key walks only at the keyboard's repeat rate.
