#!/usr/bin/env python3
"""Listet Arbeitsaufträge, denen eine Angabe zum selbstständigen Arbeiten fehlt (Lehrkraft 27.12.2026).

Maßstab: Jemand ohne Fachkenntnis (Notenbereich 3 bis 4) weiß allein nach dem Wortlaut, was zu tun ist, wo die Angaben stehen und was in jedes
leere Feld gehört. Das Skript findet, was sich durch Wortvergleich erkennen lässt (Anlass: „Untersuche jeden Satz mit Tabelle 2“ und eine
Spalte „Vorgehen“, die im Auftrag nicht vorkam):

  WORAUF    „Untersuche …“, „Prüfe …“ ohne „ob“, „welche“, „wie“ …: Es fehlt, worauf zu achten ist.
            „Vergleiche …“ ohne Merkmale (nach …, Doppelpunkt, Tabelle, Kriterien); „Ordne die Stoffe.“ ohne „zu“ oder „nach“ (Reihenfolge oder
            Zuordnung?)
  TABELLE   Tabelle mit leeren Feldern, die der Auftrag nicht erwähnt; auch Beobachtungstabellen im Versuch oder in der Erarbeitung
  BEISPIEL  „Bearbeite die Aufgaben wie im Beispiel“ über mehreren Aufgaben: Das Beispiel passt selten zu allen
  KOPF      Kopf einer leeren Spalte, dessen Wörter im Auftrag nicht vorkommen
  FUNDORT   „die Tabelle“, „das Diagramm“ ohne Nummer, obwohl das Blatt mehrere nummerierte hat und die Aufgabe selbst keine enthält

Aufruf (Repo-Wurzel): python3 tools/pruefe_auftraege.py [--art WORAUF,KOPF] [--json] [datei.md ...]    Hinweisliste, immer Exit 0.
         python3 tools/pruefe_auftraege.py --leseprobe ORDNER datei.md ...           Blatt aus Sicht der Lernenden als Text
Grenzen: vergleicht Wörter, keine Bedeutung. Ob der Auftrag verständlich ist, prüft die Leseprobe (Kerndoku auftraege-pruefen.md).
Deterministisch, ohne KI.
"""
import html
import json
import os
import re
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pfade import ROOT  # noqa: E402

UNSICHTBAR = {"lehrkraft", "loesung", "erwartungshorizont", "abbildung-beschreibung", "abbildung-todo", "medien-todo", "kompetenzcheck", "leitfrage"}
AUFTRAG = {"aufgaben", "gemeinsam", "individuell"}
WORT = re.compile(r"[A-Za-zÄÖÜäöüß]{4,}")
ENDUNG = re.compile(r"(?:innen|ern|em|en|er|es|e|n|s)$")
# Köpfe, die ohne Erklärung verständlich sind
KLAR = {"begründung", "beispiel", "ergebnis", "name", "formel", "nummer", "erklärung", "antwort", "richtig", "falsch", "einheit", "beobachtung", "deutung"}
SATZ = re.compile(r"(?<=[.!?:])\s+(?=[A-ZÄÖÜ„(])")
UNTERSUCHE = re.compile(r"\b(?:Untersucht?|Untersuche|Prüfe|Prüft|Überprüfe|Überprüft)\b")
WORAUF = re.compile(r"\b(?:ob|welche[rsnm]?|wie|was|warum|wo\w*|wann|auf|beide|hinsichtlich|nach|in Bezug)\b|[:?]")
VERGLEICHE = re.compile(r"\b(?:Vergleiche|Vergleicht)\b")
MERKMALE = re.compile(r"\b(?:nach|hinsichtlich|in Bezug|Kriteri\w*|Merkmal\w*|Gemeinsamkeit\w*|Unterschied\w*|gemeinsam|ob|welche[rsnm]?|wie|was|mit|damit|dazu|Tabelle)\b|[:?]")   # „mit …“: Bezugsgröße genannt
FUNDORT = re.compile(r"\b(?:der|die|das|dem) (Tabelle|Abbildung|Diagramm|Material)\b(?! ?\d)(?! (?:unten|oben|darunter|rechts|links|in|von|aus|auf|der|des|zu|hier|dieser))")
ORDNE = re.compile(r"\bOrdnet?\b")
WONACH = re.compile(r"\b(?:zu|nach|ein|in|von|ob|Reihenfolge)\b")
BEISPIEL = re.compile(r"Aufgaben\b.*\bwie im Beispiel")
ERWAEHNT = re.compile(r"Tabelle|Spalte|Zeile|Feld|[Ee]rgänz|[Tt]rag|[Ff]üll|[Kk]reuz")
SCHREIB_AUF = re.compile(r"\b[Ss]chreibt?e?\b[^.!?]*\bauf\b")   # vor einer Beobachtungstabelle: „Schreibe auf, was …“
LEER = re.compile(r"^[\s_.…–-]*$")


def staemme(text: str) -> set[str]:
    erg = set()
    for w in WORT.findall(text):
        w = w.lower().replace("ä", "a").replace("ö", "o").replace("ü", "u")
        erg.add(ENDUNG.sub("", w) if len(w) > 5 else w)
    return erg


def kommt_vor(kopf: str, text: str) -> bool:
    """Ein Wort des Spaltenkopfs steht im Auftrag, auch als Teil einer Zusammensetzung oder umgekehrt"""
    k, t = staemme(kopf), staemme(text)
    return not k or any(a in b or (len(b) > 4 and b in a) for a in k for b in t)


def klartext(k, loesung=False) -> str:
    """Sichtbarer Text der Schülerfassung; mit loesung=True auch die Lösungen im Text"""
    if isinstance(k, list):
        return "".join(klartext(x, loesung) for x in k)
    if not isinstance(k, dict):
        return ""
    t, c = k.get("t"), k.get("c")
    if t == "Str":
        return c
    if t in ("Space", "SoftBreak", "LineBreak"):
        return " "
    if t == "Math":
        return c[1]
    if t == "Quoted":
        return "„" + klartext(c[1], loesung) + "“"
    if t in ("Span", "Div"):
        if set(c[0][1]) & UNSICHTBAR and not loesung:
            return ""
        return klartext(c[1], loesung) + (" " if t == "Div" else "")
    if t in ("Link", "Image", "Header"):
        return klartext(c[1] if t != "Header" else c[2], loesung) + " "
    if t in ("Code", "CodeBlock", "RawInline", "RawBlock", "Note"):
        return ""
    if t in ("Para", "Plain"):
        return klartext(c, loesung) + " "
    if t == "OrderedList":
        return klartext(c[1], loesung)
    if t == "Table":
        return ""
    return klartext(c, loesung) if isinstance(c, list) else ""


def zeilen(tab) -> tuple[list, list]:
    """(Kopfzellen, Körperzeilen); eine Zelle ist die Blockliste"""
    c = tab["c"]
    kopf = [z[4] for r in c[3][1] for z in r[1]]
    koerper = [[z[4] for z in r[1]] for b in c[4] for r in b[2] + b[3]]
    return kopf, koerper


def leere_spalten(tab) -> list[str]:
    kopf, koerper = zeilen(tab)
    erg = []
    for i, k in enumerate(kopf):
        zellen = [r[i] for r in koerper if i < len(r)]
        leer = [z for z in zellen if LEER.match(klartext(z))]
        if zellen and len(leer) * 2 > len(zellen):
            erg.append(klartext(k).strip())
    return erg


def finde(k, typ: str, erg=None) -> list:
    """Alle sichtbaren Blöcke eines Typs"""
    erg = [] if erg is None else erg
    if isinstance(k, list):
        for x in k:
            finde(x, typ, erg)
    elif isinstance(k, dict):
        c = k.get("c")
        if k.get("t") == typ:
            erg.append(k)
        if not (k.get("t") in ("Div", "Span") and set(c[0][1]) & UNSICHTBAR) and isinstance(c, list):
            finde(c, typ, erg)
    return erg


class Blatt:
    def __init__(self, pfad: Path):
        self.pfad = pfad
        quelle = pfad.read_text(encoding="utf-8")
        r = subprocess.run(["pandoc", "--from", "markdown", "--to", "json"], input=quelle, capture_output=True, text=True, check=True)
        self.bloecke = json.loads(r.stdout)["blocks"]
        self.nummeriert = {a: len(set(re.findall(rf"\b{a} (\d+)\s*[:(]", quelle))) for a in ("Tabelle", "Abbildung", "Diagramm", "Material")}
        self.funde = []        # (Art, Aufgabe, Stelle, Grund)
        self.abschnitt, self.vortext = "", ""   # Überschrift und sichtbarer Text seit der letzten Überschrift
        self._geh(self.bloecke, False, "")

    def _geh(self, k, auftrag: bool, titel: str):
        for b in k:
            t, c = b.get("t"), b.get("c")
            if t == "Header":
                self.abschnitt = klartext(c[2]).strip()
                if not self.abschnitt.startswith("Beobachtung"):   # die Tabelle „Beobachtung“ führt schon die Durchführung ein
                    self.vortext = ""
            elif t == "Table":
                self._freie_tabelle(b)
            elif t in ("Para", "Plain", "BulletList") or t == "OrderedList" and not auftrag:
                self.vortext += klartext(b)
            if t == "Div":
                klassen, attr = set(c[0][1]), dict(c[0][2])
                if not klassen & UNSICHTBAR:
                    if BEISPIEL.search(attr.get("kopf", "")):
                        self.funde.append(("BEISPIEL", self.abschnitt, attr["kopf"], "Passt das Beispiel zu jeder Aufgabe?"))
                    self.vortext += " ".join(attr.get(a, "") for a in ("hinweis", "kopf")) + " "
                    self._geh(c[1], auftrag or bool(klassen & AUFTRAG), attr.get("titel") or titel)
            elif t == "OrderedList" and auftrag:
                for i, punkt in enumerate(c[1], c[0][0]):
                    self._aufgabe(punkt, f"{titel or 'Aufgabe'} {i}")

    def _freie_tabelle(self, tab):
        """Tabelle außerhalb einer Aufgabe (Versuch, Erarbeitung): Der Text davor im selben Abschnitt muss sie einführen"""
        spalten = leere_spalten(tab)
        if spalten and not ERWAEHNT.search(self.vortext) and not SCHREIB_AUF.search(self.vortext):
            self.funde.append(("TABELLE", f"Abschnitt „{self.abschnitt}“", " | ".join(spalten), "Kein Auftrag zum Ausfüllen vor der Tabelle"))

    def _aufgabe(self, punkt: list, name: str):
        """Eine Aufgabe mit ihren Teilaufgaben: Text, dann Tabellen"""
        text = re.sub(r"\s+", " ", " ".join(klartext(x) for x in punkt if not self._kasten(x)))
        tabellen = finde(punkt, "Table")
        zum_fuellen = [(t, leere_spalten(t)) for t in tabellen]
        zum_fuellen = [(t, s) for t, s in zum_fuellen if s]
        for satz in SATZ.split(text):
            if UNTERSUCHE.search(satz) and not WORAUF.search(satz):
                self.funde.append(("WORAUF", name, satz, "Worauf soll man achten?"))
            elif VERGLEICHE.search(satz) and not MERKMALE.search(satz) and not zum_fuellen:
                self.funde.append(("WORAUF", name, satz, "Nach welchen Merkmalen vergleichen?"))
            if ORDNE.search(satz) and not WONACH.search(satz) and "Beginn" not in text:
                self.funde.append(("WORAUF", name, satz, "Zuordnen oder in eine Reihenfolge bringen? Wonach?"))
            m = FUNDORT.search(satz)
            if m and self.nummeriert.get(m[1], 0) > 1 and not tabellen and not finde(punkt, "Image"):
                self.funde.append(("FUNDORT", name, satz, f"Welche? Das Blatt hat {self.nummeriert[m[1]]} nummerierte ({m[1]})"))
        for tab, spalten in zum_fuellen:
            if not ERWAEHNT.search(text):
                self.funde.append(("TABELLE", name, " | ".join(spalten), "Der Auftrag erwähnt die Tabelle nicht"))
                continue
            fremd = [s for s in spalten if s and s.lower().strip(" ?:") not in KLAR and not kommt_vor(s, text)]
            if fremd:
                self.funde.append(("KOPF", name, " | ".join(fremd), "Wörter des Spaltenkopfs fehlen im Auftrag"))

    @staticmethod
    def _kasten(b) -> bool:
        return b.get("t") == "Div" and bool(set(b["c"][0][1]) & {"tipp", "infokasten"})


def bildtext(ziel: str, ordner: Path) -> str:
    """Beschriftungen einer SVG-Abbildung: Ohne sie sieht die Leseprobe nicht, was im Bild vorgedruckt ist"""
    p = ordner / ziel
    if p.suffix != ".svg" or not p.is_file():
        return f"[Bild {p.stem}]"
    worte = [html.unescape(re.sub(r"<[^>]+>", "", w)).strip() for w in re.findall(r"<text\b.*?</text>", p.read_text(encoding="utf-8"), re.S)]
    return f"[Bild mit den Beschriftungen: {' / '.join(w for w in worte if w) or 'keine'}]"


def _felder(b: dict) -> dict:
    """Leere Zellen einer Spalte, die ausgefüllt wird, als leeres Feld zeigen; sonst verriete eine Ankreuztabelle die Lösung"""
    for i, k in enumerate(zeilen(b)[0]):
        zellen = [r[i] for r in zeilen(b)[1] if i < len(r)]
        if any("loesung" in json.dumps(z) for z in zellen):
            for z in zellen:
                if not klartext(z, True).strip():
                    z[:] = [{"t": "Plain", "c": [{"t": "Str", "c": "____"}]}]
    return b


def schuelersicht(k):
    """Blöcke so, wie Lernende sie sehen: ohne Lehrkraft-Teile, Lösungen in Tabellen und Lücken als ____"""
    if isinstance(k, list):
        return [y for x in k for y in ([schuelersicht(x)] if not isinstance(x, dict) else _sicht(x))]
    return k


def _sicht(b: dict) -> list:
    t, c = b.get("t"), b.get("c")
    if t == "Table":
        c = _felder(b)["c"]
    if t in ("Span", "Div"):
        klassen, attr = set(c[0][1]), dict(c[0][2])
        if "freiflaeche" in klassen:      # Inhalt außerhalb des Gerüsts ist die Lösung
            c = [c[0], [x for x in c[1] if x["t"] == "Div" and "geruest" in x["c"][0][1]]]
        if t == "Span" and klassen & {"loesung", "luecke"}:
            return [{"t": "Str", "c": "____"}]
        if klassen & UNSICHTBAR:
            return []
        kopf = [{"t": "Para", "c": [{"t": "Str", "c": f"[{attr[a]}]"}]} for a in ("titel", "kopf", "hinweis") if t == "Div" and attr.get(a)]
        if "wissenssicherung" in klassen and not attr.get("titel"):
            kopf.append({"t": "Para", "c": [{"t": "Str", "c": "[Kasten Wissenssicherung]"}]})
        if klassen & {"karo", "freiflaeche", "linien"}:
            kopf.append({"t": "Para", "c": [{"t": "Str", "c": "[Schreibfeld]"}]})
        return kopf + schuelersicht(c[1])
    if t in ("RawBlock", "RawInline"):
        return []
    return [{**b, "c": schuelersicht(c)} if isinstance(c, list) else b]


def leseprobe(pfad: Path) -> str:
    """Text des ganzen Blatts aus Sicht der Lernenden, Eingabe für die Prüfung auf Verständlichkeit durch ein Sprachmodell"""
    r = subprocess.run(["pandoc", "--from", "markdown", "--to", "json"], input=pfad.read_text(encoding="utf-8"), capture_output=True, text=True, check=True)
    d = json.loads(r.stdout)
    d["blocks"], d["meta"] = schuelersicht(d["blocks"]), {}
    for bild in finde(d["blocks"], "Image"):
        bild.update(t="Str", c=bildtext(bild["c"][2][0], pfad.parent))
    r = subprocess.run(["pandoc", "--from", "json", "--to", "markdown-raw_html-native_divs-native_spans-fenced_divs-bracketed_spans-header_attributes",
                        "--wrap=none"], input=json.dumps(d), capture_output=True, text=True, check=True)
    return r.stdout


def main(argv: list[str]) -> int:
    if "--leseprobe" in argv:
        ziel = Path(argv.pop(argv.index("--leseprobe") + 1))
        ziel.mkdir(parents=True, exist_ok=True)
        dateien = [Path(a).resolve() for a in argv if not a.startswith("--")]
        for p in dateien:
            (ziel / f"{p.stem}.md").write_text(leseprobe(p), encoding="utf-8")
        print(f"{len(dateien)} Leseproben in {ziel}")
        return 0
    arten = set(argv.pop(argv.index("--art") + 1).split(",")) if "--art" in argv else None
    dateien = [Path(a).resolve() for a in argv if not a.startswith("--")] or sorted((ROOT / "blaetter").rglob("*.md"))
    with ThreadPoolExecutor(os.cpu_count() or 2) as ex:
        blaetter = list(ex.map(Blatt, dateien))
    zahl, alle = Counter(), []
    for b in blaetter:
        ort = b.pfad.relative_to(ROOT) if b.pfad.is_relative_to(ROOT) else b.pfad
        for art, name, stelle, grund in dict.fromkeys(b.funde):
            if arten and art not in arten:
                continue
            zahl[art] += 1
            alle.append({"blatt": str(ort), "art": art, "aufgabe": name, "stelle": stelle, "grund": grund})
    if "--json" in argv:
        print(json.dumps(alle, ensure_ascii=False, indent=1))
        return 0
    for f in alle:
        print(f"{f['art']:8} {f['blatt']}, {f['aufgabe']}: „{f['stelle'][:160]}“ ({f['grund']})")
    print(f"{len(blaetter)} Blätter, {len(alle)} Hinweise ({', '.join(f'{a} {n}' for a, n in zahl.most_common()) or 'keine'})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
