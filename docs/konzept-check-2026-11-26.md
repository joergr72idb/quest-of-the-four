# Quest of the Four – Konzept-Check gegen die GitHub-Basis

2026-11-26 · joergr72idb

> Importiert am 2026-11-28 aus dem Claude-Doc
> https://claude.ai/artifact/11uxuv8fNUb7JCU2iPndGG (Stand rev 7).

Das Konzept passt grundsätzlich auf die vorhandene Basis, hat aber Widersprüche zum bestehenden Protokoll, eine Lücke bei den Spielregeln und ein Problem mit dem 9600-Baud-Pfad. Geprüft wurden nur die READMEs von [retro-game-battle](https://github.com/joergr72idb/retro-game-battle), [development-kit-atari-xl-and-fujinet](https://github.com/joergr72idb/development-kit-atari-xl-and-fujinet) und [fujinet-network-cpc](https://github.com/joergr72idb/fujinet-network-cpc).

## Was schon zur Basis passt

- **Port und Plattformen:** Der Server in `retro-game-battle` lauscht auf TCP 6502 und HTTP 8080, wie im Konzept. Clients existieren für Atari XL/XE, C64, CPC und Apple IIe.
- **CPC-Netzwerk:** `fujinet-network-cpc` stellt die Netzwerk-API von fujinet-lib mit denselben Namen bereit. `libnet_m4.a` aus dem Konzept ist damit im Kern vorhanden.
- **Entwicklung aus der Ferne:** Das Atari-Kit kann mit `make shot` headless laufen, Eingaben abspielen und Screenshots sowie Audio aufnehmen. Das hilft, solange die Hardware zu Hause steht.

## Widersprüche zwischen Konzept und Code

Sechs Punkte müssen vor dem Coden entschieden werden, am dringendsten das Protokoll.

| Thema | Vorhandener Code | Konzept | Zu entscheiden |
|---|---|---|---|
| Protokoll | `MOVE` bei Stickänderung, `FIRE`; `docs/protocol.md` ist Quelle der Wahrheit | `HELLO`/`CHALLENGE`/`AUTH`, binäre Frames, `K <ascii>` | Neues „Protocol 2“ oder Erweiterung des bestehenden |
| Spielmodell | 2 Spieler, erster Client wählt das Spiel, zweiter wird zugeordnet; Plugins in `server/games/` | 4 Spieler, 40×24-Textschirm, Diplomatie | Eigenes Repo mit Devkits und CPC-Lib per Subtree statt Plugin |
| Server-Stack | Python mit pygame | Python mit asyncio und WebSockets | Neubau nötig |
| Tick-Länge | 250 ms; HTTP-Polling-Clients dadurch entfernt | nicht mehr genannt (alte Fassung: 300 ms) | Tick-Länge im Konzept festlegen |
| Lizenz | Hauptrepo und CPC-Lib GPL-3.0-or-later, Devkits MIT | nur „Open Source“ | GPL-3 für Quest festlegen, weil fujinet-lib gelinkt wird |
| Eingabe | Clients sind auf Joystick ausgelegt | Tastatur für `P`, `Y`, `N`, `X`, `1`–`4` | Joystick-Belegung für Pakt und Funksprüche definieren |

## Bei der Gemini-Überarbeitung verlorene Regeln

Aus Abschnitt 3 des Konzepts sind Nahkampf, HP-Regeln, Respawn und die PvE-Wächter verschwunden, obwohl der Rest des Papiers sie voraussetzt. Das ist die größte inhaltliche Lücke.

- `HP` und `RUNE: SCHILD` stehen weiter in der Statusleiste, ihre Regeln fehlen.
- Das `o` auf der Karte hat keine Bedeutung mehr.
- Der „Doppel-Runen-Bonus“ beim Kopfgeld verweist auf Runen, deren Quelle (Monster-Drops) gestrichen wurde.
- Die alte Fassung nannte Respawn nach 5 Ticks und einen 300-ms-Tick; beides fehlt jetzt.

## Technische Fallen

Das Delta-Update ist bei 9600 Baud nur dann „ideal“, wenn der Kartenausschnitt nicht mit dem Spieler mitscrollt. 9600 Baud entsprechen etwa 960 Byte pro Sekunde.

| Fall | Rechnung / Befund | Folge |
|---|---|---|
| Full-Frame `0x53` | 960 + 960 = 1920 Byte | rund 2 s pro Frame |
| Delta bei Scrolling | 20×11 Zellen × 4 Byte = 880 Byte | fast 1 s pro Schritt |
| Fairness-Equalizer | bremst nur schnelle Verbindungen | die serielle Leitung wird dadurch nicht schneller |

Mögliche Auswege: höhere Baudraten, Scrolling im Client (kostet RAM) oder ein Spielfeld ohne Mitscrollen.

Weitere Punkte:

- **Ausschnittsgröße:** Der 11×11-Ausschnitt und die Bedingung `x < 22 && y < 22` passen nicht zum gezeichneten Layout mit 20 Spalten und 11 Zeilen.
- **„ANSI-C89“ und `<stdint.h>`:** `<stdint.h>` ist erst C99. cc65 und SDCC kommen damit klar; DECUS C auf RT-11 ist nach meinem Wissen eher K&R-C, bei C68 bin ich unsicher. Für die PDP-11 früh testen, ob der Core kompiliert.
- **Kein HTTPS auf dem CPC:** Die M4-Lib kennt kein TLS. Raw TCP ist richtig, auf einem öffentlichen VPS läuft aber alles unverschlüsselt.
- **CPC nie auf echter Hardware getestet:** Laut README lief die Lib nur im Emulator CPCSyntaxError. Das sollte vor der Messe passieren. Code-Größe der Lib: etwa 11,9 KB voll, 3,3 KB nur TCP.
- **Anti-Bot-Schutz:** Challenge plus CRC16 ist bei Open Source nur eine Hürde für Anfänger. Für den 24/7-Server braucht es zusätzlich Rate-Limits, IP-Sperren und serverseitige Plausibilitätsprüfung.

## Im Konzept noch nicht geregelt

- **Datenschutz:** Hochgeladene Porträts mit PIN auf einem öffentlichen Server und FOTOFIX-Besucherfotos brauchen Einwilligung, Löschmöglichkeit und Moderation.
- **Verbindungsabbruch:** Was passiert, wenn mitten im Match ein Client wegbricht (Reconnect, Platz an eine KI geben, Match-Ende)?
- **Ablauf:** Lobby, Platzvergabe, Rematch und Ergebnis-Logging fehlen. `retro-game-battle` schreibt schon `game_results.csv`.
- **Hardware und Tests:** QL, PDP-11 und CP/M stehen nicht in der Test-Hardware-Liste. Dafür nötig: Emulatoren mit Serial-zu-TCP-Bridge. Der `bots/`-Testclient sollte auf 4 Spieler erweitert werden.
- **Eigene Assets:** Musik und Video-Clips für die Chronik müssen selbst erstellt oder frei lizenziert sein. Der Scroll-Font ist im Repo nicht enthalten.
- **Namen:** „Mondtor“ und „Schrein der Tugend“ erinnern noch deutlich an Ultima. Wenn die Entkopplung vom Vorbild wichtig ist, sind neutrale Namen sicherer.

## Nächste Schritte und Prüfgrenzen

- [x] Protokoll festlegen: neues Protocol 2 oder Erweiterung von `docs/protocol.md` (entschieden 2026-11-28: eigenes „Quest Protocol 1“, siehe [protocol.md](protocol.md))
- [ ] Tick-Länge sowie Kampf-, HP-, Respawn- und Runen-Regeln im Konzept wiederherstellen (Tick entschieden 2026-11-28: 250 ms, in `START` angekündigt, siehe [protocol.md](protocol.md); Regeln offen)
- [x] Kartenausschnitt und Scrolling so festlegen, dass 9600 Baud tragfähig sind (entschieden 2026-11-28: Karte bis 64×64 einmal pro Match, Ausschnitt 20×11, Client scrollt selbst; Ausschnitt später auf 20×17 geändert, siehe [protocol.md](protocol.md))
- [ ] Repo-Struktur entscheiden: eigenes Repo mit Subtree-Einbindung der Devkits
- [ ] Lizenz (GPL-3) und Datenschutzkonzept für Avatare und Fotos festlegen
- [ ] Kompilierbarkeit des Cores für DECUS C und C68 früh testen

**Nicht geprüft:** die Repo-Liste (Profilseite war nicht abrufbar), `docs/protocol.md` und der Client-Code. Alle Aussagen zum Bestand beruhen auf den READMEs von [retro-game-battle](https://github.com/joergr72idb/retro-game-battle), [development-kit-atari-xl-and-fujinet](https://github.com/joergr72idb/development-kit-atari-xl-and-fujinet) und [fujinet-network-cpc](https://github.com/joergr72idb/fujinet-network-cpc).
