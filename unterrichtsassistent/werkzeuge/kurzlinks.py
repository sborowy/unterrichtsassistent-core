#!/usr/bin/env python3
"""Kurzpfade für die Ü-Blätter der individuellen Übung (Lehrkraft 10.12.2026): https://<domain>/<code> (domain: fach.yaml).

Jedes Blatt mit individueller Übung (tools/individuelle_uebung.py) bekommt einen festen Code aus vier Kleinbuchstaben
(z. B. `sdkf`). Unter https://<domain>/<code>/ liegt die Seite mit Kurztest, Selbsteinschätzung und passender Übung als PDF
(tools/selbstcheck.py), dazu das ganze Ü-Blatt und seine Lösung;
das Hauptblatt zeigt Link und QR-Code im Kasten „Individuelle Übung (freiwillig)“ (schule/schule.yaml,
individuelle_uebung.link_muster mit „{kurz}“). Kein fremder Kurzlink-Dienst: eigene Domain, keine API, kein Limit.

Verzeichnis: veroeffentlichung/kurzlinks.yaml, Eintrag `<code>: <Pfad des Blatts>`. Ein vergebener Code bleibt für immer bei
seinem Blatt (gedruckte QR-Codes): Wird ein Blatt umbenannt oder verschoben, nur den Pfad im Eintrag anpassen; Codes nie
löschen oder neu vergeben. Fällt ein Blatt weg, bleibt der Eintrag mit `null` stehen (Code gesperrt).

Aufruf (Repo-Wurzel):
  python3 tools/kurzlinks.py --vergeben          Codes für alle Blätter mit individueller Übung ohne Code vergeben
                                                 (deterministisch aus dem Pfad; nach dem Anlegen eines Ü-Teils ausführen)
  python3 tools/kurzlinks.py --pruefen           Fehler (Exit 1): Blatt mit individueller Übung ohne Code, Code ohne Blatt,
                                                 Blatt mit zwei Codes, Code nicht aus vier Kleinbuchstaben
  python3 tools/kurzlinks.py --liste             Code, URL, Blatt
  python3 tools/kurzlinks.py --seiten MATERIAL ZIEL
                                                 Je Code ZIEL/<code>/index.html und die PDFs (Ü-Blatt, Lösung) aus MATERIAL
                                                 (Ausgabe von tools/website.py --oeffentlich, export/site-oeffentlich/material)
Deterministisch, ohne KI.
"""
from __future__ import annotations

import hashlib
import re
import shutil
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fach  # noqa: E402
import individuelle_uebung  # noqa: E402

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
DATEI = Path("veroeffentlichung") / "kurzlinks.yaml"
ALPHABET = "abcdefghjkmnpqrstuvwxyz"     # ohne i, l, o (Verwechslung mit 1, 0)
RE_CODE = re.compile(rf"^[{ALPHABET}]{{4}}$")
# Codes, die mit Ordnern oder Seiten auf der Domain kollidieren könnten
RESERVIERT = {"dok", "site", "test", "mail", "user", "unterrichtsmaterial", "klausurzugang", "klausur", "ar"}
KOPF = """# Kurzpfade der Ü-Blätter (individuelle Übung): https://{domain}/<code> (tools/kurzlinks.py).
# Ein Code bleibt für immer bei seinem Blatt (gedruckte QR-Codes). Umbenennen: nur den Pfad anpassen. Nie löschen;
# fällt ein Blatt weg, Pfad auf null setzen. Neue Codes: python3 tools/kurzlinks.py --vergeben
"""


def lade(root: Path = ROOT) -> dict[str, str | None]:
    f = root / DATEI
    if not f.is_file():
        return {}
    daten = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    return {str(k): (str(v) if v else None) for k, v in daten.items()}


def speichere(eintraege: dict[str, str | None], root: Path = ROOT) -> None:
    zeilen = [KOPF.format(domain=fach.domain())] + [f"{c}: {p if p else 'null'}" for c, p in sorted(eintraege.items(), key=lambda x: (x[1] or "", x[0]))]
    (root / DATEI).write_text("\n".join(zeilen) + "\n", encoding="utf-8")


def blaetter_mit_uebung(root: Path = ROOT) -> list[str]:
    """Blätter mit individueller Übung oder mit Selbsteinschätzung online (tools/selbstcheck.py)."""
    import selbstcheck
    return [p.relative_to(root).as_posix() for p in sorted((root / "blaetter").rglob("*.md")) if selbstcheck.braucht_seite(p, root)]


def code_fuer(pfad: str, belegt: set[str]) -> str:
    """Deterministischer Code aus dem Pfad; bei Kollision mit dem nächsten Zähler."""
    n = 0
    while True:
        h = int(hashlib.sha256(f"{pfad}#{n}".encode()).hexdigest(), 16)
        code = ""
        for _ in range(4):
            h, r = divmod(h, len(ALPHABET))
            code += ALPHABET[r]
        if code not in belegt and code not in RESERVIERT:
            return code
        n += 1


def code_von(pfad: Path, root: Path = ROOT) -> str | None:
    pfad, root = Path(pfad).resolve(), Path(root).resolve()
    if not pfad.is_relative_to(root):
        return None
    rel = pfad.relative_to(root).as_posix()
    for c, p in lade(root).items():
        if p == rel:
            return c
    return None


def vergeben(root: Path = ROOT) -> list[str]:
    import pdf_kurzlinks
    e = lade(root)
    vorhanden = {p for p in e.values() if p}
    pdf = set(pdf_kurzlinks.codes(root))       # Codes der PDF-Kurzlinks liegen in denselben Ordnern der Domain
    neu = []
    for rel in blaetter_mit_uebung(root):
        if rel not in vorhanden:
            c = code_fuer(rel, set(e) | pdf)
            e[c] = rel
            neu.append(f"{c} {rel}")
    if neu or not (root / DATEI).is_file():
        speichere(e, root)
    return neu


def pruefe(root: Path = ROOT) -> list[str]:
    e = lade(root)
    fehler = []
    for c, p in e.items():
        if not RE_CODE.match(c) or c in RESERVIERT:
            fehler.append(f"{DATEI}: Code „{c}“ ist nicht vier Kleinbuchstaben aus „{ALPHABET}“ oder reserviert")
        if p and not (root / p).is_file():
            fehler.append(f"{DATEI}: {c}: Blatt {p} fehlt (umbenannt? Pfad anpassen; entfallen? null setzen, Code nie löschen)")
    pfade = [p for p in e.values() if p]
    for p in sorted({p for p in pfade if pfade.count(p) > 1}):
        fehler.append(f"{DATEI}: {p} hat mehrere Codes")
    for rel in blaetter_mit_uebung(root):
        if rel not in pfade:
            fehler.append(f"{rel}: individuelle Übung ohne Kurzpfad (python3 tools/kurzlinks.py --vergeben)")
    return fehler


def url(code: str, root: Path = ROOT) -> str:
    muster = individuelle_uebung.konfig(root)["link_muster"].strip()
    return muster.replace("{kurz}", code) if "{kurz}" in muster else ""


def seiten(material: Path, ziel: Path, root: Path = ROOT) -> list[str]:
    """Je Code ZIEL/<code>/index.html und Kopien der PDFs. Fehlt ein PDF, ist das ein Fehler (Rückgabe)."""
    import dokumente
    import selbstcheck
    fehler, eintraege, dateien = [], [], {}
    for code, rel in sorted(lade(root).items()):
        if not rel or not (root / rel).is_file() or not selbstcheck.braucht_seite(root / rel, root):
            continue
        pfad = root / rel
        if individuelle_uebung.hat_uebung(pfad, root):       # PDFs des ganzen Ü-Blatts für alle, die nichts auswählen möchten
            name = dokumente.exportname_datei(pfad, "uebung")
            d = {"aufgaben": f"{name}.pdf", "loesung": f"{name}_Loesung.pdf"}
            fehlt = [x for x in d.values() if not (material / x).is_file()]
            if fehlt:
                fehler.append(f"{code} ({rel}): PDF fehlt in {material}: {', '.join(fehlt)}")
                continue
            (ziel / code).mkdir(parents=True, exist_ok=True)
            for x in d.values():
                shutil.copyfile(material / x, ziel / code / x)
            dateien[code] = d
        eintraege.append((code, pfad))
    if eintraege:
        selbstcheck.baue(ziel, eintraege, root, dateien)
    return fehler


def main(argv: list[str]) -> int:
    if argv == ["--vergeben"]:
        for z in vergeben():
            print(f"NEU {z}")
        return 0
    if argv == ["--pruefen"]:
        fehler = pruefe()
        for f in fehler:
            print(f"FEHLER {f}")
        print(f"{len(lade())} Kurzpfade, {len(fehler)} Fehler.")
        return 1 if fehler else 0
    if argv == ["--liste"]:
        for c, p in sorted(lade().items(), key=lambda x: (x[1] or "", x[0])):
            print(f"{c}  {url(c) or '-'}  {p or '(gesperrt)'}")
        return 0
    if len(argv) == 3 and argv[0] == "--seiten":
        fehler = seiten(Path(argv[1]).resolve(), Path(argv[2]).resolve())
        for f in fehler:
            print(f"FEHLER {f}")
        return 1 if fehler else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
