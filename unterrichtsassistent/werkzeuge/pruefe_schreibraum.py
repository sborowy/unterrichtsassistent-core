#!/usr/bin/env python3
"""Prüft, ob jede Aufgabe eines Arbeitsblatts Schreibraum auf dem Blatt hat (keine Aufgaben „ins Heft“).

Regel (Lehrkraft 06.12.2026, bekräftigt 10.12.2026 für alle Blätter): Die Seitenzahl ist ein Indikator für den Umfang. Aufgaben
nicht ins Heft auslagern, um Seiten zu sparen; jede Aufgabe bekommt auf dem Blatt ein Karofeld oder einen anderen Schreibraum,
auch auf dem Ü-Blatt der individuellen Übung (docs/material-agent.md, „Umfang der Schülerfassung“;
docs/erarbeitung-checkliste.md, „Platz für Antworten und Werte“).

Aufruf (Repo-Wurzel):  python3 tools/pruefe_schreibraum.py [--wurzel DIR] [datei.md ...]
Ohne Dateien: alle blaetter/**/*.md.

FEHLER (Exit 1):
  * Aufgabe ohne Schreibraum: ein Listenpunkt in `::: aufgaben` oder `::: gemeinsam` mit `::: loesung` bzw.
    `::: erwartungshorizont`, aber ohne Schreibraum. Als Schreibraum gilt: `::: {.karo zeilen=n}`, `::: freiflaeche`,
    `[…]{.luecke}`, eine Tabelle, ein Ankreuzkästchen (☐), ein Gerüst nur für die Schülerfassung (`::: schueler`) oder ein
    Auftrag, der in eine Tabelle, ein Gerüst, eine Abbildung bzw. auf Linien des Blatts schreiben lässt (TEXT_RAUM).
    Begründete Ausnahme im Punkt: `<!-- schreibraum: <Grund> -->` (z. B. „Korrektur in der Zeichnung von Aufgabe 1“).
    Punkte ohne Lösung zählen nicht (sie gehören zur Lösung des nächsten Punkts, z. B. „Zeichne …“ und „Beschrifte …“).
  * Von Hand geschätzte Feldhöhe: `::: {.karo zeilen=n}` vor einer Lösung, die nur aus Text besteht. Ohne `zeilen=` berechnet
    filter/arbeitsblatt.lua die Höhe aus der Lösung (3 Karozeilen je getippter Zeile, Lehrkraft 19.11.2026). `zeilen=` bleibt
    erlaubt, wo die Lösung ein Bild oder eine Freifläche enthält, der Auftrag eine Zeichnung verlangt (ZEICHNUNG), keine Lösung
    folgt, das Blatt ein Test ist (`::: testkopf`) oder `grund="…"` am Feld steht.
  * Von Hand gesetzter Seitenumbruch (`.neueseite`) ohne `grund="…"`: Er passt nur zu einer Fassung des Satzes und lässt später
    halbleere Seiten. Erlaubt mit inhaltlichem Grund, z. B. `{.neueseite grund="verrät sonst die Antwort"}`.
  * „ins Heft“, „im Heft“, „in dein Heft“ … in Text, den die Lernenden sehen (nicht in `::: loesung`, `::: lehrkraft`,
    `::: erwartungshorizont`). Erlaubt bleiben der Notbehelf „Schreibe ins Heft, wenn das Feld nicht reicht“, „ins Heft
    kleben“ und „im Heft nachschlagen“.
  * Karte zum mehrfachen Gebrauch (`schreibraum: karte` im Kopf): Die Karofelder stehen in der Quelle der Karte wie sonst auch,
    der Export zeigt sie aber nicht auf der Karte, sondern auf dem Begleitblatt (`::: {.begleit karte="<Pfad der Karte>"}`,
    filter/arbeitsblatt.lua; Lehrkraft 10.12.2026). Fehler, wenn kein Blatt unter blaetter/ die Karte so einbindet oder ein
    Begleitblatt auf eine fehlende Datei zeigt.
Deterministisch, ohne KI.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_nummern  # noqa: E402

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo

RAUM_KLASSEN = {"karo", "freiflaeche", "luecke", "schueler"}
TEXT_RAUM = re.compile(r"in (der |die |deine[mr]? |eure[rn]? )?Tabelle|in (das|dem) Gerüst|ins Gerüst|auf (die|den) Linien?"
                       r"|in (die|der) Abbildung|im Bild|in den Trennplan", re.I)
ZEICHNUNG = re.compile(r"\b(zeichne|beschrifte|skizzier|konstruier|diagramm|strukturformel|lewis|halbstruktur|mechanismus|concept|mind)"
                       r"|\btrag\w* .*(ein|auf)\b|\bstell\w* .*gra(ph|f)isch", re.I)
RE_HEFT = re.compile(r"\b(ins|im|in (dein|euer|ihr)(em|en)?|in deinem|in eurem) Heft\b", re.I)
HEFT_ERLAUBT = re.compile(r"wenn (das|dein) (Feld|Karofeld|Platz) nicht reicht|ins Heft kleben|kein Heft|nachschlagen", re.I)
LOESUNG_KLASSEN = {"loesung", "erwartungshorizont"}
VERBORGEN = {"loesung", "lehrkraft", "erwartungshorizont"}
RE_BEGLEIT = re.compile(r'^:::+\s*\{[^}]*\.begleit\b[^}]*karte="([^"]+)"', re.M)


def kopf(src: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---\n", src, re.S)
    if not m:
        return {}
    try:
        return yaml.safe_load(m.group(1)) or {}
    except (yaml.YAMLError, ValueError):
        return {}


def text(node) -> str:
    """Sichtbarer Text eines Pandoc-JSON-Knotens (ohne Lösung/Lehrkraft)."""
    teile: list[str] = []

    def lauf(n):
        if isinstance(n, list):
            for x in n:
                lauf(x)
        elif isinstance(n, dict):
            t, c = n.get("t"), n.get("c")
            if t == "Str":
                teile.append(c)
            elif t in ("Space", "SoftBreak", "LineBreak"):
                teile.append(" ")
            elif t in ("Div", "Span") and set(c[0][1]) & VERBORGEN:
                return
            elif t in ("Div", "Span"):
                kopf_attr = dict(c[0][2]).get("kopf")
                if kopf_attr:
                    teile.append(" " + kopf_attr + " ")
                lauf(c[1])
            elif t == "Header":
                lauf(c[2])
            elif c is not None:
                lauf(c)
    lauf(node)
    return re.sub(r"\s+", " ", "".join(teile))


def hat_klasse(node, klassen: set[str]) -> bool:
    if isinstance(node, list):
        return any(hat_klasse(x, klassen) for x in node)
    if isinstance(node, dict):
        t, c = node.get("t"), node.get("c")
        if t in ("Div", "Span") and set(c[0][1]) & klassen:
            return True
        if t == "Table":
            return "Table" in klassen
        if t == "RawBlock" and "schreibraum:" in c[1]:
            return "Raw" in klassen
        return hat_klasse(c, klassen) if c is not None else False
    return False


def hat_raum(item) -> bool:
    if hat_klasse(item, RAUM_KLASSEN | {"Table", "Raw"}):
        return True
    sichtbar = text(item)
    return "☐" in sichtbar or bool(TEXT_RAUM.search(sichtbar))


def geschaetzte_felder(blocks, davor: str = "") -> list[tuple[str, str]]:
    """Karofelder mit zeilen=, deren Höhe sich aus der folgenden Lösung berechnen ließe: [(Zeilen, Auftrag)]."""
    erg: list[tuple[str, str]] = []
    auftrag = davor
    for i, b in enumerate(blocks):
        t, c = b["t"], b.get("c")
        if t in ("Para", "Plain"):
            auftrag = text(b)
        elif t == "OrderedList":
            for item in c[1]:
                erg += geschaetzte_felder(item, auftrag)
            auftrag = text(b)
        elif t == "Div":
            klassen, attr = set(c[0][1]), dict(c[0][2])
            if "karo" not in klassen:
                if not klassen & VERBORGEN:
                    erg += geschaetzte_felder(c[1], auftrag)
                continue
            if "zeilen" not in attr or attr.get("grund"):
                continue
            for n in blocks[i + 1:]:
                if n["t"] != "Div":
                    break
                k = set(n["c"][0][1])
                if k & LOESUNG_KLASSEN:
                    if not hat_typ(n, "Image") and not hat_klasse(n, {"freiflaeche", "abbildung-todo"}) \
                            and not ZEICHNUNG.search(auftrag):
                        erg.append((attr["zeilen"], auftrag))
                    break
                if "karo" in k:
                    break
    return erg


def hat_typ(node, typ: str) -> bool:
    if isinstance(node, list):
        return any(hat_typ(x, typ) for x in node)
    if isinstance(node, dict):
        return node.get("t") == typ or hat_typ(node.get("c"), typ)
    return False


def pruefe_blatt(pfad: Path, wurzel: Path = ROOT) -> list[str]:
    quelle = ab_nummern.quelltext(pfad, wurzel)
    rel = pfad.relative_to(wurzel).as_posix() if pfad.is_relative_to(wurzel) else str(pfad)
    r = subprocess.run(["pandoc", "-f", "markdown", "-t", "json"], input=quelle, capture_output=True, text=True)
    if r.returncode != 0:
        return [f"{rel}: pandoc: {r.stderr.strip()}"]
    fehler: list[str] = []
    zaehler = {"aufgaben": 0, "gemeinsam": 0}

    def liste(blocks, art: str):
        for b in blocks:
            if b["t"] != "OrderedList":
                continue
            for item in b["c"][1]:
                zaehler[art] += 1
                nr = ("G" if art == "gemeinsam" else "") + str(zaehler[art])
                if hat_klasse(item, LOESUNG_KLASSEN) and not hat_raum(item):
                    anfang = text(item)[:60].strip()
                    fehler.append(f"{rel}: Aufgabe {nr} („{anfang} …“) ohne Schreibraum auf dem Blatt "
                                  "(Karofeld ::: {.karo zeilen=n} vor der Lösung; Ausnahme: <!-- schreibraum: Grund -->)")

    def lauf(blocks):
        for b in blocks:
            t, c = b["t"], b.get("c")
            if t == "Div":
                klassen, attr = c[0][1], dict(c[0][2])
                if set(klassen) & VERBORGEN:
                    continue
                k = attr.get("kopf", "")
                if k and RE_HEFT.search(k) and not HEFT_ERLAUBT.search(k):
                    fehler.append(f"{rel}: Aufgabenkopf „{k}“ schickt Aufgaben ins Heft")
                for art in ("aufgaben", "gemeinsam"):
                    if art in klassen:
                        if attr.get("nummer") == "neu":
                            zaehler[art] = 0
                        liste(c[1], art)
                lauf(c[1])
            elif t in ("Para", "Plain", "Header"):
                s = text(b)
                for m in RE_HEFT.finditer(s):
                    satz = s[max(0, s.rfind(".", 0, m.start()) + 1):s.find(".", m.end()) + 1 or len(s)]
                    if not HEFT_ERLAUBT.search(satz):
                        fehler.append(f"{rel}: „{satz.strip()[:90]}“ schickt Aufgaben ins Heft")
            elif t == "OrderedList":
                for item in c[1]:
                    lauf(item)
            elif t == "BulletList":
                for item in c:
                    lauf(item)
            elif t == "BlockQuote":
                lauf(c)

    blocks = json.loads(r.stdout)["blocks"]
    lauf(blocks)
    for wo in umbrueche_ohne_grund(blocks):
        fehler.append(f"{rel}: Seitenumbruch von Hand (.neueseite) bei „{wo[:60].strip()}“: streichen, die Vorlage bricht selbst um "
                      "(Ausnahme mit inhaltlichem Grund: {.neueseite grund=\"…\"})")
    if not hat_klasse(blocks, {"testkopf"}):
        for zeilen, auftrag in geschaetzte_felder(blocks):
            fehler.append(f"{rel}: Feldhöhe von Hand geschätzt (zeilen={zeilen}) bei „{auftrag[:60].strip()} …“: zeilen= streichen, "
                          "der Filter berechnet die Höhe aus der Lösung (Ausnahme: grund=\"…\" am Karofeld)")
    return fehler


def umbrueche_ohne_grund(blocks: list) -> list[str]:
    """Texte der Überschriften und Blöcke mit .neueseite ohne grund="…" (auch verschachtelt)."""
    erg = []
    for b in blocks:
        if b["t"] == "Header":
            attr, inhalt = b["c"][1], b
        elif b["t"] == "Div":
            attr, inhalt = b["c"][0], (b["c"][1] or [{"t": "Plain", "c": []}])[0]
            erg += umbrueche_ohne_grund(b["c"][1])
        else:
            continue
        if "neueseite" in attr[1] and not dict(attr[2]).get("grund"):
            erg.append(text(inhalt) or "leerer Block")
    return erg


def pruefe_karten(wurzel: Path = ROOT) -> list[str]:
    """Karten (schreibraum: karte) brauchen ein Begleitblatt; Begleitblätter zeigen auf vorhandene Dateien."""
    fehler, eingebunden = [], set()
    alle = sorted((wurzel / "blaetter").rglob("*.md"))
    for p in alle:
        rel = p.relative_to(wurzel).as_posix()
        for ziel in RE_BEGLEIT.findall(p.read_text(encoding="utf-8")):
            eingebunden.add(ziel)
            if not (wurzel / ziel).is_file():
                fehler.append(f"{rel}: Begleitblatt zeigt auf {ziel}, die Datei fehlt")
    for p in alle:
        rel = p.relative_to(wurzel).as_posix()
        if str(kopf(p.read_text(encoding="utf-8")).get("schreibraum", "")).strip() == "karte" and rel not in eingebunden:
            fehler.append(f"{rel}: Karte (schreibraum: karte) ohne Begleitblatt mit Karofeldern "
                          f'(::: {{.begleit karte="{rel}"}} in einem Blatt)')
    return fehler


def main(argv: list[str]) -> int:
    wurzel, dateien = ROOT, []
    a = list(argv)
    while a:
        x = a.pop(0)
        if x == "--wurzel" and a:
            wurzel = Path(a.pop(0)).resolve()
        elif x.startswith("-"):
            print(__doc__)
            return 2
        else:
            dateien.append(Path(x).resolve())
    if not dateien:
        dateien = sorted((wurzel / "blaetter").rglob("*.md"))
    fehler = [f for p in dateien for f in pruefe_blatt(p, wurzel)]
    fehler += pruefe_karten(wurzel)
    for f in fehler:
        print(f"FEHLER {f}")
    print(f"{len(dateien)} Blätter geprüft, {len(fehler)} Fehler.")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
