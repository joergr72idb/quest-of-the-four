# Quest of the Four

4-Spieler-Netzwerkspiel für Retro-Rechner (Atari XL/XE, C64, CPC, Apple IIe, geplant auch QL, PDP-11, CP/M) auf Basis von `retro-game-battle` und den FujiNet-/M4-Devkits.

Status: Konzeptphase, noch kein Code.

## Dokumente

- [docs/konzept-check-2026-11-26.md](docs/konzept-check-2026-11-26.md): Konzept-Check gegen die GitHub-Basis (Quelle: Claude-Doc https://claude.ai/artifact/11uxuv8fNUb7JCU2iPndGG)
- [docs/protocol.md](docs/protocol.md): Quest Protocol 1, Entwurf mit den Grundsatzentscheidungen vom 2026-11-28
- Konzeptpapier: fehlt noch, lag nur im claude.ai-Chat „Quest of Four“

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
