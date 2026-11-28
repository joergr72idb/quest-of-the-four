# Regeln v1

Stand: 2026-11-28. Quelle ist das [Konzeptpapier, Fassung 4](konzept-fassung-4-2026-11-26.pdf), Abschnitt 3 („Kampf, Respawn & Wächter“ und „Spezial- & Comeback-Mechaniken“). Die Regeln entscheidet allein der Server ([`server/game.py`](../server/game.py)); die Clients zeigen nur an, was er schickt. Alle Zahlen stehen dort in `RULES` und `GUARDIANS` und sind **vorläufig**: Sie werden beim Spielen mit echten Leuten justiert.

Alle Dauern sind in **Ticks** angegeben (1 Tick = 250 ms, siehe Entscheidung 5 in [`protocol.md`](protocol.md)). Wird der Tick länger, dauert alles entsprechend länger. Das ist gewollt, weil dann alle Abläufe im Verhältnis gleich bleiben.

## Ziel

Jedes Haus hat eine Zitadelle: Haus 1 (Atari) im Norden, 2 (Commodore) im Süden, 3 (Apple) im Westen, 4 (Amstrad) im Osten. Der Äther-Kern liegt zu Beginn im Sumpf in der Mitte. **Wer den Kern auf den Heimatboden seiner eigenen Zitadelle trägt, gewinnt die Runde.** Danach ruht das Spiel 40 Ticks (10 s), dann beginnt die nächste Runde: alle zurück in ihre Zitadellen, der Kern zurück in die Mitte. Die Siege pro Haus zählt das Kriegs-Barometer über alle Runden und Neustarts hinweg.

## Bewegung

| Regel | Wert |
|---|---|
| Ein Schritt pro Tick in die gewählte Richtung | |
| Gras, Wald, Mondtor, Schrein, Heimatboden | 1 Tick pro Feld |
| Sumpf | 2 Ticks pro Feld |
| Zitadellenmauer, Gebirge | nicht begehbar |
| Wer den Kern trägt (Äther-Last) | setzt jeden **4.** Tick aus |
| Rune EILE | 2 Schritte pro Tick |

Wer nicht drückt, setzt aus. Niemand wartet auf langsame Spieler. Pro Tick zieht ein anderer Spieler zuerst.

## Kampf

| Regel | Wert |
|---|---|
| Wer in ein besetztes Feld laufen will, greift an | |
| Lebenspunkte eines Helden | **20** |
| Schlag eines Helden | **3** |
| Rune SCHILD | halbiert den Schaden (mindestens 1) |
| Bei 0 HP | Der Held fällt. Trägt er den Kern, bleibt der Kern dort liegen |
| Respawn | nach **5** Ticks in der eigenen Zitadelle, mit vollen HP, ohne Rune |
| Wer weg ist (Verbindung verloren, Entscheidung 15) | kann nicht angegriffen werden |

Noch gibt es keine Bündnisse: jeder Held ist jedermanns Gegner.

## Wächter

| Wächter | Zeichen | Anzahl (64×64) | HP | Schlag | Beute |
|---|---|---|---|---|---|
| Ork | `o` | 5 | 6 | 2 | Rune EILE |
| Skelett | `s` | 3 | 8 | 3 | Rune SCHILD |
| Drache | `D` | 1 | 16 | 5 | EILE + SCHILD |

- Wächter ziehen jeden 2. Tick. Ein Held, der höchstens **5** Felder entfernt ist, wird verfolgt; steht er direkt daneben, schlägt der Wächter zu. Sonst wandern sie.
- Wächter betreten keine Zitadelle: der Heimatboden ist sicher.
- Der Drache bleibt höchstens **8** Felder von der Mitte entfernt. Er bewacht den Sumpf.
- Eine Rune hält **20** Ticks. Hat der Held schon die andere Rune, bekommt er beide.
- Ein besiegter Wächter kommt nach **60** Ticks an anderer Stelle zurück.
- Auf kleineren Karten gibt es entsprechend weniger Wächter, aber von jeder Art mindestens einen.

## Schrein (`+`)

Betritt ein Held mit höchstens **7** HP (ein Drittel) einen Schrein, bekommt er volle HP und **10** Ticks lang SCHILD („Segen des Architekten“).

## Die Monde Solis und Lunaris

Alle **25** Ticks wechseln die Monde ihre Phase. Solis läuft NEU, HALB, VOLL, HALB; Lunaris NEU, HALB, VOLL. Nach 12 Wechseln (300 Ticks, 75 s) wiederholt sich alles.

| Bei jedem Wechsel | Die zwei Mondtore wandern an neue Orte. |
|---|---|
| **Doppel-Vollmond** (beide VOLL) | Ein drittes Mondtor öffnet sich direkt neben dem Kern, für **15** Ticks. |
| **Doppel-Neumond** (beide NEU) | Finsternis: Bis zum nächsten Wechsel sieht jeder Held andere Figuren nur noch bis **6** Felder seitlich und **5** Felder nach oben und unten. Der Kompass funktioniert weiter. |

Wer ein Mondtor betritt, kommt neben dem nächsten Tor wieder heraus (bei drei Toren reihum).

## Sicht

- Jeder sieht seinen Ausschnitt (20×17, Entscheidung 10). Der Server schickt nur die Figuren darin (Entscheidung 13).
- **Wald verbirgt Helden**: Ein Held im Wald ist nur aus einem Feld Entfernung zu sehen.
- Den Kern zeigt der **Kompass** in der Statusleiste immer an, auch außerhalb des Ausschnitts: Richtung und Entfernung in Feldern (`KERN: NO (14)`), `KERN: DU!` für den Träger.

## Statusleiste

Der Server schickt die Statusleiste als Text (Frame `STATUS`, acht Felder à höchstens 18 Zeichen). So kommen alle Texte aus dem Theme-Pack, und kein Client muss für ein neues Theme geändert werden.

| Feld | Inhalt (Aetheria) |
|---|---|
| 0 | `HELD: ATARI` |
| 1 | `HP: 20/20`, gefallen: `TOT: 3` (Ticks bis zum Respawn) |
| 2 | `RUNE: EILE 12` (Ticks übrig) oder `RUNE: -` |
| 3 | `KERN: NO (14)` oder `KERN: DU!` |
| 4 | `SOLIS: VOLL` |
| 5 | `LUNARIS: NEU` |
| 6 | `SIEGE: 3` (Siege des eigenen Hauses) |
| 7 | `X 32 Y 17`, `FINSTERNIS` oder `RUNDE ENDET` |

## Noch nicht drin

Aus dem Konzeptpapier fehlen noch: Bündnisse (`P` + 1–4, `Y`/`N`, Bruch mit `X`), die vier Funksprüche, das Kopfgeld auf Verräter, die Äther-Phantome (Sudden Death nach 4 Minuten). Dafür muss zuerst die Eingabe festgelegt werden (Tasten und Joystick je Plattform).
