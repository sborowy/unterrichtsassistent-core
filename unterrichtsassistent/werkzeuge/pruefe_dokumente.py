#!/usr/bin/env python3
"""Prüft `info:` und `referenzen:` im YAML-Kopf der Arbeitsblätter (docs/datenformate.md, Abschnitt 7).

Aufruf (Repo-Wurzel):  python3 tools/pruefe_dokumente.py [--veroeffentlichen] [datei.md ...]
Ohne Dateien: alle blaetter/**/*.md, dazu Verweise „[<sammlung>/<id>]“ in docs/analysen/*.md und
docs/stilleitfaden.md.

Geprüft: erlaubte `art`-Werte (nicht loesung/lehrkraft: Fassungen ergänzt der Generator), titel vorhanden, höchstens eines von url/datei (ohne beides nur bei art quelle), url mit http(s),
Datei existiert im Repo, Datumsangaben gültig (JJJJ-MM-TT), keine unbekannten Schlüssel;
`info.ursprung.herkunft` und Verweise: aufgelöst über die ID in ALLEN herkunft/*.yaml (die
Sammlung ist nur ein Hinweis, z. B. nach Umbenennen der Sammlungsordner); Fehler nur, wenn die
ID nirgends steht, Hinweis, wenn sie nur in einer anderen Sammlung steht (autor und freigabe
freiwillig).
Personen-IDs (urheber, lieferant) aller Herkunftsverzeichnisse stehen in herkunft/personen.yaml.
Freigabe: ohne Angabe gilt bei herkunft der `freigabe_standard` der Sammlung, sonst „erteilt“
(Entscheidung der Lehrkraft 17.11.). Nur ausdrücklich `offen` ist ein Hinweis, mit
--veroeffentlichen (GitHub-Workflow auf main) ein Fehler.
Fehlende `info`/`referenzen` sind kein Fehler (wird nur gezählt).
Exit-Code 1, wenn ein Fehler gefunden wurde. Deterministisch, ohne KI.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_nummern  # noqa: E402
import fach  # noqa: E402
from dokumente import (ROOT, herkunft_hinweise, nur_vorbild_verweise, offene_freigaben, pruefe_angaben,  # noqa: E402
                       pruefe_herkunft, pruefe_verweise)


def kopf(pfad: Path) -> dict | None:
    m = re.match(r"^---\n(.*?)\n---\n", ab_nummern.quelltext(pfad), re.S)    # abgeleitete Blattnummern aufgelöst
    if not m:
        return None
    try:
        return yaml.safe_load(m.group(1)) or {}
    except (yaml.YAMLError, ValueError) as e:  # ValueError: z. B. Datum 2026-13-01
        raise ValueError(f"YAML-Kopf nicht lesbar: {e}") from None


def main(argv: list[str]) -> int:
    streng = "--veroeffentlichen" in argv
    argv = [a for a in argv if a != "--veroeffentlichen"]
    dateien = [Path(a).resolve() for a in argv] or sorted((ROOT / "blaetter").rglob("*.md"))
    fehler_gesamt, ohne_info, ohne_ref = 0, [], []
    for f in pruefe_herkunft():
        print(f"FEHLER {f}")
        fehler_gesamt += 1
    if not argv:
        for p in [*sorted((ROOT / "docs" / "analysen").glob("*.md")), ROOT / "docs" / "stilleitfaden.md"]:
            if not p.is_file():
                continue
            rel = p.relative_to(ROOT).as_posix()
            fehler, hinweise = pruefe_verweise(p.read_text(encoding="utf-8"))
            for f in fehler:
                print(f"FEHLER {rel}: {f}")
                fehler_gesamt += 1
            for h in hinweise:
                print(f"HINWEIS {rel}: {h}")
    for p in dateien:
        rel = p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else str(p)
        try:
            meta = kopf(p)
        except ValueError as e:
            print(f"FEHLER {rel}: {e}")
            fehler_gesamt += 1
            continue
        if meta is None:
            continue
        for f in pruefe_angaben(meta):
            print(f"FEHLER {rel}: {f}")
            fehler_gesamt += 1
        for h in herkunft_hinweise(meta):
            print(f"HINWEIS {rel}: {h}")
        for ref in nur_vorbild_verweise(meta):
            print(f"FEHLER {rel}: herkunft {ref} ist nur Vorbild (Abiturklausur o. Ä.): stattdessen "
                  f"keine herkunft, das Vorbild in info.ursprung.aenderung nennen: „nach Abitur {fach.name()} <GK|LK> <Jahr>, "
                  "Aufgabe <n>, abgewandelt“")
            fehler_gesamt += 1
        for ref in offene_freigaben(meta):
            if streng:
                print(f"FEHLER {rel}: Freigabe für {ref} noch offen – erst nach Zustimmung veröffentlichen")
                fehler_gesamt += 1
            else:
                print(f"HINWEIS {rel}: Freigabe für {ref} noch offen (vor dem Veröffentlichen klären)")
        if not meta.get("info"):
            ohne_info.append(rel)
        if not meta.get("referenzen"):
            ohne_ref.append(rel)
    print(f"{len(dateien)} Dateien geprüft, {fehler_gesamt} Fehler.")
    if ohne_info:
        print(f"Ohne info: {len(ohne_info)} ({', '.join(Path(x).stem for x in ohne_info)})")
    if ohne_ref:
        print(f"Ohne referenzen: {len(ohne_ref)} ({', '.join(Path(x).stem for x in ohne_ref)})")
    return 1 if fehler_gesamt else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
