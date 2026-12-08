#!/usr/bin/env python3
"""Makes the players' handout: docs/handout/quest-handout-<lang>.pdf (English and German).

    python3 tools/make_handout.py            both languages
    python3 tools/make_handout.py en         one

The sprites are drawn from themes/aetheria/tiles.txt and the status bar examples come from the
theme texts (theme.json, lang/de.json), so the handout shows what the game shows. The HTML
is printed to PDF with headless Chrome (google-chrome or chromium must be installed).
Numbers in the texts follow RULES in server/game.py: change them together.
"""
import base64
import io
import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))
import tiles as tilesfile                               # noqa: E402
from game import load_theme, RULES                      # noqa: E402

OUT = os.path.join(ROOT, "docs", "handout")
TILES = tilesfile.parse(os.path.join(ROOT, "themes", "aetheria", "tiles.txt"))
HOUSE_RGB = ["#e63c3c", "#4678f0", "#3cc83c", "#f0d228"]


def rgb(c, slot):
    if c == "*":
        c = HOUSE_RGB[(slot or 1) - 1]
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) + (255,)


def layer(name, slot=None):
    """One tile as a 16x16 RGBA image (a 16x8 tile is a square map cell: rows twice as tall)."""
    t = TILES[name]
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    sx = 16 // t["width"]
    if t["bg"] != "-":
        img.paste(rgb(t["bg"], slot), (0, 0, 16, 16))
    for y, row in enumerate(t["rows"]):
        for x, ch in enumerate(row):
            ink = {"X": t["ink"], "o": t["ink2"]}.get(ch)
            if ink and ink != "-":
                img.paste(rgb(ink, slot), (x * sx, y * 2, x * sx + sx, y * 2 + 2))
    return img


def sprite(name, slot=None, ground="grass"):
    """A data: URI of the tile, figures standing on `ground`, scaled up for print."""
    img = layer(name, slot)
    if TILES[name]["bg"] == "-" and ground:
        img = Image.alpha_composite(layer(ground), img)
    img = img.resize((64, 64), Image.NEAREST)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def icon(name, slot=None, ground="grass", cls="sp"):
    return '<img class="%s" src="%s" alt="">' % (cls, sprite(name, slot, ground))


# ---- the texts ---------------------------------------------------------------------------

R = RULES
TEXT = {
    "en": {
        "title": "Player's handout",
        "tagline": "Four houses. One aether core. Pacts are made to be broken.",
        "goal_h": "A round in five steps",
        "steps": [
            ("orc", "<b>Earn the sigils.</b> The core rests sealed on an altar in the swamp. Defeat an orc, a skeleton and the dragon: each gives you its sigil and a rune."),
            ("altar", "<b>Break the seal.</b> With all three sigils, step onto the altar and the core is yours. At a double full moon the seal opens for everybody for a while."),
            ("hero_core", "<b>Carry it home.</b> The core is heavy: you skip every 4th step. Everybody's compass points at you now."),
            ("home", "<b>Hold the siege.</b> On your own home floor, hold the core for %d ticks (about %d s). Fall or step out, and the siege is broken." % (R["hold"], round(R["hold"] * R["tick_ms"] / 1000))),
            ("phantom", "<b>Hurry.</b> After %d minutes the seal breaks by itself and the aether phantoms rise. They cannot be harmed, and they hunt the carrier." % (round(R["phantoms_after"] * R["tick_ms"] / 60000))),
        ],
        "win": "A held siege wins the round for your house <b>and for your ally's house</b>. The war barometer on the cloth map counts the wins.",
        "screen_h": "Your screen",
        "screen_p": "The map scrolls with you; you stand in the middle. Below it, the server writes eight status fields and the last two messages:",
        "fields": [
            ("HERO / HP / RUNE", "your house, hit points (DEAD: ticks until you are back home), your rune and how long it lasts"),
            ("CORE", "the compass to the core: direction and distance. YOU! when you carry it"),
            ("MOONS", "Solis and Lunaris. FULL/FULL opens the seal; NEW/NEW is the eclipse"),
            ("SIGILS", "which guardians you have defeated (O S D). SEAL: OPEN once it is broken"),
            ("WINS", "the wins of your house"),
            ("last field", "the most urgent: a siege countdown, a bounty on you, where your ally is, the phantoms, or your position"),
        ],
        "legend_h": "What you see on the map",
        "legend": [
            ("grass", None, "Grass: 1 tick per cell"),
            ("forest", None, "Forest: hides heroes"),
            ("swamp", None, "Swamp: 2 ticks per cell"),
            ("mountain", None, "Mountains: blocked"),
            ("wall", None, "Citadel wall"),
            ("home", 1, "Home floor (yours inverse on the Atari and the Spectrum)"),
            ("moongate", None, "Moon gate: to the next gate"),
            ("shrine", None, "Shrine: heals at 7 HP or less"),
            ("altar", None, "Altar: the sealed core"),
            ("core", None, "The aether core"),
            ("hero", 2, "A hero (with the player number)"),
            ("hero_core", 3, "A hero carrying the core"),
            ("orc", None, "Orc"),
            ("skeleton", None, "Skeleton"),
            ("dragon", None, "Dragon, guards the altar"),
            ("phantom", None, "Aether phantom"),
        ],
        "marks": "A hero is the figure plus their player number; <code>!</code> instead of the number marks a traitor with a bounty, number + <code>z</code> a player whose connection dropped. <b>Apple IIe:</b> letters instead of pictures: <code>.</code> grass, <code>TT</code> forest, <code>~~</code> swamp, <code>/\\</code> mountains, <code>()</code> moon gate, <code>++</code> shrine, <code>::</code> home floor, <code>&lt;&gt;</code> core, <code>@1</code> hero (<code>*1</code> carrying the core), <code>oo ss DD WW</code> orc, skeleton, dragon, phantom. <b>Spectrum:</b> 16 of the 20 map columns.",
        "controls_h": "Controls",
        "controls_cols": ("", "Joystick", "Keyboard"),
        "controls": [
            ("Walk", "push and hold", "one step per press: cursor keys (Atari: CTRL + arrows)"),
            ("Attack", "walk into the enemy", "the same"),
            ("Pick up the core", "walk onto it", "the same"),
            ("Offer a pact", "hold fire + push towards the house", "<k>P</k> then <k>1</k>–<k>4</k>"),
            ("Accept an offer", "tap fire", "<k>Y</k>"),
            ("Refuse an offer", "do nothing", "<k>N</k>"),
            ("Break your pact", "hold fire for 3 s", "<k>X</k>"),
            ("Radio to your ally", "hold fire + push (see below)", "<k>1</k>–<k>4</k>"),
            ("Leave the game", "", "<k>Q</k>"),
        ],
        "compass": "Fire + direction points at a house: <b>up Atari</b> (north), <b>down Commodore</b> (south), <b>left Apple</b> (west), <b>right Amstrad</b> (east). Once you have an ally, the same move sends a radio message instead. <b>Guests</b> (QL, Atari ST, PC, Spectrum) play in a free citadel under their own name, e.g. SINCLAIR in Amstrad's seat.",
        "emu": "No joystick? The keyboard plays everything. In an emulator a joystick can also be put on the keyboard (see the setup guide). The C64 reads port 2. Spectrum: <k>5</k>–<k>8</k> walk, with <k>SPACE</k> held they fire. QL: <k>SPACE</k> = fire.",
        "pact_h": "Pacts, betrayal and radio",
        "pact": [
            "One ally per house. An offer waits %d ticks for an answer; everybody learns when a pact is made." % R["pact_offer"],
            "Allies cannot hurt each other and always see each other. The last status field shows where your ally is: <code>ALLY: SW (12)</code>.",
            "<b>If one of you holds the siege, both houses win.</b> Pacts end with the round.",
            "Breaking a pact is <b>betrayal</b>: the whole world hears it, and the traitor carries a <b>bounty</b> (<code>!</code>) for %d ticks. Whoever defeats the traitor gets both runes." % R["bounty"],
        ],
        "radio_cols": ("Key", "Fire +", "Message"),
        "radio_dirs": ["up", "right", "down", "left"],
        "guard_h": "Guardians",
        "guard_cols": ("", "HP", "Blow", "Loot"),
        "guard_loot": ["HASTE: 2 steps per tick", "SHIELD: half damage", "both runes"],
        "guard_note": "Guardians chase heroes within 5 cells, never enter a citadel, and come back %d ticks after they fall. Every blow (yours too) hits %d %% of the time. A hero has %d HP and hits for %d; a fallen hero is back home after %d ticks and keeps the sigils." % (R["guardian_respawn"], R["hit"], R["hp"], R["damage"], R["respawn"]),
        "world_h": "The world",
        "world": [
            "<b>Two moons</b>, Solis and Lunaris, change their phase every %d ticks; the moon gates wander each time." % R["moon_phase"],
            "<b>Double full moon:</b> a third gate opens next to the core, and the seal opens until the next phase.",
            "<b>Double new moon:</b> eclipse. You see others only up to 6 cells sideways and 5 up and down.",
            "<b>Phantoms</b> rest every 3rd tick: a carrier who keeps walking stays just ahead of them. They never enter a citadel; only heroes can break a siege.",
        ],
        "tips_h": "Tips",
        "tips": [
            "Get the skeleton's SHIELD before you face the dragon: it halves the dragon's blows.",
            "Low on HP? A shrine heals you completely, and gives you SHIELD for %d ticks." % R["shield"],
            "The carrier is slow and everybody knows where they are. Escort your ally, or ambush in the forest.",
            "The best moment for betrayal is just before the other side's siege ends. The best answer is the bounty.",
        ],
        "easy": "<b>Easy level</b> (if the organiser starts the server with <code>--difficulty easy</code>): any <b>two</b> sigils lift the seal, and an ally's sigils count too; guardians notice you from 3 cells and hit only half the time; shrines heal at any HP (once per 20 ticks); a fallen hero is back after 3 ticks.",
        "watch": "Watch the game in the browser: <b>/map</b> (the cloth map) and <b>/chronicle</b> (every event as a scene, with sound) on port 8541 of the server.",
        "foot": "Quest of the Four · prototype, rules v2 (2026-11-28) · all numbers are provisional",
    },
    "de": {
        "title": "Spielerhandbuch",
        "tagline": "Vier Häuser. Ein Äther-Kern. Pakte sind da, um gebrochen zu werden.",
        "goal_h": "Eine Runde in fünf Schritten",
        "steps": [
            ("orc", "<b>Siegel verdienen.</b> Der Kern ruht versiegelt auf einem Altar im Sumpf. Besiege einen Ork, ein Skelett und den Drachen: Jeder gibt dir sein Siegel und eine Rune."),
            ("altar", "<b>Das Siegel brechen.</b> Mit allen drei Siegeln betrittst du den Altar, und der Kern gehört dir. Bei Doppel-Vollmond öffnet sich das Siegel eine Weile für alle."),
            ("hero_core", "<b>Ihn heimtragen.</b> Der Kern ist schwer: Jeden 4. Schritt setzt du aus. Der Kompass aller zeigt jetzt auf dich."),
            ("home", "<b>Die Belagerung halten.</b> Auf deinem eigenen Heimatboden musst du den Kern %d Ticks halten (etwa %d s). Fällst du oder trittst hinaus, ist die Belagerung gebrochen." % (R["hold"], round(R["hold"] * R["tick_ms"] / 1000))),
            ("phantom", "<b>Beeil dich.</b> Nach %d Minuten bricht das Siegel von selbst, und die Äther-Phantome erheben sich. Sie sind unverwundbar und jagen den Träger." % (round(R["phantoms_after"] * R["tick_ms"] / 60000))),
        ],
        "win": "Eine gehaltene Belagerung gewinnt die Runde für dein Haus <b>und das Haus deines Verbündeten</b>. Das Kriegs-Barometer auf der Stoffkarte zählt die Siege.",
        "screen_h": "Dein Bildschirm",
        "screen_p": "Die Karte scrollt mit dir, du stehst in der Mitte. Darunter schreibt der Server acht Statusfelder und die letzten zwei Meldungen:",
        "fields": [
            ("HELD / HP / RUNE", "dein Haus, Lebenspunkte (TOT: Ticks bis du wieder zu Hause bist), deine Rune und wie lange sie hält"),
            ("KERN", "der Kompass zum Kern: Richtung und Entfernung. DU! wenn du ihn trägst"),
            ("MONDE", "Solis und Lunaris. VOLL/VOLL öffnet das Siegel, NEU/NEU ist die Finsternis"),
            ("SIEGEL", "welche Wächter du besiegt hast (O S D). SIEGEL: OFFEN, sobald es gebrochen ist"),
            ("SIEGE", "die Siege deines Hauses"),
            ("letztes Feld", "das Dringendste: der Countdown einer Belagerung, ein Kopfgeld auf dich, wo dein Verbündeter ist, die Phantome oder deine Position"),
        ],
        "legend_h": "Was du auf der Karte siehst",
        "legend": [
            ("grass", None, "Gras: 1 Tick pro Feld"),
            ("forest", None, "Wald: verbirgt Helden"),
            ("swamp", None, "Sumpf: 2 Ticks pro Feld"),
            ("mountain", None, "Gebirge: unpassierbar"),
            ("wall", None, "Zitadellenmauer"),
            ("home", 1, "Heimatboden (deiner invers auf dem Atari und dem Spectrum)"),
            ("moongate", None, "Mondtor: zum nächsten Tor"),
            ("shrine", None, "Schrein: heilt bei höchstens 7 HP"),
            ("altar", None, "Altar: der versiegelte Kern"),
            ("core", None, "Der Äther-Kern"),
            ("hero", 2, "Ein Held (mit Spielernummer)"),
            ("hero_core", 3, "Ein Held, der den Kern trägt"),
            ("orc", None, "Ork"),
            ("skeleton", None, "Skelett"),
            ("dragon", None, "Drache, bewacht den Altar"),
            ("phantom", None, "Äther-Phantom"),
        ],
        "marks": "Ein Held ist die Figur plus Spielernummer; <code>!</code> statt der Nummer markiert einen Verräter mit Kopfgeld, Nummer + <code>z</code> einen Spieler, dessen Verbindung weg ist. <b>Apple IIe:</b> Zeichen statt Bilder: <code>.</code> Gras, <code>TT</code> Wald, <code>~~</code> Sumpf, <code>/\\</code> Gebirge, <code>()</code> Mondtor, <code>++</code> Schrein, <code>::</code> Heimatboden, <code>&lt;&gt;</code> Kern, <code>@1</code> Held (<code>*1</code> mit Kern), <code>oo ss DD WW</code> Ork, Skelett, Drache, Phantom. <b>Spectrum:</b> 16 der 20 Kartenspalten.",
        "controls_h": "Steuerung",
        "controls_cols": ("", "Joystick", "Tastatur"),
        "controls": [
            ("Laufen", "drücken und halten", "ein Schritt pro Druck: Cursortasten (Atari: CTRL + Pfeile)"),
            ("Angreifen", "in den Gegner laufen", "genauso"),
            ("Kern aufheben", "darauf laufen", "genauso"),
            ("Pakt anbieten", "Feuer halten + Richtung des Hauses", "<k>P</k>, dann <k>1</k>–<k>4</k>"),
            ("Angebot annehmen", "Feuer kurz drücken", "<k>Y</k>"),
            ("Angebot ablehnen", "nichts tun", "<k>N</k>"),
            ("Pakt brechen", "Feuer 3 s halten", "<k>X</k>"),
            ("Funkspruch an den Verbündeten", "Feuer halten + Richtung (siehe unten)", "<k>1</k>–<k>4</k>"),
            ("Spiel verlassen", "", "<k>Q</k>"),
        ],
        "compass": "Feuer + Richtung zeigt auf ein Haus: <b>hoch Atari</b> (Norden), <b>runter Commodore</b> (Süden), <b>links Apple</b> (Westen), <b>rechts Amstrad</b> (Osten). Hast du einen Verbündeten, schickt dieselbe Bewegung stattdessen einen Funkspruch. <b>Gäste</b> (QL, ST, PC, Spectrum) spielen unter eigenem Namen in einer freien Zitadelle.",
        "emu": "Kein Joystick? Die Tastatur reicht für alles; im Emulator geht der Joystick auch auf der Tastatur (siehe Einrichtung). Der C64 liest Port 2. Spectrum: <k>5</k>–<k>8</k> laufen, mit gehaltenem <k>SPACE</k> Feuer. QL: <k>SPACE</k> = Feuer.",
        "pact_h": "Pakte, Verrat und Funk",
        "pact": [
            "Ein Verbündeter pro Haus. Ein Angebot wartet %d Ticks auf Antwort; alle erfahren, wenn ein Pakt geschlossen wird." % R["pact_offer"],
            "Verbündete können einander nicht verletzen und sehen sich immer. Das letzte Statusfeld zeigt, wo dein Verbündeter ist: <code>BUND: SW (12)</code>.",
            "<b>Hält einer von euch die Belagerung, gewinnen beide Häuser.</b> Pakte enden mit der Runde.",
            "Einen Pakt zu brechen ist <b>Verrat</b>: Die ganze Welt hört es, und der Verräter trägt %d Ticks lang ein <b>Kopfgeld</b> (<code>!</code>). Wer ihn besiegt, bekommt beide Runen." % R["bounty"],
        ],
        "radio_cols": ("Taste", "Feuer +", "Funkspruch"),
        "radio_dirs": ["hoch", "rechts", "runter", "links"],
        "guard_h": "Wächter",
        "guard_cols": ("", "HP", "Schlag", "Beute"),
        "guard_loot": ["EILE: 2 Schritte pro Tick", "SCHILD: halber Schaden", "beide Runen"],
        "guard_note": "Wächter jagen Helden bis 5 Felder Entfernung, betreten nie eine Zitadelle und kommen %d Ticks nach ihrem Fall zurück. Jeder Schlag (auch deiner) trifft in %d %% der Fälle. Ein Held hat %d HP und schlägt mit %d; ein gefallener Held ist nach %d Ticks wieder zu Hause und behält seine Siegel." % (R["guardian_respawn"], R["hit"], R["hp"], R["damage"], R["respawn"]),
        "world_h": "Die Welt",
        "world": [
            "<b>Zwei Monde</b>, Solis und Lunaris, wechseln alle %d Ticks ihre Phase; jedes Mal wandern die Mondtore." % R["moon_phase"],
            "<b>Doppel-Vollmond:</b> Ein drittes Tor öffnet sich neben dem Kern, und das Siegel öffnet sich bis zur nächsten Phase.",
            "<b>Doppel-Neumond:</b> Finsternis. Du siehst andere nur noch bis 6 Felder seitlich und 5 nach oben und unten.",
            "<b>Phantome</b> rasten jeden 3. Tick: Ein Träger, der weiterläuft, bleibt knapp vor ihnen. Sie betreten nie eine Zitadelle; eine Belagerung brechen nur Helden.",
        ],
        "tips_h": "Tipps",
        "tips": [
            "Hol dir das SCHILD des Skeletts, bevor du den Drachen angehst: Es halbiert seine Schläge.",
            "Wenig HP? Ein Schrein heilt dich ganz und gibt dir %d Ticks SCHILD." % R["shield"],
            "Der Träger ist langsam, und alle wissen, wo er ist. Begleite deinen Verbündeten, oder lauere im Wald.",
            "Der beste Moment für Verrat ist kurz bevor die Belagerung der anderen endet. Die beste Antwort ist das Kopfgeld.",
        ],
        "easy": "<b>Leichte Stufe</b> (<code>--difficulty easy</code>): zwei beliebige Siegel reichen, die des Verbündeten zählen mit; Wächter bemerken dich erst auf 3 Felder und treffen nur halb so oft; Schreine heilen immer (alle 20 Ticks); Gefallene sind nach 3 Ticks zurück.",
        "watch": "Das Spiel im Browser verfolgen: <b>/map</b> (die Stoffkarte) und <b>/chronicle</b> (jedes Ereignis als Szene, mit Ton) auf Port 8541 des Servers.",
        "foot": "Quest of the Four · Prototyp, Regeln v2 (28.11.2026) · alle Zahlen sind vorläufig",
    },
}

CSS = """
@page { size: A4; margin: 11mm 12mm 10mm 12mm; }
* { box-sizing: border-box; }
body { margin: 0; font: 9.4pt/1.38 "Ubuntu", "DejaVu Sans", sans-serif; color: #2b1d10; background: #fff; }
.page { page-break-after: always; }
.page:last-child { page-break-after: auto; }
header { display: flex; align-items: center; gap: 12px; border-bottom: 2px solid #8a5a2b; padding-bottom: 6px; margin-bottom: 8px; }
header .houses { display: flex; gap: 3px; }
header h1 { font: 700 22pt/1 Georgia, "DejaVu Serif", serif; letter-spacing: .12em; margin: 0; color: #5a3410; }
header .sub { font: italic 10pt Georgia, serif; color: #7a5a3a; }
header .right { margin-left: auto; text-align: right; font: 700 11pt Georgia, serif; color: #8a5a2b; }
h2 { font: 700 12pt Georgia, "DejaVu Serif", serif; font-variant: small-caps; letter-spacing: .06em; color: #5a3410;
     margin: 9px 0 5px; border-bottom: 1px dotted #b08a5a; }
.sp { width: 26px; height: 26px; image-rendering: pixelated; vertical-align: middle; border-radius: 2px; }
.big { width: 34px; height: 34px; image-rendering: pixelated; border-radius: 3px; }
ol.steps { list-style: none; padding: 0; margin: 0; counter-reset: s; }
ol.steps li { display: flex; gap: 9px; align-items: center; margin: 4px 0; padding: 5px 7px; background: #f7efe0; border-radius: 6px; counter-increment: s; }
ol.steps li::before { content: counter(s); font: 700 15pt Georgia, serif; color: #b07a3a; width: 14px; }
.win { margin: 6px 0 0; padding: 5px 8px; border-left: 4px solid #f5c542; background: #fffaf0; }
.cols { display: grid; grid-template-columns: 1fr 1fr; gap: 0 16px; }
.screen { font: 9pt/1.32 "DejaVu Sans Mono", monospace; background: #1d4fb0; color: #cfe0ff; padding: 6px 9px; border-radius: 6px;
          border: 3px solid #12306a; white-space: pre; letter-spacing: .02em; }
.screen .div { color: #8fb0e8; }
dl.fields { margin: 5px 0 0; display: grid; grid-template-columns: max-content 1fr; gap: 2px 8px; }
dl.fields dt { font: 700 8.6pt "DejaVu Sans Mono", monospace; color: #1d4fb0; }
dl.fields dd { margin: 0; }
.legend { display: grid; grid-template-columns: 1fr 1fr; gap: 3px 10px; }
.legend div { display: flex; align-items: center; gap: 6px; }
.small { font-size: 8.4pt; color: #5a4a3a; margin: 5px 0 0; }
table { border-collapse: collapse; width: 100%; }
th { text-align: left; font: 700 8.6pt Georgia, serif; color: #7a5a3a; border-bottom: 1px solid #b08a5a; padding: 2px 5px; }
td { padding: 2px 5px; border-bottom: 1px solid #eadfcc; vertical-align: middle; }
td:first-child { font-weight: 700; }
k { display: inline-block; font: 700 8.4pt "DejaVu Sans Mono", monospace; border: 1px solid #8a7a6a; border-bottom-width: 2px;
    border-radius: 3px; padding: 0 4px; background: #fbf8f2; }
code { font: 8.6pt "DejaVu Sans Mono", monospace; background: #f2ebdd; padding: 0 3px; border-radius: 2px; }
.compassbox { display: flex; gap: 10px; align-items: center; margin: 6px 0; padding: 5px 8px; background: #f7efe0; border-radius: 6px; }
.rose { display: grid; grid-template-columns: 30px 34px 30px; grid-template-rows: 30px 30px 30px; place-items: center; flex: none; }
.rose .c { font: 700 7pt sans-serif; color: #7a5a3a; display: flex; align-items: center; justify-content: center; }
ul { margin: 3px 0; padding-left: 16px; }
ul.two { columns: 2; column-gap: 26px; }
ul.two li { break-inside: avoid; }
li { margin: 2px 0; }
footer { margin-top: 8px; border-top: 1px solid #b08a5a; padding-top: 4px; font-size: 8pt; color: #7a5a3a; display: flex; justify-content: space-between; }
.watch { margin-top: 7px; padding: 5px 8px; background: #eef4ff; border-radius: 6px; }
"""


def build(lang):
    tx = TEXT[lang]
    th = load_theme("aetheria", lang)
    s, runes, ph = th["status"], th["runes"], th["phases"]
    houses = th["houses"]
    g = th["guardians"]
    letters = " ".join(g[k][0] for k in ("orc", "skeleton"))
    # an example status bar, built like Game.status() does it
    fields = ["%s: %s" % (s["hero"], houses[0]), "%s: 14/20" % s["hp"],
              "%s: %s 12" % (s["rune"], runes["DEF"]), "%s: %s (14)" % (s["core"], th["compass"][1]),
              "%s: %s/%s" % (s["moons"], ph[2], ph[0]), "%s: %s -" % (s["sigils"], letters),
              "%s: 3" % s["wins"], "%s: %s (12)" % (s["ally"], th["compass"][5])]
    rows = ["%-20s%s" % (fields[i][:18], fields[i + 1][:18]) for i in range(0, 8, 2)]
    msg1 = th["messages"]["pact_made"].format(a=houses[0], b=houses[2])
    msg2 = th["messages"]["sigil"].format(guardian=g["skeleton"], n=2, of=3)
    screen = "\n".join(rows) + '\n<span class="div">' + "-" * 40 + "</span>\n" + msg1 + "\n" + msg2

    hdr_houses = "".join(icon("hero", i, ground=None, cls="sp") for i in (1, 2, 3, 4))
    steps = "".join("<li>%s<span>%s</span></li>" % (icon(n, 1 if n in ("hero_core", "home") else None, cls="big"), t)
                    for n, t in tx["steps"])
    fields_dl = "".join("<dt>%s</dt><dd>%s</dd>" % (a, b) for a, b in tx["fields"])
    legend = "".join("<div>%s<span>%s</span></div>" % (icon(n, slot), t) for n, slot, t in tx["legend"])
    controls = "".join("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % r for r in tx["controls"])
    rose = ('<div class="rose"><span></span><span>%s</span><span></span>'
            '<span>%s</span><span class="c">%s</span><span>%s</span>'
            '<span></span><span>%s</span><span></span></div>') % (
        icon("hero", 1, None), icon("hero", 3, None), "FIRE" if lang == "en" else "FEUER", icon("hero", 4, None), icon("hero", 2, None))
    radio = "".join("<tr><td><k>%d</k></td><td>%s</td><td>%s</td></tr>" % (i + 1, tx["radio_dirs"][i], th["radio"][i])
                    for i in range(4))
    guards = "".join("<tr><td>%s %s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (icon(n), g[n], hp, dmg, loot)
                     for (n, hp, dmg), loot in zip((("orc", 6, 2), ("skeleton", 8, 3), ("dragon", 16, 5)), tx["guard_loot"]))
    li = lambda items: "".join("<li>%s</li>" % x for x in items)

    head = ('<header><div class="houses">%s</div><div><h1>QUEST OF THE FOUR</h1><div class="sub">%s</div></div>'
            '<div class="right">%s</div></header>') % (hdr_houses, tx["tagline"], tx["title"])
    foot = "<footer><span>%s</span><span>%%s</span></footer>" % tx["foot"]
    return """<!doctype html><html lang="%(lang)s"><head><meta charset="utf-8"><title>Quest of the Four - %(title)s</title>
<style>%(css)s</style></head><body>
<section class="page">%(head)s
<h2>%(goal_h)s</h2><ol class="steps">%(steps)s</ol><p class="win">%(win)s</p>
<div class="cols"><div><h2>%(screen_h)s</h2><p style="margin:0 0 5px">%(screen_p)s</p><div class="screen">%(screen)s</div>
<dl class="fields">%(fields)s</dl></div>
<div><h2>%(legend_h)s</h2><div class="legend">%(legend)s</div><p class="small">%(marks)s</p></div></div>
<h2>%(world_h)s</h2><ul class="two">%(world)s</ul>
%(foot1)s</section>
<section class="page">%(head)s
<h2>%(controls_h)s</h2><table><tr><th>%(c0)s</th><th>%(c1)s</th><th>%(c2)s</th></tr>%(controls)s</table>
<div class="compassbox">%(rose)s<div>%(compass)s<p class="small">%(emu)s</p></div></div>
<div class="cols"><div><h2>%(pact_h)s</h2><ul>%(pact)s</ul>
<table><tr><th>%(r0)s</th><th>%(r1)s</th><th>%(r2)s</th></tr>%(radio)s</table></div>
<div><h2>%(guard_h)s</h2><table><tr><th>%(g0)s</th><th>%(g1)s</th><th>%(g2)s</th><th>%(g3)s</th></tr>%(guards)s</table>
<p class="small">%(guard_note)s</p></div></div>
<div class="cols"><div><h2>%(tips_h)s</h2><ul>%(tips)s</ul></div><div><h2>&nbsp;</h2>
<p class="watch">%(watch)s</p><p class="watch" style="background:#f7efe0;font-size:8.4pt;margin-top:4px">%(easy)s</p></div></div>
%(foot2)s</section></body></html>""" % dict(
        lang=lang, title=tx["title"], css=CSS, head=head, goal_h=tx["goal_h"], steps=steps, win=tx["win"],
        screen_h=tx["screen_h"], screen_p=tx["screen_p"], screen=screen, fields=fields_dl,
        legend_h=tx["legend_h"], legend=legend, marks=tx["marks"], foot1=foot % "1 / 2", foot2=foot % "2 / 2",
        controls_h=tx["controls_h"], c0=tx["controls_cols"][0], c1=tx["controls_cols"][1], c2=tx["controls_cols"][2],
        controls=controls, rose=rose, compass=tx["compass"], emu=tx["emu"], pact_h=tx["pact_h"], pact=li(tx["pact"]),
        r0=tx["radio_cols"][0], r1=tx["radio_cols"][1], r2=tx["radio_cols"][2], radio=radio,
        guard_h=tx["guard_h"], g0=tx["guard_cols"][0], g1=tx["guard_cols"][1], g2=tx["guard_cols"][2],
        g3=tx["guard_cols"][3], guards=guards, guard_note=tx["guard_note"], world_h=tx["world_h"], world=li(tx["world"]),
        tips_h=tx["tips_h"], tips=li(tx["tips"]), watch=tx["watch"], easy=tx["easy"])


def main():
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        sys.exit("needs google-chrome or chromium to print the PDF")
    os.makedirs(OUT, exist_ok=True)
    for lang in sys.argv[1:] or ["en", "de"]:
        html = os.path.join(OUT, "quest-handout-%s.html" % lang)
        pdf = os.path.join(OUT, "quest-handout-%s.pdf" % lang)
        with open(html, "w", encoding="utf-8") as f:
            f.write(build(lang))
        with tempfile.TemporaryDirectory() as profile:
            subprocess.run([chrome, "--headless", "--disable-gpu", "--no-first-run", "--user-data-dir=" + profile,
                            "--no-pdf-header-footer", "--print-to-pdf=" + pdf, "file://" + html],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(pdf)


if __name__ == "__main__":
    main()
