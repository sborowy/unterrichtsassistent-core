#!/usr/bin/env python3
"""Angaben zum Fach dieses Repos aus fach.yaml (docs/datenformate.md, Abschnitt 14; Issue #143).

Werkzeuge holen Fachname, Titel, Domain, Repo, Operatorenliste und Fachfilter nur hier, nicht aus eigenen Konstanten, damit
derselbe Unterbau für weitere Fächer trägt (Informatik u. a., docs/plan.md, „Wiederverwendung für andere Fächer“).

Aufruf (Repo-Wurzel):
  python3 tools/fach.py --pruefe        fach.yaml prüfen (Pflichtfelder, Dateien vorhanden)
  python3 tools/fach.py WERT            einen Wert ausgeben, z. B. domain (für Shell-Skripte)
  python3 tools/fach.py --filter        Fachfilter, je Zeile ein Pfad (tools/export.sh)
  python3 tools/fach.py --stil          Fach-Stylesheets, je Zeile ein Pfad (tools/export.sh)
Deterministisch, ohne KI.
"""
from __future__ import annotations

import re
import sys
from functools import lru_cache
from pathlib import Path

import yaml

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
DATEI = ROOT / "fach.yaml"
PFLICHT = ("id", "name", "titel", "domain", "repo", "vm_pfad", "operatoren", "fachberatung", "beispielblatt")


@lru_cache(maxsize=None)
def lade(datei: Path = DATEI) -> dict:
    """fach.yaml als dict (zwischengespeichert). Fehlt die Datei oder ein Pflichtfeld: Abbruch mit klarer Meldung."""
    if not datei.is_file():
        sys.exit(f"FEHLER: {datei.name} fehlt im Repo-Wurzelordner (docs/datenformate.md, Abschnitt 14)")
    d = yaml.safe_load(datei.read_text(encoding="utf-8")) or {}
    fehlt = [k for k in PFLICHT if not str(d.get(k) or "").strip()]
    if fehlt:
        sys.exit(f"FEHLER {datei.name}: es fehlt {', '.join(fehlt)}")
    d["fachfilter"] = [str(f) for f in d.get("fachfilter") or []]
    d["fachstil"] = [str(f) for f in d.get("fachstil") or []]
    return d


def wert(schluessel: str) -> str:
    return str(lade()[schluessel])


def name() -> str:
    return wert("name")


def titel() -> str:
    return wert("titel")


def domain() -> str:
    return wert("domain")


def repo() -> str:
    return wert("repo")


def operatoren_pfad() -> Path:
    return ROOT / wert("operatoren")


def operatoren_rel() -> str:
    return wert("operatoren")


def fachfilter() -> list[Path]:
    """Pandoc-Filter des Fachs (absolute Pfade), in der Reihenfolge aus fach.yaml; laufen vor filter/arbeitsblatt.lua."""
    return [ROOT / f for f in lade()["fachfilter"]]


def filter_argumente(relativ: bool = False) -> list[str]:
    """Pandoc-Argumente für die Fachfilter: ["--lua-filter", <pfad>, …] (relativ: Pfade relativ zur Repo-Wurzel)."""
    erg = []
    for f in lade()["fachfilter"]:
        erg += ["--lua-filter", f if relativ else str(ROOT / f)]
    return erg


def operatoren(datei: Path | None = None) -> list[dict]:
    """Operatoren der Operatorenliste des Fachs (je Eintrag name, definition, anforderungsbereich). Zwei Formate
    (docs/datenformate.md, Abschnitt 14): `operatoren: [...]` oder `listen: [{id, quelle, gueltig_ab, …, operatoren: [...]}]`
    (eine Liste je offiziellem Dokument, z. B. Informatik); dann alle Listen in ihrer Reihenfolge, ein Name nur einmal
    (der erste gilt)."""
    daten = yaml.safe_load((datei or operatoren_pfad()).read_text(encoding="utf-8")) or {}
    if "operatoren" in daten:
        return list(daten["operatoren"] or [])
    erg, gesehen = [], set()
    for liste in daten.get("listen") or []:
        for o in liste.get("operatoren") or []:
            if o["name"] not in gesehen:
                gesehen.add(o["name"])
                erg.append(o)
    return erg


def fachstil() -> list[Path]:
    """Stylesheets des Fachs (absolute Pfade), in der Reihenfolge aus fach.yaml; nach styles/arbeitsblatt.css eingebunden."""
    return [ROOT / f for f in lade()["fachstil"]]


def stil_bytes() -> bytes:
    """Inhalt aller Fach-Stylesheets hintereinander (für Zwischenspeicher-Schlüssel)."""
    return b"".join(p.read_bytes() for p in fachstil())


def filter_bytes() -> bytes:
    """Inhalt aller Fachfilter und `leitfrage_schueler` hintereinander (für Zwischenspeicher-Schlüssel)."""
    return b"".join(p.read_bytes() for p in fachfilter()) + str(lade().get("leitfrage_schueler") or "").encode()


def pruefe(d: dict | None = None) -> list[str]:
    d = d or lade()
    fehler = []
    if not re.fullmatch(r"[a-z][a-z0-9_-]*", str(d["id"])):
        fehler.append("id: Kleinbuchstaben, Ziffern, - und _")
    if not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", str(d["domain"])):
        fehler.append("domain: nur der Rechnername, z. B. chemie.lehrkraft.nrw (ohne https://)")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", str(d["repo"])):
        fehler.append("repo: <besitzer>/<name>")
    if not re.fullmatch(r"[a-z0-9-]+", str(d["vm_pfad"])):
        fehler.append("vm_pfad: Kleinbuchstaben, Ziffern, Bindestrich")
    for feld, pfad in [("operatoren", d["operatoren"]), ("beispielblatt", d["beispielblatt"]), *[("fachfilter", f) for f in d["fachfilter"]],
                       *[("fachstil", f) for f in d["fachstil"]]]:
        if not (ROOT / pfad).is_file():
            fehler.append(f"{feld}: Datei {pfad} fehlt")
    return fehler


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if argv[0] == "--pruefe":
        fehler = pruefe()
        for f in fehler:
            print(f"FEHLER fach.yaml: {f}")
        if not fehler:
            print(f"OK: fach.yaml ({name()}, {domain()})")
        return 1 if fehler else 0
    if argv[0] == "--filter":
        print("\n".join(lade()["fachfilter"]))
        return 0
    if argv[0] == "--stil":
        print("\n".join(lade()["fachstil"]))
        return 0
    if argv[0] not in lade():
        sys.exit(f"FEHLER: fach.yaml kennt „{argv[0]}“ nicht")
    print(wert(argv[0]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
