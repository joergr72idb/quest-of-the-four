# Rules v1

As of 2026-11-28. The source is the [concept paper, version 4](konzept-fassung-4-2026-11-26.pdf) (German), section 3 ("Kampf, Respawn & Wächter" and "Spezial- & Comeback-Mechaniken"). The rules are decided by the server alone ([`server/game.py`](../server/game.py)); the clients only show what it sends. All numbers are in `RULES` and `GUARDIANS` there and are **provisional**: they will be tuned by playing with real people.

All durations are in **ticks** (1 tick = 250 ms, see decision 5 in [`protocol.md`](protocol.md)). If the tick gets longer, everything takes correspondingly longer. That is on purpose, so all timings keep their proportions.

The game texts below are those of the Aetheria theme in English (the default). `--lang de` on the server switches to the German texts in `themes/aetheria/lang/de.json`.

## Goal

Every house has a citadel: house 1 (Atari) in the north, 2 (Commodore) in the south, 3 (Apple) in the west, 4 (Amstrad) in the east. At the start, the aether core lies in the swamp in the middle. **Whoever carries the core onto the home floor of their own citadel wins the round.** Then the game rests for 40 ticks (10 s) and the next round begins: everybody back to their citadels, the core back to the middle. The war barometer counts the wins of each house across all rounds and restarts.

## Movement

| Rule | Value |
|---|---|
| One step per tick in the chosen direction | |
| Grass, forest, moon gate, shrine, home floor | 1 tick per cell |
| Swamp | 2 ticks per cell |
| Citadel wall, mountain | not walkable |
| Carrying the core (aether burden) | skips every **4th** tick |
| Rune HASTE | 2 steps per tick |

Whoever doesn't press anything stands still. Nobody waits for slow players. Each tick a different player moves first.

A held joystick keeps walking (`MOVE`); a key press makes exactly one step (`STEP`, see [`protocol.md`](protocol.md#in-the-prototype-provisional)).

## Combat

| Rule | Value |
|---|---|
| Trying to walk into an occupied cell attacks | |
| Hit points of a hero | **20** |
| A hero's blow | **3** |
| Rune SHIELD | halves the damage (at least 1) |
| At 0 HP | the hero falls. If they carry the core, it stays where they fell |
| Respawn | after **5** ticks in your own citadel, with full HP, without a rune |
| A player who is away (connection lost, decision 15) | cannot be attacked |

There are no pacts yet: every hero is everybody's enemy.

## Guardians

| Guardian | ASCII | Number (64×64) | HP | Blow | Loot |
|---|---|---|---|---|---|
| Orc | `o` | 5 | 6 | 2 | rune HASTE |
| Skeleton | `s` | 3 | 8 | 3 | rune SHIELD |
| Dragon | `D` | 1 | 16 | 5 | HASTE + SHIELD (DOUBLE) |

- Guardians move every 2nd tick. A hero at most **5** cells away is chased; if the hero is right next to it, the guardian strikes. Otherwise they wander.
- Guardians never enter a citadel: the home floor is safe.
- The dragon stays at most **8** cells from the middle. It guards the swamp.
- A rune lasts **20** ticks. A hero who already has the other rune gets both.
- A defeated guardian comes back after **60** ticks somewhere else.
- Smaller maps have correspondingly fewer guardians, but at least one of each kind.

## Shrine (`+`)

A hero with at most **7** HP (a third) who steps onto a shrine gets full HP and SHIELD for **10** ticks ("Blessing of the Architect").

## The moons Solis and Lunaris

The moons change their phase every **25** ticks. Solis runs NEW, HALF, FULL, HALF; Lunaris NEW, HALF, FULL. After 12 changes (300 ticks, 75 s) everything repeats.

| At every change | The two moon gates wander to new places. |
|---|---|
| **Double full moon** (both FULL) | A third moon gate opens right next to the core, for **15** ticks. |
| **Double new moon** (both NEW) | Eclipse: until the next change, every hero sees other figures only up to **6** cells sideways and **5** cells up and down. The compass keeps working. |

Whoever steps into a moon gate comes out next to the next gate (with three gates, in turn).

## Sight

- Everybody sees their viewport (20×17, decision 10). The server sends only the figures in it (decision 13).
- **The forest hides heroes**: a hero in the forest can only be seen from one cell away.
- The **compass** in the status bar always shows the core, even outside the viewport: direction and distance in cells (`CORE: NE (14)`), `CORE: YOU!` for the carrier.

## Status bar

The server sends the status bar as text (`STATUS` frame, eight fields of at most 18 characters). So all texts come from the theme pack, and no client has to change for a new theme or language.

| Field | Content (Aetheria, English) |
|---|---|
| 0 | `HERO: ATARI` |
| 1 | `HP: 20/20`; fallen: `DEAD: 3` (ticks until the respawn) |
| 2 | `RUNE: HASTE 12` (ticks left) or `RUNE: -` |
| 3 | `CORE: NE (14)` or `CORE: YOU!` |
| 4 | `SOLIS: FULL` |
| 5 | `LUNARIS: NEW` |
| 6 | `WINS: 3` (wins of your own house) |
| 7 | `X 32 Y 17`, `ECLIPSE` or `ROUND ENDS` |

## Not in yet

Still missing from the concept paper: pacts (`P` + 1–4, `Y`/`N`, breaking with `X`), the four radio messages, the bounty on traitors, the aether phantoms (sudden death after 4 minutes). For those the input must be decided first (keys and joystick per platform).
