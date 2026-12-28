#!/usr/bin/env python3
"""Material-Index: das Material der internen Website als eine JSON-Datei mit stabilen IDs (Issue #79).

Schnittstelle für den Kursplaner (Repo sborowy/kursplaner): Er kennt das Material nur über diese Datei, nie über Pfade
oder Code dieses Repos. `tools/website.py` schreibt sie als `export/site/material-index.json` (nur interne Website).
Format: docs/datenformate.md, Abschnitt 11. Deterministisch, ohne KI.

IDs (stabil, solange Stufe, UV-Nummer, Stundenbereich bzw. AB-Kennung gleich bleiben):
  Stufe   lehrplan/stufen.yaml `id`                 z. B. q2-gk
  UV      <stufe>/uv<NN>                            z. B. q2-gk/uv06
  Stunde  <uv-id>/std<AA>-<BB> (Dateinamensanfang)  z. B. q2-gk/uv06/std03-04
  Blatt   Kennung des Blatts                        z. B. QGK-UV06-AB06
Links (`seite`, `dok`) sind relativ zur Wurzel der internen Website; der Kursplaner stellt seine Basisadresse davor.
`datei` nennt den Pfad im Repo (Übergang: die Kursdateien verweisen heute noch mit Pfaden auf UV und Stunden).

Aufruf (Repo-Wurzel):  python3 tools/material_index.py [--ausgabe DATEI]   (ohne --ausgabe: auf die Standardausgabe)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import stundenstatus
from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
SCHEMA_VERSION = "1.1"          # Hauptversion ändern, wenn sich Bedeutung oder Pflichtfelder ändern
DATEINAME = "material-index.json"


def _rel(p: Path | None) -> str | None:
    return p.relative_to(ROOT).as_posix() if p else None


def _anker(seite: str) -> str:
    """Seitenbaustein uv-q2-gk-06.html -> Anker der Ein-Seiten-Website #uv-q2-gk-06."""
    return "#" + seite[:-5] if seite.endswith(".html") else seite


def uv_id(stufe_id: str, nr: int) -> str:
    return f"{stufe_id}/uv{nr:02d}"


def stunde_id(uv: str, dateiname: str) -> str:
    m = re.match(r"(std\d+(?:-\d+)?)", dateiname)
    return f"{uv}/{m.group(1) if m else Path(dateiname).stem}"


def stand() -> str | None:
    """Commit, aus dem gebaut wurde (GITHUB_SHA im Workflow, sonst git), oder None."""
    if os.environ.get("GITHUB_SHA"):
        return os.environ["GITHUB_SHA"]
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              check=True).stdout.strip() or None
    except (OSError, subprocess.CalledProcessError):
        return None


def baue(stufen, links) -> dict:
    """Index aus den geladenen Stufen (tools/website.py lade_daten). links: Funktion Blatt -> dict (website.material_links)."""
    blaetter: dict[str, dict] = {}

    def blatt(b) -> str:
        m = links(b)
        if m["kennung"] not in blaetter:
            blaetter[m["kennung"]] = {"id": m["kennung"], "ab": m["ab"], "titel": m["titel"], "status": m["status"],
                                      "dok": m["dok"], "uebung": m["uebung"]["dok"] if m["uebung"] else None,
                                      "datei": m["quelle"]}
        return m["kennung"]

    erg = []
    for st in stufen:
        uvs = []
        for uv in st.uvs:
            uid = uv_id(st.id, uv.nr)
            stunden = []
            for std in uv.stunden:
                stunden.append({"id": stunde_id(uid, std.pfad.name), "stunden": std.stunden, "titel": std.titel,
                                "seite": _anker(std.seite), "datei": _rel(std.pfad),
                                "status": None,      # Stufen entfallen (Kern 0.28.0); Feld bleibt bis Schema 2
                                **{a: a in {b["art"] for b in std.badges} for a in stundenstatus.BADGES},
                                "material": [blatt(b) for b in std.blaetter], "material_fehlt": list(map(str, std.fehlend))})
            uvs.append({"id": uid, "nr": uv.nr, "titel": uv.titel, "seite": _anker(uv.seite), "datei": _rel(uv.pfad),
                        "erfasst": uv.pfad is not None, "stunden": stunden,
                        "material": [blatt(b) for b in uv.blaetter]})
        erg.append({"id": st.id, "name": st.name, "bereich": st.bereich, "niveau": st.niveau,
                    "seite": _anker(st.seite), "uvs": uvs})
    return {"schema_version": SCHEMA_VERSION, "stand": stand(), "fassung": "intern", "stufen": erg,
            "blaetter": dict(sorted(blaetter.items()))}


def pruefe(index: dict) -> list[str]:
    """Strukturprüfung des Index: Pflichtfelder, eindeutige IDs, jedes verwendete Blatt steht unter `blaetter`."""
    fehler = []
    if not str(index.get("schema_version", "")).startswith("1."):
        fehler.append(f"schema_version {index.get('schema_version')!r} statt 1.x")
    ids: set[str] = set()
    for st in index.get("stufen", []):
        for uv in st.get("uvs", []):
            for x in [uv, *uv.get("stunden", [])]:
                for feld in ("id", "titel", "seite"):
                    if not x.get(feld):
                        fehler.append(f"{x.get('id', '?')}: Feld {feld} fehlt")
                if x.get("id") in ids:
                    fehler.append(f"ID doppelt: {x['id']}")
                ids.add(x.get("id"))
                for b in x.get("material", []):
                    if b not in index.get("blaetter", {}):
                        fehler.append(f"{x.get('id')}: Blatt {b} fehlt unter blaetter")
    for k, b in index.get("blaetter", {}).items():
        if k != b.get("id") or not b.get("dok"):
            fehler.append(f"Blatt {k}: id oder dok fehlt")
    return fehler


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ausgabe", type=Path)
    a = ap.parse_args(argv)
    import website  # noqa: E402  (website importiert dieses Modul; hier erst zur Laufzeit)
    stufen, _ = website.lade_daten()
    idx = baue(stufen, website.material_links)
    fehler = pruefe(idx)
    for f in fehler:
        print("FEHLER", f, file=sys.stderr)
    text = json.dumps(idx, ensure_ascii=False, indent=1) + "\n"
    if a.ausgabe:
        a.ausgabe.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
