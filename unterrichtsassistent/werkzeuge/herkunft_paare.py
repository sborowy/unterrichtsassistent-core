#!/usr/bin/env python3
"""herkunft_paare.py – Paare ähnlicher Dateien als Markdown (für den lokalen Material-Agenten).

Aufruf (Repo-Wurzel):
    python3 tools/herkunft_paare.py [herkunft] [--min 0.70] [--max 0.90] [--dubletten]

Liest die Textabdrücke in herkunft/*.yaml (tools/aehnlichkeit.py) und gibt auf die Standardausgabe
aus:
- Grauzone: alle Paare mit Ähnlichkeit von --min (0,70) bis unter --max (0,90), absteigend
  sortiert; mit `--dubletten` zusätzlich die Dublettengruppen (>= 0,90, verschiedene Inhalte).
Je Datei: Sammlung/ID, Dateiname (kein Pfad), Größe, Änderungsdatum, Wortzahl, Lieferant/in
(Anzeigename aus herkunft/personen.yaml). Kein Text aus den Dateien. Zum Beurteilen liest der
Agent die Auszüge beider Dateien (docs/material-agent.md, „Dubletten und Fassungen“); das
Herkunftsverzeichnis wird dabei nie von Hand geändert. Deterministisch, ohne KI.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aehnlichkeit  # noqa: E402
from personen import anzeigename, lade_personen  # noqa: E402

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo


def lade(ordner: Path) -> list[dict]:
    erg = []
    for p in sorted(ordner.glob("*.yaml")):
        d = yaml.safe_load(p.read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("dateien"), list) and d.get("sammlung"):
            erg.append(d)
    return erg


def _kb(n) -> str:
    return f"{n / 1024:.0f} KB" if isinstance(n, int) and n >= 1024 else f"{n} B"


def paare_aus(sammlungen: list[dict], minimum: float, maximum: float | None) -> tuple[list, dict]:
    """(Paare (a, b, Wert), Info je ID). Wert gerundet, minimum <= Wert < maximum (None: offen)."""
    info: dict[str, dict] = {}
    abdruecke: dict[str, str] = {}
    for d in sorted(sammlungen, key=lambda d: str(d["sammlung"])):
        for e in d["dateien"]:
            if not aehnlichkeit.gueltig(e.get("textabdruck")):
                continue
            i = info.setdefault(e["id"], {"ref": f"{d['sammlung']}/{e['id']}", "pfad": e.get("pfad", ""),
                                          "bytes": e.get("bytes"), "geaendert": e.get("geaendert"),
                                          "woerter": e.get("woerter"), "lieferanten": [], "sammlungen": []})
            i["sammlungen"].append(str(d["sammlung"]))
            if d.get("lieferant") and d["lieferant"] not in i["lieferanten"]:
                i["lieferanten"].append(d["lieferant"])
            abdruecke[e["id"]] = e["textabdruck"]
    alle = aehnlichkeit.paare(abdruecke, minimum)
    if maximum is not None:
        alle = [t for t in alle if t[2] < maximum]
    return alle, info


def datei_zeile(i: dict, personen: list[dict]) -> str:
    lief = ", ".join(anzeigename(x, personen) or x for x in i["lieferanten"]) or "–"
    return (f"`{i['ref']}` {Path(i['pfad']).name} | {_kb(i['bytes'])} | "
            f"{str(i['geaendert'] or '')[:10] or '–'} | {i['woerter']} Wörter | {lief}")


def bericht(sammlungen: list[dict], personen: list[dict], minimum: float, maximum: float,
            dubletten: bool) -> str:
    zeilen = ["# Paare ähnlicher Dateien", ""]
    teile = [("Grauzone", minimum, maximum)]
    if dubletten:
        teile.append(("Dubletten", aehnlichkeit.SCHWELLE_DUBLETTE, None))
    for titel, lo, hi in teile:
        alle, info = paare_aus(sammlungen, lo, hi)
        spanne = f"{lo:.2f}" + (f" bis unter {hi:.2f}" if hi is not None else " und mehr")
        zeilen += [f"## {titel} ({spanne}): {len(alle)} Paare", ""]
        for n, (a, b, w) in enumerate(alle, 1):
            zeilen += [f"{n}. Ähnlichkeit {w:.2f}".replace(f" {w:.2f}", f" {w:.2f}".replace(".", ",")),
                       f"   - A: {datei_zeile(info[a], personen)}",
                       f"   - B: {datei_zeile(info[b], personen)}"]
        zeilen.append("")
    return "\n".join(zeilen).rstrip() + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Paare ähnlicher Dateien als Markdown")
    ap.add_argument("ordner", nargs="?", default=str(ROOT / "herkunft"), help="Standard: herkunft/")
    ap.add_argument("--min", type=float, default=aehnlichkeit.SCHWELLE_AEHNLICH)
    ap.add_argument("--max", type=float, default=aehnlichkeit.SCHWELLE_DUBLETTE)
    ap.add_argument("--dubletten", action="store_true", help="zusätzlich Paare ab 0,90 (Dubletten)")
    ap.add_argument("--personen", help="Positivliste (Standard: herkunft/personen.yaml)")
    a = ap.parse_args(argv)
    personen = lade_personen(Path(a.personen) if a.personen else None)
    sys.stdout.write(bericht(lade(Path(a.ordner)), personen, a.min, a.max, a.dubletten))
    return 0


if __name__ == "__main__":
    sys.exit(main())
