#!/usr/bin/env python3
"""Makes the Atari ST client's tile header from a theme's tiles.txt and theme.json.

    python3 tools/tiles2st.py themes/aetheria > clients/atarist/build/tiles.h

The ST shows 16 colours at once (low resolution, 3 bits per channel). The palette:
  0 black (outside the map, text background), 1-4 the house colours (theme.json), 15 white (text),
  5-14 the tiles' own colours - when the theme has more than 10, the closest ones are merged.
Each 16-pixel tile becomes two 8x8 glyphs G_<NAME>_L / G_<NAME>_R, an 8-pixel tile one, G_<NAME>.
A glyph is two masks (X pixels, o pixels, one byte per row) and three colours: background, ink,
ink2 - each a palette index, or C_CLEAR (transparent: the tile under the figure shows) or
C_HOUSE (the colour of the figure's house). The client composes the four bit planes at runtime.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
import tiles as tilesfile  # noqa: E402

FREE = list(range(5, 15))          # palette slots for the tiles' colours


def st_rgb(hexcol):
    """#rrggbb -> (r, g, b) in 0-7, as the ST's palette holds it"""
    v = int(hexcol[1:], 16)
    return ((v >> 16) * 7 + 127) // 255, (((v >> 8) & 255) * 7 + 127) // 255, ((v & 255) * 7 + 127) // 255


def dist(a, b):
    return 3 * (a[0] - b[0]) ** 2 + 4 * (a[1] - b[1]) ** 2 + 2 * (a[2] - b[2]) ** 2


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    theme_dir = sys.argv[1]
    tiles = tilesfile.parse(os.path.join(theme_dir, "tiles.txt"))
    theme = json.load(open(os.path.join(theme_dir, "theme.json"), encoding="utf-8"))

    pal = {0: (0, 0, 0), 15: (7, 7, 7)}
    for i, c in enumerate(theme["house_colours"][:4]):
        pal[1 + i] = st_rgb(c)

    # the tiles' colours, most used first; merge the closest pair until they fit
    count = {}
    for t in tiles.values():
        for c in (t["bg"], t["ink"], t["ink2"]):
            if c.startswith("#"):
                count[st_rgb(c)] = count.get(st_rgb(c), 0) + 1
    fixed = list(pal.values())
    colours = [c for c in sorted(count, key=lambda c: -count[c]) if min(dist(c, f) for f in fixed) > 0]
    while len(colours) > len(FREE):
        best = min(((dist(a, b), i, j) for i, a in enumerate(colours) for j, b in enumerate(colours) if i < j))
        _, i, j = best
        a, b = colours[i], colours[j]
        na, nb = count.pop(a), count.pop(b)
        n = na + nb
        merged = tuple(round((x * na + y * nb) / n) for x, y in zip(a, b))   # weighted by use
        rest = [c for k, c in enumerate(colours) if k not in (i, j)]
        if merged in rest:                  # the mix is an existing colour: join it
            count[merged] += n
        else:
            count[merged] = n
            rest.append(merged)
        colours = rest
    for slot, c in zip(FREE, colours):
        pal[slot] = c

    def index(c, avoid=()):
        """palette index for c; never one in avoid (so the ink stays visible on its background)"""
        if c == "-":
            return "C_CLEAR"
        if c == "*":
            return "C_HOUSE"
        rgb = st_rgb(c)
        return str(min((k for k in pal if str(k) not in avoid), key=lambda k: dist(pal[k], rgb)))

    glyphs, defines = [], []
    for name, t in tiles.items():
        # with 8 levels per channel the theme's dark greens and browns fall together: a forest
        # would be dark green on the same dark green. Ink and ink2 take the nearest colour that
        # differs from the background (and ink2 from ink, when the theme has them different).
        bg = index(t["bg"])
        ink = index(t["ink"], (bg,))
        ink2 = index(t["ink2"], (bg,) if t["ink2"] == t["ink"] else (bg, ink))
        t["idx"] = (bg, ink, ink2)
        halves = [("", 0)] if t["width"] == 8 else [("_L", 0), ("_R", 8)]
        for suffix, x0 in halves:
            xm = [int("".join("1" if c == "X" else "0" for c in r[x0:x0 + 8]), 2) for r in t["rows"]]
            om = [int("".join("1" if c == "o" else "0" for c in r[x0:x0 + 8]), 2) for r in t["rows"]]
            defines.append("#define G_%s%s %d" % (name.upper(), suffix, len(glyphs)))
            glyphs.append((name + suffix, xm, om) + t["idx"])

    out = ["/* made by tools/tiles2st.py from %s - do not edit */" % theme_dir,
           "#define C_CLEAR 0xFF", "#define C_HOUSE 0xFE", "#define NGLYPHS %d" % len(glyphs), ""]
    out += defines + [""]
    out.append("static const unsigned short st_palette[16] = {")
    out.append("    " + ", ".join("0x%03X" % (pal[i][0] << 8 | pal[i][1] << 4 | pal[i][2]) for i in range(16)))
    out.append("};")
    out.append("struct glyph { unsigned char x[8], o[8], bg, ink, ink2; };")
    out.append("static const struct glyph glyphs[NGLYPHS] = {")
    for name, xm, om, bg, ink, ink2 in glyphs:
        out.append("    { {%s}, {%s}, %s, %s, %s },   /* %s */" % (
            ",".join("0x%02X" % v for v in xm), ",".join("0x%02X" % v for v in om), bg, ink, ink2, name))
    out.append("};")
    print("\n".join(out))


if __name__ == "__main__":
    main()
