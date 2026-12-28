#!/usr/bin/env python3
"""oeffentlich.py – Freigabeliste und Schlussprüfung für die öffentliche Website.

Die öffentliche Website (python3 tools/website.py --oeffentlich) enthält nur, was in der Freigabeliste
`veroeffentlichung/oeffentlich.yaml` steht (Format dort und in docs/veroeffentlichung.md). Alles andere fehlt:
Aufgabenpool, Klausuren und fertige Tests, Kurse und Kalender, Herkunftsangaben, nicht freigegebene Blätter, Unterrichtsvorhaben und
Stunden. Fachneutral: Fachname, Kopfzeile und verbotene Wörter kommen aus der Freigabeliste.

Nach dem Bau prüft `pruefe_ausgabe()` jede erzeugte Datei (HTML, JS, CSS, JSON, SVG, Text in PDF und Word) auf
- Namen und Kürzel aller Personen aus herkunft/personen.yaml (außer `erlaubte_personen`),
- interne Herkunftsverweise `<sammlung>/<id>` (herkunft/*.yaml),
- die Wörter aus `verboten` (z. B. Schulname, Ort),
- Ordner und Dateien, die nie öffentlich sind (`klausuren/`, Kursdaten mit Inhalt; `testgenerator/` nur mit `testgenerator: true` und nur ohne die Aufgabenlisten der fertigen Tests).
Ein Treffer bricht den Bau ab (kein stilles Weglassen). Deterministisch, ohne KI.

Aufruf als Prüfung einer fertigen Ausgabe:  python3 tools/oeffentlich.py [export/site-oeffentlich]
"""
from __future__ import annotations

import fnmatch
import json
import re
import shutil
import subprocess
import sys
import unicodedata
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
FREIGABE = ROOT / "veroeffentlichung" / "oeffentlich.yaml"
AUSFUELLEN = "[AUSFÜLLEN"          # Platzhalter in Impressum und Datenschutzerklärung: Bau bricht ab
TEXT_ENDUNGEN = {".html", ".js", ".css", ".json", ".svg", ".txt", ".md", ".xml"}
NIE_OEFFENTLICH = ("klausuren/", "testgenerator/", "pool/", "kurse/", "herkunft/")


@dataclass
class Freigabe:
    pfad: Path
    kopf: str = ""                       # Zeile rechts in der Kopfleiste (statt Schule · Fachschaft)
    titel: str = "Unterrichtsassistent"
    blaetter: list[str] = field(default_factory=list)            # Muster (fnmatch) relativ zum Repo; „!…“ schließt aus
    unterrichtsvorhaben: list[str] = field(default_factory=list)
    stunden: list[str] = field(default_factory=list)
    kernlehrplan: bool = False           # Kompetenzerwartungen im KLP-Wortlaut auf den Stufenseiten
    kompaktwoche: bool = False
    impressum: str = ""
    datenschutz: str = ""
    erlaubte_personen: list[str] = field(default_factory=list)   # IDs aus herkunft/personen.yaml
    verboten: list[str] = field(default_factory=list)
    testgenerator: bool = False          # Testaufgaben komplett mit Lösungen, Instruktion und Testseiten (tools/testgenerator.py)
    passwortschutz: bool = True          # Login vor /unterrichtsmaterial/ (.github/workflows/unterrichtsmaterial.yml)

    def erlaubt(self, art: str, pfad: Path | str) -> bool:
        rel = Path(pfad).resolve().relative_to(ROOT).as_posix() if Path(pfad).is_absolute() else str(pfad)
        muster = getattr(self, art)
        return any(fnmatch.fnmatchcase(rel, m) for m in muster if not m.startswith("!")) \
            and not any(fnmatch.fnmatchcase(rel, m[1:]) for m in muster if m.startswith("!"))


def lade(pfad: Path = FREIGABE) -> Freigabe:
    d = yaml.safe_load(pfad.read_text(encoding="utf-8")) or {}
    seiten = d.get("seiten") or {}
    f = Freigabe(pfad=pfad, kopf=str(d.get("kopf") or ""), titel=str(d.get("titel") or "Unterrichtsassistent"),
                 blaetter=[str(x) for x in d.get("blaetter") or []],
                 unterrichtsvorhaben=[str(x) for x in d.get("unterrichtsvorhaben") or []],
                 stunden=[str(x) for x in d.get("stunden") or []],
                 kernlehrplan=bool(d.get("kernlehrplan", False)), kompaktwoche=bool(d.get("kompaktwoche", False)),
                 impressum=str(seiten.get("impressum") or ""), datenschutz=str(seiten.get("datenschutz") or ""),
                 erlaubte_personen=[str(x) for x in d.get("erlaubte_personen") or []],
                 verboten=[str(x) for x in d.get("verboten") or []],
                 testgenerator=d.get("testgenerator") is True,
                 passwortschutz=d.get("passwortschutz", True) is not False)
    return f


def pruefe_freigabe(f: Freigabe) -> list[str]:
    """Fehler in der Freigabeliste selbst (vor dem Bau): Pflichtseiten fehlen oder sind nicht ausgefüllt,
    Muster treffen keine Datei."""
    fehler = []
    for art in ("impressum", "datenschutz"):
        rel = getattr(f, art)
        if not rel:
            fehler.append(f"seiten.{art} fehlt (Pflicht für eine öffentliche Website)")
        elif not (ROOT / rel).is_file():
            fehler.append(f"seiten.{art}: Datei {rel} fehlt")
        elif AUSFUELLEN in (ROOT / rel).read_text(encoding="utf-8"):
            fehler.append(f"seiten.{art}: {rel} enthält noch Platzhalter „{AUSFUELLEN} …]“")
    for art in ("blaetter", "unterrichtsvorhaben", "stunden"):
        for m in getattr(f, art):
            if not any(fnmatch.fnmatchcase(p.relative_to(ROOT).as_posix(), m.removeprefix("!")) for p in ROOT.glob("**/*.md")
                       if not p.relative_to(ROOT).as_posix().startswith(("export/", "node_modules/"))):
                fehler.append(f"{art}: Muster „{m}“ trifft keine Datei")
    return fehler


# ---------------------------------------------------------------- Schlussprüfung der Ausgabe

def _norm(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def verbotene_muster(f: Freigabe) -> list[tuple[str, re.Pattern]]:
    """(Grund, Muster) für die Schlussprüfung. Namen: ganzes Wort, Groß-/Kleinschreibung egal."""
    muster = []
    personen = (yaml.safe_load((ROOT / "herkunft" / "personen.yaml").read_text(encoding="utf-8")) or {}).get("personen") or []
    for p in personen:
        if str(p.get("id")) in f.erlaubte_personen:
            continue
        woerter = [str(p.get("name") or "")] + [str(k) for k in p.get("kuerzel") or []]
        nachname = str(p.get("name") or "").split()[-1:] if p.get("name") else []
        for w in {x for x in woerter + nachname if x and len(x) >= 4}:
            if w.casefold() in {str(x).casefold() for x in p.get("allgemeine_woerter") or []}:
                continue                              # allgemeines Wort (herkunft/personen.yaml): nur voller Name
            muster.append((f"Person {p.get('id')}", re.compile(r"(?<!\w)" + re.escape(_norm(w)) + r"(?!\w)", re.I)))
    sammlungen = sorted(p.stem for p in (ROOT / "herkunft").glob("*.yaml")
                        if p.stem not in ("personen", "ausschluss", "generische_namen"))
    if sammlungen:
        muster.append(("Herkunftsverweis", re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, sammlungen))
                                                     + r")/[0-9a-f]{6,}")))
    for w in f.verboten:                              # nur am Wortanfang: „Herne“ trifft „Herner“ und „GBU_Herne“, nicht „Fischernetz“
        muster.append((f"verboten „{w}“", re.compile(r"(?<![^\W\d_])" + re.escape(_norm(w)), re.I)))
    return muster


def _text(datei: Path) -> str:
    endung = datei.suffix.lower()
    if endung in TEXT_ENDUNGEN:
        return datei.read_text(encoding="utf-8", errors="replace")
    if endung == ".docx":
        with zipfile.ZipFile(datei) as z:
            teile = [n for n in z.namelist() if n.endswith(".xml")]
            xml = " ".join(z.read(n).decode("utf-8", "replace") for n in teile)
        return re.sub(r"<[^>]+>", "", xml) + " " + xml        # Text ohne Tags und Metadaten (dc:creator …)
    if endung == ".pdf":
        if not shutil.which("pdftotext"):
            raise RuntimeError("pdftotext fehlt (poppler-utils): PDFs lassen sich nicht prüfen")
        txt = subprocess.run(["pdftotext", "-q", str(datei), "-"], capture_output=True, text=True).stdout
        info = subprocess.run(["pdfinfo", str(datei)], capture_output=True, text=True).stdout if shutil.which("pdfinfo") else ""
        return txt + " " + info
    return ""


def _sammlungen() -> list[str]:
    return sorted(p.stem for p in (ROOT / "herkunft").glob("*.yaml")
                  if p.stem not in ("personen", "ausschluss", "generische_namen"))


def ohne_herkunft(text: str) -> str:
    """Interne Herkunftsverweise <sammlung>/<id> (auch in eckigen Klammern) aus einem Text entfernen; Reste wie
    „, ,“ oder „()“ glätten. Gegenstück zu filter/oeffentlich.lua für Seiten, die nicht über Pandoc entstehen."""
    s = _sammlungen()
    if not s:
        return text
    verweis = r"\[?(?<![\w-])(?:" + "|".join(map(re.escape, s)) + r")/[0-9a-f]{6,}\]?"
    # Geglättet wird nur an den Stellen, an denen ein Verweis stand (Marke M): ein pauschales Entfernen von „()“
    # oder „;;“ zerstört JavaScript (Funktionsaufrufe, for(;;)); so geschehen am 07.12.2026, die Seite unter
    # /unterrichtsmaterial/ lief ohne Skripte, Links wie stufe-jg7.html führten ins Leere (404).
    M = "\x00"
    neu = re.sub(r"[ \t]*(?:,[ \t\n]*)?" + verweis + r"(?:[ \t]*,[ \t\n]*" + verweis + r")*", M, text)
    if neu == text:
        return text
    neu = re.sub(r"[ \t]*\([ \t]*" + M + r"[ \t]*\)", "", neu)
    neu = re.sub(M + r"[ \t]*[,;](?=[ \t]*[,;.])", "", neu)
    return neu.replace(M, "")


def bereinige_ausgabe(ziel: Path) -> int:
    """Herkunftsverweise aus allen HTML- und JS-Dateien der Ausgabe entfernen (Arbeitsblätter, PDFs und Word-Dateien
    bereinigt schon filter/oeffentlich.lua). Liefert die Zahl der geänderten Dateien."""
    n = 0
    for d in sorted(p for p in ziel.rglob("*") if p.suffix in (".html", ".js") and p.is_file()):
        alt = d.read_text(encoding="utf-8")
        neu = ohne_herkunft(alt)
        if neu != alt:
            d.write_text(neu, encoding="utf-8")
            n += 1
    return n


def pruefe_ausgabe(ziel: Path, f: Freigabe) -> list[str]:
    """Treffer als „<Datei>: <Grund>“ (ohne den gefundenen Text zu wiederholen, außer bei verbotenen Wörtern)."""
    fehler = []
    muster = verbotene_muster(f)
    nie = tuple(o for o in NIE_OEFFENTLICH if not (o == "testgenerator/" and f.testgenerator))
    for d in sorted(p for p in ziel.rglob("*") if p.is_file()):
        rel = d.relative_to(ziel).as_posix()
        if rel.startswith(nie) or "/klausuren/" in rel:
            fehler.append(f"{rel}: Ordner ist nie öffentlich")
            continue
        if d.suffix == ".quelle":
            continue
        text = _norm(_text(d))
        if not text:
            continue
        gruende = sorted({g for g, m in muster if m.search(text)})
        if rel.startswith("testgenerator/") and re.search(r'"vorgaben":\s*\[\s*\[', text):
            gruende.append("Aufgabenlisten der fertigen Tests")
        fehler += [f"{rel}: {g}" for g in gruende]
    if (ziel / "kurse_daten.js").exists():            # Kursdaten führt nur der Kursplaner (Issue #106)
        fehler.append("kurse_daten.js: Kursdaten gehören nicht auf die Website")
    return fehler


def main(argv: list[str]) -> int:
    if argv[:1] == ["--passwortschutz"]:      # für den Workflow: 1 = Login einrichten, 0 = frei zugänglich
        print("1" if lade().passwortschutz else "0")
        return 0
    ziel = Path(argv[0]) if argv else ROOT / "export" / "site-oeffentlich"
    f = lade()
    fehler = pruefe_freigabe(f) + (pruefe_ausgabe(ziel, f) if ziel.is_dir() else [f"{ziel}: Ordner fehlt"])
    for x in fehler:
        print("FEHLER " + x)
    print("OK: öffentliche Ausgabe ohne Befund" if not fehler else f"{len(fehler)} Befunde")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
