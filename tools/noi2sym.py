#!/usr/bin/env python3
"""SDCC's linker symbols (.noi: "DEF _main 0x40EB") -> a symbol file for CPCSyntaxError's debugger
("_main EQU &40EB"), so breakpoints, disassembly and the MCP tools can use C function names.

    noi2sym.py build/fnhello.noi build/fnhello.sym

Lengths (l__*) and the absolute area (.__.ABS.) are left out: they are sizes, not addresses.
"""
import sys


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    out = []
    with open(sys.argv[1]) as f:
        for line in f:
            parts = line.split()
            if len(parts) != 3 or parts[0] != "DEF":
                continue
            name, value = parts[1], parts[2]
            if name.startswith(("l__", ".__")):
                continue
            out.append(f"{name} EQU &{int(value, 0) & 0xFFFF:04X}\n")
    with open(sys.argv[2], "w") as f:
        f.writelines(out)


if __name__ == "__main__":
    main()
