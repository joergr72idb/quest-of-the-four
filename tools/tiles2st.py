#!/usr/bin/env python3
"""Makes the Atari ST client's tile header from a theme's tiles.txt and theme.json.

    python3 tools/tiles2st.py themes/aetheria > clients/atarist/build/tiles.h

The ST shows 16 colours at once in low resolution: 8 levels per channel on the ST, 16 on the STE
(and TT/Falcon). The header has a palette and a glyph table for each; the client picks one at the
start (the _MCH cookie). The palette:
  0 black (outside the map, text background), 1-4 the house colours (theme.json), 15 white (text),
  5-14 the tiles' own colours - when the theme has more than 10, the least important are merged
  (backgrounds count most: they fill the screen; a colour close to a fixed one simply uses it).
Colours are compared in CIELAB, so a dark grass green stays green instead of turning olive.
Each 16-pixel tile becomes two 8x8 glyphs G_<NAME>_L / G_<NAME>_R, an 8-pixel tile one, G_<NAME>.
A glyph is two masks (X pixels, o pixels, one byte per row) and three colours: background, ink,
ink2 - each a palette index, or C_CLEAR (transparent: the tile under the figure shows) or
C_HOUSE (the colour of the figure's house). The client composes the four bit planes at runtime.
"""
import itertools
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
import tiles as tilesfile  # noqa: E402

FREE = list(range(5, 15))          # palette slots for the tiles' colours
WEIGHT = {"bg": 6, "ink": 2, "ink2": 1}


def lab(rgb):
    """(r, g, b) 0-255 -> CIELAB (D65)"""
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    xyz = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047, 0.2126 * r + 0.7152 * g + 0.0722 * b, \
          (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    f = [t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116 for t in xyz]
    return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])


def de(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def hex_rgb(c):
    v = int(c[1:], 16)
    return v >> 16, (v >> 8) & 255, v & 255


class Levels:
    """colours as the hardware holds them: levels 0..n-1 per channel"""
    def __init__(self, n):
        self.n = n

    def rgb(self, q):
        return tuple(round(v * 255 / (self.n - 1)) for v in q)

    def lab(self, q):
        return lab(self.rgb(q))

    def quant(self, rgb):
        """the level triple closest to rgb, judged by eye (CIELAB), not per channel"""
        want = lab(rgb)
        opts = [sorted({int(c * (self.n - 1) / 255), min(self.n - 1, int(c * (self.n - 1) / 255) + 1)}) for c in rgb]
        return min(itertools.product(*opts), key=lambda q: de(self.lab(q), want))

    def word(self, q):
        if self.n == 8:
            return q[0] << 8 | q[1] << 4 | q[2]
        ste = [(v & 1) << 3 | v >> 1 for v in q]        # the STE keeps the lowest bit in bit 3
        return ste[0] << 8 | ste[1] << 4 | ste[2]


def build(tiles, theme, lv):
    """-> (16 palette words, {tile name: (bg, ink, ink2) as C expressions})

    The 10 free slots are chosen by a small search: the cost of a palette is how far every tile's
    drawn colours are from the theme's (CIELAB), weighted by how much screen they cover, plus a
    penalty where a tile loses a contrast the theme has (ink = background, or two inks become one).
    Candidates are the tiles' colours at the hardware's levels and their neighbours one level away."""
    pal = {0: (0, 0, 0), 15: (lv.n - 1,) * 3}
    for i, c in enumerate(theme["house_colours"][:4]):
        pal[1 + i] = lv.quant(hex_rgb(c))
    fixed = list(pal.items())

    # what each tile wants: (key, theme colour, weight)
    wants = []
    for name, t in tiles.items():
        terrain = 2 if t["bg"].startswith("#") else 1       # terrain fills the map, figures are small
        wants.append((name, [(k, t[k], WEIGHT[k] * (terrain if k != "bg" else 1)) for k in WEIGHT]))
    targets = {c: lab(hex_rgb(c)) for _, ks in wants for _, c, _ in ks if c.startswith("#")}

    cand = set()
    for c in targets:
        q = lv.quant(hex_rgb(c))
        cand |= {tuple(min(lv.n - 1, max(0, v + d)) for v, d in zip(q, s))
                 for s in itertools.product((-1, 0, 1), repeat=3)}
    cand -= {q for _, q in fixed}
    cand = sorted(cand)
    clab = {q: lv.lab(q) for q in cand}
    clab.update({q: lv.lab(q) for _, q in fixed})

    dcache = {(c, q): de(l, want) for c, want in targets.items() for q, l in clab.items()}

    def assign(pal):
        """-> (cost, {tile: (bg, ink, ink2)}) for a palette {index: levels}"""
        dist = {c: sorted((dcache[c, q], k) for k, q in pal.items()) for c in targets}

        def pick(c, avoid):
            for d, k in dist[c]:
                if k not in avoid:
                    return k, d
        cost, out = 0.0, {}
        for name, ks in wants:
            got = {}
            bgc = ks[0][1]
            for k, c, w in ks:
                if c == "-":
                    got[k] = "C_CLEAR"
                    continue
                if c == "*":
                    got[k] = "C_HOUSE"
                    continue
                avoid = set()
                if k != "bg" and isinstance(got["bg"], int):
                    avoid.add(got["bg"])                    # never ink on its own background
                idx, d = pick(c, avoid)
                if k == "ink2" and isinstance(got["ink"], int) and idx == got["ink"] and c != ks[1][1]:
                    alt, d2 = pick(c, avoid | {idx})        # the theme has two inks: keep them apart
                    if d2 < 20:
                        idx, d = alt, d2
                    else:
                        cost += 8 * w                       # a lost contrast
                got[k] = idx
                cost += d * w
                if k != "bg" and isinstance(got["bg"], int):
                    # keep the contrast to the background: a tile that fades into it is worse
                    # than one a little off in colour
                    lost = de(targets[c], targets[bgc]) - de(clab[pal[idx]], clab[pal[got["bg"]]])
                    cost += max(0.0, lost) * w
            out[name] = (got["bg"], got["ink"], got["ink2"])
        return cost, out

    # greedy: fill the slots one by one with the best candidate, then swap until nothing improves
    chosen = []
    base = dict(fixed)
    for slot in FREE:
        best = min(cand, key=lambda q: assign({**base, slot: q})[0] if q not in chosen else 1e18)
        chosen.append(best)
        base[slot] = best
    cost = assign(base)[0]
    improved = True
    while improved:
        improved = False
        for slot in FREE:
            for q in cand:
                if q in base.values():
                    continue
                trial = {**base, slot: q}
                c = assign(trial)[0]
                if c < cost - 1e-9:
                    base, cost, improved = trial, c, True
    _, cols = assign(base)
    cols = {n: tuple(str(v) for v in c) for n, c in cols.items()}
    return [lv.word(base[i]) for i in range(16)], cols


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    theme_dir = sys.argv[1]
    tiles = tilesfile.parse(os.path.join(theme_dir, "tiles.txt"))
    theme = json.load(open(os.path.join(theme_dir, "theme.json"), encoding="utf-8"))
    st_pal, st_cols = build(tiles, theme, Levels(8))
    ste_pal, ste_cols = build(tiles, theme, Levels(16))

    glyphs, defines = [], []
    for name, t in tiles.items():
        halves = [("", 0)] if t["width"] == 8 else [("_L", 0), ("_R", 8)]
        for suffix, x0 in halves:
            xm = [int("".join("1" if c == "X" else "0" for c in r[x0:x0 + 8]), 2) for r in t["rows"]]
            om = [int("".join("1" if c == "o" else "0" for c in r[x0:x0 + 8]), 2) for r in t["rows"]]
            defines.append("#define G_%s%s %d" % (name.upper(), suffix, len(glyphs)))
            glyphs.append((name, suffix, xm, om))

    out = ["/* made by tools/tiles2st.py from %s - do not edit */" % theme_dir,
           "#define C_CLEAR 0xFF", "#define C_HOUSE 0xFE", "#define NGLYPHS %d" % len(glyphs), ""]
    out += defines + [""]
    out.append("struct glyph { unsigned char x[8], o[8], bg, ink, ink2; };")
    for tag, pal, cols in (("st", st_pal, st_cols), ("ste", ste_pal, ste_cols)):
        out.append("static const unsigned short %s_palette[16] = {" % tag)
        out.append("    " + ", ".join("0x%03X" % w for w in pal))
        out.append("};")
        out.append("static const struct glyph %s_glyphs[NGLYPHS] = {" % tag)
        for name, suffix, xm, om in glyphs:
            out.append("    { {%s}, {%s}, %s, %s, %s },   /* %s */" % (
                ",".join("0x%02X" % v for v in xm), ",".join("0x%02X" % v for v in om), *cols[name], name + suffix))
        out.append("};")
    print("\n".join(out))


if __name__ == "__main__":
    main()
