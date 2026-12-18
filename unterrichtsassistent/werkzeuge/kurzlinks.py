#!/usr/bin/env python3
"""Kurzpfade für die Ü-Blätter der individuellen Übung (Lehrkraft 10.12.2026): https://<domain>/<code> (domain: fach.yaml).

Jedes Blatt mit individueller Übung (tools/individuelle_uebung.py) bekommt einen festen Code aus vier Kleinbuchstaben
(z. B. `sdkf`). Unter https://<domain>/<code>/ liegt eine kleine Seite mit dem Ü-Blatt (Aufgaben) und seiner Lösung als PDF;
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
import html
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
    return [p.relative_to(root).as_posix() for p in sorted((root / "blaetter").rglob("*.md"))
            if individuelle_uebung.hat_uebung(p, root)]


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
    e = lade(root)
    vorhanden = {p for p in e.values() if p}
    neu = []
    for rel in blaetter_mit_uebung(root):
        if rel not in vorhanden:
            c = code_fuer(rel, set(e))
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


SEITE = """<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{titel}</title>
<style>
body{{font-family:system-ui,-apple-system,"Segoe UI",Roboto,"Liberation Sans",sans-serif;margin:0;background:#f4f6f8;color:#1b2430}}
main{{max-width:34rem;margin:0 auto;padding:2rem 1.2rem}}
.kennung{{color:#5b6573;font-size:.9rem;margin:0 0 .3rem}}
h1{{font-size:1.35rem;line-height:1.3;margin:0 0 .8rem}}
p{{line-height:1.5}}
a.knopf{{display:block;text-decoration:none;background:#002060;color:#fff;border-radius:.6rem;padding:1rem 1.1rem;margin:.8rem 0;
font-weight:600}}
a.knopf.loesung{{background:#fff;color:#002060;border:2px solid #002060}}
a.knopf span{{display:block;font-weight:400;font-size:.85rem;opacity:.85}}
footer{{color:#5b6573;font-size:.8rem;margin-top:2rem}}
</style>
</head>
<body>
<main>
<p class="kennung">{kennung}</p>
<h1>{titel}</h1>
<p>Freiwillige Übung zum Arbeitsblatt. Bearbeite die Aufgaben und kontrolliere sie danach mit der Lösung.</p>
<a class="knopf" href="{aufgaben}">Aufgaben (PDF)<span>zum Ausdrucken oder Bearbeiten auf dem Tablet</span></a>
<a class="knopf loesung" href="{loesung}">Lösung (PDF)<span>erst nach dem Bearbeiten öffnen</span></a>
<footer>Unterrichtsmaterial {fach} · {domain}</footer>
</main>
</body>
</html>
"""


def seiten(material: Path, ziel: Path, root: Path = ROOT) -> list[str]:
    """Je Code ZIEL/<code>/index.html und Kopien der PDFs. Fehlt ein PDF, ist das ein Fehler (Rückgabe)."""
    import dokumente
    import pruefe_verweise
    fehler = []
    domain = re.sub(r"^https?://([^/]+).*$", r"\1", url("x", root)) or ""
    for code, rel in sorted(lade(root).items()):
        if not rel or not (root / rel).is_file():
            continue
        pfad = root / rel
        blatt = pruefe_verweise.Blatt(pfad, root)
        name = dokumente.exportname_datei(pfad, "uebung")
        dateien = {"aufgaben": f"{name}.pdf", "loesung": f"{name}_Loesung.pdf"}
        fehlt = [d for d in dateien.values() if not (material / d).is_file()]
        if fehlt:
            fehler.append(f"{code} ({rel}): PDF fehlt in {material}: {', '.join(fehlt)}")
            continue
        ordner = ziel / code
        ordner.mkdir(parents=True, exist_ok=True)
        for d in dateien.values():
            shutil.copyfile(material / d, ordner / d)
        titel = f"{individuelle_uebung.UE_TITEL}: {blatt.meta.get('titel', '')}".strip()
        kennung = (blatt.kennung + individuelle_uebung.ZUSATZ) if blatt.kennung else ""
        (ordner / "index.html").write_text(SEITE.format(
            titel=html.escape(titel), kennung=html.escape(kennung), domain=html.escape(domain), fach=html.escape(fach.name()),
            aufgaben=html.escape(dateien["aufgaben"]), loesung=html.escape(dateien["loesung"])), encoding="utf-8")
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
