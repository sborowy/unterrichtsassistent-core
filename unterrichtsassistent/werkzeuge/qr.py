#!/usr/bin/env python3
"""QR-Code als SVG für Arbeitsblätter (Link zu Simulation, Internetseite usw.).

Aufruf (Repo-Wurzel):  python3 tools/qr.py <url> <ziel.svg>
Deterministisch, ohne KI: gleiche URL ergibt dieselbe Datei (Fehlerkorrektur M,
Ruhezone 4 Module, schwarz auf weiß, ohne XML-Deklaration). Einbinden im Blatt z. B.
`![](img/qr_name.svg){width=30mm}` mit dem Link als Text daneben.
Benötigt das Paket `segno` (requirements.txt).
"""
import sys

import segno


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    url, ziel = argv
    qr = segno.make(url, error="m", boost_error=False, micro=False)
    qr.save(ziel, kind="svg", scale=1, border=4, xmldecl=False, svgns=True,
            title=url, dark="#000", light="#fff")
    print(f"OK {ziel} (Version {qr.version}, {qr.symbol_size(border=4)[0]} Module)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
