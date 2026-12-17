#!/usr/bin/env python3
"""The CPC's text screen as plain text, read from a screenshot of CPCSyntaxError (make shot).

    cpctext.py SHOT.png ROM OUT.txt

The CPC has no text screen in memory: text is pixels. So every character cell of the screenshot
is compared with the character matrices of the firmware ROM (ROM = the OS ROM, its font at &3800:
8 bytes a character, top row first - firmware manual p.50, TXT GET MATRIX). The screenshot is
pixel-exact in size: a scan line is 2 rows, a pixel 1 (mode 2), 2 (mode 1)
or 4 (mode 0) columns wide; the screen starts at row 78 and near column 64 (the firmware's standard
CRTC setting). Modes 2, 1 and 0 are tried at columns 60-68; the one with the most exact matches is
taken, then each cell is the font character it matches, or the nearest one within NEAR pixels.

Each cell is split into its darker and brighter pixels (the middle of each pixel: the emulator
blends some colours at the pixel edges); it is a character when that shape (or the inverted one:
PAPER and PEN swapped) is one of the font's, a space when it has one colour, else '#'. Characters the
program redefined (SYMBOL) come out as '#'. Like the C64 kit's shot.txt: plain ASCII, inverse
characters as normal ones, no spaces at the line ends.
"""
import struct
import sys
import zlib

X0, Y0 = 64, 78                     # the screen's top left corner in the screenshot
ROWS_PER_LINE = 2
ALL = (1 << 64) - 1
NEAR = 4                            # differing pixels a shape may have and still be a character
MODES = {2: (80, 1), 1: (40, 2), 0: (20, 4)}   # mode: (characters per line, columns per pixel)


def read_png(path):
    """RGB(A) PNG, 8 bits per channel -> (width, height, rows of (r, g, b) tuples)."""
    data = open(path, "rb").read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        sys.exit(f"cpctext: {path} is no PNG")
    pos, idat = 8, b""
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + n]
        pos += 12 + n
        if kind == b"IHDR":
            w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", chunk)
            if depth != 8 or ctype not in (2, 6) or interlace:
                sys.exit(f"cpctext: {path}: only 8-bit RGB/RGBA PNGs without interlacing")
        elif kind == b"IDAT":
            idat += chunk
    raw = zlib.decompress(idat)
    bpp = 3 if ctype == 2 else 4
    stride = w * bpp
    rows, prev, p = [], bytearray(stride), 0
    for _ in range(h):
        f = raw[p]
        line = bytearray(raw[p + 1:p + 1 + stride])
        p += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            if f == 1:
                line[x] = (line[x] + a) & 255
            elif f == 2:
                line[x] = (line[x] + b) & 255
            elif f == 3:
                line[x] = (line[x] + ((a + b) >> 1)) & 255
            elif f == 4:
                c = prev[x - bpp] if x >= bpp else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append([bytes(line[x:x + 3]) for x in range(0, stride, bpp)])
        prev = line
    return w, h, rows


def luma(p):
    return 0.3 * p[0] + 0.59 * p[1] + 0.11 * p[2]


def font_table(rom):
    """Shape (64 bits, top row first) -> character, for the printable ASCII characters."""
    table = {}
    for code in range(126, 31, -1):             # lower codes win when two shapes are the same
        shape = int.from_bytes(rom[0x3800 + 8 * code:0x3808 + 8 * code], "big")
        if shape:
            table[shape] = chr(code)
    return table


def cell_shape(lum, x0, y0, step):
    """The cell's 8x8 shape (64 bits, top row first, 1 = brighter half), or None for one colour."""
    vals = [lum[y0 + r * ROWS_PER_LINE][x0 + c * step + step // 2] for r in range(8) for c in range(8)]
    lo, hi = min(vals), max(vals)
    if hi - lo < 24:
        return None
    mid = (lo + hi) / 2
    shape = 0
    for v in vals:
        shape = shape << 1 | (v > mid)
    return shape


def nearest(shape, glyphs):
    """The font character nearest to the shape (or to the inverted shape), within NEAR pixels."""
    best, ch = NEAR + 1, None
    for g, c in glyphs:
        d = min(bin(shape ^ g).count("1"), bin(shape ^ ALL ^ g).count("1"))
        if d < best:
            best, ch = d, c
    return ch


def grid(w, h, mode, x0):
    cols, step = MODES[mode]
    cw, chh = 8 * step, 8 * ROWS_PER_LINE
    return [[(x0 + cx * cw, Y0 + cy * chh) for cx in range(cols) if x0 + (cx + 1) * cw <= w]
            for cy in range((h - Y0) // chh)]


def read_screen(rows, w, h, rom):
    lum = [[luma(p) for p in row] for row in rows]
    table = font_table(rom)
    glyphs = list(table.items())
    # where is the grid? Each mode at a few columns around X0, the one with most exact matches
    # (the emulator blends pixel edges, mode 2's most: its characters can sit a column off)
    score, mode, x0 = max((sum((cell_shape(lum, x, y, MODES[m][1]) or 0) in table
                               for line in grid(w, h, m, xs) for x, y in line), m, xs)
                          for m in MODES for xs in range(X0 - 4, X0 + 5))
    lines = []
    for line in grid(w, h, mode, x0):
        text = ""
        for x, y in line:
            shape = cell_shape(lum, x, y, MODES[mode][1])
            if shape is None:
                text += " "
            else:
                text += table.get(shape) or table.get(shape ^ ALL) or nearest(shape, glyphs) or "#"
        lines.append(text.rstrip())
    while lines and not lines[-1]:
        lines.pop()
    return lines


def main():
    if len(sys.argv) != 4:
        sys.exit("usage: cpctext.py SHOT.png ROM OUT.txt")
    w, h, rows = read_png(sys.argv[1])
    rom = open(sys.argv[2], "rb").read()
    if len(rom) != 16384:
        sys.exit(f"cpctext: {sys.argv[2]}: not a 16 KB ROM")
    lines = read_screen(rows, w, h, rom)
    with open(sys.argv[3], "w") as f:
        f.write("".join(l + "\n" for l in lines))


if __name__ == "__main__":
    main()
