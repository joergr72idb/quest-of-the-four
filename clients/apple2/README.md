# Apple II client

C with cc65 + fujinet-lib (≥ 5.1.1), built with the Apple II kit (`devkits/development-kit-apple2-and-fujinet`). It needs an Apple //e enhanced or later with a FujiNet on the SmartPort. It is a ProDOS SYS program (`QUEST.SYSTEM`) on a ProDOS boot disk that starts by itself. The protocol and game flow are the shared [`../common/quest_core.c`](../common/quest_core.c); [`platform.c`](platform.c) holds what is Apple-specific.

![The Apple II client](../../docs/screenshots/apple2.png)

In the FujiNet Go Apple II emulator, against the server with two test bots (2026-11-28).

## What you see

The Apple's text characters are fixed in ROM, so the map uses the ASCII substitutes from the protocol (decision 9), doubled for the 2-character cells:

| | | | |
|---|---|---|---|
| `. ` grass | `TT` forest | `~~` swamp | `/\` mountains |
| `()` moon gate | `++` shrine | `::` home floor | `<>` the core |
| `oo` orc | `ss` skeleton | `DD` dragon | `WW` phantom |

- MouseText of the //e enhanced draws the citadel walls (checkerboard), the altar (diamond) and the divider.
- Heroes appear as `@` + number, and as `*` + number while carrying the core.
- Your own hero and home floor are inverse.

The Apple II has no timer. Its clock counts vertical blanks while the program polls, so it runs slow when the program is busy: waits and the 3 s fire hold get a little longer. `PING` doesn't depend on it, because the core also counts the server's `TICK`s.

## Controls

- **Joystick:** hold it to keep walking. **Arrow keys:** one step per press. **Q** quits.
- **Pacts and radio:** the keys `P Y N X 1-4`. Fire is button 0 (Open Apple); fire + direction points at a house (see the [rules](../../docs/rules.md#pacts)).

## Build and run

```sh
cd clients/apple2
make                                      # quest.po (ProDOS boot disk) for the server 127.0.0.1:6540 (the same computer)
make shot KEYS='wait 900; joy down 60'    # headless in the kit, last frame -> build/shot.png
```

The kit's `make run` opens the FujiNet Go emulator; mount `quest.po` there.

`quest.po` contains ProDOS, which has no licence statement, so it is never committed (`.gitignore`). Build it yourself with the kit.

Tested in the emulator only (2026-11-28): connect, map, status, messages, joystick, arrow keys as `STEP`, `P` + `1` (a pact was made).
