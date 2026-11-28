#!/usr/bin/env python3
"""Makes the setup guide for the players: docs/handout/quest-setup-<lang>.pdf (English, German).

    python3 tools/make_setup_guide.py --server 10.0.0.5        both languages
    python3 tools/make_setup_guide.py --server 10.0.0.5 de     German only

The PDFs name your server's address and are meant for your players only: they are not in git.

How to get onto the server over the VPN and start a client in an emulator on Windows, macOS or
Linux. Uses the look and the PDF printing of tools/make_handout.py.

Not checked on this machine (the emulators were not installed here): the exact menu names in
FujiNet Go and CPCSyntaxError. The texts say what to look for; correct them after a first try.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_handout as H                                # noqa: E402

FNGO = "https://fujinet.online/fujinet-go/"
FNGO_A8 = "https://github.com/FujiNetWIFI/fujinet-go-atari800-desktop/releases/latest"
FNGO_A2 = "https://github.com/FujiNetWIFI/fujinet-go-apple2-desktop/releases/latest"
CPCSE = "https://github.com/WacKEDmaN/CPCSyntaxError/releases/latest"
C64KIT = "https://github.com/joergr72idb/development-kit-c64-and-fujinet"

TEXT = {
    "en": {
        "title": "Setup guide",
        "intro": "This gets you from nothing to your hero standing in the citadel: VPN, emulator, client. Plan 15 minutes for the Atari, Apple or CPC, more for the C64. How to play is in the players' handout.",
        "need_h": "What you need",
        "need": [
            "A PC with <b>Windows 10/11, macOS or Linux</b>.",
            "The <b>VPN access</b> from the organiser.",
            "The <b>client file</b> for your machine from the organiser (table below). The files have the server address built in: <code>{server}:6540</code>.",
        ],
        "pick_h": "1 · Choose your machine",
        "pick_cols": ("Machine", "Emulator", "File", "Effort"),
        "pick": [
            ("Atari XL/XE", '<a href="%s">FujiNet Go Atari 800</a>: emulator with FujiNet built in, Windows/macOS/Linux' % FNGO_A8, "quest.xex", "easy"),
            ("Apple IIe", '<a href="%s">FujiNet Go Apple II</a>: emulator with FujiNet built in, Windows/macOS/Linux' % FNGO_A2, "quest.po", "easy"),
            ("Schneider/Amstrad CPC", '<a href="%s">CPCSyntaxError</a>: emulator with the M4 network board, Windows/macOS/Linux' % CPCSE, "QUEST.BIN", "easy"),
            ("C64", 'VICE with the FujiNet bridge: only with the <a href="%s">C64 kit</a>, Linux/macOS (Windows: WSL2)' % C64KIT, "quest.prg", "advanced"),
        ],
        "houses": "Your machine is your house: an Atari plays for house Atari (north), a C64 for Commodore (south), an Apple II for Apple (west), a CPC for Amstrad (east). If your house is already taken, for example by a second Atari, you get the next free one. Four players at most.",
        "vpn_h": "2 · VPN and the test",
        "vpn": [
            "Connect the VPN as the organiser explains.",
            'Open <b><a href="http://{server}:8541/map">http://{server}:8541/map</a></b> in your browser. When you see the cloth map, the network is right, and you are done with this step.',
            "No map? Check the VPN, then ask the organiser whether the server is running.",
        ],
        "start_h": "3 · Start the client",
        "a8_h": "Atari: FujiNet Go Atari 800",
        "a8": [
            'Download it from <a href="%s">fujinet.online/fujinet-go</a> and install. The builds are not signed yet: on Windows choose <i>More info → Run anyway</i>, on macOS Control-click → <i>Open</i>.' % FNGO,
            "No Atari ROMs needed. The app starts in FujiNet's <b>CONFIG</b> screen.",
            "Put <code>quest.xex</code> into the FujiNet's SD folder (the app has a menu item for the FujiNet web interface and the SD folder).",
            "In CONFIG: choose the host <b>SD</b>, select <code>quest.xex</code>, put it into drive slot 1, then boot (on the Atari: <b>OPTION</b>).",
        ],
        "a2_h": "Apple IIe: FujiNet Go Apple II",
        "a2": [
            "Download and install as for the Atari (same page). It also starts in CONFIG.",
            "Put <code>quest.po</code> into the FujiNet's SD folder; in CONFIG choose host <b>SD</b>, select <code>quest.po</code>, drive slot 1, boot. ProDOS on the disk starts the game by itself.",
            "<code>quest.po</code> contains ProDOS: it only comes from the organiser, never from GitHub. Please don't pass it on.",
        ],
        "cpc_h": "CPC: CPCSyntaxError",
        "cpc": [
            'Download the package for your system from <a href="%s">its releases</a> (Windows zip, macOS zip, Linux tar.gz or Flatpak) and start it.' % CPCSE,
            "Switch the <b>M4 board</b> on (menu <i>Expansions</i> or the settings) and choose a folder on your PC as its SD card. The M4's network is your PC's network, so the VPN works for it.",
            "Copy <code>QUEST.BIN</code> into that folder, then type <code>RUN\"QUEST\"</code> and press ENTER.",
        ],
        "c64_h": "C64: the C64 kit (VICE + FujiNet-PC, advanced)",
        "c64": [
            'There is no FujiNet Go for the C64 yet. The organiser\'s <a href="%s">C64 development kit</a> on GitHub builds VICE with an emulated FujiNet. Linux or macOS; on Windows inside WSL2 (see the kit\'s README). The first setup builds everything and takes a while.' % C64KIT,
            "<code>git clone %s.git</code>, then in that folder <code>tools/setup-linux.sh</code> (Debian/Ubuntu: it lists the apt packages it needs first) or <code>tools/setup-macos.sh</code>." % C64KIT,
            "Start the game with the file from the organiser: <code>make run PRG=/path/to/quest.prg</code>. VICE opens and the client starts by itself.",
            "<code>make stop</code> afterwards stops the kit's FujiNet-PC.",
        ],
        "play_h": "4 · In the game",
        "play": [
            "The client connects by itself: <code>CONNECTING...</code>, <code>MAP 64x64 .........</code>, then the map with your hero in the middle.",
            "<b>No joystick needed:</b> the keyboard alone plays everything. Single steps: cursor keys (Atari: CTRL+arrows); pacts and radio: <code>P Y N X 1-4</code>. For a joystick on the keyboard (cursor keys + fire key), look in the emulator's joystick or input settings; the C64 reads port 2.",
            "Pacts, radio and everything else: the players' handout.",
        ],
        "trouble_h": "If something goes wrong",
        "trouble_cols": ("You see", "What to do"),
        "trouble": [
            ("NO CONNECTION / RECONNECTING", "the VPN or the server is down. The client keeps trying for a minute and gets your hero back. Check the map page in the browser."),
            ("ERR FULL", "four players are in already. Wait for a free seat."),
            ("NO NETWORK DEVICE FOUND", "the emulator's FujiNet (or the CPC's M4) is off. Switch it on, restart the client."),
            ("BEHIND 3", "your client fell behind the server for a moment. It catches up by itself."),
            ("the hero doesn't move", "check the emulator's joystick settings. With the keyboard, one press is one step."),
            ("AWAY / slow / drops out", "keep the emulator window in front. In the background some emulators slow down, the client falls silent and the server marks you as away. Bring the window back: the client reconnects by itself."),
        ],
        "org_h": "For the organiser",
        "org": [
            "Start the server so that the VPN players reach the browser pages too: <code>python3 server/quest_server.py --web-host 0.0.0.0 --difficulty easy</code> (easy is recommended for the first games). Without bots: four seats for four players.",
            "Build the four client files for this server: <code>tools/make_dist.sh &lt;address&gt;</code> (and the port, if not 6540), then hand out what is in <code>dist/</code>. The address must be the one the VPN players reach this machine at.",
            "A firewall on the server must let in TCP <b>6540</b> (game) and <b>8541</b> (browser pages).",
            "To check what a client sends: start the server with <code>--log-input</code>.",
        ],
        "foot": "Quest of the Four · setup guide · prototype (2026-11-28) · emulator menus may differ in newer versions",
    },
    "de": {
        "title": "Einrichtung",
        "intro": "Damit kommst du von null bis zu deinem Helden in der Zitadelle: VPN, Emulator, Client. Plane 15 Minuten für Atari, Apple oder CPC, mehr für den C64. Wie man spielt, steht im Spielerhandbuch.",
        "need_h": "Was du brauchst",
        "need": [
            "Einen PC mit <b>Windows 10/11, macOS oder Linux</b>.",
            "Den <b>VPN-Zugang</b> vom Organisator.",
            "Die <b>Client-Datei</b> für deinen Rechner vom Organisator (Tabelle unten). Die Serveradresse ist schon eingebaut: <code>{server}:6540</code>.",
        ],
        "pick_h": "1 · Wähle deinen Rechner",
        "pick_cols": ("Rechner", "Emulator", "Datei", "Aufwand"),
        "pick": [
            ("Atari XL/XE", '<a href="%s">FujiNet Go Atari 800</a>: Emulator mit eingebautem FujiNet, Windows/macOS/Linux' % FNGO_A8, "quest.xex", "leicht"),
            ("Apple IIe", '<a href="%s">FujiNet Go Apple II</a>: Emulator mit eingebautem FujiNet, Windows/macOS/Linux' % FNGO_A2, "quest.po", "leicht"),
            ("Schneider CPC", '<a href="%s">CPCSyntaxError</a>: Emulator mit der Netzwerkkarte M4, Windows/macOS/Linux' % CPCSE, "QUEST.BIN", "leicht"),
            ("C64", 'VICE mit FujiNet-Brücke: nur mit dem <a href="%s">C64-Kit</a>, Linux/macOS (Windows: WSL2)' % C64KIT, "quest.prg", "für Fortgeschrittene"),
        ],
        "houses": "Dein Rechner ist dein Haus: Ein Atari spielt für Haus Atari (Norden), ein C64 für Commodore (Süden), ein Apple II für Apple (Westen), ein CPC für Amstrad (Osten). Ist dein Haus schon besetzt, etwa von einem zweiten Atari, bekommst du das nächste freie. Höchstens vier Spieler.",
        "vpn_h": "2 · VPN und der Test",
        "vpn": [
            "Verbinde das VPN, wie es der Organisator erklärt.",
            'Öffne <b><a href="http://{server}:8541/map">http://{server}:8541/map</a></b> im Browser. Siehst du die Stoffkarte, stimmt das Netz, und dieser Schritt ist fertig.',
            "Keine Karte? Prüfe das VPN, dann frag den Organisator, ob der Server läuft.",
        ],
        "start_h": "3 · Den Client starten",
        "a8_h": "Atari: FujiNet Go Atari 800",
        "a8": [
            'Lade ihn von <a href="%s">fujinet.online/fujinet-go</a> und installiere ihn. Die Builds sind noch nicht signiert: unter Windows <i>Weitere Informationen → Trotzdem ausführen</i>, unter macOS Ctrl-Klick → <i>Öffnen</i>.' % FNGO,
            "Atari-ROMs braucht es nicht. Die App startet im <b>CONFIG</b>-Bildschirm des FujiNet.",
            "Lege <code>quest.xex</code> in den SD-Ordner des FujiNet (die App hat einen Menüpunkt für die Weboberfläche des FujiNet und den SD-Ordner).",
            "In CONFIG: Host <b>SD</b> wählen, <code>quest.xex</code> auswählen, in Laufwerk 1 legen, dann booten (beim Atari: <b>OPTION</b>).",
        ],
        "a2_h": "Apple IIe: FujiNet Go Apple II",
        "a2": [
            "Laden und installieren wie beim Atari (dieselbe Seite). Er startet ebenfalls in CONFIG.",
            "Lege <code>quest.po</code> in den SD-Ordner; in CONFIG Host <b>SD</b> wählen, <code>quest.po</code> auswählen, Laufwerk 1, booten. ProDOS auf der Diskette startet das Spiel von selbst.",
            "<code>quest.po</code> enthält ProDOS: Es kommt nur vom Organisator, nie von GitHub. Bitte nicht weitergeben.",
        ],
        "cpc_h": "CPC: CPCSyntaxError",
        "cpc": [
            'Lade das Paket für dein System aus <a href="%s">seinen Releases</a> (Windows-Zip, macOS-Zip, Linux-tar.gz oder Flatpak) und starte es.' % CPCSE,
            "Schalte die <b>M4-Karte</b> ein (Menü <i>Expansions</i> oder die Einstellungen) und wähle einen Ordner auf deinem PC als ihre SD-Karte. Das Netz der M4 ist das Netz deines PCs, also geht es auch übers VPN.",
            "Kopiere <code>QUEST.BIN</code> in diesen Ordner, tippe <code>RUN\"QUEST\"</code> und drücke ENTER.",
        ],
        "c64_h": "C64: das C64-Kit (VICE + FujiNet-PC, für Fortgeschrittene)",
        "c64": [
            'Für den C64 gibt es noch kein FujiNet Go. Das <a href="%s">C64-Entwicklungskit</a> des Organisators auf GitHub baut VICE mit einem emulierten FujiNet. Linux oder macOS; unter Windows in WSL2 (siehe README des Kits). Die erste Einrichtung baut alles und dauert eine Weile.' % C64KIT,
            "<code>git clone %s.git</code>, dann in diesem Ordner <code>tools/setup-linux.sh</code> (Debian/Ubuntu: nennt zuerst die nötigen apt-Pakete) oder <code>tools/setup-macos.sh</code>." % C64KIT,
            "Das Spiel mit der Datei vom Organisator starten: <code>make run PRG=/pfad/zu/quest.prg</code>. VICE öffnet sich, und der Client startet von selbst.",
            "<code>make stop</code> beendet danach das FujiNet-PC des Kits.",
        ],
        "play_h": "4 · Im Spiel",
        "play": [
            "Der Client verbindet sich von selbst: <code>CONNECTING...</code>, <code>MAP 64x64 .........</code>, dann die Karte mit deinem Helden in der Mitte.",
            "<b>Kein Joystick nötig:</b> Die Tastatur allein reicht für alles. Einzelne Schritte: Cursortasten (Atari: CTRL+Pfeiltasten); Pakte und Funk: <code>P Y N X 1-4</code>. Für einen Joystick auf der Tastatur (Cursortasten + Feuertaste) schau in die Joystick- oder Eingabe-Einstellungen des Emulators; der C64 liest Port 2.",
            "Pakte, Funk und alles andere: das Spielerhandbuch.",
        ],
        "trouble_h": "Wenn etwas schiefgeht",
        "trouble_cols": ("Du siehst", "Was tun"),
        "trouble": [
            ("NO CONNECTION / RECONNECTING", "VPN oder Server sind weg. Der Client versucht es eine Minute lang weiter und bekommt deinen Helden zurück. Prüfe die Kartenseite im Browser."),
            ("ERR FULL", "Es sind schon vier Spieler da. Warte auf einen freien Platz."),
            ("NO NETWORK DEVICE FOUND", "Das FujiNet des Emulators (oder die M4 des CPC) ist aus. Einschalten, Client neu starten."),
            ("BEHIND 3", "Dein Client ist kurz hinter den Server zurückgefallen. Er holt von selbst auf."),
            ("Der Held bewegt sich nicht", "Prüfe die Joystick-Einstellungen des Emulators. Mit der Tastatur ist ein Druck ein Schritt."),
            ("AWAY / langsam / fliegt raus", "Lass das Emulatorfenster im Vordergrund. Im Hintergrund werden manche Emulatoren langsamer, der Client verstummt und der Server meldet dich als abwesend. Hol das Fenster zurück: Der Client verbindet sich von selbst wieder."),
        ],
        "org_h": "Für den Organisator",
        "org": [
            "Den Server so starten, dass die VPN-Spieler auch die Browserseiten erreichen: <code>python3 server/quest_server.py --web-host 0.0.0.0 --difficulty easy</code> (für die ersten Spiele empfohlen). Ohne Bots: vier Plätze für vier Spieler.",
            "Die vier Client-Dateien für diesen Server bauen: <code>tools/make_dist.sh &lt;Adresse&gt;</code> (und der Port, falls nicht 6540), dann den Inhalt von <code>dist/</code> verteilen. Die Adresse muss die sein, unter der die VPN-Spieler diesen Rechner erreichen.",
            "Eine Firewall auf dem Server muss TCP <b>6540</b> (Spiel) und <b>8541</b> (Browserseiten) durchlassen.",
            "Um zu sehen, was ein Client sendet: den Server mit <code>--log-input</code> starten.",
        ],
        "foot": "Quest of the Four · Einrichtung · Prototyp (28.11.2026) · Menüs der Emulatoren können sich in neueren Versionen ändern",
    },
}

CSS_EXTRA = """
a { color: #1d4fb0; text-decoration: none; }
.intro { margin: 0 0 4px; }
.box { padding: 5px 9px; border-radius: 6px; background: #f7efe0; margin: 5px 0; }
.org { background: #eef4ff; }
h3 { font: 700 10.5pt Georgia, serif; margin: 7px 0 2px; color: #5a3410; }
ol.steps2 { margin: 2px 0 4px; padding-left: 18px; }
ol.steps2 li { margin: 2px 0; }
td.file { font: 8.6pt "DejaVu Sans Mono", monospace; white-space: nowrap; }
"""


def build(lang, server):
    tx = {k: (v.replace("{server}", server) if isinstance(v, str) else
              [x.replace("{server}", server) if isinstance(x, str) else x for x in v])
          for k, v in TEXT[lang].items()}
    li = lambda items: "".join("<li>%s</li>" % x for x in items)
    ol = lambda items: '<ol class="steps2">%s</ol>' % li(items)
    houses = "".join(H.icon("hero", i, ground=None) for i in (1, 2, 3, 4))
    head = ('<header><div class="houses">%s</div><div><h1>QUEST OF THE FOUR</h1><div class="sub">%s</div></div>'
            '<div class="right">%s</div></header>') % (houses, H.TEXT[lang]["tagline"], tx["title"])
    foot = "<footer><span>%s</span><span>%%s</span></footer>" % tx["foot"]
    pick = "".join("<tr><td>%s</td><td>%s</td><td class=\"file\">%s</td><td>%s</td></tr>" % r for r in tx["pick"])
    trouble = "".join("<tr><td><code>%s</code></td><td>%s</td></tr>" % r for r in tx["trouble"])
    return """<!doctype html><html lang="%(lang)s"><head><meta charset="utf-8"><title>Quest of the Four - %(title)s</title>
<style>%(css)s%(css2)s</style></head><body>
<section class="page">%(head)s
<p class="intro">%(intro)s</p>
<h2>%(need_h)s</h2><ul>%(need)s</ul>
<h2>%(pick_h)s</h2><table><tr><th>%(p0)s</th><th>%(p1)s</th><th>%(p2)s</th><th>%(p3)s</th></tr>%(pick)s</table>
<p class="small">%(houses_t)s</p>
<h2>%(vpn_h)s</h2>%(vpn)s
<h2>%(start_h)s</h2>
<div class="cols"><div><h3>%(a8_h)s</h3>%(a8)s</div><div><h3>%(a2_h)s</h3>%(a2)s</div></div>
%(foot1)s</section>
<section class="page">%(head)s
<div class="cols"><div><h3>%(cpc_h)s</h3>%(cpc)s</div><div><h3>%(c64_h)s</h3>%(c64)s</div></div>
<h2>%(play_h)s</h2><ul>%(play)s</ul>
<h2>%(trouble_h)s</h2><table><tr><th>%(t0)s</th><th>%(t1)s</th></tr>%(trouble)s</table>
<div class="box org"><h3 style="margin-top:0">%(org_h)s</h3><ul>%(org)s</ul></div>
%(foot2)s</section></body></html>""" % dict(
        lang=lang, title=tx["title"], css=H.CSS, css2=CSS_EXTRA, head=head, intro=tx["intro"],
        need_h=tx["need_h"], need=li(tx["need"]), pick_h=tx["pick_h"], p0=tx["pick_cols"][0], p1=tx["pick_cols"][1],
        p2=tx["pick_cols"][2], p3=tx["pick_cols"][3], pick=pick, houses_t=tx["houses"], vpn_h=tx["vpn_h"], vpn=ol(tx["vpn"]),
        start_h=tx["start_h"], a8_h=tx["a8_h"], a8=ol(tx["a8"]), a2_h=tx["a2_h"], a2=ol(tx["a2"]),
        cpc_h=tx["cpc_h"], cpc=ol(tx["cpc"]), c64_h=tx["c64_h"], c64=ol(tx["c64"]), play_h=tx["play_h"], play=li(tx["play"]),
        trouble_h=tx["trouble_h"], t0=tx["trouble_cols"][0], t1=tx["trouble_cols"][1], trouble=trouble,
        org_h=tx["org_h"], org=li(tx["org"]), foot1=foot % "1 / 2", foot2=foot % "2 / 2")


def main():
    ap = argparse.ArgumentParser(description="the players' setup guide as PDF")
    ap.add_argument("--server", required=True, help="the server address the VPN players use")
    ap.add_argument("langs", nargs="*", default=["en", "de"])
    a = ap.parse_args()
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        sys.exit("needs google-chrome or chromium to print the PDF")
    os.makedirs(H.OUT, exist_ok=True)
    for lang in a.langs:
        html = os.path.join(H.OUT, "quest-setup-%s.html" % lang)
        pdf = os.path.join(H.OUT, "quest-setup-%s.pdf" % lang)
        with open(html, "w", encoding="utf-8") as f:
            f.write(build(lang, a.server))
        with tempfile.TemporaryDirectory() as profile:
            subprocess.run([chrome, "--headless", "--disable-gpu", "--no-first-run", "--user-data-dir=" + profile,
                            "--no-pdf-header-footer", "--print-to-pdf=" + pdf, "file://" + html],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(pdf)


if __name__ == "__main__":
    main()
