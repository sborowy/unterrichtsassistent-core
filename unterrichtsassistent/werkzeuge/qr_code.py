#!/usr/bin/env python3
"""QR-Code als SVG erzeugen (deterministisch, ohne KI): python3 tools/qr_code.py <URL> <Ziel.svg> [--titel TEXT]

Fachneutral: Link und Ziel kommen als Argumente. Fehlerkorrektur M, Rand 4 Module (Norm), schwarz auf weiß,
damit der Code auch im Dunkelmodus und im Druck lesbar bleibt.
"""
import argparse
import sys

import segno


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("url")
    a.add_argument("ziel")
    a.add_argument("--titel", default="QR-Code")
    o = a.parse_args(argv)
    if not o.url.startswith("https://"):
        print("Fehler: nur https-Links", file=sys.stderr)
        return 1
    qr = segno.make(o.url, error="m", micro=False)
    qr.save(o.ziel, kind="svg", scale=4, border=4, dark="#000000", light="#ffffff", title=o.titel, xmldecl=False, svgns=True)
    print(f"OK {o.ziel}: Version {qr.version}, {qr.symbol_size(scale=1, border=4)[0]} Module")
    return 0


if __name__ == "__main__":
    sys.exit(main())
