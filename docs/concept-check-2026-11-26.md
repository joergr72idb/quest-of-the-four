# Quest of the Four – concept check against the GitHub code base

2026-11-26 · joergr72idb

> Imported on 2026-11-28 from the Claude Doc
> https://claude.ai/artifact/11uxuv8fNUb7JCU2iPndGG (rev 7), translated to English on 2026-11-28.

The concept fits the existing code base in principle, but it contradicts the existing protocol, has a gap in the game rules and a problem with the 9600 baud path. Only the READMEs of [retro-game-battle](https://github.com/joergr72idb/retro-game-battle), [development-kit-atari-xl-and-fujinet](https://github.com/joergr72idb/development-kit-atari-xl-and-fujinet) and [fujinet-network-cpc](https://github.com/joergr72idb/fujinet-network-cpc) were checked.

## What already fits the code base

- **Port and platforms:** the server in `retro-game-battle` listens on TCP 6502 and HTTP 8080, as in the concept. Clients exist for Atari XL/XE, C64, CPC and Apple IIe.
- **CPC network:** `fujinet-network-cpc` provides fujinet-lib's network API with the same names. So the core of `libnet_m4.a` from the concept already exists.
- **Remote development:** the Atari kit can run headless with `make shot`, play back input and record screenshots and audio. That helps as long as the hardware is at home.

## Contradictions between concept and code

Six points must be decided before coding, the protocol most urgently.

| Topic | Existing code | Concept | To decide |
|---|---|---|---|
| Protocol | `MOVE` on stick change, `FIRE`; `docs/protocol.md` is the source of truth | `HELLO`/`CHALLENGE`/`AUTH`, binary frames, `K <ascii>` | A new "Protocol 2" or an extension of the existing one |
| Game model | 2 players, the first client picks the game, the second is assigned; plugins in `server/games/` | 4 players, 40×24 text screen, diplomacy | Own repo with the devkits and the CPC lib as subtrees instead of a plugin |
| Server stack | Python with pygame | Python with asyncio and WebSockets | Needs a new server |
| Tick length | 250 ms; HTTP polling clients were dropped because of it | no longer given (old version: 300 ms) | Set the tick length in the concept |
| Licence | Main repo and CPC lib GPL-3.0-or-later, devkits MIT | only "open source" | Choose GPL-3 for Quest, because fujinet-lib is linked |
| Input | Clients are built for the joystick | Keyboard for `P`, `Y`, `N`, `X`, `1`–`4` | Define the joystick mapping for pacts and radio messages |

## Rules lost in the Gemini revision

Melee combat, HP rules, respawn and the PvE guardians have disappeared from section 3 of the concept, although the rest of the paper relies on them. That is the biggest gap in the content.

- `HP` and `RUNE: SCHILD` are still in the status bar, but their rules are missing.
- The `o` on the map no longer means anything.
- The "double rune bonus" of the bounty refers to runes whose source (monster drops) was removed.
- The old version had a respawn after 5 ticks and a 300 ms tick; both are missing now.

## Technical traps

The delta update is only "ideal" at 9600 baud if the map view does not scroll with the player. 9600 baud is about 960 bytes per second.

| Case | Calculation / finding | Consequence |
|---|---|---|
| Full frame `0x53` | 960 + 960 = 1920 bytes | about 2 s per frame |
| Delta while scrolling | 20×11 cells × 4 bytes = 880 bytes | almost 1 s per step |
| Fairness equalizer | only slows down fast connections | the serial line does not get any faster |

Possible ways out: higher baud rates, scrolling in the client (costs RAM) or a playfield that does not scroll.

More points:

- **View size:** the 11×11 view and the condition `x < 22 && y < 22` do not match the drawn layout with 20 columns and 11 rows.
- **"ANSI C89" and `<stdint.h>`:** `<stdint.h>` only came with C99. cc65 and SDCC handle it; DECUS C on RT-11 is K&R C as far as I know, and I am unsure about C68. Test early whether the core compiles for the PDP-11.
- **No HTTPS on the CPC:** the M4 lib has no TLS. Raw TCP is right, but on a public VPS everything runs unencrypted.
- **CPC never tested on real hardware:** according to its README the lib only ran in the CPCSyntaxError emulator. That should happen before the fair. Code size of the lib: about 11.9 KB in full, 3.3 KB TCP only.
- **Anti-bot protection:** a challenge plus CRC16 is only a hurdle for beginners in open source. The 24/7 server also needs rate limits, IP bans and server-side plausibility checks.

## Not yet covered by the concept

- **Privacy:** uploaded portraits with a PIN on a public server and FOTOFIX visitor photos need consent, a way to delete them and moderation.
- **Lost connections:** what happens when a client drops out in the middle of a match (reconnect, hand the seat to an AI, end the match)?
- **Flow:** lobby, seat assignment, rematch and result logging are missing. `retro-game-battle` already writes `game_results.csv`.
- **Hardware and tests:** the QL, PDP-11 and CP/M are not on the test hardware list. They need emulators with a serial-to-TCP bridge. The `bots/` test client should be extended to 4 players.
- **Own assets:** music and video clips for the chronicle must be made by ourselves or be freely licensed. The scroll font is not in the repo.
- **Names:** "moon gate" ("Mondtor") and "shrine of virtue" ("Schrein der Tugend") still clearly recall Ultima. If keeping apart from the model matters, neutral names are safer.

## Next steps and limits of the check

- [x] Decide the protocol: a new Protocol 2 or an extension of `docs/protocol.md` (decided 2026-11-28: our own "Quest Protocol 1", see [protocol.md](protocol.md))
- [x] Restore the tick length and the combat, HP, respawn and rune rules in the concept (tick decided 2026-11-28: 250 ms, announced in `START`, see [protocol.md](protocol.md); rules v1 on 2026-11-28, see [rules.md](rules.md))
- [x] Set the map view and scrolling so that 9600 baud is workable (decided 2026-11-28: map up to 64×64 once per match, view 20×11, the client scrolls itself; the view later changed to 20×17, see [protocol.md](protocol.md))
- [x] Decide the repo structure: own repo with the devkits as subtrees (done 2026-11-28)
- [ ] Decide the licence (GPL-3) and a privacy concept for avatars and photos (code: GPL-3 since 2026-11-28; theme content and privacy still open)
- [ ] Test early whether the core compiles with DECUS C and C68

**Not checked:** the repo list (the profile page could not be fetched), `docs/protocol.md` and the client code. All statements about the existing code are based on the READMEs of [retro-game-battle](https://github.com/joergr72idb/retro-game-battle), [development-kit-atari-xl-and-fujinet](https://github.com/joergr72idb/development-kit-atari-xl-and-fujinet) and [fujinet-network-cpc](https://github.com/joergr72idb/fujinet-network-cpc).
