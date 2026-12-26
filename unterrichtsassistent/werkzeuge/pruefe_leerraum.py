"""Leerraum in fertigen PDF: Auf keiner Seite außer der letzten bleibt mehr als ein Viertel frei (Lehrkraft 26.12.2026).

Aufruf:  python3 tools/pruefe_leerraum.py ORDNER_ODER_PDF …  [--grenze 25] [--streng]

Den Satz regelt html2pdf.cjs (docs/formatspezifikation.md, 4.14): Felder teilen, Kästen umbrechen, Felder bis 20 % kürzer. Übrig bleiben
Stellen, an denen etwas Unteilbares folgt (Abbildung, Freifläche, hohe Tabellenzeile) oder ein begründeter Umbruch steht
(`.neueseite grund="…"`). Diese Hinweisliste nennt sie, damit man die Reihenfolge im Blatt ändern kann. --streng: Rückgabewert 1 bei Treffern.
"""
import argparse
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DPI = 20
SEITE, RAND = 297, 15      # A4-Höhe und Seitenrand oben/unten in mm


def leer(pdf: Path) -> list[float]:
    """Freier Anteil des Satzspiegels am Ende jeder Seite (0 = voll)."""
    roh = subprocess.run(["pdftoppm", "-r", str(DPI), "-gray", str(pdf)], capture_output=True, check=True).stdout
    erg, i = [], 0
    while i < len(roh):
        kopf = re.match(rb"P5\s+(\d+)\s+(\d+)\s+255\s", roh[i:i + 40])
        b, h = int(kopf[1]), int(kopf[2])
        i += kopf.end()
        zeilen = [roh[i + y * b:i + (y + 1) * b] for y in range(h)]
        i += b * h
        # rechts und links bleibt der Rand außer Betracht
        unten = max((y + 1 for y, z in enumerate(zeilen) if min(z[20:-12]) < 240), default=0)
        erg.append(min(1.0, max(0.0, 1 - (unten / h * SEITE - RAND) / (SEITE - 2 * RAND))))
    return erg


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ziele", nargs="+", type=Path)
    ap.add_argument("--grenze", type=float, default=25, help="höchstens so viel Prozent einer Seite bleiben frei")
    ap.add_argument("--streng", action="store_true")
    a = ap.parse_args(argv)
    pdfs = sorted(p for z in a.ziele for p in (z.rglob("*.pdf") if z.is_dir() else [z]))
    if not pdfs:
        print("Keine PDF gefunden.")
        return 2
    with ThreadPoolExecutor() as ex:
        werte = list(ex.map(leer, pdfs))
    # ein halber Prozentpunkt Spielraum für die grobe Auflösung
    treffer = [(p, i + 1, x) for p, w in zip(pdfs, werte) for i, x in enumerate(w[:-1]) if x * 100 > a.grenze + 0.5]
    for p, seite, x in treffer:
        print(f"{p.name}: Seite {seite} zu {x:.0%} leer")
    print(f"{len(pdfs)} PDF, {sum(map(len, werte))} Seiten: {len(treffer)} Seiten mit mehr als {a.grenze:g} % Leerraum.")
    return 1 if treffer and a.streng else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
