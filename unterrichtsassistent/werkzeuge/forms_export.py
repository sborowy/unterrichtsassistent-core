#!/usr/bin/env python3
"""Word-Datei für den Schnellimport in Microsoft Forms aus einer *.forms.yaml erzeugen.

Aufruf (Repo-Wurzel):  python3 tools/forms_export.py [quelle.forms.yaml ...]
Ohne Argumente: alle blaetter/**/*.forms.yaml.
Ausgabe:               export/forms/<name>_Forms.docx (Ordner per --out änderbar)

Format der Quelle (Beispiel: blaetter/sek1/jg10_uv01/Test_Saure_Loesungen_A.forms.yaml):
  titel, blatt (Papierfassung), punkte (Summe), einleitung, fragen: Liste mit
  aufgabe (Nummer im Papierblatt), typ (auswahl | text), punkte, frage,
  optionen (genau 4, nur bei auswahl), richtig (a–d, nur bei auswahl), erwartung (nur bei text).

Die Word-Datei enthält nur Klartext (Forms stellt kein LaTeX dar): nummerierte Fragen mit
Punkten, Antwortoptionen a) bis d), am Ende ein getrennter Antwortschlüssel. Geprüft wird:
Punktsumme = punkte, vier Optionen, richtig in a–d, keine LaTeX-Reste ($, \\ce), Verweise
„Frage n“ nur auf frühere Fragen. Anleitung zum Import: docs/forms-import.md.

Deterministisch, ohne KI: Pandoc (markdown -> docx), SOURCE_DATE_EPOCH = Commit-Zeit der Quelle.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
BUCHST = "abcd"


def pruefe(q: dict, name: str) -> list[str]:
    fehler = []
    fragen = q.get("fragen") or []
    summe = sum(f.get("punkte", 0) for f in fragen)
    if summe != q.get("punkte"):
        fehler.append(f"{name}: Punktsumme {summe} ≠ punkte {q.get('punkte')}")
    for i, f in enumerate(fragen, 1):
        wo = f"{name}, Frage {i}"
        if f.get("typ") not in ("auswahl", "text"):
            fehler.append(f"{wo}: typ muss auswahl oder text sein")
        if not str(f.get("frage") or "").strip():
            fehler.append(f"{wo}: frage fehlt")
        if f.get("typ") == "auswahl":
            if len(f.get("optionen") or []) != 4:
                fehler.append(f"{wo}: genau 4 optionen erwartet")
            if f.get("richtig") not in list(BUCHST):
                fehler.append(f"{wo}: richtig muss a, b, c oder d sein")
        elif not str(f.get("erwartung") or "").strip():
            fehler.append(f"{wo}: erwartung fehlt (Freitext)")
        texte = [str(f.get(k) or "") for k in ("frage", "erwartung")] + [str(o) for o in f.get("optionen") or []]
        for t in texte:
            if "$" in t or "\\" in t:
                fehler.append(f"{wo}: LaTeX-Rest in „{t[:40]}…“ – Formeln mit Unicode schreiben (H₃O⁺)")
        for n in re.findall(r"Frage (\d+)", str(f.get("frage", ""))):
            if int(n) >= i:
                fehler.append(f"{wo}: verweist auf Frage {n}, die noch nicht gestellt ist")
    return fehler


def esc(t: str) -> str:
    """Klartext für Pandoc-Markdown (keine Listen-, Formel- oder Hervorhebungs-Erkennung)."""
    t = re.sub(r"([\\`*_{}\[\]<>#|$~^])", r"\\\1", str(t))
    return t


def punkte(n) -> str:
    return f"{n} Punkt" if n == 1 else f"{n} Punkte"


def markdown(q: dict) -> str:
    z = [f"# {esc(q['titel'])}", "", esc(q.get("einleitung", "")).strip(), ""]
    for i, f in enumerate(q["fragen"], 1):
        z += [f"{i}\\. {esc(f['frage'])} ({punkte(f['punkte'])})", ""]
        if f["typ"] == "auswahl":
            for b, o in zip(BUCHST, f["optionen"]):
                z += [f"{b}\\) {esc(o)}", ""]
    z += ["# Antwortschlüssel (vor dem Teilen aus dem Formular entfernen)", ""]
    for i, f in enumerate(q["fragen"], 1):
        if f["typ"] == "auswahl":
            z += [f"{i}\\. {f['richtig']}) – {punkte(f['punkte'])}", ""]
        else:
            z += [f"{i}\\. Freitext, von Hand bewerten – {punkte(f['punkte'])}. "
                  f"Erwartung: {esc(f['erwartung'])}", ""]
    z += [f"Gesamt: {q['punkte']} Punkte. Papierfassung: {esc(q.get('blatt', ''))}", ""]
    return "\n".join(z)


def commit_zeit(p: Path) -> str:
    r = subprocess.run(["git", "log", "-1", "--format=%ct", "--", str(p.relative_to(ROOT))],
                       cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip() or "315532800"   # nicht eingecheckt: fester Zeitpunkt (1980-01-01)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("quellen", nargs="*")
    ap.add_argument("--out", default=str(ROOT / "export" / "forms"))
    a = ap.parse_args(argv)
    quellen = [Path(q).resolve() for q in a.quellen] or sorted((ROOT / "blaetter").rglob("*.forms.yaml"))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    fehler_gesamt = 0
    for p in quellen:
        q = yaml.safe_load(p.read_text(encoding="utf-8"))
        name = p.name.removesuffix(".forms.yaml")
        fehler = pruefe(q, name)
        for f in fehler:
            print("FEHLER", f)
        fehler_gesamt += len(fehler)
        if fehler:
            continue
        ziel = out / f"{name}_Forms.docx"
        env = dict(os.environ, SOURCE_DATE_EPOCH=commit_zeit(p))
        r = subprocess.run(["pandoc", "--from", "markdown", "--to", "docx", "-o", str(ziel)],
                           input=markdown(q), text=True, capture_output=True, env=env)
        if r.returncode:
            print("FEHLER", name, r.stderr.strip())
            fehler_gesamt += 1
            continue
        n_aus = sum(f["typ"] == "auswahl" for f in q["fragen"])
        print(f"OK {ziel.relative_to(ROOT) if ziel.is_relative_to(ROOT) else ziel}: "
              f"{len(q['fragen'])} Fragen ({n_aus} Auswahl, {len(q['fragen']) - n_aus} Freitext), "
              f"{q['punkte']} Punkte")
    return 1 if fehler_gesamt else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
