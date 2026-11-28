#!/usr/bin/env python3
"""Makes the Atari client's font header from a theme's tiles.txt.

    python3 tools/tiles2atari.py themes/aetheria/tiles.txt > clients/atari/build/tiles.h

Each 16-pixel tile becomes two characters, G_<NAME>_L and G_<NAME>_R; an 8-pixel tile one
character, G_<NAME>. Identical halves share a character. The characters take the internal
codes 0x40-0x5F (ATASCII's control graphics, which the client never prints as text).
The Atari text screen has one colour: X and o are both ink.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
import tiles as tilesfile  # noqa: E402

FIRST, LAST = 0x40, 0x5F


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    tiles = tilesfile.parse(sys.argv[1])
    codes, glyphs, defines = {}, [], []

    def code_for(rows):
        data = tuple(int("".join("0" if c == "." else "1" for c in r), 2) for r in rows)
        if data not in codes:
            if FIRST + len(glyphs) > LAST:
                sys.exit("too many characters: only %d fit (0x%02X-0x%02X)" % (LAST - FIRST + 1, FIRST, LAST))
            codes[data] = FIRST + len(glyphs)
            glyphs.append(data)
        return codes[data]

    for name, t in tiles.items():
        n = name.upper()
        if t["width"] == 8:
            defines.append((n, code_for(t["rows"])))
        else:
            defines.append((n + "_L", code_for([r[:8] for r in t["rows"]])))
            defines.append((n + "_R", code_for([r[8:] for r in t["rows"]])))

    out = ["/* generated from %s by tools/tiles2atari.py - do not edit */"
           % os.path.relpath(sys.argv[1], os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")),
           "#define GLYPH_FIRST 0x%02X" % FIRST,
           "#define NGLYPHS %d" % len(glyphs)]
    out += ["#define G_%s 0x%02X" % d for d in defines]
    out.append("static const unsigned char glyphs[NGLYPHS][8] = {")
    for i, data in enumerate(glyphs):
        out.append("    { %s },     /* 0x%02X */" % (", ".join("0x%02X" % b for b in data), FIRST + i))
    out.append("};")
    print("\n".join(out))


if __name__ == "__main__":
    main()
