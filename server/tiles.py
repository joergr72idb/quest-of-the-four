"""Reads a theme's tiles.txt (format: see the head of themes/aetheria/tiles.txt)."""


def parse(path):
    """Returns {name: {"width", "bg", "ink", "ink2", "rows"}} in file order."""
    tiles, cur = {}, None
    with open(path, encoding="ascii") as f:
        for n, line in enumerate(f, 1):
            line = line.rstrip("\n")
            if line.startswith("#") or (not line.strip() and cur is None):
                continue
            if line.startswith("="):
                parts = line[1:].split()
                if len(parts) != 5 or parts[1] not in ("8", "16"):
                    raise ValueError("%s:%d: header must be '= name 8|16 bg ink ink2'" % (path, n))
                name, width, bg, ink, ink2 = parts
                cur = tiles[name] = {"width": int(width), "bg": bg, "ink": ink, "ink2": ink2, "rows": []}
                continue
            if not line.strip():
                continue
            if cur is None or len(cur["rows"]) == 8:
                raise ValueError("%s:%d: pixel row outside a tile" % (path, n))
            if len(line) != cur["width"] or set(line) - set(".Xo"):
                raise ValueError("%s:%d: row must be %d of . X o" % (path, n, cur["width"]))
            cur["rows"].append(line)
    for name, t in tiles.items():
        if len(t["rows"]) != 8:
            raise ValueError("%s: tile %s has %d rows, needs 8" % (path, name, len(t["rows"])))
    return tiles
