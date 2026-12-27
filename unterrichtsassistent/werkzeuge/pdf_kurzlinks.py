#!/usr/bin/env python3
"""Kurzlink für jede PDF (Lehrkraft 26.12.2026): Schaltfläche „Kurzlink kopieren“ im Kopf des Dokument-Viewers.

Jede Fassung (Schüler, Lösung, Lehrkraft) jedes Arbeitsblatts, jedes Ü-Blatts und jeder Klausur bekommt einen eigenen Code aus
vier Kleinbuchstaben. Unter <code>/ liegt eine Seite, die sofort zur PDF weiterleitet. Die Codes der Fassungen hängen nicht
erkennbar zusammen: Wer den Link der Schülerfassung hat, kommt damit nicht zur Lösung.

Ein Kurzlink macht nichts öffentlich: Er leitet auf die PDF derselben Website weiter. Auf der internen Website gilt er nur dort;
öffentlich gibt es ihn nur für freigegebene Blätter (veroeffentlichung/oeffentlich.yaml), Klausuren nie, und solange
/unterrichtsmaterial/ ein Passwort hat, fragt auch der Kurzlink danach. Die Kurzpfade der Ü-Blätter für Lernende
(tools/kurzlinks.py, gedruckte QR-Codes) bleiben davon unberührt; beide Verzeichnisse teilen sich die Codes ohne Überschneidung.

Verzeichnis: veroeffentlichung/kurzlinks_pdf.yaml, je Quelle eine Zeile `<Pfad>: {schueler: abcd, loesung: efgh, …}` (Ü-Blatt:
`uebung`, `uebung_loesung`, `uebung_lehrkraft`). Ein Code bleibt für immer bei seiner PDF (verschickte Links): Wird eine Quelle
umbenannt, nur den Pfad anpassen; fällt sie weg, ihre Codes unter `gesperrt:` eintragen. Ohne die Datei hat das Fach keine
PDF-Kurzlinks (keine Schaltfläche, keine Prüfung); angelegt wird sie mit --vergeben.

Aufruf (Repo-Wurzel):
  python3 tools/pdf_kurzlinks.py --vergeben      fehlende Codes vergeben (deterministisch aus Pfad und Fassung)
  python3 tools/pdf_kurzlinks.py --pruefen       Fehler (Exit 1): PDF ohne Code, Eintrag ohne Quelle, Code doppelt oder ungültig
  python3 tools/pdf_kurzlinks.py --liste         Code, Fassung, Quelle
  python3 tools/pdf_kurzlinks.py --seiten SITE ZIEL BASIS
                                                 Weiterleitungen ZIEL/<code>/index.html für alle PDFs, die es in SITE gibt
                                                 (öffentlich: export/site-oeffentlich export/kurz /unterrichtsmaterial/)
Deterministisch, ohne KI.
"""
from __future__ import annotations

import html
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dokumente  # noqa: E402
import fach  # noqa: E402
import individuelle_uebung  # noqa: E402
import kurzlinks  # noqa: E402

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
DATEI = Path("veroeffentlichung") / "kurzlinks_pdf.yaml"
GESPERRT = "gesperrt"
FASSUNGEN = ("schueler", "loesung", "lehrkraft")
UEBUNG = {"schueler": "uebung", "loesung": "uebung_loesung", "lehrkraft": "uebung_lehrkraft"}
SCHLUESSEL = (*FASSUNGEN, *UEBUNG.values())
# Links gehen auch an Lernende: keine Codes, die sich als Schimpfwort lesen; „true“ wäre in YAML kein Text
NICHT = {"true", "anus", "cunt", "depp", "dumm", "fuck", "hure", "kack", "kaka", "puff", "sack", "saus", "scum", "wank"}
KOPF = """# Kurzlinks aller PDFs (tools/pdf_kurzlinks.py): Schaltfläche „Kurzlink kopieren“ im Dokument-Viewer.
# Ein Code bleibt für immer bei seiner PDF (verschickte Links). Umbenennen: nur den Pfad anpassen. Fällt eine Quelle weg, ihre
# Codes unter gesperrt: eintragen. Neue Codes: python3 tools/pdf_kurzlinks.py --vergeben
"""


def schluessel(fassung: str, teil: str = "haupt") -> str:
    return UEBUNG[fassung] if teil == "uebung" else fassung


def lade(root: Path = ROOT) -> dict:
    """{Pfad: {Schlüssel: Code}}, dazu ggf. gesperrt: [Codes]."""
    f = root / DATEI
    return (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.is_file() else {}


def _eintraege(daten: dict):
    """(Pfad, Schlüssel, Code) aller Einträge ohne die gesperrten."""
    for pfad, codes in daten.items():
        if pfad != GESPERRT:
            for s, c in codes.items():
                yield pfad, s, str(c)


def codes(root: Path = ROOT) -> list[str]:
    """Alle vergebenen Codes, auch gesperrte."""
    d = lade(root)
    return [c for _, _, c in _eintraege(d)] + [str(c) for c in d.get(GESPERRT) or []]


def speichere(daten: dict, root: Path = ROOT) -> None:
    zeilen = [KOPF]
    if daten.get(GESPERRT):
        zeilen.append(f"{GESPERRT}: [{', '.join(map(str, daten[GESPERRT]))}]")
    for pfad in sorted(p for p in daten if p != GESPERRT):
        zeilen.append(f"{pfad}: {{" + ", ".join(f"{s}: {daten[pfad][s]}" for s in SCHLUESSEL if s in daten[pfad]) + "}")
    (root / DATEI).write_text("\n".join(zeilen) + "\n", encoding="utf-8")


def soll(root: Path = ROOT) -> dict[str, list[str]]:
    """Schlüssel je Quelle, für die es eine PDF gibt. Klausuren: immer alle drei (ob es Lehrkraft-Hinweise gibt, zeigt erst der Bau)."""
    aus = {}
    for p in sorted((root / "blaetter").rglob("*.md")):
        if p.read_text(encoding="utf-8").startswith("---\n"):            # wie website.lade_blaetter(): nur mit YAML-Kopf
            aus[p.relative_to(root).as_posix()] = [schluessel(f, t) for t in ("haupt", "uebung")
                                                   for f in individuelle_uebung.fassungen(p, t, root)]
    for p in sorted((root / "pool" / "bauplaene").glob("*.yaml")):
        aus[p.relative_to(root).as_posix()] = list(FASSUNGEN)
    return aus


def vergeben(root: Path = ROOT) -> list[str]:
    daten = lade(root)
    belegt = set(codes(root)) | set(kurzlinks.lade(root)) | NICHT
    neu = []
    for pfad, liste in soll(root).items():
        for s in liste:
            if s not in daten.get(pfad, {}):
                c = kurzlinks.code_fuer(f"{pfad}#{s}", belegt)
                belegt.add(c)
                daten.setdefault(pfad, {})[s] = c
                neu.append(f"{c} {s} {pfad}")
    if neu or not (root / DATEI).is_file():
        speichere(daten, root)
    return neu


def pruefe(root: Path = ROOT) -> list[str]:
    if not (root / DATEI).is_file():
        return []
    daten, fehler = lade(root), []
    alle, ue = codes(root), kurzlinks.lade(root)
    for c in sorted(set(alle)):
        if not kurzlinks.RE_CODE.match(c) or c in kurzlinks.RESERVIERT | NICHT:
            fehler.append(f"{DATEI}: Code „{c}“ ist nicht vier Kleinbuchstaben aus „{kurzlinks.ALPHABET}“ oder reserviert")
        if alle.count(c) > 1:
            fehler.append(f"{DATEI}: Code „{c}“ ist mehrfach vergeben")
        if c in ue:
            fehler.append(f"{DATEI}: Code „{c}“ steht auch in {kurzlinks.DATEI} (den neueren Eintrag löschen, dann --vergeben)")
    for pfad, s, _ in _eintraege(daten):
        if s not in SCHLUESSEL:
            fehler.append(f"{DATEI}: {pfad}: unbekannte Fassung „{s}“ ({' | '.join(SCHLUESSEL)})")
    for pfad in daten:
        if pfad != GESPERRT and not (root / pfad).is_file():
            fehler.append(f"{DATEI}: {pfad} fehlt (umbenannt? Pfad anpassen; entfallen? Codes unter {GESPERRT}: eintragen)")
    for pfad, liste in soll(root).items():
        fehlt = [s for s in liste if s not in daten.get(pfad, {})]
        if fehlt:
            fehler.append(f"{pfad}: PDF ohne Kurzlink: {', '.join(fehlt)} (python3 tools/pdf_kurzlinks.py --vergeben)")
    return fehler


_cache: dict[Path, dict] = {}


def fuer_viewer(quelle: Path | str, fassung: str, teil: str, kennung: str, titel: str, oeffentlich: bool = False,
                root: Path = ROOT) -> dict | None:
    """{url, text} für die Schaltfläche im Viewer (eine Ebene unter der Wurzel der Website: dok/, klausuren/) oder None ohne Code.
    Intern ein relativer Link, den viewer.js zur vollen Adresse ergänzt (Name oder IP der VM kennt der Bau nicht)."""
    daten = _cache.setdefault(root, lade(root))
    q = Path(quelle)
    rel = q.resolve().relative_to(Path(root).resolve()).as_posix() if q.is_absolute() else q.as_posix()
    code = daten.get(rel, {}).get(schluessel(fassung, teil))
    if not code:
        return None
    zusatz = {"schueler": "", "loesung": " (Lösung)", "lehrkraft": " (für Lehrkräfte)"}[fassung]
    return {"url": f"https://{fach.domain()}/{code}" if oeffentlich else f"../{code}/",
            "text": (f"{kennung}: " if kennung else "") + titel + zusatz}


SEITE = """<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>PDF öffnen</title>
<meta http-equiv="refresh" content="0; url={ziel}">
<script>location.replace("{ziel}");</script>
</head>
<body><p><a href="{ziel}">PDF öffnen</a></p></body>
</html>
"""


def pdf_pfad(quelle: str, s: str, root: Path = ROOT) -> str:
    """Pfad der PDF relativ zur Wurzel der Website."""
    teil = "uebung" if s in UEBUNG.values() else "haupt"
    zusatz = dokumente.FASSUNGEN[next(f for f in FASSUNGEN if schluessel(f, teil) == s)][0]
    if quelle.startswith("pool/bauplaene/"):
        import klausur_viewer
        return f"{klausur_viewer.ORDNER}/pdf/{klausur_viewer.name_von(quelle)}{zusatz}.pdf"
    return f"material/{dokumente.exportname_datei(root / quelle, teil)}{zusatz}.pdf"


def seiten(site: Path, ziel: Path, basis: str = "../", root: Path = ROOT) -> int:
    """Weiterleitung je Code, dessen PDF in `site` liegt (nicht freigegebene Blätter und Klausuren fehlen dort); liefert die Anzahl."""
    n = 0
    for quelle, s, code in _eintraege(lade(root)):
        if not (root / quelle).is_file():
            continue
        pdf = pdf_pfad(quelle, s, root)
        if (site / pdf).is_file():
            (ziel / code).mkdir(parents=True, exist_ok=True)
            (ziel / code / "index.html").write_text(SEITE.format(ziel=html.escape(basis + pdf)), encoding="utf-8")
            n += 1
    return n


def main(argv: list[str]) -> int:
    if argv == ["--vergeben"]:
        neu = vergeben()
        for z in neu:
            print(f"NEU {z}")
        print(f"{len(neu)} neue Codes, {len(codes())} insgesamt.")
        return 0
    if argv == ["--pruefen"]:
        fehler = pruefe()
        for f in fehler:
            print(f"FEHLER {f}")
        print(f"{len(codes())} Kurzlinks für PDFs, {len(fehler)} Fehler.")
        return 1 if fehler else 0
    if argv == ["--liste"]:
        for pfad, s, c in _eintraege(lade()):
            print(f"{c}  {s:17} {pfad}")
        return 0
    if len(argv) == 4 and argv[0] == "--seiten":
        print(f"{seiten(Path(argv[1]).resolve(), Path(argv[2]).resolve(), argv[3])} Kurzlinks für PDFs")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
