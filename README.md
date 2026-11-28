# Quest of the Four

4-Spieler-Netzwerkspiel für Retro-Rechner (Atari XL/XE, C64, CPC, Apple IIe, geplant auch QL, PDP-11, CP/M) auf Basis von `retro-game-battle` und den FujiNet-/M4-Devkits.

Status: Konzeptphase. Ein erster Prototyp von Server und Atari-Client läuft (2026-11-28), noch ohne Spielregeln.

## Prototyp

| Server-Übersicht | Atari XL, Ausschnitt 20×17, 2 Zeichen pro Zelle |
|---|---|
| ![Server](docs/screenshots/server-view.png) | ![Atari XL](docs/screenshots/atari-tiles.png) |

Zuschauerseite im Browser (die Rahmen zeigen, was jeder Client sieht):

![Zuschauerseite](docs/screenshots/spectator-web.png)

- `server/quest_server.py`: Server-Prototyp, nur Python-Standardbibliothek. TCP 6540, 250-ms-Tick, 64×64-Karte mit den Kacheln aus Entscheidung 17 (vier Zitadellen im Norden, Süden, Westen und Osten, Sumpf mit dem Äther-Kern in der Mitte, Wald, Gebirge, Mondtore, Schreine), bis zu 4 Spieler (Spieler n = Haus n, Start in dessen Zitadelle), 8 Wächter. Noch ohne Regeln. Zeigt im Terminal die ganze Karte mit allen Figuren (`--no-view` für Logzeilen) und im Browser eine Zuschauerseite auf http://127.0.0.1:8541/ mit den Ausschnitten aller Spieler (`--web 0` schaltet sie ab, `--web-host 0.0.0.0` macht sie im LAN erreichbar; der Port ist vorläufig). WebSocket (8540) fehlt noch.
- `clients/atari/`: Atari-XL-Client, gebaut mit dem Atari-Kit, 2 Zeichen pro Zelle. Siehe [clients/atari/README.md](clients/atari/README.md).
- `tools/quest_bot.py`: Test-Client in Python. `--bots 3` lässt drei Figuren herumlaufen, `--flaky 45` lässt die erste alle 45 s die Verbindung verlieren und mit ihrem Token zurückkommen, `--check --ticks 20` prüft das Protokoll, `--test-disconnect` den Umgang mit Abbrüchen (Server dafür mit `--silence 3 --hold 5` starten).

```sh
python3 server/quest_server.py               # Terminal 1 (braucht 64×46 Zeichen und Truecolor)
python3 tools/quest_bot.py --bots 2          # Terminal 2, optional
cd clients/atari && make run                 # Terminal 3: Atari in atari800 + FujiNet-PC
```

Die Nachrichten, die der Prototyp über die Entscheidungen hinaus benutzt, stehen in [docs/protocol.md](docs/protocol.md) unter „Im Prototyp (vorläufig)“.

## Dokumente

- [docs/konzept-check-2026-11-26.md](docs/konzept-check-2026-11-26.md): Konzept-Check gegen die GitHub-Basis (Quelle: Claude-Doc https://claude.ai/artifact/11uxuv8fNUb7JCU2iPndGG)
- [docs/protocol.md](docs/protocol.md): Quest Protocol 1, Entwurf mit den Grundsatzentscheidungen vom 2026-11-28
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
