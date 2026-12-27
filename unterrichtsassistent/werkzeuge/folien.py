#!/usr/bin/env python3
"""Einstiegsfolien der Arbeitsblätter als PDF mit eigener Viewer-Seite (Link „Einstiegsfolien (PDF)“ auf der Stundenseite).

Quelle ist das Blatt selbst: Jede gezeichnete Folie `…/img/projektion/<name>.svg` mit „einstieg“ im Namen, die im Blatt
genannt wird (Verlaufsplan, Lehrkraft-Kasten, Einbindung), gehört dazu, in der Reihenfolge der ersten Nennung. Ein eigenes
Feld gibt es nicht. Noch nicht gezeichnete Folien (Abbildungs-Todo) fehlen, bis die Datei da ist.

  baue(blaetter, material_dir, dok_dir, env)   material/<exportname>_Folien.pdf und dok/<exportname>_Folien.html
  python3 tools/folien.py --pruefe             Einstiegsfolien, die kein Blatt nennt (sie wären nirgends verlinkt)

Die PDF druckt Chromium aus den SVG (folien2pdf.cjs), eine Seite 16:9 je Folie; Stempel <exportname>_Folien.quelle.
docs/datenformate.md, Abschnitt 18. Deterministisch, ohne KI."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dokumente  # noqa: E402
from pfade import KERN, ROOT  # noqa: E402

ZUSATZ = "_Folien"
SKRIPT = KERN / "werkzeuge" / "folien2pdf.cjs"
NENNUNG = re.compile(r"((?:\.\./)*(?:[\w-]+/)*img/projektion/[\w-]*einstieg[\w-]*)")
# Beschreibungen noch zu zeichnender Bilder nennen auch fremde Folien (als Stilvorbild)
TODO = re.compile(r"^(:{3,}) *\{[^}\n]*abbildung-todo.*?^\1 *$", re.S | re.M)


def folien(pfad: Path) -> list[Path]:
    """Gezeichnete Einstiegsfolien (SVG) eines Blatts in der Reihenfolge der ersten Nennung."""
    erg = []
    for m in NENNUNG.finditer(TODO.sub("", pfad.read_text(encoding="utf-8"))):
        svg = (pfad.parent / f"{m.group(1)}.svg").resolve()
        if svg.is_file() and svg not in erg:
            erg.append(svg)
    return erg


def link(blatt) -> dict | None:
    """Für die Stundenseite: {dok, titel}, None ohne gezeichnete Einstiegsfolie."""
    n = len(folien(blatt.pfad)) if blatt.pfad.is_file() else 0
    return {"dok": f"dok/{blatt.export}{ZUSATZ}.html", "titel": titel(n)} if n else None


def titel(anzahl: int) -> str:
    return "Einstiegsfolie" if anzahl == 1 else "Einstiegsfolien"


def baue_pdfs(blaetter, material_dir: Path) -> int:
    """PDF je Blatt mit Folien; nur neu, wenn sich Folien oder Skript geändert haben. Liefert die Zahl der neuen PDFs."""
    auftraege, stempel = [], {}
    for b in blaetter:
        liste = folien(b.pfad)
        pdf = material_dir / f"{b.export}{ZUSATZ}.pdf"
        quelle = pdf.with_suffix(".quelle")
        if not liste:                       # Folie entfernt: alte Dateien aus dem Zwischenspeicher nehmen
            pdf.unlink(missing_ok=True)
            quelle.unlink(missing_ok=True)
            continue
        h = hashlib.sha256(SKRIPT.read_bytes())
        for f in liste:
            h.update(hashlib.sha256(f.read_bytes()).digest())
        if pdf.exists() and quelle.exists() and quelle.read_text() == h.hexdigest():
            continue
        auftraege.append({"pdf": str(pdf), "folien": [str(f) for f in liste]})
        stempel[quelle] = h.hexdigest()
    if auftraege:
        subprocess.run(["node", str(SKRIPT)], input=json.dumps(auftraege), text=True, cwd=ROOT, check=True)
        for quelle, h in stempel.items():
            quelle.write_text(h)
    return len(auftraege)


def baue(blaetter, material_dir: Path, dok_dir: Path, env, mit_material: bool = True) -> int:
    """PDFs (nur mit_material) und Viewer-Seiten; nach dokumente.baue_dokumente aufrufen (leert dok_dir)."""
    if mit_material:
        baue_pdfs(blaetter, material_dir)
    n = 0
    for b in blaetter:
        liste = folien(b.pfad)
        if not liste:
            continue
        name = f"{b.export}{ZUSATZ}"
        pdf = material_dir / f"{name}.pdf"
        adresse = f"../{material_dir.name}/{name}.pdf" if pdf.exists() else ""
        kennung = dokumente.blatt_kennung(b)
        art = titel(len(liste))
        dokumente._schreibe(
            env, dok_dir, name, titel=b.titel, kennung=" · ".join(x for x in (kennung, art) if x), kurz=b.ab,
            status="", status_kurz="", status_titel="", klp_hinweis="", fassung="folien",
            seiten=dokumente.seiten(pdf), pdf=adresse, docx=None, kurzlink=None,
            fassungen=[{"fassung": "folien", "titel": art, "pdf": adresse, "docx": None, "aktuell": True}],
            referenzen=[{"art": "sonstiges", "titel": "Zum Arbeitsblatt", "eintraege": [
                {"titel": f"{kennung or b.ab} {b.titel}".strip(), "href": f"{b.export}.html", "extern": False,
                 "hinweis": "", "ort": ""}]}],
            info=[{"titel": "Dieses Dokument", "hinweis": "", "zeilen": [
                ("Inhalt", f"{art} für den Beamer (16:9)"), ("Folien", str(len(liste)))]
                + ([("Stunden", b.stunden)] if b.stunden else [])}],
            leer=dokumente.LEER)
        n += 1
    return n


def verwaist() -> list[str]:
    """Einstiegsfolien im Repo, die kein Blatt nennt."""
    genannt = {f for p in (ROOT / "blaetter").rglob("*.md") for f in folien(p)}
    return [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / "blaetter").rglob("img/projektion/*einstieg*.svg"))
            if p.resolve() not in genannt]


if __name__ == "__main__":
    if sys.argv[1:] != ["--pruefe"]:
        sys.exit("Aufruf: python3 tools/folien.py --pruefe")
    fehler = verwaist()
    for x in fehler:
        print(f"FEHLER {x}: kein Blatt nennt diese Folie (voller Pfad img/projektion/<name>), sie fehlt auf der Stundenseite")
    print(f"{len(fehler)} Fehler" if fehler else "OK: Jede Einstiegsfolie ist einem Blatt zugeordnet")
    sys.exit(1 if fehler else 0)
