# Rules v2

As of 2026-11-28. Rules v1 came from the [concept paper, version 4](konzept-fassung-4-2026-11-26.pdf) (German), section 3. Rules v2 adds the rest of section 3 (pacts, radio messages, bounty, phantoms) and what we decided on 2026-11-28 to give the game more of the feel of the classic tile RPGs: a slower pace, blows that can miss, a core that must be earned, and a siege at the end. The rules are decided by the server alone ([`server/game.py`](../server/game.py)); the clients only show what it sends. All numbers are in `RULES` and `GUARDIANS` there and are **provisional**: they will be tuned by playing with real people.

All durations are in **ticks**. A tick is **450 ms** by default (decision 5 in [`protocol.md`](protocol.md), revised 2026-11-28: 250 ms, then 600 ms, then 450 ms): turn-like, as in the old games, where every step counts, but not sluggish. If the tick changes, everything keeps its proportions.

There are two **difficulty levels**, chosen on the server with `--difficulty` (see [Difficulty](#difficulty)). The numbers below are those of `normal`.

The game texts below are those of the Aetheria theme in English (the default). `--lang de` on the server switches to the German texts in `themes/aetheria/lang/de.json`.

## A round in short

1. The **aether core** rests **sealed** on its altar in the swamp in the middle.
2. To lift the seal, a hero needs the **sigils of all three guardian kinds**: orc, skeleton and dragon. Or they wait for the double full moon, which opens the seal for a while.
3. Whoever carries the core walks it home, slowed by its burden, while everybody else hunts them.
4. On their own home floor the carrier must **hold the core for 25 ticks (about 11 s)**: the siege. If they hold, their house wins, and their ally's house with it.
5. If a round drags on for **4 minutes**, the seal breaks and the **aether phantoms** rise to hunt the carrier.

## Goal and siege

Every house has a citadel: house 1 (Atari) in the north, 2 (Commodore) in the south, 3 (Apple) in the west, 4 (Amstrad) in the east. Each machine plays for its own house: an Atari joins house Atari, a C64 house Commodore, an Apple II house Apple, a CPC house Amstrad. If that house is already taken, for example by a second Atari, the player gets the next free house.

- A carrier who steps onto the home floor of their own citadel starts the **siege**: everybody gets `HOUSE ATARI HOLDS THE CORE! (25)`, and status field 7 counts down.
- If the carrier is still on their home floor with the core after **25** ticks, their house wins the round. If they have a pact, **both houses win**.
- If the carrier falls or leaves the home floor, the siege is broken; whoever picks up the core next can try again.
- Guardians and phantoms never enter a citadel; other heroes do. Storming a citadel is the only way to stop a siege.

After a win the game rests for **20** ticks, then the next round begins: everybody back home, the core back on its sealed altar, pacts, sigils and bounties cleared. The war barometer counts the wins of each house across all rounds and restarts.

## The sealed core

- The core starts each round on the **altar** (tile 0x07) in the middle of the swamp. While the altar is there, the core is sealed.
- Defeating a guardian gives its **sigil** (once per kind). Status field 5 shows them: `SIGILS: O S -` (orc and skeleton, no dragon yet).
- A hero with all **3** sigils who steps onto the altar breaks the seal (`ATARI BREAKS THE SEAL!`) and takes the core. Without them: `THE SEAL HOLDS. SIGILS: 2 OF 3`.
- At a **double full moon** the seal opens for everybody until the next moon phase (25 ticks). If nobody takes the core by then, it closes again.
- When the phantoms rise, the seal breaks for good.
- Sigils are kept when a hero falls; they are cleared at the end of the round.

The order is part of the game: the skeleton gives SHIELD, which halves the dragon's blows.

## Movement

| Rule | Value |
|---|---|
| One step per tick in the chosen direction | |
| Grass, forest, moon gate, shrine, altar, home floor | 1 tick per cell |
| Swamp | 2 ticks per cell |
| Citadel wall, mountain | not walkable |
| Carrying the core (aether burden) | skips every **4th** tick |
| Rune HASTE | 2 steps per tick |

Whoever doesn't press anything stands still. Nobody waits for slow players. Each tick a different player moves first.

A held joystick keeps walking (`MOVE`); a key press makes exactly one step (`STEP`, see [`protocol.md`](protocol.md#in-the-prototype-provisional)).

## Combat

| Rule | Value |
|---|---|
| Trying to walk into an occupied cell attacks | (not an ally: then you just stop) |
| A blow hits | **70 %** of the time; a miss shows `MISSED!` |
| Hit points of a hero | **20** |
| A hero's blow | **3** |
| Rune SHIELD | halves the damage (at least 1) |
| At 0 HP | the hero falls. If they carry the core, it stays where they fell |
| Respawn | after **5** ticks in your own citadel, with full HP, without a rune; sigils are kept |
| A player who is away (connection lost, decision 15) | cannot be attacked |

## Guardians

| Guardian | ASCII | Number (64×64) | HP | Blow | Loot |
|---|---|---|---|---|---|
| Orc | `o` | 5 | 6 | 2 | rune HASTE, orc sigil |
| Skeleton | `s` | 3 | 8 | 3 | rune SHIELD, skeleton sigil |
| Dragon | `D` | 1 | 16 | 5 | HASTE + SHIELD (DOUBLE), dragon sigil |

- Guardians move every 2nd tick. A hero at most **5** cells away is chased; if the hero is right next to it, the guardian strikes (also 70 %). Otherwise they wander.
- Guardians never enter a citadel: the home floor is safe from them.
- The dragon stays at most **8** cells from the middle. It guards the altar.
- A rune lasts **20** ticks. A hero who already has the other rune gets both.
- A defeated guardian comes back after **60** ticks somewhere else.
- Smaller maps have correspondingly fewer guardians, but at least one of each kind.

## Pacts

A pact makes two houses allies until the end of the round. Each house can have **one** ally at a time.

| | Keyboard | Joystick |
|---|---|---|
| Offer a pact to house 1–4 | `P`, then `1`–`4` | fire + direction of the house: up = Atari (north), down = Commodore (south), left = Apple (west), right = Amstrad (east) |
| Accept an offer | `Y` | fire alone |
| Refuse an offer | `N` | let it run out |
| Break the pact | `X` | hold fire for 3 s |

- The offer reaches the other side as `ATARI OFFERS A PACT! Y/FIRE=YES N=NO` and waits **15** ticks.
- When a pact is made, everybody learns it: `PACT: ATARI AND APPLE!`
- Allies cannot hurt each other: walking into your ally just stops you.
- Allies always see each other inside their viewport, even in the forest or during an eclipse. Status field 7 shows where the ally is: `ALLY: SW (12)`.
- **A win counts for both houses**: if the carrier holds the siege, the carrier's house and the ally's house both get a win.
- A pact ends at the end of the round, when one side leaves the game, or by betrayal.

## Betrayal and bounty

- Breaking a pact (`X`, or fire held for 3 s) is a betrayal: everybody gets `ATARI HAS BROKEN THE PACT!`, and the chronicle shows the betrayal scene.
- The traitor carries a **bounty** for **30** ticks: their figure shows `!` instead of their number (figure kind 7), and their status field 7 says `BOUNTY ON YOU!`.
- Whoever defeats the traitor while the bounty is on claims it: both runes (DOUBLE) for 20 ticks.
- Breaking a pact just before your ally's siege ends is allowed. That is what the bounty is for.

## Radio messages

With an ally, a hero can send one of four messages. Both of them see it in the message rows, as `[ATARI] HELP AT THE CENTRE!`:

| Key | Joystick: fire + | Message |
|---|---|---|
| `1` | up | HELP AT THE CENTRE! |
| `2` | right | ATTACK THE CARRIER! |
| `3` | down | MEET AT THE MOON GATE! |
| `4` | left | RETREAT TO THE CITADEL! |

At most one message every 2 ticks. Without an ally: `NO ALLY TO HEAR YOU`.

## The aether phantoms

- After **533** ticks of a round (4 minutes at 450 ms) without a win, the seal breaks and **2** phantoms rise far from the core (figure kind 8, ASCII `W`).
- Phantoms cannot be harmed (`THE PHANTOM CANNOT BE HARMED!`). They hunt the **carrier of the core** and strike for **4**; while the core lies free they gather around it.
- They rest every 3rd tick, so they are a little slower than a carrier under the burden (who skips every 4th): a carrier who keeps walking stays ahead, one who dawdles is caught.
- Phantoms never enter a citadel, so a siege is only threatened by heroes.
- They vanish at the end of the round.

## Shrine (`+`)

A hero with at most **7** HP (a third) who steps onto a shrine gets full HP and SHIELD for **10** ticks ("Blessing of the Architect").

## The moons Solis and Lunaris

The moons change their phase every **25** ticks. Solis runs NEW, HALF, FULL, HALF; Lunaris NEW, HALF, FULL. After 12 changes (300 ticks, about 2¼ minutes) everything repeats.

| At every change | The two moon gates wander to new places. |
|---|---|
| **Double full moon** (both FULL) | A third moon gate opens right next to the core for **15** ticks, and the seal opens until the next change. |
| **Double new moon** (both NEW) | Eclipse: until the next change, every hero sees other figures only up to **6** cells sideways and **5** cells up and down. The compass keeps working. |

Whoever steps into a moon gate comes out next to the next gate (with three gates, in turn).

## Sight

- Everybody sees their viewport (20×17, decision 10). The server sends only the figures in it (decision 13).
- **The forest hides heroes**: a hero in the forest can only be seen from one cell away (allies always).
- The **compass** in the status bar always shows the core, even outside the viewport: direction and distance in cells (`CORE: NE (14)`), `CORE: YOU!` for the carrier.

## Difficulty

`python3 server/quest_server.py --difficulty easy` changes these numbers (`DIFFICULTY` in `server/game.py`); everything else stays as above. Recommended for first games.

| | normal | easy |
|---|---|---|
| Sigils to lift the seal | all **3** kinds | any **2** kinds: the dragon is optional |
| Allies' sigils | each counts their own | counted together |
| Guardians notice a hero from | 5 cells | **3** cells |
| Guardians' and phantoms' blows hit | 70 % | **50 %** |
| A slain guardian is back after | 60 ticks | **90** ticks |
| Shrine heals | at 7 HP or less | at **any** HP, once per **20** ticks per hero |
| A fallen hero is back after | 5 ticks | **3** ticks |

## Status bar

The server sends the status bar as text (`STATUS` frame, eight fields of at most 18 characters). So all texts come from the theme pack, and no client has to change for a new theme or language.

| Field | Content (Aetheria, English) |
|---|---|
| 0 | `HERO: ATARI` |
| 1 | `HP: 20/20`; fallen: `DEAD: 3` (ticks until the respawn) |
| 2 | `RUNE: HASTE 12` (ticks left) or `RUNE: -` |
| 3 | `CORE: NE (14)`, `CORE: YOU!` or `CORE: HERE` |
| 4 | `MOONS: FULL/NEW` (Solis/Lunaris) or `MOONS: ECLIPSE` |
| 5 | `SIGILS: O S -` while the core is sealed, else `SEAL: OPEN` |
| 6 | `WINS: 3` (wins of your own house) |
| 7 | the most important of: `ROUND ENDS`, `HOLD: ATARI 12` (a siege, for everybody), `BOUNTY ON YOU! 25`, `ALLY: SW (12)`, `PHANTOMS!`, else your position `X 32 Y 17` |
