#!/usr/bin/env python3
"""Listet Fachbegriffe, die ein Auftrag oder eine Lösung braucht, bevor sie eingeführt sind (Lehrkraft 26.12.2026: kein Gefrickel).

Fachbegriff ist, was ein Blatt in Wissenssicherung, Merk- oder Infokasten fett setzt oder was mindestens zwei Blätter im Lehrtext fett setzen
(Hauptwort, höchstens zwei Beiwörter; keine Operatoren). Dazu kommen Zusammensetzungen mit den Endungen aus fachdaten/<fach>/begriffe.yaml (z. B. „…gruppe“). Eingeführt ist ein Begriff, sobald er im Lehrtext steht: Schritte, Infokästen, Beispiele, Tabellen, Wissenssicherung,
Lücken und Tafelbilder, nicht in Aufträgen, Tipps und Lösungen. Die Reihenfolge folgt lehrplan/stufen.yaml (Stufe, Kursart, UV), dann den Stunden und
der Blattnummer. Gemeldet wird je Blatt:

  NEU       weder im Blatt noch in einem früheren Blatt (auch früherer Stufen) eingeführt; mit dem Blatt, das den Begriff später einführt
  GRUPPE    vorher nur in Blättern einer Gruppenarbeit (`verlaufsplan: parallel:`), die nicht alle Lernenden hatten
  FRÜHER    nur in einer früheren Stufe eingeführt, in dieser nicht aufgefrischt (nur mit --frueher; lange Liste)

Aufruf (Repo-Wurzel): python3 tools/pruefe_begriffe.py [--frueher] [datei.md ...]    Hinweisliste, immer Exit 0.
Grenzen: vergleicht Wortstämme, keine Bedeutung. Ob ein Begriff die Aufgabe wirklich blockiert, entscheidet das Lesen des Blatts.
Je Begriff steht nur das erste betroffene Blatt, dahinter die Zahl der weiteren.
Deterministisch, ohne KI.
"""
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pfade import ROOT  # noqa: E402
import ab_nummern  # noqa: E402
import fach  # noqa: E402

UNSICHTBAR = {"lehrkraft", "abbildung-beschreibung", "abbildung-todo", "medien-todo", "kompetenzcheck", "leitfrage"}
AUFTRAG = {"aufgaben", "gemeinsam", "individuell"}
LOESUNG = {"loesung", "erwartungshorizont"}
# Fett gesetzt, aber kein Fachbegriff: Gliederung und Alltagswörter der Blätter
KEIN_BEGRIFF = re.compile(r"^(Schritt|Aufgabe|Tabelle|Abbildung|Material|Station|Gruppe|Karte|Versuch|Beispiel|Beobachtung|Deutung|Ergebnis|Auswertung|"
                          r"Hinweis|Regel|Merke|Wichtig|Ziel|Frage|Antwort|Quelle|Kontrolle|Probe|Vorteil|Nachteil|Fazit|Tipp|Seite|Teil|Zeile|Spalte|Glas|Zeit|"
                          r"Gründe|Ursache|Hälfte|Deckel|Interesse|Annahme|Zahlenwert|Wiederholung|Scanne|Herstellung|Verarbeitung|Alternative|Schätzung|Temperatur$)")
BEIWORT = re.compile(r"^(kein|wenig|viel|mehr|weniger|alle|jede|gleich|zwei|drei|beide|nur|neu|heiß|kalt|warm|groß|klein|gut|kurz|lang)", re.I)
ENDUNG = re.compile(r"(?:innen|ern|em|en|er|es|e|n|s)$")
WORT = re.compile(r"[A-Za-zÄÖÜäöüß]+(?:-[A-Za-zÄÖÜäöüß]+)*")


def stamm(wort: str) -> str:
    w = wort.lower().replace("ä", "a").replace("ö", "o").replace("ü", "u")
    return ENDUNG.sub("", w) if len(w) > 5 else w


def staemme(text: str) -> tuple[str, ...]:
    return tuple(stamm(w) for w in WORT.findall(text))


class Blatt:
    def __init__(self, pfad: Path):
        self.pfad = pfad
        quelle = pfad.read_text(encoding="utf-8")
        self.kopf = yaml.safe_load(quelle.split("---\n", 2)[1]) or {}
        self.fett, self.merk, self.lehrtext, self.bedarf = {}, set(), [], []      # Stamm -> Schreibweise; davon im Kasten; Texte; (Ort, Text)
        self.kasten = False
        r = subprocess.run(["pandoc", "--from", "markdown", "--to", "json"], input=quelle, capture_output=True, text=True, check=True)
        self.lehrtext.append(f"{self.kopf.get('titel', '')} . {self.kopf.get('aspekt', '')}")
        self._geh(json.loads(r.stdout)["blocks"], "lehrtext")
        vp = self.kopf.get("verlaufsplan")
        self.gelehrt = ngramme(self.lehrtext)
        self.gruppe = bool(isinstance(vp, dict) and vp.get("parallel"))

    def _geh(self, k, ort):
        """Text eines Blocks nach Ort sammeln: lehrtext, Auftrag, Lösung"""
        if isinstance(k, list):
            for x in k:
                self._geh(x, ort)
            return
        if not isinstance(k, dict):
            return
        t, c = k.get("t"), k.get("c")
        if t == "Div":
            klassen, attr = set(c[0][1]), dict(c[0][2])
            if klassen & UNSICHTBAR:
                return
            for a in ("titel", "hinweis"):
                if attr.get(a):
                    self._dazu(attr[a], ort if ort != "lehrtext" or a == "titel" else "Auftrag")
            neu = "Lösung" if klassen & LOESUNG else "Tipp" if "tipp" in klassen else "Auftrag" if klassen & AUFTRAG else None
            # Beispiel und Lücken im Aufgabenteil lehren trotzdem; Tafelbild mit Lösung ist gemeinsam erarbeitet
            if neu == "Lösung" and ort == "lehrtext":
                neu = None
            vorher, self.kasten = self.kasten, self.kasten or bool(klassen & {"wissenssicherung", "merkkasten", "infokasten"})
            self._geh(c[1], neu or ("lehrtext" if klassen & {"beispiel", "infokasten", "merkkasten", "wissenssicherung"} else ort))
            self.kasten = vorher
        elif t in ("Para", "Plain", "Header"):
            self._dazu(self._text(c if t != "Header" else c[2], ort == "lehrtext"), ort)
        elif t not in ("CodeBlock", "RawBlock") and c is not None:
            self._geh(c, ort)

    def _dazu(self, text, ort):
        if ort == "lehrtext":
            self.lehrtext.append(text)
        elif ort != "Tipp":
            self.bedarf.append((ort, text))

    def _text(self, inl, lehrt) -> str:
        erg = []
        for k in inl:
            t, c = k["t"], k.get("c")
            if t == "Str":
                erg.append(c)
            elif t in ("Space", "SoftBreak", "LineBreak"):
                erg.append(" ")
            elif t == "Strong":
                s = self._text(c, lehrt)
                if lehrt:
                    self._begriff(s)
                erg.append(s)
            elif t in ("Emph", "Underline", "Subscript", "Superscript", "SmallCaps"):
                erg.append(self._text(c, lehrt))
            elif t in ("Span", "Quoted", "Link"):
                erg.append(self._text(c[1], lehrt))
            elif t == "Math":
                erg.append(" § ")
        return "".join(erg)

    def _begriff(self, s):
        s = s.strip()
        if not re.fullmatch(r"(?:[a-zäöüß]+(?:-[a-zäöüß]+)* ){0,2}[A-ZÄÖÜ][A-Za-zÄÖÜäöüß]+(?:-[A-Za-zÄÖÜäöüß]+)*", s):
            return                                  # höchstens zwei Beiwörter und ein Hauptwort, ohne Satzzeichen
        if len(s) >= 6 and not KEIN_BEGRIFF.match(s.split()[-1]) and not KEIN_BEGRIFF.match(s) and not BEIWORT.match(s):
            self.fett.setdefault(staemme(s), s)
            if self.kasten:
                self.merk.add(staemme(s))


def ergaenze(text: str) -> str:
    """„Isocyanat- und Hydroxygruppe“ enthält auch „Isocyanatgruppe“; auch mit einem Wort dazwischen („und einer“)"""
    for m in re.finditer(r"\b([A-ZÄÖÜ][a-zäöüß]+)- (?:und|oder|bzw\.) (?:\w+ )?([A-ZÄÖÜ][a-zäöüß]+)", text):
        for d in ENDUNGEN:
            if e := re.search(rf"{d}(?:e?n)?$", m[2]):
                text += f" . {m[1]}{e[0]}"
    return text


def begriffsdaten() -> list[dict]:
    return [yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "fachdaten").glob("*/begriffe.yaml"))]


ENDUNGEN = [x for d in begriffsdaten() for x in d["endungen"]]


def ngramme(texte: list[str]) -> set:
    erg = set()
    for t in map(ergaenze, texte):
        for satz in re.split(r"[.;:!?§(),„“|]", t):
            w = staemme(satz)
            for n in (1, 2, 3):
                erg |= {w[i:i + n] for i in range(len(w) - n + 1)}
    return erg


def kurz(b: "Blatt") -> str:
    return str(b.pfad.relative_to(ROOT) if b.pfad.is_relative_to(ROOT) else b.pfad.name)


def reihenfolge() -> dict[str, tuple[int, dict]]:
    """UV-Datei -> (laufende Nummer, Eintrag der Stufe)"""
    d = yaml.safe_load((ROOT / "lehrplan/stufen.yaml").read_text(encoding="utf-8"))
    erg = {}
    for s in d["stufen"]:
        for uv in s["uv"]:
            erg[uv["datei"]] = (len(erg), s)
    return erg


def operatoren() -> list[str]:
    """Namen der Operatoren in Befehlsform (Liste des Fachs aus fach.yaml)"""
    d = yaml.safe_load((ROOT / fach.lade()["operatoren"]).read_text(encoding="utf-8"))
    return [str(v) for o in d["operatoren"] for k, v in o.items() if k in ("name", "du", "ihr", "imperativ", "formen", "synonyme", "operator")]


def erste_zahl(v, sonst=999) -> int:
    m = re.search(r"\d+", str(v or ""))
    return int(m[0]) if m else sonst


def finde(blaetter: list["Blatt"], nur: set[Path] = frozenset()) -> tuple[dict, int]:
    """Blätter in Reihenfolge (mit .stufe) -> {(Art, Begriff, Stufe): [Zeile, betroffene Blätter]}, Zahl der Begriffe"""
    begriffe, anzahl, merk = {}, {}, set()
    for b in blaetter:
        merk |= b.merk
        for st, s in b.fett.items():
            begriffe.setdefault(st, s)
            anzahl[st] = anzahl.get(st, 0) + 1
    klein = {w for b in blaetter for x in b.lehrtext + [y for _, y in b.bedarf] for w in re.findall(r"\b[a-zäöüß]{5,}\b", x)}
    operator = {stamm(w) for w in WORT.findall(" ".join(operatoren()))}
    begriffe = {st: s for st, s in begriffe.items() if (st in merk or anzahl[st] > 1)
                and not (len(st) == 1 and (s.lower() in klein or stamm(re.sub(r"t$", "", s)) in operator or st[0] in operator))}
    for d in begriffsdaten():
        rx = re.compile(r"(?<![\w-])[A-ZÄÖÜ][a-zäöüß]{2,}(?:" + "|".join(d["endungen"]) + r")(?:e?n)?\b")
        ohne = {staemme(x) for x in d.get("ausnahmen") or []}
        for b in blaetter:
            for _, x in b.bedarf:
                for w in rx.findall(x):
                    if w[0].isupper() and staemme(w) not in ohne:
                        begriffe.setdefault(staemme(w), w)
    funde = {}                                      # (Art, Begriff) -> [Zeile, weitere Blätter]
    for i, b in enumerate(blaetter):
        if nur and b.pfad.resolve() not in nur:
            continue
        niveau = b.stufe.get("niveau")
        vor = [x for x in blaetter[:i] if x.stufe.get("niveau") in ("sek1", "ef", niveau) or x.stufe["id"] == b.stufe["id"]]
        for ort in ("Auftrag", "Lösung"):
            braucht = ngramme([t for o, t in b.bedarf if o == ort])
            for st in sorted(begriffe.keys() & braucht):
                if st in b.gelehrt or ort == "Lösung" and st in ngramme([t for o, t in b.bedarf if o == "Auftrag"]):
                    continue
                wo = [x for x in vor if st in x.gelehrt]
                hier = [x for x in wo if x.stufe["id"] == b.stufe["id"]]
                if not wo:
                    art = "NEU"
                    spaeter = [x for x in blaetter[i + 1:] if st in x.fett]
                    zusatz = f"eingeführt in {kurz(spaeter[0])}" if spaeter else "nirgends vorher eingeführt"
                elif all(x.gruppe for x in wo) and not b.gruppe:
                    art, zusatz = "GRUPPE", f"nur in {kurz(wo[-1])}"
                elif not hier:
                    art, zusatz = "FRÜHER", f"zuletzt {kurz(wo[-1])}"
                else:
                    continue
                zeile = f"{art:<7} {kurz(b)}: „{begriffe[st]}“ in {ort} ({zusatz}"
                funde.setdefault((art, st, b.stufe["id"] if art == "FRÜHER" else ""), [zeile, set()])[1].add(b.pfad)
    return funde, len(begriffe)


def main(argv: list[str]) -> int:
    frueher = "--frueher" in argv
    nur = {Path(a).resolve() for a in argv if not a.startswith("--")}
    with ThreadPoolExecutor(os.cpu_count() or 2) as ex:
        blaetter = list(ex.map(Blatt, sorted((ROOT / "blaetter").rglob("*.md"))))
    uvs = reihenfolge()
    blaetter = [b for b in blaetter if b.kopf.get("uv") in uvs]
    for b in blaetter:
        lauf, b.stufe = uvs[b.kopf["uv"]]
        b.ort = (lauf, erste_zahl(b.kopf.get("stunden")), erste_zahl(ab_nummern.nummer_von(b.pfad) or b.kopf.get("ab")), b.pfad.name)
    blaetter.sort(key=lambda b: b.ort)
    funde, n_begriffe = finde(blaetter, nur)
    zahl = {"NEU": 0, "GRUPPE": 0, "FRÜHER": 0}
    for (art, *_), (zeile, wo) in funde.items():
        zahl[art] += 1
        if art != "FRÜHER" or frueher:
            print(zeile + (f"; auch in {len(wo) - 1} weiteren)" if len(wo) > 1 else ")"))
    print(f"HINWEIS: {len(blaetter)} Blätter, {n_begriffe} Fachbegriffe; {zahl['NEU']} neu, {zahl['GRUPPE']} nur aus Gruppenarbeit, "
          f"{zahl['FRÜHER']} nur aus früheren Stufen" + ("" if frueher else " (--frueher zeigt sie)"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
