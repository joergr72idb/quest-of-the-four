# Quest of the Four

4-Spieler-Netzwerkspiel für Retro-Rechner (Atari XL/XE, C64, CPC, Apple IIe, geplant auch QL, PDP-11, CP/M) auf Basis von `retro-game-battle` und den FujiNet-/M4-Devkits.

Status: spielbarer Prototyp (2026-11-28). Server mit den Regeln v1, Atari-Client, Python-Bots, zwei Browser-Bildschirme. Bündnisse, Funksprüche, Kopfgeld und Phantome fehlen noch.

| Atari XL (atari800 + FujiNet-PC) | Die Stoffkarte `/map` im Browser |
|---|---|
| ![Atari XL](docs/screenshots/atari-rules.png) | ![Stoffkarte](docs/screenshots/map-cloth.png) |

## Worum es geht

Vier Häuser, vier Zitadellen: Atari im Norden, Commodore im Süden, Apple im Westen, Amstrad im Osten. In der Mitte liegt der Äther-Kern im Sumpf. Wer ihn in die eigene Zitadelle trägt, gewinnt die Runde. Unterwegs: Orks, Skelette und ein Drache, die Runen fallen lassen, Schreine, die heilen, und Mondtore, die mit den Phasen der Monde Solis und Lunaris wandern. Alle Regeln: [docs/rules.md](docs/rules.md).

## Mitspielen

Gebraucht werden Python 3 (nur die Standardbibliothek) und für den Atari-Client das Atari-Kit (siehe unten, einmal `tools/setup-linux.sh` bzw. `tools/setup-macos.sh` im Kit).

```sh
git clone git@github.com:joergr72idb/quest-of-the-four.git && cd quest-of-the-four
python3 server/quest_server.py                 # Terminal 1: der Server (Übersicht im Terminal, braucht 64x46 Zeichen)
python3 tools/quest_bot.py --bots 3            # Terminal 2: drei Bots als Gegner (optional)
cd clients/atari && make run                   # Terminal 3: Atari in atari800, Joystick = Cursortasten + Leertaste
```

Im Browser:

- http://127.0.0.1:8541/map: die Stoffkarte mit Kriegs-Barometer, Champions und Monden
- http://127.0.0.1:8541/chronicle: die Chronik, zeigt jedes Ereignis als Pixel-Szene, mit Ton (einmal klicken)

Im LAN mit mehreren Rechnern: den Server mit `--web-host 0.0.0.0` starten und den Atari-Client mit `make SERVER=<IP des Servers>` bauen. Auf einem echten Atari mit FujiNet: `quest.xex` auf die SD-Karte kopieren und booten.

Bedienung am Atari: Joystick (festhalten = weiterlaufen) oder CTRL+Pfeiltasten (ein Schritt pro Druck). Laufen, in Gegner hineinlaufen = angreifen, über den Kern laufen = aufheben. **Q** beendet.

## Was im Repo steckt

- `server/quest_server.py`: der Server, nur Python-Standardbibliothek. TCP 6540, 250-ms-Tick, 64×64-Karte (`--size 33` für die Messe-Arena). Zeigt im Terminal die ganze Karte (`--no-view` für Logzeilen), im Browser `/map` und `/chronicle` (Port 8541, `--web 0` schaltet sie ab). Das Kriegs-Barometer liegt in `server/data/`. WebSocket (8540) fehlt noch.
- `server/game.py`: die Regeln v1, alle Zahlen in `RULES` und `GUARDIANS`.
- `themes/aetheria/`: das Theme-Pack: `theme.json` (alle Texte), `tiles.txt` (die Grafik als lesbares Pixel-Raster, für Atari und Browser).
- `clients/atari/`: der Atari-XL-Client, gebaut mit dem Atari-Kit. Siehe [clients/atari/README.md](clients/atari/README.md).
- `tools/quest_bot.py`: Bots in Python, die wie ein Retro-Client spielen. `--bots 3` drei Gegner, `--check --ticks 20` prüft das Protokoll, `--test-disconnect` den Umgang mit Abbrüchen (Server dafür mit `--silence 3 --hold 5`), `--flaky 45` lässt einen Bot alle 45 s die Verbindung verlieren.
- `tools/tiles2atari.py`: macht aus `tiles.txt` den Atari-Zeichensatz.
- `tools/mini_client.py`: Referenz-Client im Terminal, nur Python-Standardbibliothek. Zeigt das ganze Protokoll ohne Hardware-Details, als Vorlage für eigene Clients.

## Dokumente

- [docs/konzept-check-2026-11-26.md](docs/konzept-check-2026-11-26.md): Konzept-Check gegen die GitHub-Basis (Quelle: Claude-Doc https://claude.ai/artifact/11uxuv8fNUb7JCU2iPndGG)
- [docs/protocol.md](docs/protocol.md): Quest Protocol 1, Entwurf mit den Grundsatzentscheidungen vom 2026-11-28
- [docs/rules.md](docs/rules.md): die Regeln v1
- [docs/client-guide.md](docs/client-guide.md): **einen eigenen Client schreiben**, Schritt für Schritt mit einem echten Mitschnitt
- [Konzeptpapier, Fassung 4 (26.11.2026)](docs/konzept-fassung-4-2026-11-26.pdf): Story, Regeln, Theme-Packs, Datenschutz, Messeaufbau. Wo es dem Protokoll widerspricht, gilt [`docs/protocol.md`](docs/protocol.md).

## Toolchains für die Clients

Die Clients werden mit unseren eigenen Development Kits gebaut. Sie liegen als `git subtree --squash` im Repo, damit jeder Checkout alles enthält:

| Plattform | Kit im Repo | Repository | Toolchain | Emulator |
|---|---|---|---|---|
| Atari XL/XE + FujiNet | `devkits/development-kit-atari-xl-and-fujinet/` | [development-kit-atari-xl-and-fujinet](https://github.com/joergr72idb/development-kit-atari-xl-and-fujinet) | cc65 + fujinet-lib (FastBasic optional) | atari800 + FujiNet-PC |
| C64 + FujiNet | `devkits/development-kit-c64-and-fujinet/` | [development-kit-c64-and-fujinet](https://github.com/joergr72idb/development-kit-c64-and-fujinet) | cc65 + fujinet-lib | VICE (FujiNet-Fork) + FujiNet-PC |
| CPC + M4 | `devkits/development-kit-cpc-and-m4/` | [development-kit-cpc-and-m4](https://github.com/joergr72idb/development-kit-cpc-and-m4) | SDCC + RASM + iDSK | CPCSyntaxError mit M4 |
| Apple IIe + FujiNet | `devkits/development-kit-apple2-and-fujinet/` | [development-kit-apple2-and-fujinet](https://github.com/joergr72idb/development-kit-apple2-and-fujinet) | cc65 + fujinet-lib, cadius | FujiNet Go Apple II |

Auf dem CPC kommt dieselbe Netzwerk-API wie bei fujinet-lib aus `lib/fujinet-network-cpc/` (Subtree von [fujinet-network-cpc](https://github.com/joergr72idb/fujinet-network-cpc)). So können sich die Clients den Netzwerkcode teilen.

Wie man ein Kit einrichtet, steht in dessen README. Alle Kits laufen auf Linux und macOS, und `make shot` funktioniert headless.

Wenn sich ein Kit ändert, wird es in seinem eigenen Repo gepflegt und hier nachgezogen:

```sh
git subtree pull --prefix=devkits/<kit> https://github.com/joergr72idb/<kit>.git main --squash
git subtree pull --prefix=lib/fujinet-network-cpc https://github.com/joergr72idb/fujinet-network-cpc.git main --squash
```

Für QL, PDP-11 und CP/M gibt es noch keine Kits.

## Lizenz

GPL-3.0-or-later, siehe [LICENSE](LICENSE).
