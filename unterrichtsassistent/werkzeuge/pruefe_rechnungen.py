#!/usr/bin/env python3
"""Rechnet die Zahlenrechnungen der Blätter nach (Lehrkraft 26.12.2026: Befunde deterministisch herleiten, kein Gefrickel).

Jede Kette „a = b ≈ c“ aus reinen Zahlenseiten, im Formelsatz ($…$) und im Fließtext, wird mit Einheiten ausgerechnet und verglichen,
in allen Teilen des Blatts (Beispiel, Lösung, Lehrkraft-Teil). Seiten mit Größen, Formeln oder Wörtern (n, M(NaCl) …) zählen nicht.

  FEHLER   Die Seiten passen auch dann nicht zusammen, wenn jeder angegebene Wert um eine halbe letzte Stelle abweicht.
  HINWEIS  gerundet: Das Ergebnis weicht um mehr als eine letzte Stelle vom nachgerechneten Wert ab (Zwischenwert zu früh gerundet?).
  HINWEIS  Grenzwert: Ein Ergebnis liegt höchstens zwei letzte Stellen neben einem Grenzwert des Blatts (≤, ≥, <, >); dann hängt die
           Einordnung am Runden (Anlass: pK_B 4,74 gerechnet, „schwach“ ab 4,75).

Aufruf (Repo-Wurzel): python3 tools/pruefe_rechnungen.py [--hinweise] [datei.md ...]     Ohne Dateien: alle Blätter und Pool-Aufgaben. Exit 1 bei FEHLER.
Begründete Ausnahme: `<!-- rechnung: <Grund> -->` im selben Absatz (z. B. absichtlich falsche Rechnung zum Finden des Fehlers).
Grenzen: Ob der Ansatz stimmt oder ein Wert aus einer Tabelle richtig übernommen ist, sieht das Skript nicht. Deterministisch, ohne KI.
"""
import json
import math
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pfade import ROOT  # noqa: E402
AUSLASSEN = {"abbildung-beschreibung", "abbildung-todo", "medien-todo"}   # englische Bildaufträge, Vorschläge

# Einheit -> (Faktor, {Dimension: Exponent})
BASIS = {"g": (1, {"m": 1}), "m": (1, {"l": 1}), "s": (1, {"t": 1}), "min": (60, {"t": 1}), "h": (3600, {"t": 1}), "d": (86400, {"t": 1}),
         "a": (31557600, {"t": 1}), "mol": (1, {"n": 1}), "L": (1e-3, {"l": 3}), "K": (1, {"T": 1}), "°C": (1, {"T": 1}), "A": (1, {"I": 1}),
         "C": (1, {"I": 1, "t": 1}), "J": (1e3, {"m": 1, "l": 2, "t": -2}), "W": (1e3, {"m": 1, "l": 2, "t": -3}),
         "V": (1e3, {"m": 1, "l": 2, "t": -3, "I": -1}), "Pa": (1e3, {"m": 1, "l": -1, "t": -2}), "bar": (1e8, {"m": 1, "l": -1, "t": -2}),
         "N": (1e3, {"m": 1, "l": 1, "t": -2}), "t": (1e6, {"m": 1}), "%": (0.01, {}), "‰": (0.001, {}), "ppm": (1e-6, {}), "Ω": (1e3, {"m": 1, "l": 2, "t": -3, "I": -2})}
VORSATZ = {"G": 1e9, "M": 1e6, "k": 1e3, "d": 0.1, "c": 1e-2, "m": 1e-3, "µ": 1e-6, "μ": 1e-6, "n": 1e-9, "p": 1e-12, "T": 1e12, "h": 100}
MIT_VORSATZ = {"g", "m", "s", "mol", "L", "J", "W", "V", "A", "C", "Pa", "bar", "N", "Wh", "t", "Ω"}
BASIS["Wh"] = (3.6e6, BASIS["J"][1])
EINHEITEN = dict(BASIS)
for _v, _f in VORSATZ.items():
    for _e in MIT_VORSATZ:
        EINHEITEN.setdefault(_v + _e, (_f * BASIS[_e][0], BASIS[_e][1]))
for _e in ("cd", "dd", "hh", "Tt", "dt", "ht", "pt", "nt", "ct", "mt", "Gs", "Ts", "hs"):
    EINHEITEN.pop(_e, None)


class Unklar(Exception):
    """Seite ist keine reine Zahlenrechnung"""


class Wert:
    """Zahl mit Ableitungen nach den Eingaben (für die Fehlerschranke), Einheit und Zahlenwert ohne Umrechnung."""
    __slots__ = ("v", "e", "roh", "roh_e", "dim")

    def __init__(self, v, e=0.0, roh=None, roh_e=None, dim=None):
        self.v, self.e, self.dim = v, e, dim or {}
        self.roh = v if roh is None else roh
        self.roh_e = e if roh_e is None else roh_e


def _dim(a, b, z=1):
    d = {k: a.get(k, 0) + z * b.get(k, 0) for k in {*a, *b}}
    return {k: round(x, 6) for k, x in d.items() if abs(x) > 1e-9}


def plus(a, b, z):
    if a.dim != b.dim and a.dim and b.dim and a.v and b.v:
        raise Unklar
    if bool(a.dim) != bool(b.dim) and a.v and b.v:      # „3,1 − 1,7 kg“: Einheit nur am Ende
        ziel, frei = (a, b) if a.dim else (b, a)
        f = ziel.v / ziel.roh if ziel.roh else 1
        frei = Wert(frei.v * f, frei.e * f, frei.roh, frei.roh_e, ziel.dim)
        a, b = (ziel, frei) if a.dim else (frei, ziel)
    return Wert(a.v + z * b.v, a.e + b.e, a.roh + z * b.roh, a.roh_e + b.roh_e, a.dim or b.dim)


def mal(a, b):
    return Wert(a.v * b.v, abs(a.v) * b.e + abs(b.v) * a.e, a.roh * b.roh, abs(a.roh) * b.roh_e + abs(b.roh) * a.roh_e, _dim(a.dim, b.dim))


def durch(a, b):
    if abs(b.v) <= b.e or not b.v:
        raise Unklar
    return Wert(a.v / b.v, a.e / abs(b.v) + abs(a.v) * b.e / b.v ** 2, a.roh / b.roh,
                a.roh_e / abs(b.roh) + abs(a.roh) * b.roh_e / b.roh ** 2, _dim(a.dim, b.dim, -1))


def hoch(a, n):
    try:
        def ab(x, e):
            y = x ** n
            return y, abs(n * x ** (n - 1)) * e if x else 0.0
        (v, e), (r, re_) = ab(a.v, a.e), ab(a.roh, a.roh_e)
        if isinstance(v, complex):
            raise Unklar
        return Wert(v, e, r, re_, {k: x * n for k, x in a.dim.items()})
    except (OverflowError, ZeroDivisionError):
        raise Unklar


def einheit(text: str) -> Wert | None:
    """„kJ/(mol*K)“, „mol^2/L^2“, „mL-1“, „g·cm⁻³“ -> Wert(Faktor); None, wenn unbekannt"""
    t = text.strip().translate(str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻−", "0123456789--")).replace("·", "*").replace(" ", "")
    erg, im_nenner, klammer = Wert(1.0), False, False
    pos = 0
    while pos < len(t):
        if t[pos] == "/":
            im_nenner = True
            pos += 1
            if t[pos:pos + 1] == "(":
                klammer, pos = True, pos + 1
            continue
        if t[pos] == ")":
            klammer = im_nenner = False
            pos += 1
            continue
        if t[pos] in "*.":
            im_nenner = im_nenner and klammer
            pos += 1
            continue
        m = re.match(r"(°C|[A-Za-zµμΩ%‰]+)\^?\{?([-+]?\d+)?\}?", t[pos:])
        if not m or m[1] not in EINHEITEN:
            return None
        f, d = EINHEITEN[m[1]]
        e = hoch(Wert(f, dim=d), int(m[2] or 1))
        e.roh = 1.0
        erg = durch(erg, e) if im_nenner else mal(erg, e)
        pos += m.end()
    return erg if t else None


LEER = r"[ \u00a0\u202f\u2009]"          # auch feste und schmale Leerzeichen
ZAHL = rf"\d{{1,3}}(?:{LEER}\d{{3}})+(?!\d)(?:,\d+)?|\d+(?:[.,]\d+)?"
RE_EINHEIT_TEXT = re.compile(LEER + r"*((?:°C|%|‰|[A-Za-zµμΩ]+)(?:\^?-?\d|[⁻⁰¹²³⁴-⁹]+)?(?:/(?:\([^()]*\)|[A-Za-zµμ]+(?:\^?\d|[²³])?))*)(?![A-Za-zäöüß\-(₀-₉])")


def zahl(t: str) -> Wert:
    t = re.sub(LEER, "", t).replace(",", ".")
    basis, _, exp = t.partition("e")
    stellen = len(basis.partition(".")[2])
    f = 10.0 ** int(exp or 0)
    ulp = 10.0 ** -stellen
    return Wert(float(basis) * f, 0.5 * ulp * f)


def letzte_stelle(t: str) -> float:
    """Wert einer letzten Stelle; Nullen am Ende ganzer Zahlen gelten als gerundet (16 000 -> 1000)"""
    t = re.sub(LEER, "", t).replace(",", ".")
    basis, _, exp = t.partition("e")
    f = 10.0 ** int(exp or 0)
    if "." in basis:
        return f * 10.0 ** -len(basis.partition(".")[2])
    nullen = len(basis) - len(basis.rstrip("0")) if basis.strip("0") else 0
    return f * 10.0 ** nullen


def tex_klammer(t: str, i: int) -> int:
    """Ende der Gruppe, die bei t[i] == '{' beginnt (Index hinter der Klammer)"""
    tiefe = 0
    for j in range(i, len(t)):
        tiefe += {"{": 1, "}": -1}.get(t[j], 0)
        if not tiefe:
            return j + 1
    raise Unklar


def zerlege(t: str, mathe: bool) -> list[tuple]:
    """Token: ('w', Wert, letzte Stelle) · ('op', zeichen) · ('rel', zeichen) · ('?',) für alles, was keine Zahlenrechnung ist"""
    if mathe:                                              # 20\\,000 und 1{,}5
        t = re.sub(r"(?<=\d)\\,(?=\d{3})", " ", t).replace("{,}", ",")
    erg, i = [], 0
    while i < len(t):
        c = t[i]
        if mathe and c == "\\":
            m = re.match(r"\\([A-Za-z]+|.)", t[i:], re.S)
            name, i = m[1], i + m.end()
            if name in ("dfrac", "frac", "tfrac") and t[i:i + 1] == "{":
                j = tex_klammer(t, i)
                while t[j:j + 1] == " ":
                    j += 1
                if t[j:j + 1] != "{":
                    raise Unklar
                k = tex_klammer(t, j)
                erg += [("op", "("), ("op", "("), *zerlege(t[i + 1:j].strip()[:-1], True), ("op", ")"), ("op", "/"), ("op", "("),
                        *zerlege(t[j + 1:k - 1], True), ("op", ")"), ("op", ")")]
                i = k
            elif name == "pu" and t[i:i + 1] == "{":
                j = tex_klammer(t, i)
                m = re.fullmatch(r"\s*(\(?)([-−+]?)\s*(" + ZAHL + r")(?:e([-+]?\d+))?\)?\s*(.*?)\s*", t[i + 1:j - 1])
                e = einheit(m[5]) if m and m[5] else Wert(1.0)
                if not m or e is None:
                    e = einheit(t[i + 1:j - 1]) if not m else None
                    erg.append(("w", e, 0.0) if e else ("?",))
                else:
                    if m[2] in ("-", "−"):
                        erg.append(("vz", "-"))
                    z = m[3] + (f"e{m[4]}" if m[4] else "")
                    w = mal(zahl(z), e)
                    erg.append(("w", w, letzte_stelle(z) * e.v))
                i = j
            elif name in ("cdot", "times"):
                erg.append(("op", "*"))
            elif name == "approx":
                erg.append(("rel", "≈"))
            elif name in ("left", "right", "big", "bigl", "bigr", "Big", "displaystyle", ",", ";", "!", " ", ":", "quad", "qquad"):
                if name in ("quad", "qquad"):
                    erg.append(("ende",))
            elif name == "sqrt" and t[i:i + 1] == "{":
                j = tex_klammer(t, i)
                erg += [("op", "sqrt"), ("op", "("), *zerlege(t[i + 1:j - 1], True), ("op", ")")]
                i = j
            elif name == "pi":
                erg.append(("w", Wert(math.pi), 0.0))
            elif name == "lg":
                erg.append(("op", "lg"))
            elif name == "%":
                erg.append(("w", Wert(0.01, 0, 1.0), 0.0))
            elif name in ("Rightarrow", "\\"):
                erg.append(("ende",))
            else:
                erg.append(("?",))
                while t[i:i + 1] in ("{", "_", "^"):      # Argumente überspringen: \text{…}, \ce{…}, \Delta_\text{r}
                    i = tex_klammer(t, i) if t[i] == "{" else i + 1
            continue
        m = re.match(ZAHL, t[i:])
        if m:
            roh = m[0]
            i += len(roh)
            w, stelle = zahl(roh), letzte_stelle(roh)
            if not mathe:
                if re.match(r"[A-Za-zäöüÄÖÜß₀-₉-]", t[i:i + 1] or " ") or t[i:i + 1] == "." and not re.match(r"\.(\s|$)", t[i:]):
                    erg.append(("?",))
                    continue
                if u := RE_EINHEIT_TEXT.match(t[i:]):
                    if e := einheit(u[1]):
                        erg.append(("w", mal(w, e), stelle * e.v))
                        i += u.end()
                        continue
            erg.append(("w", w, stelle))
            continue
        if c in "=≈":
            erg.append(("rel", c))
        elif c in "·*×⋅":
            erg.append(("op", "*"))
        elif c in ":/":
            erg.append(("op", "/") if mathe or c == "/" or t[i - 1:i].isspace() else ("ende",))
        elif c in "+−-–":
            frei = mathe or not i or t[i - 1].isspace() or t[i - 1] in "(=≈"      # nicht der Strich in „10-mal“, „5–6“
            erg.append(("op", "+" if c == "+" else "-") if frei else ("?",))
        elif c in "()[]":
            erg.append(("op", {"[": "(", "]": ")"}.get(c, c)))
            if c == ")" and not mathe and (u := RE_EINHEIT_TEXT.match(t[i + 1:])) and (f := einheit(u[1])):      # (3,1 − 1,7) kg
                erg.append(("w", f, 0.0))
                i += u.end()
        elif c == "^" and mathe:
            j = tex_klammer(t, i + 1) if t[i + 1:i + 2] == "{" else i + 2
            m = re.fullmatch(r"\{?\s*([-−+]?\d+(?:[.,]\d+)?)\s*\}?", t[i + 1:j])
            erg.append(("hoch", float(m[1].replace("−", "-").replace(",", "."))) if m else ("?",))
            i = j
            continue
        elif c.isspace() or c == "&" and mathe:
            pass
        elif c in "{}" and mathe:
            pass
        elif c in ",;.!?":
            erg.append(("ende",))
        elif not mathe and (m := re.match(r"⁻?[⁰¹²³⁴-⁹]+", t[i:])):
            erg.append(("hoch", float(m[0].translate(str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")))))
            i += m.end()
            continue
        else:
            erg.append(("?",))
            i += re.match(r"[^\W\d]*", t[i:]).end() or 1
            continue
        i += 1
    return erg


class Rechner:
    """Absteigender Parser für eine Seite; Unklar, wenn etwas übrig bleibt"""

    def __init__(self, token):
        self.t, self.i = token, 0

    def schau(self):
        return self.t[self.i] if self.i < len(self.t) else ("",)

    def rechne(self):
        w = self.summe()
        if self.i != len(self.t):
            raise Unklar
        return w

    def summe(self):
        w = self.produkt()
        while self.schau() in (("op", "+"), ("op", "-"), ("vz", "-")):
            z = -1 if self.schau()[1] == "-" else 1
            self.i += 1
            w = plus(w, self.produkt(), z)
        return w

    def produkt(self):
        w = self.faktor()
        while True:
            s = self.schau()
            if s in (("op", "*"), ("op", "/")):
                self.i += 1
                w = (mal if s[1] == "*" else durch)(w, self.faktor())
            elif s[0] == "w" or s == ("op", "("):          # 3 (…), (…) kg
                w = mal(w, self.faktor())
            else:
                return w

    def faktor(self):
        s = self.schau()
        self.i += 1
        if s in (("op", "-"), ("vz", "-"), ("op", "+")):
            w = self.faktor()
            return Wert(-w.v, w.e, -w.roh, w.roh_e, w.dim) if s[1] == "-" else w
        if s == ("op", "sqrt"):
            return hoch(self.faktor(), 0.5)
        if s == ("op", "lg"):
            w = self.faktor()
            if w.roh <= 0:
                raise Unklar
            return Wert(math.log10(w.roh), w.roh_e / w.roh / math.log(10))
        if s == ("op", "("):
            w = self.summe()
            if self.schau() != ("op", ")"):
                raise Unklar
            self.i += 1
        elif s[0] == "w":
            w = s[1]
        else:
            raise Unklar
        if self.schau()[0] == "hoch":
            n = self.t[self.i][1]
            self.i += 1
            if s[0] == "w" and w.v == 10:                   # Zehnerpotenz: 10 ist genau
                w = Wert(10.0)
            w = hoch(w, n)
        return w


def _exakt(token):
    """Ganze Zahlen ohne Einheit sind genau (Anzahl, Koeffizient)"""
    return [("w", Wert(k[1].v, 0.0), k[2]) if k[0] == "w" and not k[1].dim and k[1].v == int(k[1].v) and k[1].v == k[1].roh else k for k in token]


def vergleiche(a: list, b: list) -> tuple[str, float, float] | None:
    """(Art, links, rechts) oder None, wenn alles passt; Unklar, wenn nichts zu vergleichen ist"""
    x, y = Rechner(_exakt(a)).rechne(), Rechner(_exakt(b)).rechne()
    einfach = lambda t: sum(k[0] == "w" for k in t) == 1
    if einfach(a) and einfach(b) and x.dim != y.dim:
        raise Unklar                                        # Maßstab, Zuordnung: „1 cm = 10 kJ“
    stelle = [k[2] for k in b if k[0] == "w" and k[2]] if einfach(b) else []
    sx = [k[2] for k in a if k[0] == "w" and k[2]] if einfach(a) else []
    moeglich = []
    if x.dim == y.dim:
        moeglich.append((x.v, y.v, x.e + y.e, 1.0))
    if x.dim != y.dim or abs(x.v - x.roh) > 0 or abs(y.v - y.roh) > 0:
        prozent = x.dim == y.dim == {}
        if x.dim != y.dim or prozent:                       # Einheit weggelassen oder „100 − 45 = 55 %“
            moeglich.append((x.roh, y.roh, x.roh_e + y.roh_e, y.roh / y.v if y.v else 1.0))
    schlimm = None
    for p, q, e, f in moeglich:
        rund = max([s * f for s in stelle] + [0.0])
        rund_x = max(sx + [0.0]) if f == 1.0 else 0.0
        if not e and p == round(p) and rund == 1:            # nur ganze Zahlen: das Ergebnis ist genau
            rund = 0.0
        d = abs(p - q)
        if d <= max(rund, rund_x) * 1.0001 + 1e-9 * max(abs(p), abs(q)):
            return None
        if einfach(a) and einfach(b) and abs(abs(p - q) - 273.15) < 0.6:
            return None                                     # °C und K
        art = "gerundet" if d <= (e + max(rund, rund_x) / 2) * 1.0001 else "falsch"
        if schlimm is None or art == "gerundet":
            schlimm = (art, p, q)
    if schlimm and schlimm[0] == "gerundet" and not einfach(b):
        return None                                         # Zwischenschritt mit gerundeten Werten, das Ergebnis folgt
    if schlimm and x.dim != y.dim and schlimm[0] == "falsch":
        raise Unklar                                        # verschiedene Einheiten, nicht vergleichbar (Maßstab, Teilrechnung)
    return schlimm


def ketten(token_mathe: list[tuple[list, bool]]):
    """Aus der Folge (Token, mathe) eines Absatzes die Vergleiche (links, rechts) bilden"""
    strom = []
    for token, mathe in token_mathe:
        if mathe:                                           # eine unbekannte Größe macht die ganze Seite unbrauchbar
            seite, teile = [], []
            for k in token + [("ende",)]:
                if k[0] in ("rel", "ende"):
                    teile += [("?",)] if ("?",) in seite else seite
                    teile.append(k)
                    seite = []
                else:
                    seite.append(k)
            strom += teile[:-1]
        else:
            strom += token
    links, seite, offen = None, [], False
    for k in strom + [("ende",)]:
        if k[0] == "rel":
            if ("?",) in seite:
                if links is not None and seite.index(("?",)) > 0:
                    yield links, seite[:seite.index(("?",))]
                seite = seite[len(seite) - seite[::-1].index(("?",)):]
            elif links is not None:
                yield links, seite
            links, seite = seite, []
        elif k[0] == "ende":
            if links is not None and seite and seite[0] != ("?",):
                yield links, seite[:seite.index(("?",))] if ("?",) in seite else seite
            links, seite = None, []
        else:
            seite.append(k)


def absaetze(knoten, klassen=()):
    """(Inlines, Klassen der umgebenden Blöcke) für jeden Absatz des Pandoc-Baums"""
    if isinstance(knoten, dict):
        t, c = knoten.get("t"), knoten.get("c")
        if t in ("Para", "Plain"):
            yield c, klassen
        elif t == "Div":
            if not AUSLASSEN & set(c[0][1]):
                yield from absaetze(c[1], klassen + tuple(c[0][1]))
        elif c is not None and t not in ("Header", "CodeBlock", "RawBlock"):
            yield from absaetze(c, klassen)
    elif isinstance(knoten, list):
        for k in knoten:
            yield from absaetze(k, klassen)


def stuecke(inlines) -> list[tuple[str, bool]]:
    """Text und Formeln in Lesereihenfolge; Kommentare als Text „<!-- … -->“"""
    erg = []

    def dazu(s, mathe=False):
        if erg and not mathe and not erg[-1][1]:
            erg[-1] = (erg[-1][0] + s, False)
        else:
            erg.append((s, mathe))

    def geh(liste):
        for k in liste:
            t, c = k["t"], k.get("c")
            if t == "Str":
                dazu(c)
            elif t in ("Space", "SoftBreak"):
                dazu(" ")
            elif t == "LineBreak":
                dazu(" ; ")
            elif t == "Math":
                dazu(c[1], True)
            elif t == "RawInline":
                dazu(c[1])
            elif t in ("Superscript",):
                geh([{"t": "Str", "c": "?"}])
            elif t in ("Strong", "Emph", "Subscript", "Underline", "SmallCaps", "Strikeout"):
                geh(c)
            elif t in ("Span", "Quoted", "Link"):
                geh(c[1])
            elif t in ("Image", "Note", "Code"):
                dazu(" ; ")
    geh(inlines)
    return erg


def lesbar(st) -> str:
    s = "".join(f"${x}$" if m else x for x, m in st)
    return re.sub(r"\s+", " ", re.sub(r"\\pu\{([^{}]*)\}", r"\1", s)).strip()


def de(x: float) -> str:
    return f"{x:.4g}".replace(".", ",").replace("-", "−")


GRENZE = re.compile(r"(?:≤|≥|<|>|\\le(?:q)?\b|\\ge(?:q)?\b|\bab\b|\bunter\b|\büber\b)\s*(?:\\pu\{)?([-−]?\d+[.,]\d+)")
ERGEBNIS = re.compile(r"(?:≈|=|\\approx)\s*(?:\\pu\{)?([-−]?\d+[.,]\d+)\s*(?:\}|(?=[^\d\w])|$)")


def pruefe_text(md: str) -> tuple[list[str], list[str], int]:
    """(Fehler, Hinweise, Zahl der nachgerechneten Schritte)"""
    r = subprocess.run(["pandoc", "--from", "markdown", "--to", "json"], input=md, capture_output=True, text=True, check=True)
    fehler, hinweise, grenzen, ergebnisse, n = [], [], {}, [], 0
    for inl, klassen in absaetze(json.loads(r.stdout)["blocks"]):
        st = stuecke(inl)
        text = lesbar(st)
        if "<!-- rechnung:" in text:
            continue
        roh = "".join(x for x, _ in st)
        if not {"loesung", "lehrkraft"} & set(klassen):
            for m in GRENZE.finditer(roh):
                grenzen.setdefault(m[1].replace("−", "-"), text)
        if "loesung" in klassen:
            ergebnisse += [(m[1].replace("−", "-"), text) for m in ERGEBNIS.finditer(roh)]
        token = []
        for s, mathe in st:
            try:
                token.append((zerlege(s, mathe), mathe))
            except (Unklar, IndexError):
                token.append(([("?",)], mathe))
        for a, b in ketten(token):
            try:
                v = vergleiche(a, b)
            except (Unklar, ZeroDivisionError, OverflowError):
                continue
            n += 1
            if v:
                art, p, q = v
                (fehler if art == "falsch" else hinweise).append(f"{art}: {de(p)} gegen {de(q)} in „{text[:220]}“")
    for wert, text in dict.fromkeys(ergebnisse):
        for g in grenzen:
            stelle, w, gr = letzte_stelle(wert.lstrip("-")), float(wert.replace(",", ".")), float(g.replace(",", "."))
            if 0 < abs(w - gr) <= 2.0001 * stelle and stelle <= 0.1 and abs(w - gr) <= 0.02 * abs(gr):
                hinweise.append(f"Grenzwert: Ergebnis {wert}, Grenze {g} in „{text[:160]}“")
    return list(dict.fromkeys(fehler)), list(dict.fromkeys(hinweise)), n


def main(argv: list[str]) -> int:
    zeige = "--hinweise" in argv
    dateien = [Path(a).resolve() for a in argv if not a.startswith("--")] or [
        p for o in ("blaetter", "pool") for p in sorted((ROOT / o).rglob("*.md"))]
    nf = nh = ns = 0
    with ThreadPoolExecutor(os.cpu_count() or 2) as ex:
        for p, (f, h, n) in zip(dateien, ex.map(lambda p: pruefe_text(p.read_text(encoding="utf-8")), dateien)):
            name = p.relative_to(ROOT) if p.is_relative_to(ROOT) else p
            nf, nh, ns = nf + len(f), nh + len(h), ns + n
            for x in f:
                print(f"FEHLER {name}: {x}")
            for x in h if zeige else []:
                print(f"HINWEIS {name}: {x}")
    print(f"{'FEHLER' if nf else 'OK'}: {len(dateien)} Dateien, {ns} Rechenschritte nachgerechnet, {nf} falsche Rechnungen, {nh} Hinweise" + ("" if zeige else " (--hinweise zeigt sie)"))
    return bool(nf)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
