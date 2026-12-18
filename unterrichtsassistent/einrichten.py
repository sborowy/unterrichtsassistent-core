"""Fach-Repo auf das Paket unterrichtsassistent einrichten bzw. prüfen.

    python3 -m unterrichtsassistent einrichten            # im Fach-Repo (Wurzel mit fach.yaml)
    python3 -m unterrichtsassistent einrichten --pruefe   # nur prüfen (Exit 1 bei Abweichung; für die CI)

Schreibt für jedes Kernwerkzeug eine kleine Weiterleitung unter tools/ (tools/website.py, tools/export.sh,
tools/html2pdf.cjs, tools/diagramme/zeichnen.py …), damit die gewohnten Aufrufe bleiben. Eine Datei unter tools/,
die keine Weiterleitung ist, wird nur ersetzt, wenn sie eine unveränderte Kopie aus der alten Einbindung ist
(kern.yaml, Kern 0.1.x); sonst bricht das Skript mit einer Meldung ab (Namensgleichheit mit einem Fachwerkzeug).
Übernimmt außerdem den Umstieg von der Kopie (kern.yaml): entfernt die unveränderten Kopien von filter/, site/, docs/,
styles/, deploy/ und tools/, dazu kern.yaml, tools/kern.py und tests/kern/. Geänderte Kopien bleiben und werden gemeldet.
"""
import argparse
import hashlib
import shutil
import sys
from pathlib import Path

import yaml

from unterrichtsassistent import KERN, WERKZEUGE, __version__

MARKE = "unterrichtsassistent: Weiterleitung"

PY = f'''#!/usr/bin/env python3
# {MARKE} auf das Kernwerkzeug {{name}} (Paket unterrichtsassistent, sborowy/unterrichtsassistent-core).
# Nicht von Hand ändern: erzeugt von python3 -m unterrichtsassistent einrichten.
import os
import sys
from pathlib import Path

os.environ.setdefault("UA_FACH", str(Path(__file__).resolve().parents[{{tiefe}}]))
try:
    import unterrichtsassistent
except ImportError:
    sys.exit("Paket unterrichtsassistent fehlt: pip install -r requirements.txt (oder pip install -e ../unterrichtsassistent-core)")
unterrichtsassistent.weiterleiten(__name__, "{{name}}")
'''

SH = f'''#!/usr/bin/env bash
# {MARKE} auf das Kernwerkzeug {{name}} (Paket unterrichtsassistent, sborowy/unterrichtsassistent-core).
# Nicht von Hand ändern: erzeugt von python3 -m unterrichtsassistent einrichten.
set -euo pipefail
export UA_FACH="${{{{UA_FACH:-$(cd "$(dirname "${{{{BASH_SOURCE[0]}}}}")/{{hoch}}" && pwd)}}}}"
exec bash "$(python3 -m unterrichtsassistent pfad {{name}})" "$@"
'''

CJS = f'''// {MARKE} auf das Kernwerkzeug {{name}} (Paket unterrichtsassistent, sborowy/unterrichtsassistent-core).
// Nicht von Hand ändern: erzeugt von python3 -m unterrichtsassistent einrichten.
const path = require('path');
process.env.UA_FACH = process.env.UA_FACH || path.resolve(__dirname, '{{hoch}}');
const ziel = require('child_process').execFileSync('python3', ['-m', 'unterrichtsassistent', 'pfad', '{{name}}'],
  {{{{ encoding: 'utf8' }}}}).trim();
require(ziel);
'''

ALTE_ORDNER = ("filter/", "site/", "styles/", "deploy/", "tools/", "docs/")   # docs/: Kerndoku liegt jetzt im Paket (docs/)


def werkzeuge() -> list[str]:
    """Namen relativ zu werkzeuge/, z. B. website.py, export.sh, diagramme/zeichnen.py."""
    erg = []
    for p in sorted(WERKZEUGE.rglob("*")):
        if p.is_file() and p.suffix in (".py", ".sh", ".cjs") and p.name != "pfade.py" and "__pycache__" not in p.parts:
            erg.append(p.relative_to(WERKZEUGE).as_posix())
    return erg


def inhalt(rel: str) -> str:
    tiefe = rel.count("/") + 1                      # tools/x.py → 1, tools/diagramme/x.py → 2
    hoch = "/".join([".."] * tiefe)
    name = rel[:-3] if rel.endswith(".py") else rel
    vorlage = PY if rel.endswith(".py") else SH if rel.endswith(".sh") else CJS
    return vorlage.format(name=name, tiefe=tiefe, hoch=hoch)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pruefe", action="store_true", help="nur prüfen, nichts schreiben")
    ap.add_argument("--ziel", type=Path, default=Path.cwd(), help="Fach-Repo (Standard: Arbeitsverzeichnis)")
    a = ap.parse_args(argv if argv is not None else sys.argv[1:])
    root = a.ziel.resolve()
    if not (root / "fach.yaml").is_file():
        print(f"FEHLER: {root} hat keine fach.yaml (kein Fach-Repo)", file=sys.stderr)
        return 2
    alt = {}
    if (root / "kern.yaml").is_file():
        alt = (yaml.safe_load((root / "kern.yaml").read_text(encoding="utf-8")) or {}).get("dateien") or {}
    fehler, neu, entfernt, geaendert = [], [], [], []

    for rel in werkzeuge():
        ziel = root / "tools" / rel
        soll = inhalt(rel)
        if ziel.is_file():
            text = ziel.read_text(encoding="utf-8", errors="replace")
            if text == soll:
                continue
            ist_alt = alt.get(f"tools/{rel}") == sha(ziel)
            if MARKE not in text and not ist_alt:
                fehler.append(f"tools/{rel} ist kein Kernwerkzeug (gleicher Name im Kern); umbenennen oder entfernen")
                continue
        neu.append(f"tools/{rel}")
        if not a.pruefe:
            ziel.parent.mkdir(parents=True, exist_ok=True)
            ziel.write_text(soll, encoding="utf-8")
            if not rel.endswith(".cjs"):
                ziel.chmod(0o755)

    # Umstieg von der Kopie: unveränderte Kopien außerhalb der Weiterleitungen entfernen
    for rel, h in sorted(alt.items()):
        p = root / rel
        if rel.startswith("tools/") and rel[len("tools/"):] in werkzeuge():
            continue                                  # jetzt Weiterleitung (oben)
        if not p.is_file() or not rel.startswith(ALTE_ORDNER):
            continue
        if sha(p) != h:
            geaendert.append(rel)
            continue
        entfernt.append(rel)
        if not a.pruefe:
            p.unlink()
    for rel in ("kern.yaml", "tools/kern.py", "tests/kern"):
        p = root / rel
        if p.exists():
            entfernt.append(rel)
            if not a.pruefe:
                shutil.rmtree(p) if p.is_dir() else p.unlink()
    if not a.pruefe:                                  # leer gewordene Ordner der alten Kopie
        for ordner in sorted({(root / r).parent for r in entfernt}, key=lambda x: -len(x.parts)):
            while ordner != root and ordner.is_dir() and not any(ordner.iterdir()):
                ordner.rmdir()
                ordner = ordner.parent

    for f in fehler:
        print("FEHLER:", f)
    for g in geaendert:
        print(f"HINWEIS: {g} weicht von der alten Kern-Kopie ab und bleibt; Änderung in den Kern übernehmen, dann löschen")
    wort = "fehlt/veraltet" if a.pruefe else "geschrieben"
    for n in neu:
        print(f"Weiterleitung {wort}: {n}")
    for e in entfernt:
        print(f"{'zu entfernen' if a.pruefe else 'entfernt'}: {e}")
    print(f"Kern {__version__} ({KERN}): {len(werkzeuge())} Werkzeuge, "
          f"{len(neu)} Weiterleitungen {wort}, {len(entfernt)} alte Dateien {'zu entfernen' if a.pruefe else 'entfernt'}")
    if fehler or (a.pruefe and (neu or entfernt or geaendert)):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
