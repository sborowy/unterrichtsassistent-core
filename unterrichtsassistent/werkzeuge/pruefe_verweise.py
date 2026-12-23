#!/usr/bin/env python3
"""Prüft die Verweise im Kompetenzcheck (Kompetenzcheck-Syntax: docs/datenformate.md, Abschnitt 6).

Aufruf (Repo-Wurzel):
  python3 tools/pruefe_verweise.py [--wurzel DIR] [--uv [UV-Datei]]

Gelesen werden alle `blaetter/**/*.md` unter der Wurzel. Jeder Listenpunkt einer Checkliste
(`- [ ] Ich kann … → AB 05, Aufgabe 3`) mit einem Pfeil „→“ wird geprüft:
  * Form `AB nn, Aufgabe m` (auch `Ü nn`, Bereich `Aufgabe 4–6`), mehrere getrennt durch „; “,
    oder `Heft, Stunden zu …` bzw. `Std. 3–4 (Material nicht im Repo)` (wird nicht weiter geprüft);
  * Kurzform `AB nn` muss in genau einem Blatt desselben Ordners (YAML `ab:`) stehen, die Aufgabe dort
    existieren. Langform mit der Kennung (`QGK-UV08-AB05, Aufgabe 3`, Schema: lehrplan/kennung.yaml,
    tools/dokumente.py kennung()) sucht in allen Ordnern unter blaetter/: unbekannte oder mehrdeutige
    Kennung ist ein Fehler. Aufgabennummern bestimmt das Skript wie filter/arbeitsblatt.lua: fortlaufend über
    alle `::: aufgaben`-Blöcke, `nummer=neu` beginnt wieder bei 1. Gemeinsam bearbeitete Aufgaben
    (`::: gemeinsam`) haben einen eigenen Zähler und heißen `Aufgabe G1` (Bereich `Aufgabe G1–G2`).
  * Abschnitt statt Aufgabe: `AB 08, Schritt 6` bzw. `AB 04, Teil 1` verweist auf eine Überschrift, die mit „Schritt 6“ bzw.
    „Teil 1“ beginnt (z. B. `### Schritt 6: Grenzen des Modells`, Erarbeitung; `### Teil 1: Praktische Prüfung`, Checkliste).
Ein Kompetenzcheck ist eine Checkliste in `::: kompetenzcheck` oder unter einer Überschrift
„Kompetenzcheck …“; dort braucht jeder Punkt einen Verweis.
Fehler (Exit 1): unbekanntes Blatt bzw. unbekannte oder mehrdeutige Kennung, fehlende Aufgabe, falsche Form, leerer Verweis im
Kompetenzcheck, Punkt-ID (`[]{#id}` im Punkt, Ziel von Verweisen aus dem Aufgabenpool) im Blatt mehrfach.
WARNUNG (mit NUR_UE_ALS_FEHLER = True: Fehler): Kompetenzcheck-Punkt, dessen Verweise alle auf Aufgaben der individuellen
Übung zeigen (die steht auf einem eigenen Blatt, tools/individuelle_uebung.py); mindestens ein Verweis muss aufs Hauptblatt
(Basisübung, Erarbeitung, G-Aufgabe) zeigen. (Aufgaben „im Heft“ ohne Schreibraum prüft tools/pruefe_schreibraum.py.) Mit `--uv` zusätzlich WARNUNG je Ordner mit Blättern ohne Kompetenzcheck
(mit Dateiangabe nur für das UV, auf das die Blätter per `uv:` zeigen).
Die Blätter werden mit Pandoc (`-t json`) gelesen, damit die Zählung der des Filters entspricht.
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
import dokumente  # noqa: E402

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo

LABEL = r"(?:AB|Ü) \d+"
KENNUNG = r"[^\s,;→]*\d[^\s,;→]*"          # Langform, z. B. QGK-UV08-AB05 (ein Wort mit Ziffer)
RE_ABREF = re.compile(rf"^({LABEL}|{KENNUNG}), Aufgabe (G?)(\d+)(?:[–-]\2(\d+))?$")
RE_KURZ = re.compile(rf"^{LABEL}$")
RE_ABSCHNITT_REF = re.compile(rf"^({LABEL}|{KENNUNG}), (Schritt|Teil) (\d+)$")   # → AB 08, Schritt 6 / AB 04, Teil 1
RE_ABSCHNITT = re.compile(r"^(Schritt|Teil) (\d+)\b")                          # Überschrift im Zielblatt
RE_STD = re.compile(r"^Std\. \d+(?:[–-]\d+)? \(Material nicht im Repo\)$|^Heft, [^→;]+$")


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace(" ", " ")).strip()


def text(inlines) -> str:
    """Klartext einer Inline-Liste (Pandoc-JSON)."""
    out = []
    for i in inlines:
        t = i["t"]
        if t == "Str":
            out.append(i["c"])
        elif t in ("Space", "SoftBreak", "LineBreak"):
            out.append(" ")
        elif t == "Code":
            out.append(i["c"][1])
        elif t in ("Emph", "Strong", "Strikeout", "Underline", "Superscript", "Subscript",
                   "SmallCaps"):
            out.append(text(i["c"]))
        elif t == "Quoted":
            out.append(text(i["c"][1]))
        elif t in ("Link", "Span"):
            out.append(text(i["c"][1]))
    return "".join(out)


def punkt_id(inlines) -> str:
    """Stabile ID eines Checklistenpunkts: erster Span mit Kennung, z. B. `[]{#iodzahl}Ich kann …` (unsichtbarer
    Anker; Verweise aus dem Aufgabenpool: `<Kennung>, Punkt iodzahl`). Ohne Span: leer."""
    for i in inlines:
        if i["t"] == "Span" and i["c"][0][0]:
            return i["c"][0][0]
    return ""


# Individuelle Übung als eigenes Blatt (Entscheidung der Lehrkraft 06.12.2026; docs/datenformate.md, Abschnitt 5,
# „Individuelle Übung als eigenes Blatt“). Gleiche Regel in filter/arbeitsblatt.lua (ist_ue_kopf, ist_ue_div), nur auf der
# obersten Ebene des Blatts: eine Überschrift, die mit „Individuelle Übung“ beginnt oder die Klasse .individuell trägt
# (Abschnitt bis zur nächsten Überschrift gleicher oder höherer Ebene), ein Block ::: {.individuell} oder ein Aufgabenblock
# ::: {.aufgaben kopf="Individuelle Übung …"}.
UE_TITEL = "Individuelle Übung"
# Kompetenzcheck-Punkt, der nur auf Aufgaben des Ü-Blatts verweist (Lehrkraft 06.12.2026: „Die Kompetenzen müssen mit den
# Basisübungen abgedeckt sein“): WARNUNG, solange der Bestand noch solche Punkte hat; danach True (dann FEHLER, Exit 1).
NUR_UE_ALS_FEHLER = False
UE_KLASSE = "individuell"


def ist_ue_kopf(c) -> bool:
    """Header (Pandoc-JSON c = [Ebene, Attr, Inlines]) beginnt einen Abschnitt der individuellen Übung."""
    return UE_KLASSE in c[1][1] or norm(text(c[2])).startswith(UE_TITEL)


def ist_ue_div(c) -> bool:
    """Div (Pandoc-JSON c = [Attr, Blöcke]) gehört zur individuellen Übung."""
    klassen, attr = c[0][1], dict(c[0][2])
    return UE_KLASSE in klassen or ("aufgaben" in klassen and norm(attr.get("kopf", "")).startswith(UE_TITEL))


def kopf(src: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---\n", src, re.S)
    if not m:
        return {}
    try:
        return yaml.safe_load(m.group(1)) or {}
    except (yaml.YAMLError, ValueError):
        return {}


class Blatt:
    """Ein Arbeitsblatt: Aufgabennummern und Checklisten-Punkte."""

    def __init__(self, pfad: Path, wurzel: Path):
        self.pfad = pfad
        self.rel = pfad.relative_to(wurzel).as_posix() if pfad.is_relative_to(wurzel) else str(pfad)
        quelle = ab_nummern.quelltext(pfad, wurzel)        # abgeleitete Blattnummern aufgelöst
        self.meta = kopf(quelle)
        self.ab = norm(str(self.meta["ab"])) if self.meta.get("ab") else ""
        self.kennung = dokumente.kennung(self.ab, self.meta.get("uv"))
        self.aufgaben: set[int] = set()
        self.gemeinsam: set[int] = set()   # G-Aufgaben (::: gemeinsam)
        self.abschnitte: set[tuple[str, int]] = set()   # Überschriften „Schritt n …“ / „Teil n …“
        self.punkte: list[dict] = []   # {text, check}
        self.hat_kompetenzcheck = False
        # Individuelle Übung als eigenes Blatt (tools/individuelle_uebung.py, gleiche Regel wie filter/arbeitsblatt.lua):
        # Aufgaben, G-Aufgaben und Abschnitte, die auf dem Ü-Blatt stehen (Teilmengen der Mengen oben), Lehrkraft-Blöcke je Teil
        self.ue_aufgaben: set[int] = set()
        self.ue_gemeinsam: set[int] = set()
        self.ue_abschnitte: set[tuple[str, int]] = set()
        self.hat_ue = False
        self.lehrkraft_haupt = False
        self.lehrkraft_ue = False
        r = subprocess.run(["pandoc", "-f", "markdown", "-t", "json"], input=quelle, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"pandoc {self.rel}: {r.stderr.strip()}")
        self._nr = 0
        self._gnr = 0
        self._ueberschrift = ""
        self._oben(json.loads(r.stdout)["blocks"])

    def _oben(self, blocks) -> None:
        """Oberste Ebene: Abschnitte und Blöcke der individuellen Übung erkennen (ist_ue_kopf, ist_ue_div)."""
        ue_ebene = None
        for b in blocks:
            if b["t"] == "Header":
                if ue_ebene is not None and b["c"][0] <= ue_ebene:
                    ue_ebene = None
                if ue_ebene is None and ist_ue_kopf(b["c"]):
                    ue_ebene = b["c"][0]
            im_ue = ue_ebene is not None or (b["t"] == "Div" and ist_ue_div(b["c"]))
            self.hat_ue = self.hat_ue or im_ue
            self._walk([b], False, im_ue)

    def _walk(self, blocks, im_check: bool, im_ue: bool = False) -> None:
        for b in blocks:
            t, c = b["t"], b.get("c")
            if t == "Header":
                self._ueberschrift = norm(text(c[2]))
                m = RE_ABSCHNITT.match(self._ueberschrift)
                if m:
                    self.abschnitte.add((m.group(1), int(m.group(2))))
                    if im_ue:
                        self.ue_abschnitte.add((m.group(1), int(m.group(2))))
            elif t == "Div":
                klassen = c[0][1]
                attr = dict(c[0][2])
                if "lehrkraft" in klassen or "medien-todo" in klassen:   # beide nur in der Fassung Lehrkraft
                    if im_ue:
                        self.lehrkraft_ue = True
                    else:
                        self.lehrkraft_haupt = True
                if "aufgaben" in klassen:
                    # wie der Filter: nur Listen direkt im Block zählen, nummer=neu setzt zurück
                    if attr.get("nummer") == "neu":
                        self._nr = 0
                    for x in c[1]:
                        if x["t"] == "OrderedList":
                            n = len(x["c"][1])
                            self.aufgaben.update(range(self._nr + 1, self._nr + n + 1))
                            if im_ue:
                                self.ue_aufgaben.update(range(self._nr + 1, self._nr + n + 1))
                            self._nr += n
                elif "gemeinsam" in klassen:
                    # G-Aufgaben (G1, G2 …): eigener Zähler, stört die Aufgabennummern nicht
                    if attr.get("nummer") == "neu":
                        self._gnr = 0
                    for x in c[1]:
                        if x["t"] == "OrderedList":
                            n = len(x["c"][1])
                            self.gemeinsam.update(range(self._gnr + 1, self._gnr + n + 1))
                            if im_ue:
                                self.ue_gemeinsam.update(range(self._gnr + 1, self._gnr + n + 1))
                            self._gnr += n
                self._walk(c[1], im_check or "kompetenzcheck" in klassen, im_ue)
            elif t == "BulletList":
                check = im_check or self._ueberschrift.lower().startswith("kompetenzcheck")
                hat_punkte = False
                for item in c:
                    first = item[0] if item else None
                    if (first and first["t"] in ("Plain", "Para") and first["c"]
                            and first["c"][0]["t"] == "Str" and first["c"][0]["c"] in ("☐", "☒")):
                        hat_punkte = True
                        self.punkte.append({"text": norm(text(first["c"][1:])), "check": check,
                                            "id": punkt_id(first["c"][1:]), "ue": im_ue})
                    else:
                        self._walk(item, im_check, im_ue)
                if hat_punkte and check:
                    self.hat_kompetenzcheck = True
            elif t == "OrderedList":
                for item in c[1]:
                    self._walk(item, im_check, im_ue)
            elif t == "BlockQuote":
                self._walk(c, im_check, im_ue)


def pruefe_punkt(blatt: Blatt, p: dict, geschwister: list[Blatt], alle: list[Blatt] | None = None,
                 orte: list[str] | None = None) -> list[str]:
    """Fehlermeldungen zu einem Checklistenpunkt. geschwister: Blätter desselben Ordners (Kurzform
    „AB 05“), alle: alle Blätter unter blaetter/ (Langform mit Kennung, Standard: geschwister).
    orte: wenn angegeben, je gültigem Verweis „haupt“ (mindestens eine Aufgabe bzw. der Abschnitt steht auf dem Hauptblatt;
    auch „Std. … (Material nicht im Repo)“) oder „ue“ (alles auf dem Ü-Blatt der individuellen Übung)."""
    alle = geschwister if alle is None else alle
    t = p["text"]
    kurz = t if len(t) <= 60 else t[:57] + "…"
    praefix = f"{blatt.rel}: „{kurz}“"
    if "→" not in t:
        return [f"{praefix}: kein Verweis (→ AB nn, Aufgabe m)"] if p["check"] else []
    rest = t.split("→", 1)[1].strip()
    if not rest:
        return [f"{praefix}: leerer Verweis nach „→“"]
    fehler = []
    for teil in rest.split("; "):
        teil = norm(teil)
        if RE_STD.match(teil):
            if orte is not None:
                orte.append("haupt")
            continue
        m = RE_ABREF.match(teil)
        ma = None if m else RE_ABSCHNITT_REF.match(teil)
        if not m and not ma:
            fehler.append(f"{praefix}: Verweis „{teil}“ entspricht nicht der Syntax "
                          "(→ AB nn, Aufgabe m[–n] bzw. → <Kennung>, Aufgabe m; → AB nn, Schritt m bzw. Teil m; … "
                          "oder Std. n–m (Material nicht im Repo) bzw. Heft, <Thema>)")
            continue
        if ma:
            label, g, von, bis = norm(ma.group(1)), "", 0, 0
        else:
            label, g, von = norm(m.group(1)), m.group(2), int(m.group(3))
            bis = int(m.group(4)) if m.group(4) else von
        if RE_KURZ.match(label):
            ziele = [x for x in geschwister if x.ab == label]
            if not ziele:
                fehler.append(f"{praefix}: Blatt „{label}“ nicht im Ordner {Path(blatt.rel).parent.as_posix()}")
                continue
        else:
            ziele = [x for x in alle if x.kennung == label]
            if not ziele:
                fehler.append(f"{praefix}: Kennung „{label}“ gehört zu keinem Blatt unter blaetter/")
                continue
        if len(ziele) > 1:
            fehler.append(f"{praefix}: „{label}“ mehrdeutig ({', '.join(g.rel for g in ziele)})")
            continue
        ziel = ziele[0]
        if ma:
            art, nr = ma.group(2), int(ma.group(3))
            if (art, nr) not in ziel.abschnitte:
                da = ", ".join(f"{a} {n}" for a, n in sorted(ziel.abschnitte) if a == art) or "keine"
                fehler.append(f"{praefix}: „{label}“ hat keine Überschrift „{art} {nr}“ (vorhanden: {da})")
            elif orte is not None:
                orte.append("ue" if (art, nr) in ziel.ue_abschnitte else "haupt")
            continue
        if bis < von:
            fehler.append(f"{praefix}: Bereich „{teil}“ ist rückwärts")
            continue
        menge = ziel.gemeinsam if g else ziel.aufgaben
        fehlend = [n for n in range(von, bis + 1) if n not in menge]
        if fehlend:
            fehler.append(f"{praefix}: „{label}“ hat keine Aufgabe {', '.join(g + str(n) for n in fehlend)} "
                          f"(vorhanden: {', '.join(g + str(n) for n in sorted(menge)) or 'keine'})")
        elif orte is not None:
            ue = ziel.ue_gemeinsam if g else ziel.ue_aufgaben
            orte.append("ue" if all(n in ue for n in range(von, bis + 1)) else "haupt")
    return fehler


def nur_ue_meldung(blatt: Blatt, p: dict) -> str:
    t = p["text"]
    kurz = t if len(t) <= 60 else t[:57] + "…"
    return (f"{blatt.rel}: „{kurz}“ verweist nur auf Aufgaben der individuellen Übung (Ü-Blatt); "
            "die Kompetenzen müssen mit der Basisübung auf dem Hauptblatt abgedeckt sein")


def pruefe(wurzel: Path, uv: str | None = None) -> tuple[list[str], list[str], int]:
    """(Fehler, Warnungen, Zahl geprüfter Punkte). uv: None, '' (alle UV) oder UV-Dateipfad."""
    ordner: dict[Path, list[Blatt]] = {}
    for p in sorted((wurzel / "blaetter").rglob("*.md")):
        ordner.setdefault(p.parent, []).append(Blatt(p, wurzel))
    fehler, warnungen, geprueft, nur_ue = [], [], 0, []
    alle = [b for blaetter in ordner.values() for b in blaetter]
    for blaetter in ordner.values():
        for b in blaetter:
            ids = [p["id"] for p in b.punkte if p["id"]]
            for d in sorted({i for i in ids if ids.count(i) > 1}):
                fehler.append(f"{b.rel}: Punkt-ID „{d}“ mehrfach (IDs der Checklistenpunkte sind je Blatt eindeutig)")
            for p in b.punkte:
                if "→" in p["text"] or p["check"]:
                    geprueft += 1
                    orte: list[str] = []
                    fehler += pruefe_punkt(b, p, blaetter, alle, orte)
                    # Kompetenzcheck: mindestens ein Verweis auf das Hauptblatt (Basisübung), nicht nur aufs Ü-Blatt
                    if p["check"] and not p.get("ue") and orte and all(o == "ue" for o in orte):
                        nur_ue.append(nur_ue_meldung(b, p))
    if NUR_UE_ALS_FEHLER:
        fehler += nur_ue
    else:
        warnungen += nur_ue
    if uv is not None:
        for pfad, blaetter in ordner.items():
            if uv and not any(norm(str(b.meta.get("uv", ""))) == uv for b in blaetter):
                continue
            if not any(b.hat_kompetenzcheck for b in blaetter):
                rel = pfad.relative_to(wurzel).as_posix()
                warnungen.append(f"{rel}: kein Kompetenzcheck (Checkliste unter „Kompetenzcheck“ oder "
                                 "::: kompetenzcheck) – jedes UV endet mit einem")
    return fehler, warnungen, geprueft


def main(argv: list[str]) -> int:
    wurzel, uv = ROOT, None
    a = list(argv)
    while a:
        x = a.pop(0)
        if x == "--wurzel" and a:
            wurzel = Path(a.pop(0)).resolve()
        elif x == "--uv":
            uv = a.pop(0) if a and not a[0].startswith("--") else ""
        else:
            print(__doc__)
            return 2
    fehler, warnungen, n = pruefe(wurzel, uv)
    for f in fehler:
        print(f"FEHLER {f}")
    for w in warnungen:
        print(f"WARNUNG {w}")
    print(f"{n} Checklistenpunkte geprüft, {len(fehler)} Fehler, {len(warnungen)} Warnungen.")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
