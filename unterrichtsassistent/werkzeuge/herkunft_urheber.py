#!/usr/bin/env python3
"""herkunft_urheber.py – zweiter Durchgang über alle Herkunftsverzeichnisse: Dubletten und
Ähnlich-Gruppen nach Inhalt, Urheber/in „vermutlich“ aus Duplikaten (Entscheidung der Lehrkraft 17.11.).

Aufruf (Repo-Wurzel):  python3 tools/herkunft_urheber.py [herkunft] [--personen herkunft/personen.yaml]
Läuft automatisch am Ende von tools/material_inventar.py (für den Ordner der Ausgabe).

1. Inhaltsvergleich (tools/aehnlichkeit.py, Textabdruck je docx/pptx): je Eintrag
   `dubletten` (Ähnlichkeit >= 0,90) und `aehnlich` (0,70 bis unter 0,90), jeweils höchstens 5
   Treffer als `<sammlung>/<id>` mit `wert`, über alle Sammlungen. Gleicher Inhalt (gleiche ID) in
   mehreren Sammlungen ist kein Treffer (das zeigen die Sammlungen selbst).
2. Urheber/in: Für jede Person mit `urheber_bei_duplikat: true` in herkunft/personen.yaml (zurzeit
   muster) gelten ihre Sammlungen (`lieferant: <id>`, Ordnerkürzel z. B. „_Must“) als Bezug.
   Ein Eintrag einer ANDEREN Sammlung ohne erkannte Urheber/in bekommt
   `urheber: [<id>]` und `urheber_quelle: annahme-duplikat`, wenn
   - er dieselbe ID (gleicher Inhalt, sha256) wie ein Eintrag einer Bezugssammlung hat, oder
   - sein Textabdruck zu einem Eintrag der Bezugssammlung >= 0,90 ähnlich ist (dazu
     `aehnlich_zu: <sammlung>/<id>` und `aehnlichkeit: 0.93`), oder
   - NUR bei Einträgen ohne Textabdruck (Videos, xlsx, alte Formate, zu kurze Texte): einer seiner
     Dateinamen ohne Kennzeichen („Kopie“, „(alt)“, „(2)“ …) ist gleich einem Dateinamen der
     Bezugssammlung, mindestens 12 Zeichen lang und nicht in herkunft/generische_namen.yaml
     (dazu `aehnlich_zu`).
   Echte Treffer (`kopfzeile`, `metadaten`) haben Vorrang und bleiben unverändert.
Frühere Annahmen und Gruppen werden vorher entfernt, so dass jeder Lauf dasselbe Ergebnis liefert.
Nur IDs aus der Positivliste; keine Dateien werden geöffnet. Deterministisch, ohne KI.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aehnlichkeit  # noqa: E402
from material_inventar import REIHENFOLGE, ROOT, als_yaml, name_schluessel  # noqa: E402
from personen import lade_personen  # noqa: E402

ANNAHME = "annahme-duplikat"
GENERISCHE_STANDARD = ROOT / "herkunft" / "generische_namen.yaml"
MIN_NAME = 12                       # Zeichen des normalisierten Dateinamens (ohne Endung)


def _ids(v) -> list[str]:
    return [str(x) for x in (v if isinstance(v, list) else [v] if v else [])]


def lade_generische(pfad: Path | None = None) -> set[str]:
    """Allgemeine Dateinamen (herkunft/generische_namen.yaml, Schlüssel `namen`), normalisiert."""
    p = pfad or GENERISCHE_STANDARD
    if not p.is_file():
        return set()
    daten = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return {_norm_stamm(str(n)) for n in daten.get("namen") or []}


def _norm_stamm(stamm: str) -> str:
    """Dateiname ohne Endung/Ziffern/Trennzeichen, casefold; ä/ö/ü/ß wie in den Namen umschrieben."""
    s = name_schluessel(stamm + ".x").rsplit(".", 1)[0]
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    return " ".join(re.sub(r"\d+", " ", s).split())


def _namen(e: dict, generische: set[str]) -> set[str]:
    """Namensschlüssel (ohne Kennzeichen) für den Rückfall: mindestens MIN_NAME Zeichen und
    mindestens ein Wort von 4+ Buchstaben, das nicht in generische_namen.yaml steht."""
    erg = set()
    for pfad in [e.get("pfad", ""), *(e.get("weitere_pfade") or [])]:
        if not pfad:
            continue
        schl = name_schluessel(Path(pfad).name)
        stamm = schl.rsplit(".", 1)[0]
        n = _norm_stamm(stamm)
        if len(stamm) < MIN_NAME or not any(w not in generische and len(w) >= 4 for w in n.split()):
            continue                         # zu kurz oder nur allgemeine Wörter („Test 2“, „Chemie Klausur Q2“)
        erg.add(schl)
    return erg


def _ref(orte: dict[str, list[str]], ident: str, bevorzugt: set[str] | None = None) -> str:
    """`<sammlung>/<id>`: erste Sammlung (alphabetisch, bei `bevorzugt` zuerst daraus), die die ID enthält."""
    namen = orte[ident]
    if bevorzugt:
        namen = [n for n in namen if n in bevorzugt] + [n for n in namen if n not in bevorzugt]
    return f"{namen[0]}/{ident}"


def gruppen(sammlungen: dict[Path, dict]) -> tuple[dict[str, list[tuple[str, float]]], list[tuple[str, str, float]]]:
    """(Treffer je ID, alle Paare). Treffer je ID: Liste (andere ID, Wert) mit Wert >= 0,70."""
    abdruecke = {e["id"]: e["textabdruck"] for d in sammlungen.values() for e in d["dateien"]
                 if aehnlichkeit.gueltig(e.get("textabdruck"))}
    alle = aehnlichkeit.paare(abdruecke)
    je_id: dict[str, list[tuple[str, float]]] = {}
    for a, b, w in alle:
        je_id.setdefault(a, []).append((b, w))
        je_id.setdefault(b, []).append((a, w))
    return je_id, alle


def annahmen(ordner: Path, personen: list[dict], generische: set[str] | None = None) -> list[str]:
    """Wendet die Regeln auf alle herkunft/*.yaml in `ordner` an; schreibt nur geänderte Dateien.
    Liefert die Namen der geänderten Sammlungen. `generische`: Standard aus
    `ordner/generische_namen.yaml`, sonst herkunft/generische_namen.yaml im Repo."""
    if generische is None:
        lokal = ordner / "generische_namen.yaml"
        generische = lade_generische(lokal if lokal.is_file() else None)
    sammlungen: dict[Path, dict] = {}
    for p in sorted(ordner.glob("*.yaml")):
        d = yaml.safe_load(p.read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("dateien"), list) and d.get("sammlung"):
            sammlungen[p] = d
    vorher = {p: als_yaml(d) for p, d in sammlungen.items()}
    # frühere Annahmen und Gruppen entfernen
    for d in sammlungen.values():
        for e in d["dateien"]:
            for k in ("dubletten", "aehnlich"):
                e.pop(k, None)
            if e.get("urheber_quelle") == ANNAHME:
                for k in ("urheber", "urheber_quelle", "aehnlich_zu", "aehnlichkeit"):
                    e.pop(k, None)

    orte: dict[str, list[str]] = {}          # ID → Sammlungen (alphabetisch)
    for d in sorted(sammlungen.values(), key=lambda d: str(d["sammlung"])):
        for e in d["dateien"]:
            orte.setdefault(e["id"], []).append(str(d["sammlung"]))
    # Inhaltsvergleich: Dubletten (>= 0,90) und Ähnliche (0,70 bis unter 0,90), je höchstens 5
    je_id, _ = gruppen(sammlungen)
    for d in sammlungen.values():
        for e in d["dateien"]:
            treffer = sorted(je_id.get(e["id"], []), key=lambda t: (-t[1], t[0]))
            for schluessel, passt in (("dubletten", lambda w: w >= aehnlichkeit.SCHWELLE_DUBLETTE),
                                      ("aehnlich", lambda w: w < aehnlichkeit.SCHWELLE_DUBLETTE)):
                liste = [{"id": _ref(orte, i), "wert": w} for i, w in treffer if passt(w)]
                if liste:
                    e[schluessel] = liste[:aehnlichkeit.MAX_AEHNLICH]

    for person in personen:
        if person.get("urheber_bei_duplikat") is not True:
            continue
        pid = person["id"]
        bezug = [d for d in sammlungen.values() if pid in _ids(d.get("lieferant"))]
        bezug_namen = {str(d["sammlung"]) for d in bezug}
        ids = {e["id"] for d in bezug for e in d["dateien"]}
        namen: dict[str, str] = {}            # Namensschlüssel → erste ID (sortiert), nur Rückfall
        for d in sorted(bezug, key=lambda d: str(d["sammlung"])):
            for e in d["dateien"]:
                for n in sorted(_namen(e, generische)):
                    namen.setdefault(n, e["id"])
        for d in sammlungen.values():
            if pid in _ids(d.get("lieferant")):
                continue
            for e in d["dateien"]:
                if e.get("urheber") and e.get("urheber_quelle") != ANNAHME:
                    continue                 # echter Treffer hat Vorrang
                zu, wert = None, None
                if e["id"] in ids:
                    pass
                elif aehnlichkeit.gueltig(e.get("textabdruck")):
                    best = [(w, i) for i, w in je_id.get(e["id"], [])
                            if i in ids and w >= aehnlichkeit.SCHWELLE_DUBLETTE]
                    if not best:
                        continue
                    wert, i = sorted(best, key=lambda t: (-t[0], t[1]))[0]
                    zu = _ref(orte, i, bezug_namen)
                else:                        # Rückfall über den Namen (nur ohne Textabdruck)
                    treffer = sorted(namen[n] for n in _namen(e, generische) if n in namen)
                    if not treffer:
                        continue
                    zu = _ref(orte, treffer[0], bezug_namen)
                e["urheber"] = sorted({*_ids(e.get("urheber")), pid})
                e["urheber_quelle"] = ANNAHME
                if zu:
                    e["aehnlich_zu"] = zu
                if wert is not None:
                    e["aehnlichkeit"] = wert
    geaendert = []
    for p, d in sammlungen.items():
        d["dateien"] = [{k: e[k] for k in REIHENFOLGE if k in e} for e in d["dateien"]]
        z = d.get("zusammenfassung")
        if isinstance(z, dict):
            if "mit_urheber" in z:
                z["mit_urheber"] = sum(1 for e in d["dateien"] if e.get("urheber"))
            if "mit_textabdruck" in z:
                z["mit_dubletten"] = sum(1 for e in d["dateien"] if e.get("dubletten"))
                z["mit_aehnlichen"] = sum(1 for e in d["dateien"] if e.get("aehnlich"))
        neu = als_yaml(d)
        if neu != vorher[p]:
            p.write_text(neu, encoding="utf-8")
            geaendert.append(str(d["sammlung"]))
    return geaendert


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Urheber/in aus Duplikaten (zweiter Durchgang)")
    ap.add_argument("ordner", nargs="?", default=str(ROOT / "herkunft"), help="Standard: herkunft/")
    ap.add_argument("--personen", help="Positivliste (Standard: herkunft/personen.yaml)")
    a = ap.parse_args(argv)
    geaendert = annahmen(Path(a.ordner), lade_personen(Path(a.personen) if a.personen else None))
    print(f"OK: Annahmen aktualisiert in {', '.join(geaendert)}" if geaendert else "OK: keine Änderung")
    return 0


if __name__ == "__main__":
    sys.exit(main())
