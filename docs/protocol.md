# Quest Protocol 1

Status: **Entwurf**. Die Grundsatzentscheidungen, Tick-Länge und Ports stehen (2026-11-28), die Nachrichten im Detail noch nicht. Diese Datei ist die Quelle der Wahrheit für das Protokoll, nicht der Code einzelner Clients.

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

## Byte-Budget bei 9600 Baud

9600 Baud sind etwa 960 Byte/s. Beim Tick von 250 ms bleiben etwa 240 Byte pro Tick.

| Übertragung | Größe (Annahme) | Dauer bei 9600 Baud |
|---|---|---|
| Karte einmal pro Match, 64×64 Zellen à 1 Byte | 4096 Byte | etwa 4,3 s, einmalig vor `START` |
| Figuren pro Tick: 4 Spieler + 8 Wächter à 4 Byte | 48 Byte | etwa 50 ms |
| Statusleiste und Meldungen, nur bei Änderung | unter 60 Byte | etwa 60 ms |

Zum Vergleich hätten die Varianten aus dem Konzept etwa 2 s (Full-Frame) bzw. 1 s (Scroll-Delta) pro Schritt gekostet.

Was das kostet: Der Client braucht RAM für die Karte (4 KB bei 64×64) und eigene Scroll- und Zeichenroutinen.

## Ablauf (Skizze)

```
Client -> Server, TCP 6540 (Textzeilen, mit CR oder LF abgeschlossen):
    HELLO <PLATFORM> <NAME> <VARIANT> [PIN]    wie in Protocol 1 von retro-game-battle

Server -> Client (Textzeilen):
    WAIT ...                                    Lobby, bis 4 Plätze besetzt sind
    MAP <w> <h> <bytes>                         danach folgen <bytes> Byte Karte, roh
    START <tick-ms> ...                         Tick-Länge in ms (Vorgabe 250); ab hier Binär-Frames

Server -> Client (binär, nach START):
    <typ> <länge> <nutzdaten>                   Typ z. B. Figuren, Status, Meldung, Kartenzelle geändert

Server -> Client (zurück zu Text):
    END ...
```

Die Eingaben des Clients (Bewegung, Pakt, Funksprüche) bleiben voraussichtlich Textzeilen. Sie sind kurz und kommen selten.

## Noch offen

- Regeldauern (z. B. Respawn nach 5 Ticks): in Ticks oder in Sekunden festlegen? In Ticks ändert sich ihre echte Dauer, wenn der Tick angepasst wird
- Kartengröße und Zeichensatz der Kartenzellen (gemeinsamer Nenner aller Plattformen)
- Wie die Binär-Frames im Einzelnen aufgebaut sind: Typen, Byte-Reihenfolge, ob eine Prüfsumme nötig ist (TCP hat schon eine)
- Eingabe-Befehle: Bewegung, Pakt `P`/`Y`/`N`, `X`, Funksprüche `1`–`4`, auf dem Joystick abgebildet
- Was bei einem Verbindungsabbruch passiert (Reconnect, Platz an eine KI geben)
- Brücke Seriell zu TCP für QL, PDP-11 und CP/M (läuft das in voller Länge über 9600 Baud?)
- Ob die WebSocket-Anbindung (Port 8540) dieselben Frames transportiert
