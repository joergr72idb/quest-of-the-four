# Einen eigenen Client schreiben

Stand: 2026-11-28, Quest Protocol 1 (Entwurf). Diese Anleitung erklärt Schritt für Schritt, was ein Client tun muss, mit einem echten Mitschnitt einer Sitzung. Verbindlich ist [`protocol.md`](protocol.md); wo diese Anleitung etwas anderes sagt, gilt das Protokoll. Die Regeln des Spiels muss ein Client **nicht** kennen: Der Server entscheidet alles und schickt fertige Texte.

Zwei Clients zum Nachlesen, beide mit denselben Namen und in derselben Reihenfolge aufgebaut:

| Datei | Was | Zum Nachlesen für |
|---|---|---|
| [`clients/atari/quest.c`](../clients/atari/quest.c) | Atari XL/XE mit FujiNet, C (cc65 + fujinet-lib), etwa 700 Zeilen mit Kommentaren | einen Client in C auf einem 8-Bit-Rechner. Jeder Teil ist mit `[PROTOCOL]` (überall gleich, übernehmen) oder `[ATARI]` (ersetzen) markiert |
| [`tools/mini_client.py`](../tools/mini_client.py) | Terminal-Client in Python, etwa 350 Zeilen, nur Standardbibliothek | das Protokoll ohne Hardware-Details, und zum Ausprobieren |

## Was ein Client braucht

- Eine **TCP-Verbindung**: FujiNet (Atari, C64, Apple II), M4 (CPC) oder eine Brücke Seriell zu TCP (QL, PDP-11, CP/M).
- Etwa **4,5 KB RAM** für den Spielzustand: die Karte (höchstens 64×64 = 4096 Byte), 256 Byte für einen Frame, ein paar Byte für Figuren und Token.
- Einen Textschirm mit **40×24** Zeichen (andere Größen gehen, dann ändert sich nur die Aufteilung).
- Eine Uhr mit etwa 1/50 s Auflösung für `PING` und die Erkennung von Abbrüchen.

### Netzwerk-Code: auf vier Plattformen derselbe

`quest.c` benutzt nur sechs Netzwerk-Funktionen: `network_init`, `network_open`, `network_status`, `network_read_nb`, `network_write`, `network_close`. Es gibt sie mit denselben Namen und Parametern

- auf Atari, C64 und Apple II in fujinet-lib (in den Devkits, siehe [README](../README.md#toolchains-für-die-clients)),
- auf dem CPC mit M4 in [`lib/fujinet-network-cpc/`](../lib/fujinet-network-cpc/include/fujinet-network.h).

Die Teile „receiving“ und „the match“ von `quest.c` lassen sich deshalb fast unverändert übernehmen. Neu zu schreiben sind Bildschirm, Zeichensatz, Joystick und Tastatur.

## Der Ablauf in sieben Schritten

```
 1  TCP-Verbindung zu <server>:6540
 2  senden:     HELLO <PLATTFORM> <NAME> <VARIANTE>\r\n
 3  empfangen:  MAP <w> <h> <bytes>\r\n   danach <bytes> Byte Karte
 4  empfangen:  START <tick-ms> <spieler> <token>\r\n
 5  ab hier binär: Frames [typ][länge][nutzdaten] lesen, bei TICK neu zeichnen
 6  dazwischen senden: MOVE / STEP bei Eingabe, PING nach 5 s Ruhe
 7  bei Abbruch: neu verbinden, im HELLO den Token mitschicken
```

## Ein echter Mitschnitt

So sieht eine Sitzung aus, mitgeschnitten am 2026-11-28 gegen den Server-Prototyp mit einer 20×20-Karte (`--size 20`). Der Client hat sich als `HELLO PYTHON DEMO TEST` gemeldet.

```
Server -> Client, Text:
4D 41 50 20 32 30 20 32 30 20 34 30 30 0D 0A      "MAP 20 20 400" CR LF
04 04 04 04 04 04 04 04 04 04 04 04 04 04 04 ...   400 Byte Karte: erste Zeile = 20x Gebirge (0x04)
53 54 41 52 54 20 32 35 30 20 31 20 43 43 ...      "START 250 1 CCC318CC" CR LF
                                                   Tick 250 ms, wir sind Spieler 1, Token CCC318CC
Server -> Client, ab hier binär:
10 14  08 04 0A 0A  01 01 0A 05  05 02 0E 0E  06 05 07 02  07 06 09 08
       FIGURES, 20 Byte = 5 Figuren [id][art][x][y]:
       id 8 Kern (4) bei (10,10)   id 1 Spieler (1) bei (10,5) = wir
       id 5 Ork (2) bei (14,14)    id 6 Skelett (5) bei (7,2)   id 7 Drache (6) bei (9,8)
11 0C  00 48 45 4C 44 3A 20 41 54 41 52 49     STATUS Feld 0: "HELD: ATARI"
11 0A  01 48 50 3A 20 32 30 2F 32 30           STATUS Feld 1: "HP: 20/20"
11 08  02 52 55 4E 45 3A 20 2D                 STATUS Feld 2: "RUNE: -"
11 0C  03 4B 45 52 4E 3A 20 53 20 28 35 29     STATUS Feld 3: "KERN: S (5)"
   ... Felder 4-7 ...
12 1F  44 45 4D 4F 20 49 53 54 20 ...          MSG: "DEMO IST SPIELER 1 (HAUS ATARI)"
01 01  04                                      TICK 4: jetzt zeichnen
10 14  ...                                     FIGURES des nächsten Ticks
01 01  05                                      TICK 5
                                               (der Client sendet "MOVE D" CR LF)
10 14  08 04 0A 0A  01 01 0A 06  ...           wir stehen jetzt bei (10,6)
11 0C  03 4B 45 52 4E 3A 20 53 20 28 34 29     STATUS Feld 3: "KERN: S (4)", nur was sich ändert
11 09  07 58 20 31 30 20 59 20 36              STATUS Feld 7: "X 10 Y 6"
01 01  08                                      TICK 8
```

Selbst ansehen kann man das mit `nc` (oder `telnet`), solange der Server läuft:

```sh
printf 'HELLO TEST ICH TEST\r\n' | timeout 2 nc 127.0.0.1 6540 | xxd | head -40
```

## Schritt 1–4: der Handshake

Bis `START` ist alles Text, Zeilen enden mit CR LF. Ein Client sollte LF als Zeilenende nehmen und CR wegwerfen, dann geht beides.

**`HELLO <PLATTFORM> <NAME> <VARIANTE> [<PIN>|- [<TOKEN>]]`**

| Feld | Beispiel | Bedeutung |
|---|---|---|
| PLATTFORM | `ATARI`, `C64`, `CPC`, `APPLE2` | wofür der Client gebaut ist (erscheint im Log und bei den anderen) |
| NAME | `ATARIXL` | Spielername, ein Wort, Großbuchstaben |
| VARIANTE | `ATARI` | frei, z. B. die Hardware-Variante |
| PIN | `-` | in v1 unbenutzt; steht ein Token dahinter, muss hier `-` stehen |
| TOKEN | `CCC318CC` | nur beim Wiederverbinden: der Token aus dem letzten `START` |

**Mögliche Antworten:**

| Zeile | Was tun |
|---|---|
| `MAP <w> <h> <bytes>` | `w` und `h` sind 1–64, `bytes` = `w × h`, sonst abbrechen. Direkt nach dem LF kommen genau `bytes` Byte Karte. Byte `y × w + x` ist die Zelle (x, y). Die Karte ganz im RAM halten. |
| `START <tick-ms> <spieler> <token>` | kommt nach der Karte. Spielernummer 1–4 und den Token merken. Ab dem nächsten Byte kommen Frames. `tick-ms` ist nur zur Information: Der Client richtet sich nach den `TICK`-Frames, nicht nach einer eigenen Uhr. |
| `ERR FULL` | vier Spieler sind schon da. Der Server schließt die Verbindung. Nicht von selbst neu versuchen. |
| `ERR EXPECTED HELLO` | die erste Zeile war kein gültiges `HELLO`. |

Die Karte kann je nach Verbindung in vielen kleinen Stücken ankommen; bei 9600 Baud dauern 4 KB etwa 4 s. Eine Fortschrittsanzeige (der Atari zeigt alle 512 Byte einen Punkt) hilft beim Warten.

## Schritt 5: Frames lesen

Nach `START` kommen nur noch Frames:

```
[typ: 1 Byte][länge: 1 Byte][nutzdaten: länge Byte]
```

**Wichtigste Regel: TCP kennt keine Frame-Grenzen.** Ein Lesezugriff kann einen halben Frame liefern, drei Frames oder das Ende des einen und den Anfang des nächsten. Ein Client darf deshalb nie annehmen, dass ein Lesezugriff genau einen Frame enthält. Zwei Wege, die beide funktionieren:

1. **Byte für Byte mit einem Zustandsautomaten** (`quest.c`, Funktion `play()`): spart RAM und kommt ohne Pufferverwaltung aus.

   ```
   zustand 0: typ = byte;   wenn typ == 0x00: aus dem Tritt -> neu verbinden
              zustand = 1
   zustand 1: länge = byte; pos = 0
              zustand = (länge == 0) ? fertig : 2
   zustand 2: nutzdaten[pos++] = byte
              wenn pos == länge: fertig
   fertig:    Frame verarbeiten, zustand = 0
   ```

2. **Puffer sammeln, ganze Frames herausnehmen** (`mini_client.py`, Methode `frames()`): Erst wenn mindestens `2 + länge` Byte im Puffer sind, ist ein Frame da; der Rest bleibt für das nächste Mal liegen.

**Unbekannte Typen** werden einfach anhand ihrer Länge übersprungen. So machen neue Frame-Typen (Bündnisse, Funksprüche, ...) alte Clients nicht kaputt. Das ist Pflicht, nicht Kür.

**Typ 0x00** sendet der Server nie. Liest ein Client 0x00 als Typ, hat er sich verzählt und findet nicht mehr in den Strom zurück (es gibt kein Sync-Byte). Dann: Verbindung trennen und mit dem Token neu verbinden.

### Die Frames im Einzelnen

| Typ | Name | Nutzdaten | Was der Client tut |
|---|---|---|---|
| 0x10 | `FIGURES` | `[id][art][x][y]` × n | Die Figurenliste **ersetzen**, nicht ergänzen. Sie ist jeden Tick vollständig und enthält nur, was im eigenen Ausschnitt sichtbar ist. Was fehlt, ist nicht zu sehen. |
| 0x11 | `STATUS` | `[feld 0–7][text, höchstens 18 Zeichen]` | Den Text an seinen Platz schreiben: Feld n in Zeile 17 + n/2, Spalte 0 (gerade n) oder 20 (ungerade n). Kommt nur bei Änderung, alles andere bleibt stehen. Vorher die 20 Spalten des Felds löschen. |
| 0x12 | `MSG` | Text, höchstens 40 Zeichen | Die Meldungszeilen 22–23 eine Zeile hochschieben, den Text in Zeile 23 schreiben. |
| 0x13 | `TILES` | `[x][y][tile]` × n | Die Zellen in der eigenen Kartenkopie ändern (die Mondtore wandern). Kommt an alle, auch wenn die Zelle nicht im Ausschnitt liegt. |
| 0x01 | `TICK` | `[zähler]` | Ende des Ticks: **jetzt** neu zeichnen. Der Zähler steigt um 1 (nach 255 kommt 0). Springt er weiter, ist der Client zurückgefallen; der Atari zeigt dann `BEHIND n`, weiter geht es trotzdem. |
| 0xFF | `TEXT` | – | Ab jetzt wieder Textzeilen (Spielende). Im Prototyp noch nicht benutzt. |

Texte in `STATUS` und `MSG` sind druckbares ASCII in Großbuchstaben, ohne Umlaute (`ZURUECK`). Der C64 muss sie nach PETSCII bzw. in Bildschirmcodes umsetzen, der Atari in seine internen Codes (`internal()` in `quest.c`).

**Figuren-IDs und -Arten:**

| ID | | Art | |
|---|---|---|---|
| 1–4 | die Spieler; ID = Spielernummer, die eigene Figur ist die mit ID = `spieler` aus `START` | 1 | Spieler |
| ab 5 | Wächter | 2 | Ork |
| die letzte | der Äther-Kern | 3 | Spieler abwesend (Verbindung weg) |
| | | 4 | Äther-Kern |
| | | 5 | Skelett |
| | | 6 | Drache |

Eine unbekannte Art zeichnet der Client mit einem Ersatzzeichen, er bricht nicht ab.

## Zeichnen

Nur bei `TICK` neu zeichnen, nie dazwischen: Erst dann sind Figuren, Status und Kartenänderungen eines Ticks vollständig.

**1. Wo bin ich?** Die eigene Figur in `FIGURES` suchen (ID = eigene Spielernummer). Fehlt sie, ist der Held gefallen und wartet auf den Respawn: Dann die letzte Position behalten.

**2. Ausschnitt berechnen.** Der Ausschnitt ist 20×17 Zellen groß, der Spieler steht in Zelle 10, Zeile 8. Am Kartenrand bleibt der Ausschnitt stehen:

```
ox = px - 10, mindestens 0, höchstens w - 20   (bei w <= 20: ox = 0)
oy = py - 8,  mindestens 0, höchstens h - 17   (bei h <= 17: oy = 0)
```

Diese Rechnung genau so übernehmen: Der Server rechnet denselben Ausschnitt, um zu entscheiden, welche Figuren er schickt. Rechnet ein Client anders, sieht er am Rand Figuren nicht, die eigentlich in seinem Bild sind.

**3. Karte zeichnen.** Jede Zelle ist zwei Zeichen breit, 20 Zellen füllen 40 Spalten. Welche Zeichen ein Tile bekommt, entscheidet der Client (Entscheidung 9). Für den Anfang reichen die ASCII-Ersatzzeichen aus [`protocol.md`](protocol.md#tiles), verdoppelt:

| ID | Tile | ASCII | | ID | Tile | ASCII |
|---|---|---|---|---|---|---|
| 0x00 | Gras | `..` | | 0x05 | Mondtor | `OO` |
| 0x01 | Mauer | `##` | | 0x06 | Schrein | `++` |
| 0x02 | Sumpf | `~~` | | 0x08–0x0B | Heimatboden Haus 1–4 | `::` |
| 0x03 | Wald | `TT` | | sonst | unbekannt | `??` |
| 0x04 | Gebirge | `^^` | | | | |

Den eigenen Heimatboden (0x08 + Spielernummer − 1) hervorheben: in Farbe, oder invers wie auf dem Atari. Dort muss der Kern hin.

**4. Figuren darüber.** Erst den Kern, dann die anderen, damit ein Träger über dem Kern steht (der getragene Kern hat dieselbe Position wie sein Träger). Spieler als Figur + Nummer (`@1`; trägt er den Kern: `*1`), die eigene Figur hervorgehoben, ein abwesender Spieler als Nummer + `z`.

Eigene Grafik: Die Tiles des Themes stehen als lesbare Pixel-Raster in [`themes/aetheria/tiles.txt`](../themes/aetheria/tiles.txt), je 8 Zeilen, `X` = Vordergrund, `o` = zweite Farbe, `.` = Hintergrund, 8 oder 16 Pixel breit. 16 breite Tiles werden zwei Zeichen (links, rechts). [`tools/tiles2atari.py`](../tools/tiles2atari.py) macht daraus den Atari-Zeichensatz; für C64, CPC und Apple II lässt sich das Skript als Vorlage nehmen (das Lesen der Datei übernimmt [`server/tiles.py`](../server/tiles.py)).

## Schritt 6: Eingabe senden

Alles, was der Client sendet, sind kurze Textzeilen mit CR LF:

| Zeile | Wann | Was passiert |
|---|---|---|
| `MOVE <U\|D\|L\|R>` | Joystick wird in eine Richtung gedrückt | Der Held geht jeden Tick einen Schritt in diese Richtung, bis `MOVE N` kommt |
| `MOVE N` | Joystick losgelassen | stehen bleiben |
| `STEP <U\|D\|L\|R>` | eine Taste wurde gedrückt | genau ein Schritt beim nächsten Tick |
| `PING` | 5 s lang nichts gesendet | nichts; zeigt nur, dass der Client noch da ist |
| `BYE` | der Spieler beendet das Spiel | die Figur verschwindet sofort, kein Halten |

Gegen einen Gegner oder Wächter laufen heißt angreifen; dafür gibt es keinen eigenen Befehl.

**`MOVE` nur bei Änderung senden**, nicht in jedem Durchlauf der Hauptschleife. Mehr als 20 Zeilen pro Tick wertet der Server als Flut und trennt die Verbindung.

**Warum `STEP` für Tasten?** Auf den meisten Rechnern gibt es kein verlässliches „Taste losgelassen“. Schickt ein Client bei einem Tastendruck `MOVE D` und gleich danach `MOVE N`, kommen beide fast immer innerhalb desselben Ticks an, und der Held bewegt sich gar nicht (so war es bis 2026-11-28 im Atari-Client). `STEP` merkt sich der Server bis zum nächsten Tick. Tastatur-Wiederholung beim Festhalten ergibt dann einfach mehrere Schritte.

## Schritt 7: Verbindungsabbruch

| | Client | Server |
|---|---|---|
| nach 5 s ohne eigene Zeile | sendet `PING` | |
| nach 10 s ohne ein Byte vom Server | Verbindung gilt als weg (der Server sendet sonst alle 250 ms) | |
| nach 15 s ohne eine Zeile vom Client | | Figur gilt als abwesend, wird 60 s gehalten |
| nach einem Abbruch | alle 2 s neu verbinden, bis zu 30-mal; im `HELLO` `- <TOKEN>` anhängen | erkennt den Token, gibt dieselbe Figur zurück, schickt `MAP` und `START` neu |
| nach `BYE` | den Token vergessen: beim nächsten Mal ein neuer Spieler | Figur sofort weg |

Der Token gilt nur, solange der Server die Figur hält. Ein abgelaufener oder unbekannter Token ist kein Fehler: Der Client wird einfach ein neuer Spieler.

## Den eigenen Client testen

Alles läuft auf einem Rechner, nur mit Python 3:

```sh
python3 server/quest_server.py --port 6549 --size 20 --web 0 --no-view   # eigener Testserver, kleine Karte
python3 tools/mini_client.py --port 6549                                # zum Vergleich: der Referenz-Client
python3 tools/mini_client.py --port 6549 --dump 30 --steps DDDRR        # ohne Terminal: Bildschirm nach 30 Ticks
python3 tools/quest_bot.py --port 6549 --bots 2                         # Gegner
python3 tools/quest_bot.py --port 6549 --check --ticks 20               # prüft das Protokoll des Servers
```

Nützliche Server-Optionen: `--size 20` (kleinste Karte, alles schnell erreichbar), `--seed N` (andere Karte), `--tick 1000` (langsamer, zum Mitlesen), `--silence 3 --hold 5` (Abbrüche schnell testen), `--data <ordner>` (eigenes Kriegs-Barometer, damit der Test das echte nicht verändert).

Was ein neuer Client mindestens können sollte, bevor er mitspielt:

- [ ] Handshake, Karte in beliebig kleinen Stücken, `START`
- [ ] Frames, die über zwei Lesezugriffe verteilt ankommen
- [ ] unbekannte Frame-Typen überspringen, unbekannte Tiles als `??`
- [ ] Ausschnitt am Kartenrand: in alle vier Ecken laufen
- [ ] `STATUS` und `MSG` an der richtigen Stelle, ohne Reste alter Texte
- [ ] `MOVE` nur bei Änderung, `STEP` pro Tastendruck, `PING` nach 5 s
- [ ] Server beenden und neu starten: der Client verbindet sich von selbst wieder
- [ ] `ERR FULL`: fünften Client starten, er zeigt die Meldung und versucht es nicht endlos

## Wo was in `quest.c` steht

| Schritt | Funktion | Plattform-Anteil |
|---|---|---|
| Verbinden, Handshake, Karte | `session()`, `get_line()`, `get_byte()`, `number()` | nur `network_open` und der Device-String `N:TCP://host:port/` |
| Bytes holen | `fill()` | `network_status`, `network_read_nb`, die Uhr `jiffies()` |
| Senden | `send_line()` | `network_write` |
| Frames lesen, Eingabe | `play()` | Joystick `stick()`, Tastatur über `OS.ch` |
| Zeichnen | `draw()`, `tile_glyphs()` | Bildschirmspeicher, Zeichensatz `setup_font()`, `internal()` |
| Status und Meldungen | `status_field()`, `message()`, `show_status()` | Bildschirmspeicher |
| Wiederverbinden | `main()` | Warteschleife mit `jiffies()` |

## Was noch kommt

Das Protokoll ist ein Entwurf. Feststehen Handshake, Kartenformat, Frame-Aufbau und die Frames oben. Mit den nächsten Regeln kommen neue Frame-Typen (0x14–0x7F: Bündnisse, Funksprüche) und neue Befehle vom Client. Ein Client, der unbekannte Frames überspringt, läuft mit neuen Servern weiter; er kann dann nur die neuen Dinge nicht. Änderungen stehen in [`protocol.md`](protocol.md) und in der Git-Historie.

Wer einen Client baut: gerne als eigenen Ordner unter `clients/<plattform>/`, mit README wie [`clients/atari/README.md`](../clients/atari/README.md).
