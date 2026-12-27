#!/usr/bin/env python3
"""Bildauftrag: Rahmen, mit dem jedes Modell Abbildungen nach den Beschreibungen im Material zeichnen kann.

Die Beschreibungen stehen im Blatt (`::: {.abbildung-todo …}` vor dem Zeichnen, `::: {.abbildung-beschreibung …}` danach;
Format: docs/abbildungen/abbildung-todo.md im Fach-Repo). Dieses Werkzeug macht daraus einen vollständigen Auftrag, misst das
Ergebnis im Browser nach und trägt es ein. Es zeichnet nicht und ruft keine KI auf. Ausführlich: docs/bildauftrag.md im Kern.

Aufruf (Wurzel des Fach-Repos):
    python3 tools/bildauftrag.py liste [--in ORDNER_ODER_BLATT] [--ids]     offene Aufträge
    python3 tools/bildauftrag.py auftrag <id> [<id> …]                      Auftrag für das Zeichenmodell (Markdown nach stdout)
    python3 tools/bildauftrag.py pruefe <id> [<id> …] [--vorschau ORDNER]   gezeichnete Bilder messen, PNG zum Ansehen
    python3 tools/bildauftrag.py pruefe --alle                              alle Bilder mit bleibender Beschreibung messen
    python3 tools/bildauftrag.py schreibplatz [--in …] [--pruefe]           Gerüste: reichen Linien und Kästen für die Antwort?
    python3 tools/bildauftrag.py fertig <id> --modell "Claude …"            Todo in bleibende Beschreibung umwandeln, Bild einbinden
    python3 tools/bildauftrag.py luecken [--in …] [--ids]                   vorhandene Bilder ohne Beschreibung
    python3 tools/bildauftrag.py entwurf <bild.svg> [<bild.svg> …]          Entwurf der Beschreibung aus einem vorhandenen Bild

`pruefe` meldet FEHLER (Exit 1): Datei fehlt, Text abgeschnitten, Texte überlappen, Text verdeckt, Beschriftung aus LABELS fehlt,
Schrift zu klein, zu wenig Schreibplatz im Gerüst, Kontrast unter 3 : 1, eingebettete Fremdbilder, Folie nicht 1920 × 1080. HINWEISE muss das Modell am Bild ansehen.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import subprocess
import sys
import textwrap
import unicodedata
from pathlib import Path

from pfade import KERN, ROOT as WURZEL  # noqa: E402
import abbildungen_inventar as inv  # noqa: E402

STIL = WURZEL / "docs" / "abbildungen" / "zeichenstil.md"
OFFEN = "AUSFÜLLEN"
FOLIE_MIN_PX = 36          # Schrift auf Folien, bezogen auf 1920 px Breite
PT_RICHTWERT, PT_MINIMUM = 9.0, 7.0
PT_INDEX = 5.5             # Hoch- und Tiefstellungen dürfen kleiner sein
ALTBESTAND_PLATZ = WURZEL / "docs" / "abbildungen" / "schreibplatz_altbestand.txt"   # Gerüste vor der Regel (nur Hinweis)
MM_JE_ZEICHEN = 3.0        # Handschrift: „kondensieren“ (12 Zeichen) braucht knapp 4 cm
MM_ZEILE = 8.0             # Abstand der Schreiblinien und Höhe je Zeile in einem leeren Kasten
PAAR_RE = re.compile(r"[_-](geruest|schueler|loesung|ohne_streifen)$")


class Bild:
    """Eine Beschreibung im Material mit den Bilddateien, die zu ihr gehören."""

    def __init__(self, md: Path, zeile: int, attr: dict, text: str):
        self.md, self.zeile, self.attr, self.text = md, zeile, attr, text
        self.id = attr.get("id", "")
        self.offen = attr["_art"] == "todo"
        self.dateien = self._dateien()

    def _dateien(self) -> list[Path]:
        a = self.attr
        if a.get("ersetzt"):
            return [(self.md.parent / x).resolve() for x in a["ersetzt"].split()]
        if a.get("datei"):
            return inv.beschriebene_dateien(self.md, a)
        if not self.offen and (m := inv.BILD_RE.search(a.get("_danach", ""))):
            haupt = (self.md.parent / m["pfad"]).resolve()
        elif m := re.search(r"[Ss]ave [^\n]*?\bas\s+[\"“`]?([\w./-]+\.svg)", self.text):
            haupt = (self.md.parent / m[1]).resolve()
        else:
            haupt = (self.md.parent / "img" / (self.id.replace("-", "_") + ".svg")).resolve()
        if a.get("geruest") != "ja":
            return [haupt]
        # Lösung zuerst, dann das Gerüst; ältere Bilder heißen „…_schueler“ statt „…_geruest“
        grund = re.sub(r"[_-](geruest|schueler)$", "", haupt.stem)
        loesung = haupt.with_name(grund + haupt.suffix)
        namen = [haupt.with_name(grund + e + haupt.suffix) for e in ("_geruest", "_schueler", "-geruest")]
        if not loesung.exists():
            loesung = haupt
        return [loesung, next((n for n in namen if n.exists() and n != loesung), namen[0])]

    @property
    def folie(self) -> bool:
        return "slide 16:9" in self.feld("TYPE") or any("/projektion/" in d.as_posix() for d in self.dateien)

    def feld(self, name: str) -> str:
        treffer = list(inv.FELD_RE.finditer(self.text))
        for i, m in enumerate(treffer):
            if m[1] == name:
                ende = treffer[i + 1].start() if i + 1 < len(treffer) else len(self.text)
                return self.text[m.end():ende].strip()
        return ""

    def beschriftungen(self) -> list[str]:
        """Texte aus LABELS: alles in geraden Anführungszeichen, ohne Doppelte."""
        return list(dict.fromkeys(re.findall(r'"([^"\n]+)"', self.feld("LABELS"))))

    def breite_mm(self, datei: Path) -> float | None:
        """Druckbreite: wie im Blatt eingebunden, sonst Attribut breite=."""
        for m in inv.BILD_RE.finditer(self.md.read_text(encoding="utf-8")):
            if (self.md.parent / m["pfad"]).resolve() == datei and (b := re.search(r"width=([\d.]+)mm", m["attr"] or "")):
                return float(b[1])
        return float(self.attr["breite"]) if self.attr.get("breite") else None


def rel(p: Path) -> str:
    return str(p.relative_to(WURZEL)) if p.is_relative_to(WURZEL) else str(p)


def alle_bilder() -> list[Bild]:
    return [Bild(md, z, attr, text) for md in inv.markdown_dateien()
            for z, attr, text in inv.todos(md.read_text(encoding="utf-8"), alle=True)]


def waehle(ids: list[str], bilder: list[Bild]) -> list[Bild]:
    nach_id = {b.id: b for b in bilder}
    if fehlt := [i for i in ids if i not in nach_id]:
        sys.exit("Keine Beschreibung mit der id: " + ", ".join(fehlt) + " (Übersicht: python3 tools/bildauftrag.py liste)")
    return [nach_id[i] for i in ids]


def im_bereich(p: Path, bereich: str | None) -> bool:
    if not bereich:
        return True
    b = (WURZEL / bereich).resolve()
    return p == b or p.is_relative_to(b)


# ------------------------------------------------------------------------------------------------ Liste und Lücken
def liste(bereich: str | None, nur_ids: bool) -> int:
    offen = [b for b in alle_bilder() if b.offen and im_bereich(b.md, bereich)]
    if nur_ids:
        print("\n".join(b.id for b in offen))
        return 0
    blatt = None
    for b in offen:
        if b.md != blatt:
            blatt = b.md
            print(f"\n{rel(b.md)}")
        art = "Folie" if b.folie else ("überarbeiten" if b.attr.get("ersetzt") else "neu")
        print(f"  {b.id}  [{art}]  {b.attr.get('titel', '')}")
    neu = sum(1 for b in offen if not b.attr.get("ersetzt"))
    print(f"\n{len(offen)} offene Aufträge: {neu} neu, {len(offen) - neu} Überarbeitungen vorhandener Bilder.")
    return 0


def generiert() -> set[str]:
    """Strukturformeln, die ohne Zeichenmodell aus molekuele.yaml entstehen."""
    y = inv.DIAGRAMME / "molekuele.yaml"
    return set(re.findall(r"^\s*-?\s*(?:name|datei|id):\s*([\w\-]+)", y.read_text(encoding="utf-8"), re.M)) if y.exists() else set()


def finde_luecken(bereich: str | None = None) -> list[tuple[Path, str]]:
    """Vorhandene Bilder ohne Beschreibung: (Datei, Fundstelle). Ein Gerüst gilt als beschrieben, wenn sein Hauptbild es ist."""
    def stamm(p: Path) -> str:
        s = p.stem
        while (k := PAAR_RE.sub("", s)) != s:
            s = k
        return str(p.parent / s)
    beschrieben = {stamm(d) for b in alle_bilder() for d in b.dateien}
    formeln = generiert()
    wo: dict[Path, str] = {}
    for md in inv.markdown_dateien():
        for m in inv.BILD_RE.finditer(md.read_text(encoding="utf-8")):
            if not m["pfad"].startswith(("http:", "https:")):
                wo.setdefault((md.parent / m["pfad"]).resolve(), rel(md))
    for ordner in inv.ORDNER:
        for p in (WURZEL / ordner).rglob("*.svg"):
            if p.parent.name in ("projektion", "lernlandkarte"):   # alles andere ohne Einbindung ist verwaist
                wo.setdefault(p.resolve(), "nicht in einem Blatt eingebunden")
    aus, gesehen = [], set()
    # Hauptbild vor Gerüst, damit je Paar die Lösung in der Liste steht
    for p in sorted(wo, key=lambda q: (stamm(q), bool(re.search(r"[_-](geruest|schueler)$", q.stem)), q.name)):
        if (not p.exists() or not im_bereich(p, bereich) or re.search(r"(^|_)qr_", p.name) or any(p.stem == f or p.stem.startswith(f + "_") for f in formeln)
                or stamm(p) in beschrieben or stamm(p) in gesehen):
            continue
        gesehen.add(stamm(p))
        aus.append((p, wo[p]))
    return aus


def luecken(bereich: str | None, nur_ids: bool) -> int:
    l = finde_luecken(bereich)
    if nur_ids:
        print("\n".join(rel(p) for p, _ in l))
        return 0
    ordner = None
    for p, wo in l:
        if p.parent != ordner:
            ordner = p.parent
            print(f"\n{rel(ordner)}/")
        print(f"  {p.name}  ({wo})")
    print(f"\n{len(l)} Bilder ohne Beschreibung (ein Gerüst zählt mit seinem Hauptbild; QR-Codes und Formeln aus molekuele.yaml ausgenommen).")
    return 0


# ------------------------------------------------------------------------------------------------ Entwurf aus vorhandenem Bild
def svg_texte(quelle: str) -> list[str]:
    quelle = re.sub(r"<(defs|style|title|desc)\b.*?</\1>", "", quelle, flags=re.S)
    roh = [html.unescape(re.sub(r"<[^>]+>", "", t)) for t in re.findall(r"<text\b[^>]*>(.*?)</text>", quelle, re.S)]
    return list(dict.fromkeys(t for t in (re.sub(r"\s+", " ", x).strip() for x in roh) if t))


def entwurf(datei: Path) -> str:
    """Beschreibung mit allem, was sich aus der SVG ablesen lässt; TYPE, PURPOSE und CONTENT füllt ein Modell aus, das das Bild ansieht."""
    if datei.suffix != ".svg":
        return f'<!-- {rel(datei)}: keine SVG, Beschreibung von Hand schreiben -->'
    q = datei.read_text(encoding="utf-8")
    geruest = next((g for g in (datei.with_name(datei.stem + "_geruest.svg"),) if g.exists()), None)
    m = re.search(r'<svg[^>]*?width="([\d.]+)"[^>]*?height="([\d.]+)"', q) or re.search(r'viewBox="[\d.-]+ [\d.-]+ ([\d.]+) ([\d.]+)"', q)
    b, h = (float(m[1]), float(m[2])) if m else (0, 0)
    index, modelle, bild_modelle = inv.skript_index()
    skript = inv.skript_fuer(datei.stem, index)
    modell = bild_modelle.get(skript, {}).get(datei.name) or modelle.get(skript) or inv.git_modelle(datei)[0]
    ort, alt, breite, eingebunden = "", "", "160", False
    for md in inv.markdown_dateien():
        for e in inv.BILD_RE.finditer(md.read_text(encoding="utf-8")):
            if not eingebunden and (md.parent / e["pfad"]).resolve() == datei:
                eingebunden, alt, ort = True, e["alt"].strip(), f"{rel(md)}:{md.read_text(encoding='utf-8').count(chr(10), 0, e.start()) + 1}"
                if w := re.search(r"width=([\d.]+)mm", e["attr"] or ""):
                    breite = w[1]
    folie = "/projektion/" in datei.as_posix()
    farben: dict[str, int] = {}
    for f in re.findall(r'(?:fill|stroke)="(#[0-9A-Fa-f]{6})"', q):
        farben[f.upper()] = farben.get(f.upper(), 0) + 1
    farbliste = ", ".join(sorted(farben, key=lambda k: -farben[k])[:10])
    hoehe = round(float(breite) * h / b) if b else 50
    attr = [f'id="{datei.stem.replace("_", "-").lower()}"', f'titel="{(alt or OFFEN).replace(chr(34), chr(39))}"']
    if not eingebunden:
        attr.append('datei="' + " ".join(rel(x) for x in (datei, geruest) if x) + '"')
    attr += (["geruest=ja"] if geruest else []) + [f"breite={float(breite):g}", f"hoehe={hoehe}", f'modell="{modell}"']
    gross = [f'{b:g} × {h:g} px']
    texte = svg_texte(q)
    labels = "\n".join(f'- {OFFEN}: "{t.replace(chr(34), "”")}"' for t in texte)
    kopf = f"<!-- Fundstelle: {ort or 'in keinem Blatt'}; Skript: {skript or 'unbekannt'}. Bild ansehen, jedes {OFFEN} ersetzen, diese Zeile löschen. -->"
    gr = ""
    if geruest:
        fehlt = [t for t in texte if t not in svg_texte(geruest.read_text(encoding="utf-8"))]
        gr = f"SCAFFOLD (student version): {OFFEN}. These labels are not in the scaffold: " + (", ".join(f'"{t}"' for t in fehlt) or "none") + ".\n"
    return (f"{kopf}\n::: {{.abbildung-beschreibung {' '.join(attr)}}}\n"
            f"TYPE: {'Projection slide 16:9. ' if folie else ''}{OFFEN}.\n"
            f"PURPOSE: {OFFEN}.\nCONTENT:\n1. {OFFEN}. (canvas {gross[0]}; colors by frequency: {farbliste})\n"
            + (f"LABELS (German, use this text exactly):\n{labels}\n" if texte else "LABELS: none\n") + gr +
            f"DO NOT SHOW: {OFFEN}.\nCHECK: {OFFEN}.\n"
            + ("  The slide has the size 1920 × 1080 px. The smallest text is 36 px high or larger.\n" if folie else
               f"  At a print width of {float(breite):g} mm: Use 9 pt. Use 7 pt or larger only if this clearly improves the layout.\n") + ":::\n")


# ------------------------------------------------------------------------------------------------ Auftrag
def vorbilder(b: Bild, bilder: list[Bild], n: int = 2) -> list[tuple[str, str]]:
    """Fertige Bilder als Muster: gleiche Art (Folie oder nicht), möglichst gleicher Ordner und gleicher Bildtyp."""
    index, _, _ = inv.skript_index()
    wort = lambda x: set(re.findall(r"[a-z]{5,}", x.feld("TYPE").lower())) - {"version", "versions", "solution", "scaffold", "drawing", "panels"}
    kandidaten = []
    for k in bilder:
        if k.offen or k.id == b.id or k.folie != b.folie or not k.dateien[0].exists():
            continue
        teile = len(os.path.commonprefix([k.md.relative_to(WURZEL).parts, b.md.relative_to(WURZEL).parts]))
        kandidaten.append((-(2 * len(wort(k) & wort(b)) + teile), rel(k.dateien[0]), k))
    return [(rel(k.dateien[0]), inv.skript_fuer(k.dateien[0].stem, index)) for _, _, k in sorted(kandidaten, key=lambda t: t[:2])[:n]]


def umgebung(skript: str) -> tuple[list[str], list[str]]:
    """Bausteine, die das vorhandene Skript importiert, und Tests, die es prüfen."""
    module = re.findall(r"^\s*(?:from|import)\s+([\w]+)", (inv.DIAGRAMME / skript).read_text(encoding="utf-8"), re.M)
    bausteine = [f"tools/diagramme/{m}.py" for m in dict.fromkeys(module) if m != "zeichnen" and (inv.DIAGRAMME / f"{m}.py").exists()]
    tests = [rel(t) for t in sorted((WURZEL / "tests" / "diagramme").glob("*.py"))
             if re.search(rf"\b{re.escape(Path(skript).stem)}\b", t.read_text(encoding="utf-8"))]
    return bausteine, tests


def eingebaute_hoehe(b: Bild) -> str:
    """Höhe, mit der das Bild schon im Blatt steht (height=…mm), sonst leer."""
    for m in inv.BILD_RE.finditer(b.md.read_text(encoding="utf-8")):
        if (b.md.parent / m["pfad"]).resolve() == b.dateien[0] and (h := re.search(r"height=([\d.]+)mm", m["attr"] or "")):
            return h[1]
    return ""


def punkte(b: Bild) -> list[str]:
    aus = [f"Inhalt {m[1]}: {re.sub(chr(92) + 's+', ' ', m[2]).strip()}"
           for m in re.finditer(r"^\s*(\d+)\.\s+(.*?)(?=^\s*\d+\.\s|\Z)", b.feld("CONTENT"), re.M | re.S)]
    if b.attr.get("geruest") == "ja":
        aus.append("Gerüst: " + re.sub(r"\s+", " ", b.feld("SCAFFOLD")))
        aus.append(f"Schreibplatz: Linien je Zeichen der Antwort {MM_JE_ZEICHEN:g} mm lang, {MM_ZEILE:g} mm Abstand; leere Kästen {MM_ZEILE:g} mm hoch je Zeile "
                   "(gedruckt, für die Handschrift). Reicht die Breite nicht, mehrere Linien untereinander")
    for name, wort in (("DO NOT SHOW", "Fehlt im Bild"), ("CHECK", "Prüfung")):
        saetze = re.split(r"(?<=[.!?])\s+(?=[A-Z])", re.sub(r"\s+", " ", b.feld(name)))
        saetze = re.sub(r"\n(?=Avoid this\b)", " ", "\n".join(saetze)).split("\n")   # „Avoid this.“ gehört zum Satz davor
        aus += [f"{wort}: {s}" for s in saetze if s]
    return aus


def auftrag(b: Bild, bilder: list[Bild]) -> str:
    index, _, _ = inv.skript_index()
    vorhanden = inv.skript_fuer(b.dateien[0].stem, index) if b.attr.get("ersetzt") else ""
    z = [f"# Bildauftrag {b.id}", "",
         "Du zeichnest eine Abbildung für Unterrichtsmaterial: ein Python-Skript, das SVG-Dateien schreibt. Der Auftrag ist vollständig. "
         "Weicht er von deinem Geschmack ab, gilt der Auftrag. Lässt sich eine Stilregel mit der Beschreibung nicht einhalten, gilt die Beschreibung. Ist er fachlich falsch oder widersprüchlich, zeichne nicht, sondern melde die Stelle.", "",
         "## Ergebnis", ""]
    z += [f"- `{rel(d)}`" + (" (Gerüst für die Lernenden)" if i and b.attr.get("geruest") == "ja" else "")
          + (" – gibt es schon, wird überschrieben" if d.exists() else "") for i, d in enumerate(b.dateien)]
    z.append(f"- Skript: `{'tools/diagramme/' + vorhanden}` – nur die Zeichenfunktion dieses Bilds neu schreiben, andere Bilder des Skripts bleiben gleich"
             if vorhanden.endswith(".py") else "- Skript: `tools/diagramme/<stufe>_<uv>_<thema>.py`, ein Skript je Blatt")
    tests: list[str] = []
    if vorhanden.endswith(".py"):
        bausteine, tests = umgebung(vorhanden)
        if bausteine:
            z.append("- Bausteine, die das Skript schon nutzt: " + ", ".join(f"`{x}`" for x in bausteine))
        if tests:
            z.append("- Tests, die danach bestehen müssen: " + ", ".join(f"`{x}`" for x in tests)
                     + ". Prüft ein Test eine Zahl oder einen Text, den die Beschreibung bewusst ändert, passe den Test an.")
        z.append(f"- Modellangabe im Skript: nur für diese Bilder, `MODELL_BILD = {{\"{b.dateien[0].name}\": \"<dein Modellname>\"}}`. `MODELL` gilt für das ganze Skript und bleibt.")
    if b.folie:
        z.append("- Größe: 1920 × 1080 px, Schrift mindestens 36 px")
    elif b.attr.get("breite"):
        mm = float(b.attr["breite"])
        z.append(f"- Druckbreite {mm:g} mm" + (f", Höhe etwa {b.attr['hoehe']} mm" if b.attr.get("hoehe") else "")
                 + f". Bei einer Zeichenfläche von {mm * 6:g} px Breite (6 px je mm) sind 9 pt = 19 px und 7 pt = 15 px Schriftgröße.")
    if (h := eingebaute_hoehe(b)) and b.attr.get("hoehe") and abs(float(h) - float(b.attr["hoehe"])) > 1:
        z.append(f"- Im Blatt steht das Bild heute mit height={h}mm. Es gilt die Höhe aus der Beschreibung; passe danach `height=` im Blatt an das Seitenverhältnis an.")
    z += [f"- Blatt zum Nachlesen des Zusammenhangs: `{rel(b.md)}`, Zeile {b.zeile}", "",
          "## Beschreibung (verbindlich, Beschriftungen wörtlich)", "", "```text", textwrap.dedent(b.text).strip(), "```", ""]
    if STIL.exists():
        text = STIL.read_text(encoding="utf-8").strip()
        z += [re.sub(r"^#", "##", x) if x.startswith("#") else x for x in text.splitlines()] + [""]
    if v := vorbilder(b, bilder):
        z += ["## Muster", "", "Sieh dir zuerst diese fertigen Bilder an (PNG daneben) und übernimm Aufbau und Bausteine des Skripts durch Import:", ""]
        z += [f"- `{bild}`" + (f", Skript `tools/diagramme/{s}`" if s.endswith(".py") else "") for bild, s in v] + [""]
    z += ["## Ablauf", "",
          "1. Schreibe zuerst das Raster als Konstanten: Zeichenfläche, Ränder, Kästen, Zeilen für Text. Rechne Positionen daraus aus, statt Zahlen zu raten.",
          "2. Schreibe das Skript mit einer Funktion je Bild" + ("" if vorhanden.endswith(".py") else " und `MODELL = \"<dein Modellname>\"` am Kopf") + ". Gerüst und Lösung kommen aus derselben Funktion.",
          "3. Führe das Skript aus und miss nach: "
          f"`python3 tools/bildauftrag.py pruefe {b.id} --vorschau /tmp/bild`. Behebe jeden FEHLER.",
          "4. Sieh dir die PNG aus `/tmp/bild` an. Gehe die Abnahmeliste Punkt für Punkt durch und notiere je Punkt, was du im Bild siehst.",
          "5. Ändere und prüfe erneut, höchstens drei Runden. Bleibt danach ein Punkt offen, lass das Todo stehen, ergänze darin eine Zeile "
          "`NOTE (<Modell>):` mit dem Problem und melde das Bild als offen.",
          "6. Rechnet das Bild etwas aus oder zählt es Teilchen, prüfe Bilanzen und Werte in einem kleinen Test unter `tests/diagramme/`."
          + (" Lass die oben genannten Tests laufen." if tests else ""),
          f"7. PNG für docx: `node tools/diagramme/svg2png.cjs {' '.join(rel(d) for d in b.dateien)}`. Eintragen: "
          f"`python3 tools/bildauftrag.py fertig {b.id} --modell \"<dein Modellname>\"`.", "",
          "## Abnahmeliste", ""]
    z += [f"- [ ] {p}" for p in punkte(b)]
    if b.beschriftungen():
        z.append("- [ ] Jede Beschriftung steht am richtigen Bildteil: " + ", ".join(f"„{t}“" for t in b.beschriftungen()))
    return "\n".join(z) + "\n"


# ------------------------------------------------------------------------------------------------ Prüfung
def normal(s: str) -> str:
    """Für den Vergleich: Hoch-/Tiefstellungen als normale Zeichen, ohne Leerraum, Trennstriche und Pfeile (oft gezeichnet)."""
    s = unicodedata.normalize("NFKC", s)
    return re.sub(r"[\s\u00ad\u200b_→←↔⇌⟶]", "", s).translate(str.maketrans({"−": "-", "–": "-", "‑": "-", "·": "·", "’": "'"})).casefold()


def bewerte(b: Bild, datei: Path, m: dict) -> tuple[list[str], list[str]]:
    fehler, hinweise = [], []
    geruest = datei != b.dateien[0]
    if m["fremd"]:
        fehler.append("eingebettete Bilder oder Links: " + ", ".join(m["fremd"])[:200])
    fehler += [f"Text abgeschnitten: „{t}“" for t in m["abgeschnitten"]]
    fehler += [f"Texte überlappen: „{x}“ und „{y}“" for x, y in m["ueberlappt"]]
    fehler += [f"Text von einer Fläche verdeckt: „{t}“" for t in m["verdeckt"]]
    hinweise += [f"Linie läuft durch Text: „{t}“" for t in m["linie"]]
    for t, k in m["kontrast"]:
        (fehler if k < 3 else hinweise).append(f"Kontrast {k} : 1 bei „{t}“ (Ziel 4,5 : 1)")
    if b.folie:
        if abs(m["breite"] / m["hoehe"] - 16 / 9) > 0.01:
            fehler.append(f"Folie ist nicht 16 : 9 ({m['breite']:g} × {m['hoehe']:g} px)")
        for t in m["texte"]:
            px = t["px"] * 1920 / m["breite"]
            if px < FOLIE_MIN_PX - 0.5:
                fehler.append(f"Schrift {px:.0f} px bei „{t['text'][:40]}“ (Folie: mindestens {FOLIE_MIN_PX} px)")
    elif mm := b.breite_mm(datei):
        pt = lambda px: px / m["breite"] * mm * 72 / 25.4
        for t in m["texte"]:
            gross, klein = pt(t["px"]), pt(t["pxKlein"])
            if len(t["text"]) <= 3 and re.fullmatch(r"[\d+\-−–⁺⁻]+|[δΔ][+−-]", t["text"]):
                gross, klein = max(gross, PT_MINIMUM) if gross >= PT_INDEX else gross, gross
            if gross < PT_MINIMUM - 0.1:
                fehler.append(f"Schrift {gross:.1f} pt bei „{t['text'][:40]}“ (Druckbreite {mm:g} mm, mindestens {PT_MINIMUM:g} pt)")
            elif klein < PT_INDEX - 0.1:
                fehler.append(f"Hoch- oder Tiefstellung {klein:.1f} pt bei „{t['text'][:40]}“ (mindestens {PT_INDEX:g} pt)")
            elif gross < PT_RICHTWERT - 0.15:
                hinweise.append(f"Schrift {gross:.1f} pt bei „{t['text'][:40]}“ (Richtwert {PT_RICHTWERT:g} pt)")
    else:
        hinweise.append("Druckbreite unbekannt (breite= fehlt), Schriftgröße nicht geprüft")
    zeichen = re.compile(r"[⊕⊖+\-−±]")    # oft als Form gezeichnet, nicht als Text
    alles = normal("".join(t["text"] for t in m["texte"]))
    if geruest:
        da = [t for t in b.beschriftungen() if normal(t) in alles]
        hinweise.append("Im Gerüst stehen: " + (", ".join(f"„{t}“" for t in da) or "keine Beschriftungen") + ". Mit SCAFFOLD vergleichen, die Lösung darf nicht dabei sein.")
    else:
        for t in b.beschriftungen():
            if normal(t) not in alles and not zeichen.fullmatch(t):
                teile = [w for w in t.split() if normal(w) not in alles]
                if teile or not t.split():
                    fehler.append(f"Beschriftung aus LABELS fehlt: „{t}“")
                else:
                    hinweise.append(f"Beschriftung nicht am Stück gefunden (umbrochen?): „{t}“")
    return fehler, hinweise


def schreibplatz(geruest: dict, loesung: dict, mm: float) -> list[str]:
    """Reicht im Gerüst der Platz für die Antworten? Antwort = Text der Lösung, der im Gerüst fehlt. Sie gehört zur Schreiblinie
    direkt darunter, sonst zum kleinsten Kasten um sie herum. Einzelne Symbole und Ladungen in Kästen gelten als Zeichnung."""
    f, fl, aus = mm / geruest["breite"], mm / loesung["breite"], []
    if abs(geruest["hoehe"] / geruest["breite"] - loesung["hoehe"] / loesung["breite"]) > 0.02:
        return []                                        # anderes Format: nicht vergleichbar
    da = [(normal(t["text"]), t["x"] * f, t["y"] * f) for t in geruest["texte"]]
    linien, kaesten = {}, {}
    for t in loesung["texte"]:
        x, y, b, h = (t[k] * fl for k in ("x", "y", "w", "h"))
        if t["gedreht"] or any(n == normal(t["text"]) and abs(x - gx) < 6 and abs(y - gy) < 6 for n, gx, gy in da):
            continue
        mitte, antwort = x + b / 2, t["text"]
        for n, gx, gy in da:                             # vorgedrucktes Stichwort („Stoff:“) zählt nicht zur Antwort
            if n.endswith(":") and normal(antwort).startswith(n) and abs(x - gx) < 6 and abs(y - gy) < 6:
                antwort = antwort.split(":", 1)[1].strip()
                break
        unter = [(abs(q["y"] * f - y - h), i) for i, q in enumerate(geruest["waagerecht"])
                 if q["w"] * f > 8 and q["x"] * f - 2 < mitte < (q["x"] + q["w"]) * f + 2 and -2 < q["y"] * f - y - h < 6]
        um = [(q["w"] * q["h"], i) for i, q in enumerate(geruest["kaesten"])
              if q["x"] * f < mitte < (q["x"] + q["w"]) * f and q["y"] * f < y + h / 2 < (q["y"] + q["h"]) * f]
        if unter:
            linien.setdefault(min(unter)[1], []).append(antwort)
        elif um and len(normal(antwort)) > 4:
            kaesten.setdefault(min(um)[1], []).append(antwort)
    for i, teile in kaesten.items():
        q = geruest["kaesten"][i]
        b, h = q["w"] * f, q["h"] * f
        belegt = sum(q["x"] < t["x"] + t["w"] / 2 < q["x"] + q["w"] and q["y"] < t["y"] + t["h"] / 2 < q["y"] + q["h"] for t in geruest["texte"])
        if belegt > 5:                                   # Bildfläche mit vielen Texten, kein Schreibfeld
            continue
        zeilen, braucht = int((h + 1 - 4 * belegt) // MM_ZEILE), sum(map(len, teile)) * MM_JE_ZEICHEN
        if zeilen < 1 or braucht > zeilen * (b - 3) + 3:
            aus.append(f"Kasten {b:.0f} × {h:.0f} mm zu klein für „{' '.join(teile)[:50]}“ (handschriftlich etwa {braucht:.0f} mm, je Zeile {MM_ZEILE:g} mm hoch)")
    bloecke: list[list] = []                             # Linien untereinander sind ein Schreibfeld
    for i in sorted(linien, key=lambda k: geruest["waagerecht"][k]["y"]):
        q = geruest["waagerecht"][i]
        e = (q["x"] * f, q["y"] * f, q["w"] * f, linien[i])
        block = next((b for b in bloecke if abs(b[-1][0] - e[0]) < 3 and e[1] - b[-1][1] < 11), None)
        block.append(e) if block else bloecke.append([e])
    for block in bloecke:
        teile = [t for e in block for t in e[3]]
        platz, braucht = sum(e[2] for e in block), sum(map(len, teile)) * MM_JE_ZEICHEN
        if braucht > platz + 3:
            aus.append(f"Schreiblinie {platz:.0f} mm zu kurz für „{' '.join(teile)[:50]}“ (handschriftlich etwa {braucht:.0f} mm)")
        abstand = min((b[1] - a[1] for a, b in zip(block, block[1:])), default=MM_ZEILE)
        if abstand < MM_ZEILE - 0.5:
            aus.append(f"Schreiblinien nur {abstand:.1f} mm auseinander bei „{teile[0][:40]}“ (mindestens {MM_ZEILE:g} mm)")
    return aus


def altbestand_platz() -> set[str]:
    if not ALTBESTAND_PLATZ.is_file():
        return set()
    return {z.strip() for z in ALTBESTAND_PLATZ.read_text(encoding="utf-8").splitlines() if z.strip() and not z.startswith("#")}


def geruestpaare(bereich: str | None = None) -> list[tuple[Path, Path, float]]:
    """(Gerüst, Lösung, Druckbreite) aller im Material eingebundenen Gerüste mit Lösungsbild; je Gerüst die kleinste Druckbreite."""
    breiten: dict[Path, float] = {}
    for md in sorted(p for o in ("blaetter", "pool") for p in (WURZEL / o).rglob("*.md")):
        for m in inv.BILD_RE.finditer(md.read_text(encoding="utf-8")):
            d = (md.parent / m["pfad"]).resolve()
            if d.suffix == ".svg" and re.search(r"[_-](geruest|schueler)$", d.stem) and (b := re.search(r"width=([\d.]+)mm", m["attr"] or "")):
                breiten[d] = min(float(b[1]), breiten.get(d, 999.0))
    aus = []
    for d, mm in sorted(breiten.items()):
        grund = re.sub(r"[_-](geruest|schueler)$", "", d.stem)
        loesung = next((x for x in (d.with_name(grund + e + ".svg") for e in ("", "_loesung")) if x.exists()), None)
        if d.exists() and loesung and im_bereich(d, bereich):
            aus.append((d, loesung, mm))
    return aus


def platz(bereich: str | None, streng: bool) -> int:
    """Schreibplatz aller Gerüste messen. streng: Exit 1 bei Befunden außerhalb des Altbestands und bei erledigten Einträgen darin."""
    paare, alt = geruestpaare(bereich), altbestand_platz()
    werte = messe(list(dict.fromkeys(x for g, l, _ in paare for x in (g, l)))) if paare else {}
    neu, bekannt = 0, set()
    for g, l, mm in paare:
        befunde = schreibplatz(werte[g], werte[l], mm)
        if not befunde:
            continue
        ist_alt = rel(g) in alt
        bekannt |= {rel(g)} if ist_alt else set()
        neu += not ist_alt
        if not (streng and ist_alt):
            print(f"{'Altbestand' if ist_alt else 'FEHLER'} {rel(g)} ({mm:g} mm breit)")
            for b in befunde:
                print("   ", b)
    erledigt = sorted(alt - bekannt) if bereich is None else []
    for e in erledigt:
        print(f"FEHLER erledigt oder nicht mehr vorhanden, aus {ALTBESTAND_PLATZ.name} streichen: {e}")
    print(f"{len(paare)} Gerüste gemessen, {neu} mit zu wenig Schreibplatz, {len(bekannt)} im Altbestand.")
    return 1 if streng and (neu or erledigt) else 0


def messe(dateien: list[Path], vorschau: Path | None = None) -> dict[Path, dict]:
    if vorschau:
        vorschau.mkdir(parents=True, exist_ok=True)
    auf = [{"svg": str(d), "png": str(vorschau / (d.stem + ".png")) if vorschau else None} for d in dateien]
    r = subprocess.run(["node", str(KERN / "werkzeuge" / "bildpruefung.cjs")], input=json.dumps(auf), capture_output=True, text=True)
    if r.returncode:
        sys.exit("Messung im Browser fehlgeschlagen: " + r.stderr[:600])
    return {Path(x["svg"]): x for x in json.loads(r.stdout)}


def pruefe(auswahl: list[Bild], vorschau: Path | None = None, kurz: bool = False) -> int:
    da = [d for b in auswahl for d in b.dateien if d.exists() and d.suffix == ".svg"]
    werte = messe(list(dict.fromkeys(da)), vorschau) if da else {}
    n, alt = 0, altbestand_platz()
    for b in auswahl:
        for d in b.dateien:
            if d.suffix != ".svg" and d.exists():
                continue
            fehler, hinweise = bewerte(b, d, werte[d]) if d in werte else (
                ([], [f"kein eigenes Gerüst {d.name}"]) if not b.offen and d != b.dateien[0] else (["Datei fehlt"], []))
            if d in werte and d != b.dateien[0] and b.dateien[0] in werte and (mm := b.breite_mm(d)):
                (hinweise if rel(d) in alt else fehler).extend(schreibplatz(werte[d], werte[b.dateien[0]], mm))
            n += len(fehler)
            if fehler or not kurz:
                print(f"{'FEHLER' if fehler else 'ok    '} {b.id}: {rel(d)}")
            for f in fehler:
                print("   FEHLER:", f)
            for h in [] if kurz else hinweise:
                print("   Hinweis:", h)
    print(f"{len(da)} Bilder gemessen, {n} Fehler." + (f" Vorschau: {vorschau}" if vorschau else ""))
    return 1 if n else 0


# ------------------------------------------------------------------------------------------------ Eintragen
def offene_kaesten(davor: str) -> set[str]:
    """Klassen der Kästen (`:::`), die am Ende von `davor` noch offen sind."""
    stapel: list[str] = []
    for m in re.finditer(r"^[ \t]*:{3,}[ \t]*(.*)$", davor, re.M):
        if m[1].strip():
            stapel.append(m[1])
        elif stapel:
            stapel.pop()
    return {k for s in stapel for k in re.findall(r"^[\w-]+|(?<=\.)[\w-]+", re.sub(r'"[^"]*"', "", s.strip()))}


def trage_ein(text: str, b: Bild, modell: str) -> str:
    """Todo-Block durch die bleibende Beschreibung ersetzen und, wenn nötig, das Bild direkt danach einbinden."""
    for m in inv.TODO_RE.finditer(text):
        if m["art"] == "todo" and re.search(rf'\bid="?{re.escape(b.id)}"?(?=[\s"}}]|$)', m["attr"]):
            break
    else:
        raise ValueError(f"{b.id}: Todo nicht gefunden")
    attr = re.sub(r'\s*\bersetzt=(?:"[^"]*"|\S+)', "", m["attr"]).rstrip() + f' modell="{modell}"'
    ind, zaun = m["ind"], m["zaun"]
    block = f"{ind}{zaun} {{.abbildung-beschreibung{attr}}}\n{m['text']}{ind}{zaun}"
    danach = text[m.end():]
    if b.attr.get("datei") or re.match(r"\s*!\[", danach):
        return text[:m.start()] + block + danach
    pfad = Path(os.path.relpath(b.dateien[0], b.md.parent)).as_posix()
    breite = f"{{width={float(b.attr['breite']):g}mm}}" if b.attr.get("breite") else ""
    bild = f"{ind}![{b.attr.get('titel', '')}]({pfad}){breite}"
    fassungen = set((b.attr.get("fassungen") or "schueler loesung lehrkraft").split())
    huelle = {frozenset({"lehrkraft"}): "lehrkraft", frozenset({"loesung", "lehrkraft"}): "loesung"}.get(frozenset(fassungen))
    if huelle and huelle not in offene_kaesten(text[:m.start()]):
        aussen = zaun + ":"
        block, bild = f"{ind}{aussen} {huelle}\n{block}", f"{bild}\n{ind}{aussen}"
    return f"{text[:m.start()]}{block}\n\n{bild}{danach}"


def fertig(b: Bild, modell: str) -> int:
    if not b.offen:
        sys.exit(f"{b.id} ist schon eingetragen.")
    if pruefe([b], kurz=True):
        print("Nicht eingetragen: erst die Fehler beheben.")
        return 1
    for d in b.dateien:
        if not d.with_suffix(".png").exists():
            print(f"Hinweis: {rel(d.with_suffix('.png'))} fehlt (node tools/diagramme/svg2png.cjs {rel(d)})")
    b.md.write_text(trage_ein(b.md.read_text(encoding="utf-8"), b, modell), encoding="utf-8")
    print(f"Eingetragen in {rel(b.md)}.")
    if b.attr.get("geruest") == "ja" and not b.attr.get("ersetzt"):
        print(f"Von Hand: Gerüst {rel(b.dateien[1])} in der Schülerfassung einbinden (::: geruest), Lösungsbild nur in der Lösung.")
    index, modelle, je_bild = inv.skript_index()
    s = inv.skript_fuer(b.dateien[0].stem, index)
    if s and (je_bild.get(s, {}).get(b.dateien[0].name) or modelle.get(s)) != modell:
        print(f"Von Hand: MODELL oder MODELL_BILD in tools/diagramme/{s} auf „{modell}“ setzen.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    unter = ap.add_subparsers(dest="befehl", required=True)
    for name in ("liste", "luecken"):
        p = unter.add_parser(name)
        p.add_argument("--in", dest="bereich", help="nur dieser Ordner oder dieses Blatt")
        p.add_argument("--ids", action="store_true", help="nur ids bzw. Dateinamen, eine je Zeile")
    p = unter.add_parser("schreibplatz")
    p.add_argument("--in", dest="bereich", help="nur dieser Ordner")
    p.add_argument("--pruefe", action="store_true", help="Exit 1 bei Gerüsten mit zu wenig Platz außerhalb des Altbestands")
    unter.add_parser("auftrag").add_argument("ids", nargs="+")
    p = unter.add_parser("pruefe")
    p.add_argument("ids", nargs="*")
    p.add_argument("--alle", action="store_true", help="alle Bilder mit bleibender Beschreibung")
    p.add_argument("--vorschau", type=Path, help="Ordner für PNG-Vorschaubilder")
    p = unter.add_parser("fertig")
    p.add_argument("id")
    p.add_argument("--modell", required=True)
    unter.add_parser("entwurf").add_argument("bilder", nargs="+", type=Path)
    a = ap.parse_args()
    if a.befehl == "liste":
        return liste(a.bereich, a.ids)
    if a.befehl == "luecken":
        return luecken(a.bereich, a.ids)
    if a.befehl == "schreibplatz":
        return platz(a.bereich, a.pruefe)
    if a.befehl == "entwurf":
        for p in a.bilder:
            if not p.exists():
                sys.exit(f"{p} gibt es nicht")
            print(entwurf(p.resolve()))
        return 0
    bilder = alle_bilder()
    if a.befehl == "auftrag":
        print("\n---\n\n".join(auftrag(b, bilder) for b in waehle(a.ids, bilder)), end="")
        return 0
    if a.befehl == "fertig":
        return fertig(waehle([a.id], bilder)[0], a.modell)
    if not a.ids and not a.alle:
        ap.error("pruefe braucht ids oder --alle")
    return pruefe([b for b in bilder if not b.offen] if a.alle else waehle(a.ids, bilder), a.vorschau, kurz=a.alle)


if __name__ == "__main__":
    raise SystemExit(main())
