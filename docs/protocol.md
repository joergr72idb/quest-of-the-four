# Quest Protocol 1

Status: **Entwurf**. Die Grundsatzentscheidungen, Tick-Länge, Ports, der Aufbau der Binär-Frames, das Kartenformat, der sichtbare Ausschnitt, die Zellbreite, die Position des Spielers, welche Figuren der Server schickt und der Umgang mit Verbindungsabbrüchen und die Tile-Liste stehen (2026-11-28). Offen sind noch die einzelnen Spiel-Frames, weil sie von den Regeln abhängen. Diese Datei ist die Quelle der Wahrheit für das Protokoll, nicht der Code einzelner Clients.

Wer einen Client schreiben will: [`client-guide.md`](client-guide.md) erklärt das Protokoll Schritt für Schritt, mit einem echten Mitschnitt.

Der Name ist absichtlich nicht „Protocol 2“. In `retro-game-battle` ist „Protocol 2“ schon das HTTP-Polling auf Port 8080.

## Entscheidungen (2026-11-28)

| # | Frage | Entscheidung | Grund |
|---|---|---|---|
| 1 | Eigenes Protokoll oder Protocol 1 von `retro-game-battle` erweitern? | **Eigenes Protokoll** mit eigener Spezifikation in diesem Repo | Bei `retro-game-battle` steuern die Clients nur, der Server zeichnet. Bei Quest zeichnet jeder Client seinen 40×24-Schirm selbst. Dazu kommen 4 statt 2 Spieler und Tastatur-Befehle. |
| 2 | Framing | **Text-Handshake, danach binär** | Handshake, Lobby und Spielende als Textzeilen wie in Protocol 1, mit telnet testbar. Spielzustand als Binär-Frames, weil bei 9600 Baud jedes Byte zählt. |
| 3 | Was schickt der Server pro Tick? | **Karte einmal, danach nur Figuren** | Der Client bekommt die Karte einmal pro Match und scrollt selbst. Pro Tick kommen nur bewegte Figuren, Statusleiste und Meldungen. |
| 4 | Anti-Bot im Protokoll | **In v1 nur `HELLO`**, Schutz auf dem Server | Rate-Limits, IP-Sperren und Plausibilitätsprüfung auf dem Server. `CHALLENGE`/`AUTH` mit CRC16 wäre im offenen Quellcode nur eine Hürde für Anfänger. Ein Handshake kann später als eigene Protokollversion dazukommen. |
| 5 | Tick-Länge | **250 ms als Vorgabe, der Server nennt sie in `START`** | In `retro-game-battle` gemessen: alle vier TCP-Clients halten 250 ms. Bei 9600 Baud bleiben etwa 240 Byte pro Tick, gebraucht werden etwa 110. Weil die Clients den Wert aus `START` lesen und nicht fest einbauen, lässt er sich später erhöhen, falls QL, PDP-11 oder CP/M nicht mithalten. |
| 6 | Ports | **TCP 6540** für die Retro-Clients, **8540** für WebSocket. Beide auf dem Server einstellbar; die Clients haben 6540 als Vorgabe, die sich ändern lässt | 6502 ist schon dreifach belegt (`retro-game-battle`, Retro Tron Battle, Blues BBS), 6503–6520, 6602, 8000/8001, 8080, 8765 und 9997/9998 von Tests und Emulatoren. 6540/8540 ist in keinem unserer Projekte belegt, damit kann Quest auf demselben Rechner laufen wie die anderen, etwa auf der Messe. |
| 7 | Binär-Frames | **Kopf `[typ][länge]`, Little-Endian, keine Prüfsumme, `TICK`-Frame am Ende jedes Ticks** | Siehe [Aufbau der Binär-Frames](#aufbau-der-binär-frames). |
| 8 | Kartengröße | **Höchstens 64×64, Breite und Höhe stehen in der `MAP`-Zeile** | 4 KB passen in jedem Client neben fujinet-lib bzw. die M4-Lib und sind bei 9600 Baud in etwa 4 s übertragen. Kleinere Karten gehen ohne Änderung an den Clients. |
| 9 | Inhalt einer Kartenzelle | **Tile-ID, jeder Client wählt Zeichen und Farbe selbst** | Gemeinsam ist allen sieben Plattformen nur druckbares ASCII. Mit Tile-IDs nutzen C64, Atari und CPC eigene Zeichensätze, der Apple IIe MouseText und die Terminals ein ASCII-Ersatzzeichen aus dieser Spezifikation. |
| 10 | Sichtbarer Ausschnitt | **20×17 Zellen** (geändert 2026-11-28, vorher 20×11). Auf 40×24-Schirmen: Karte in Zeilen 0–16, Statusleiste in Zeilen 17–20 (je Zeile zwei Felder à höchstens 18 Zeichen), Trennlinie in Zeile 21, Meldungen in Zeilen 22–23 | Das Konzeptpapier (Fassung 4) zeichnet 22×22 mit einem Zeichen pro Zelle und der Statusleiste rechts. Mit 20×11 sah ein Spieler nur 5 Zeilen nach oben und unten, und im Prototyp blieben die Zeilen unter dem Ausschnitt fast leer. 20×17 behält das Aussehen von Entscheidung 11 und zeigt 340 Zellen (22×22: 484, 20×11: 220). Weil die Karte einmal kommt, scrollt jeder Client seinen Ausschnitt selbst; das Protokoll überträgt keinen Ausschnitt. Die Bedingung im Konzept `x < 22 && y < 22` wird zu `x < 20 && y < 17`. Der Finsternis-Radius (Konzept: 14×14) wird mit den Regeln neu festgelegt. |
| 11 | Zeichen pro Zelle | **2 Zeichen breit**, der Ausschnitt füllt die 40 Spalten | Im Prototyp auf dem Atari verglichen ([1 Zeichen](screenshots/atari-layout1.png), [2 Zeichen](screenshots/atari-layout2.png)): Mit 2 Zeichen sind die Zellen ungefähr quadratisch, Wächter bekommen eine zweiteilige Form und Spieler Figur plus Nummer. Unter dem Ausschnitt bleiben 7 Zeilen für Statusleiste und Meldungen (Entscheidung 10). Betrifft nur die Clients mit 40 Spalten; das Protokoll ändert sich nicht. |
| 12 | Position des Spielers im Ausschnitt | **Zelle 10 von 0–19, Zeile 8 von 0–16**; am Kartenrand bleibt der Ausschnitt stehen | Bei 20 Zellen gibt es keine Mitte: Zelle 10 liegt eine halbe Zelle rechts davon (Bildschirmspalten 20–21), links sind 10 Zellen zu sehen, rechts 9. Zeile 8 ist die echte Mitte (8 Zeilen darüber, 8 darunter). Ein 19 Zellen breiter Ausschnitt hätte eine echte Mitte, würde aber Entscheidung 10 ändern. Am Rand stehen bleiben heißt: Der Bildschirm ist immer voll Karte, der Spieler wandert dort aus der Mitte. Betrifft nur die Clients; das Protokoll ändert sich nicht. |
| 13 | Welche Figuren der Server schickt | **Nur die im Ausschnitt des Spielers** | Der Server kennt Karte und Positionen und rechnet den Ausschnitt jedes Spielers nach denselben Regeln wie der Client (Entscheidungen 10 und 12). Die Clients sind Open Source; schickte der Server alle Figuren, könnte ein umgebauter Client alle Spieler und Wächter auf der Karte zeigen, ein Vorteil beim Kopfgeld und in der Diplomatie. Spart außerdem Bytes. Die Clients ändern sich nicht: `FIGURES` ist ohnehin jeden Tick die vollständige Liste, eine fehlende Figur ist einfach nicht sichtbar. Ob Verbündete einander sehen, kommt mit den Regeln, als eigener Frame. |
| 14 | Wie der Server einen Abbruch merkt | **`PING` nach 5 s ohne eigene Zeile, nach 15 s Stille gilt der Client als weg** | Clients senden `MOVE` nur bei Änderungen, ein stehender Spieler schweigt. Ein stiller WLAN-Ausfall fällt TCP oft erst nach Minuten auf, und bei QL, PDP-11 und CP/M hält die Brücke die Verbindung, auch wenn der Rechner aus ist. Umgekehrt gilt für den Client: 10 s ohne ein Byte vom Server (der jeden Tick sendet) heißt Verbindung weg. |
| 15 | Was mit der Figur passiert | **60 s halten, dann entfernen**; `BYE` entfernt sofort | Die Figur bleibt stehen und ist als abwesend markiert; kommt der Spieler rechtzeitig zurück, spielt er weiter. Wie „geschützt“ im Spiel aussieht, kommt mit den Regeln. Wer mit `BYE` geht, will gehen: kein Halten. |
| 16 | Wie ein zurückkehrender Spieler erkannt wird | **Token aus `START`**, beim Wiederverbinden in `HELLO` zurückgeschickt | Name und Plattform sind nicht eindeutig (zwei `ATARIXL`). Der Client hält den Token im RAM; er geht nur verloren, wenn das Programm neu startet. Ein abgelaufener oder unbekannter Token heißt: neuer Spieler. |
| 17 | Kacheln (Tile-Liste) | **0x00 Gras, 0x01 Zitadellenmauer, 0x02 Sumpf, 0x03 Wald, 0x04 Gebirge, 0x05 Mondtor, 0x06 Schrein, 0x08–0x0B Heimatboden der Häuser 1–4** (siehe [Tiles](#tiles)) | Die Gelände-Liste aus dem Konzeptpapier (Fassung 4, Abschnitt 3), ohne den Äther-Kern (Entscheidung 18) und um den Heimatboden ergänzt (Entscheidung 19). Tiefes Wasser aus dem Prototyp entfällt: das Gebirge sperrt schon, und jede Kachel kostet auf jeder Plattform ein eigenes Zeichen. 0x07 bleibt frei. |
| 18 | Äther-Kern: Kachel oder Figur? | **Figur**, `FIGURES` Art 4 | Der Kern wird getragen und fällt bei 0 HP zu Boden. Als Figur wandert er mit seinem Träger, ohne dass sich Kartenzellen ändern. Sichtbar ist er wie jede Figur nur im eigenen Ausschnitt (Entscheidung 13); die Richtung zeigt der Kompass in der Statusleiste. Wird er getragen, hat er dieselbe Position wie der Träger. |
| 19 | Woran erkennt man die eigene Zitadelle? | **Eigene Kachel „Heimatboden“ pro Haus** (0x08 + Haus − 1) | Die Clients zeichnen den Boden in der Hausfarbe (Atari rot, C64 blau, Apple grün, CPC/QL gelb), Terminals mit `:`. Abgeliefert ist der Kern, sobald sein Träger auf dem Heimatboden seines Hauses steht. Das Tor ist eine Lücke in der Mauer, keine eigene Kachel. |

## Karte

```
MAP <w> <h> <bytes>
```

- `w` und `h` sind 1 bis 64. `bytes` ist immer `w × h`; stimmt das nicht, bricht der Client ab.
- Direkt nach dem Zeilenende folgen `bytes` Byte Kartendaten, zeilenweise von links oben: Byte `y × w + x` ist die Zelle (x, y), x und y zählen ab 0.
- Jedes Byte ist eine **Tile-ID**, kein Zeichen. Wie ein Tile aussieht, entscheidet der Client.
- Bit 7 ist reserviert und in v1 immer 0. Damit bleiben 128 Tile-IDs.
- Kennt ein Client eine Tile-ID nicht, zeigt er `?`.
- Ändert sich im Spiel eine Zelle, kommt dieselbe Tile-ID in einem Spiel-Frame.

### Tiles

Festgelegt in Entscheidung 17. Für jedes Tile legt die Spezifikation ein ASCII-Ersatzzeichen fest. Das benutzen die Terminals (PDP-11, CP/M), und jeder andere Client kann damit anfangen, bevor er eigene Grafik hat. Was ein Tile im Spiel bewirkt, entscheidet allein der Server; die Spalte „Wirkung“ ist hier nur zur Orientierung, die Regeln stehen im Konzeptpapier.

| ID | Tile | ASCII-Ersatz | Begehbar | Wirkung (Konzept, Abschnitt 3) |
|---|---|---|---|---|
| 0x00 | Gras / Ebene | `.` | ja | 1 Tick pro Feld |
| 0x01 | Zitadellenmauer | `#` | nein | umgibt die 4 Heimatburgen, je ein Tor (Lücke) |
| 0x02 | Sumpf | `~` | ja | 2 Ticks pro Feld |
| 0x03 | Wald | `T` | ja | verbirgt Spieler (Fog-of-War) |
| 0x04 | Gebirge | `^` | nein | formt Pässe und Engstellen |
| 0x05 | Mondtor | `O` | ja | teleportiert zum aktiven Partner-Portal |
| 0x06 | Schrein | `+` | ja | Segen des Architekten |
| 0x07 | frei | | | |
| 0x08–0x0B | Heimatboden Haus 1–4 | `:` | ja | Abgabeort für den Kern; Farbe des Hauses |
| 0x0C–0x7F | frei | | | |

Mondtore wechseln im Spiel ihre Position, und bei Doppel-Vollmond öffnet sich ein drittes Tor. Das sind Änderungen einzelner Kartenzellen (Spiel-Frame, noch festzulegen).

Figuren (Spieler, Wächter, der Äther-Kern) sind keine Tiles. Sie kommen in eigenen Spiel-Frames und werden über die Karte gezeichnet.

## Verbindungsabbruch

```
Client -> Server:
    HELLO <PLATFORM> <NAME> <VARIANT> [<PIN>|- [<TOKEN>]]   beim Wiederverbinden mit Token; ohne PIN steht dort -
    PING                                                    nach 5 s ohne eigene Zeile

Server -> Client:
    START <tick-ms> <spieler> <token>                       Token: 8 Zeichen 0-9/A-F
```

| Was passiert | Server | Andere Spieler sehen |
|---|---|---|
| 15 s keine Zeile vom Client, oder TCP geschlossen | Figur wird gehalten, Verbindung geschlossen | eine Meldung (Text aus dem Theme, Aetheria: `SPIELER n (NAME) IST WEG`), die Figur als abwesend (`FIGURES` Art 3) |
| Client kommt innerhalb von 60 s mit seinem Token wieder | bekommt dieselbe Figur und denselben Token, `MAP` und `START` werden neu geschickt | `SPIELER n (NAME) IST ZURUECK` |
| Client meldet sich mit dem Token, während die alte Verbindung noch offen ist (er hat den Abbruch zuerst gemerkt) | die neue Verbindung übernimmt, die alte wird geschlossen | nichts |
| 60 s ohne Rückkehr | Figur entfernt, Platz frei | `SPIELER n (NAME) IST GEGANGEN` |
| Client sendet `BYE` | Figur sofort entfernt, kein Halten | `SPIELER n (NAME) IST GEGANGEN` |
| Token unbekannt oder abgelaufen | wie ein neuer Spieler | `NAME IST SPIELER n (HAUS ...)` |

Der Client verbindet sich nach einem Abbruch selbst neu (der Atari-Client: alle 2 s, bis zu 30-mal, also etwa so lange, wie der Server hält). Die Zeiten sind auf dem Server einstellbar (`--silence`, `--hold`); die Werte hier sind die Vorgaben.

## Aufbau der Binär-Frames

Jeder Frame hat einen Kopf aus zwei Byte, danach folgen die Nutzdaten:

```
+-------+---------+----------------------+
| typ   | länge   | nutzdaten            |
| 1 Byte| 1 Byte  | 0..255 Byte          |
+-------+---------+----------------------+
```

- **`länge`** zählt nur die Nutzdaten, nicht den Kopf. Ein Frame ist also höchstens 257 Byte lang. Pro Tick werden etwa 110 Byte gebraucht.
- **Unbekannte Typen** überspringt der Client anhand von `länge`. Neue Frame-Typen machen alte Clients deshalb nicht kaputt.
- **Byte-Reihenfolge:** Werte mit mehr als einem Byte (z. B. HP, Punkte) sind Little-Endian, so wie 6502, Z80 und PDP-11 sie ablegen. Nur der QL-Client (68008) dreht die Bytes um.
- **Keine Prüfsumme.** Bei TCP sichert TCP selbst. Bei QL, PDP-11 und CP/M muss die serielle Strecke zur Brücke 8-Bit-sauber sein und RTS/CTS benutzen. XON/XOFF ist verboten, weil sonst die Bytes 0x11 und 0x13 aus den Daten verschwinden.
- **Aus dem Tritt:** Ohne Sync-Byte findet ein Client nach einem Lesefehler nicht wieder in den Strom. Merkt er das (unbekannter Zähler im `TICK`, Typ 0x00), trennt er die Verbindung und verbindet sich neu.

### Typen

| Typ | Name | Länge | Inhalt |
|---|---|---|---|
| 0x00 | ungültig | – | wird nie gesendet; ein Client, der 0x00 als Typ liest, ist aus dem Tritt |
| 0x01 | `TICK` | 1 | Tick-Zähler 0–255 (läuft über). Kommt nach allen Frames eines Ticks; erst dann zeichnet der Client neu. Springt der Zähler um mehr als 1, ist der Client zurückgefallen |
| 0x02–0x0F | reserviert | | für weitere Steuer-Frames |
| 0x10 | `FIGURES` | 4·n | Die Figuren im Ausschnitt des Spielers (Entscheidung 13), je `[id][art][x][y]`. Jeden Tick die vollständige Liste; eine fehlende Figur ist nicht sichtbar |
| 0x11 | `STATUS` | 1–19 | `[feld 0–7][text]`: ein Feld der Statusleiste, ASCII, höchstens 18 Zeichen. Nur bei Änderung. Feld n steht auf 40×24-Schirmen in Zeile 17 + n/2, Spalte 0 oder 20 ([Regeln](rules.md#statusleiste)) |
| 0x12 | `MSG` | 1–40 | Eine Meldung, ASCII, höchstens 40 Zeichen, für die Meldungszeilen |
| 0x13 | `TILES` | 3·n | Geänderte Kartenzellen, je `[x][y][tile]` (wandernde Mondtore). An alle Spieler, unabhängig vom Ausschnitt, damit jeder Client eine aktuelle Karte hat |
| 0x14–0x7F | Spiel-Frames | | Pakt-Anfrage, Funkspruch, ... Kommen mit den nächsten Regeln |
| 0x80–0xFE | reserviert | | für spätere Protokollversionen |
| 0xFF | `TEXT` | 0 | Ab dem nächsten Byte kommen wieder Textzeilen (z. B. `END`) |

### Beispiel eines Ticks

```
.. Spiel-Frames dieses Ticks ..
01 01 2A        TICK, Länge 1, Zähler 42 -> jetzt neu zeichnen
```

## Im Prototyp (vorläufig)

Der Prototyp (`server/quest_server.py`, `clients/atari/`, `tools/quest_bot.py`) braucht schon ein paar Nachrichten, die noch nicht entschieden sind. Sie gelten nur, bis die Regeln feststehen:

| Nachricht | Richtung | Inhalt |
|---|---|---|
| `START <tick-ms> <spieler> <token>` | Server → Client | Tick-Länge, die eigene Spielernummer 1–4 und der Token (Entscheidung 16) |
| `MOVE <U\|D\|L\|R\|N>` | Client → Server | für den Joystick, nur bei Änderung; der Server bewegt die Figur einen Schritt pro Tick, solange nicht `N` |
| `STEP <U\|D\|L\|R>` | Client → Server | für Tasten: genau ein Schritt beim nächsten Tick (seit 2026-11-28). `MOVE D` und gleich danach `MOVE N` kämen meist im selben Tick an und bewegten nichts. Kommt `STEP`, gilt es in diesem Tick vor `MOVE` |
| `PING` | Client → Server | nach 5 s ohne eigene Zeile (Entscheidung 14) |
| `BYE` | Client → Server | Verbindung beenden |
| `ERR FULL`, `ERR EXPECTED HELLO` | Server → Client | danach schließt der Server die Verbindung |
| Figuren-IDs | | 1–4 = Spieler, ab 5 die Wächter, danach der Kern |

Figuren-Arten in `FIGURES`: 1 = Spieler, 2 = Ork, 3 = Spieler abwesend, 4 = Äther-Kern (Entscheidung 18), 5 = Skelett, 6 = Drache. Trägt ein Spieler den Kern, hat der Kern dieselbe Position wie er.

Außerdem im Prototyp: keine Lobby (wer kommt, spielt sofort mit, bis 4 Spieler), Spieler n gehört zu Haus n und startet in dessen Zitadelle (Haus 1 Norden, 2 Süden, 3 Westen, 4 Osten), die Regeln v1 aus [`rules.md`](rules.md).

## Byte-Budget bei 9600 Baud

9600 Baud sind etwa 960 Byte/s. Beim Tick von 250 ms bleiben etwa 240 Byte pro Tick.

| Übertragung | Größe (Annahme) | Dauer bei 9600 Baud |
|---|---|---|
| Karte einmal pro Match, höchstens 64×64 Zellen à 1 Byte | höchstens 4096 Byte | höchstens etwa 4,3 s, einmalig vor `START` |
| Figuren pro Tick: höchstens 4 Spieler + 8 Wächter à 4 Byte, nur die im Ausschnitt | höchstens 48 Byte | höchstens etwa 50 ms |
| Statusleiste und Meldungen, nur bei Änderung | unter 60 Byte | etwa 60 ms |
| Frame-Köpfe (2 Byte pro Frame) und `TICK` (3 Byte) | etwa 10 Byte | etwa 10 ms |

Zum Vergleich hätten die Varianten aus dem Konzept etwa 2 s (Full-Frame) bzw. 1 s (Scroll-Delta) pro Schritt gekostet.

Was das kostet: Der Client braucht RAM für die Karte (4 KB bei 64×64) und eigene Scroll- und Zeichenroutinen.

## Ablauf (Skizze)

```
Client -> Server, TCP 6540 (Textzeilen, mit CR oder LF abgeschlossen):
    HELLO <PLATFORM> <NAME> <VARIANT> [PIN [TOKEN]]   wie in Protocol 1 von retro-game-battle, Token siehe Verbindungsabbruch

Server -> Client (Textzeilen):
    WAIT ...                                    Lobby, bis 4 Plätze besetzt sind (noch nicht im Prototyp)
    MAP <w> <h> <bytes>                         danach folgen <bytes> Byte Tile-IDs, siehe Karte
    START <tick-ms> ...                         Tick-Länge in ms (Vorgabe 250); ab hier Binär-Frames

Server -> Client (binär, nach START):
    <typ> <länge> <nutzdaten>                   Spiel-Frames eines Ticks
    01 01 <zähler>                              TICK: Ende des Ticks, jetzt zeichnen
    ...
    FF 00                                       TEXT: ab hier wieder Textzeilen

Server -> Client (Textzeilen):
    END ...                                     (noch nicht im Prototyp)
```

Die Eingaben des Clients (Bewegung, Pakt, Funksprüche) bleiben voraussichtlich Textzeilen. Sie sind kurz und kommen selten.

## Noch offen

- Spiel-Frames für Bündnisse und Funksprüche
- Eingabe-Befehle: Bewegung, Pakt `P`/`Y`/`N`, `X`, Funksprüche `1`–`4`, auf dem Joystick abgebildet
- Brücke Seriell zu TCP für QL, PDP-11 und CP/M (läuft das in voller Länge über 9600 Baud?)
- Ob die WebSocket-Anbindung (Port 8540) dieselben Frames transportiert
