"""Kleine Zeichenbibliothek für Strukturformeln und Mechanismen als SVG (ohne RDKit/Inkscape).

Konventionen (docs/formatspezifikation.md 4.15, Bildstil): Linien schwarz, Elektronenpaar-Pfeile
und Hervorhebungen 0070C0, Beschriftungen 002060, serifenlose Schrift, weißer Hintergrund.
- Atome als Elementsymbol, freie Elektronenpaare als zwei Punkte (Richtung in Grad: 0 = rechts,
  90 = oben, 180 = links, 270 = unten).
- Bindungen werden an der Beschriftung gekürzt (Ellipse um das Symbol).
- Gebogene Pfeile (kubische Bézierkurve) mit vollem Pfeilkopf = Verschiebung eines Elektronenpaars.
- Teilladungen δ+/δ− und Ladungen im Kreis (⊕/⊖ als Linien gezeichnet, nicht als Schriftzeichen).
Deterministisch: gleiche Eingabe, gleiche Datei (Zahlen auf 0,1 gerundet).
"""
from __future__ import annotations

import math
import re
from pathlib import Path

SCHWARZ = "#000000"
BLAU = "#0070C0"
AKZENT = "#002060"
GRAU = "#404040"
SCHRIFT = "Arial, 'Liberation Sans', Helvetica, sans-serif"

# Hellfarben zum Unterlegen und Einrahmen funktioneller Gruppen (Füllung, Rand), wie QGK-UV06-AB02, Abbildung 1
GRUEN = ("#E2F0D9", "#548235")      # Carboxygruppe
ORANGE = ("#FBE5D6", "#C55A11")     # Carbonylgruppe am Kettenende
HELLBLAU = ("#DEEBF7", "#2E75B6")   # Hydroxygruppe
GELB = ("#FFF2CC", "#BF9000")       # Carbonylgruppe in der Kette
LILA = ("#EADCF4", "#7030A0")       # Estergruppe
GRAUTON = ("#EDEDED", "#7F7F7F")    # C=C, C≡C
FLAECHEN = {"gruen": GRUEN, "orange": ORANGE, "hellblau": HELLBLAU, "gelb": GELB, "lila": LILA, "grau": GRAUTON}

# Breite der Zeichen in Einheiten der Schriftgröße (Arial, grob) für die Bindungskürzung
BREITE = {"C": 0.72, "H": 0.72, "B": 0.67, "r": 0.33, "I": 0.28, "O": 0.78, "l": 0.22}

# Valenzelektronen der Elemente, die in Valenzstrichformeln vorkommen (Hauptgruppe = Zahl der Valenzelektronen)
VALENZ = {"H": 1, "B": 3, "C": 4, "N": 5, "O": 6, "S": 6, "P": 5, "F": 7, "Cl": 7, "Br": 7, "I": 7}


def f(x: float) -> str:
    s = f"{x:.1f}"
    return s[:-2] if s.endswith(".0") else s


def label_breite(label: str, size: float) -> float:
    """Breite eines Labels wie „CH3“ (Ziffern tiefgestellt, 70 %)."""
    b = 0.0
    for ch in label:
        if ch.isdigit():
            b += 0.556 * 0.7
        else:
            b += BREITE.get(ch, 0.6)
    return b * size


class Zeichnung:
    def __init__(self, breite: float, hoehe: float, size: float = 22):
        self.w, self.h, self.size = breite, hoehe, size
        self.el: list[str] = []
        self.atome: dict[str, tuple[float, float, str]] = {}
        self.vor_ausgabe: list = []   # Rückrufe, die vor der Ausgabe laufen (z. B. Lage der Halbstrukturformeln)
        # Buchführung für die Valenzprüfung (valenz_fehler): je Atom freie Paare, ungepaarte Elektronen, Ladung, Bindungen
        self.elektronen: dict[str, dict] = {}

    # ------------------------------------------------------------ Text
    def text(self, x, y, s, size=None, farbe=SCHWARZ, anker="middle", fett=False, kursiv=False):
        """Text, y = optische Mitte der Großbuchstaben. Ziffern nach Buchstaben werden tiefgestellt,
        wenn s mit „_“ markiert ist: „CH_3“; δ+ und δ− bleiben normal."""
        size = size or self.size
        teile = re.split(r"_(\d+)", s)
        inner, tief = [], False
        for i, t in enumerate(teile):
            t = t.replace("&", "&amp;").replace("<", "&lt;")
            if i % 2 == 0:
                if t:
                    inner.append(f'<tspan dy="{f(-size * 0.25)}">{t}</tspan>' if tief else t)
                tief = False
            else:
                inner.append(f'<tspan dy="{f(size * 0.25)}" font-size="{f(size * 0.7)}">{t}</tspan>')
                tief = True
        attr = f' font-weight="bold"' if fett else ""
        attr += ' font-style="italic"' if kursiv else ""
        self.el.append(f'<text x="{f(x)}" y="{f(y + size * 0.36)}" font-size="{f(size)}" fill="{farbe}" '
                       f'text-anchor="{anker}"{attr}>{"".join(inner)}</text>')

    # ------------------------------------------------------------ Atome, Bindungen
    def atom(self, name, x, y, label, paare=(), size=None, ladung=0, radikal=0, teilladung=None):
        """Atom mit Symbol und freien Elektronenpaaren (Richtungen in Grad).
        ladung (Formalladung, z. B. +1) und radikal (Zahl der ungepaarten Elektronen) zeichnet atom() nicht selbst
        (dafür ladung() bzw. ein Radikalpunkt); sie gehen nur in die Valenzprüfung ein (valenz_fehler). Ebenso
        teilladung ("+" oder "-", gezeichnet mit teilladung()): im Übergangszustand darf das Atom dann ein Elektron
        weniger bzw. mehr haben."""
        size = size or self.size
        self.atome[name] = (x, y, label)
        self.elektronen[name] = {"paare": len(paare), "radikal": radikal, "ladung": ladung, "bindungen": 0,
                                "teilbindungen": 0, "teilladung": teilladung}
        self.text(x, y, label.replace("3", "_3").replace("2", "_2"), size=size)
        rx, ry = self._radien(label, size)
        for winkel in paare:
            a = math.radians(winkel)
            dx, dy = math.cos(a), -math.sin(a)
            r = 1 / math.sqrt((dx / rx) ** 2 + (dy / ry) ** 2) + 3.5
            cx, cy = x + dx * r, y + dy * r
            px, py = -dy * 3.3, dx * 3.3
            for s in (1, -1):
                self.el.append(f'<circle cx="{f(cx + s * px)}" cy="{f(cy + s * py)}" r="2" fill="{SCHWARZ}"/>')

    def _radien(self, label, size):
        return label_breite(label, size) / 2 + 3, size * 0.5 + 1

    def _kuerzung(self, name, dx, dy):
        x, y, label = self.atome[name]
        if not label:
            return 0.0
        rx, ry = self._radien(label, self.size)
        return 1 / math.sqrt((dx / rx) ** 2 + (dy / ry) ** 2) + 1.5

    def bindung(self, a, b, ordnung=1, farbe=SCHWARZ, gestrichelt=False):
        x1, y1, _ = self.atome[a]
        x2, y2, _ = self.atome[b]
        self.bindung_zaehlen(a, b, ordnung, teil=gestrichelt)
        l = math.hypot(x2 - x1, y2 - y1)
        dx, dy = (x2 - x1) / l, (y2 - y1) / l
        k1, k2 = self._kuerzung(a, dx, dy), self._kuerzung(b, -dx, -dy)
        sx, sy, ex, ey = x1 + dx * k1, y1 + dy * k1, x2 - dx * k2, y2 - dy * k2
        versatz = [0] if ordnung == 1 else [-3.5, 3.5]
        stil = ' stroke-dasharray="4 3"' if gestrichelt else ""
        for v in versatz:
            ox, oy = -dy * v, dx * v
            self.el.append(f'<line x1="{f(sx + ox)}" y1="{f(sy + oy)}" x2="{f(ex + ox)}" y2="{f(ey + oy)}" '
                           f'stroke="{farbe}" stroke-width="2.2" stroke-linecap="round"{stil}/>')
        return (sx + ex) / 2, (sy + ey) / 2

    def mitte(self, a, b):
        x1, y1, _ = self.atome[a]
        x2, y2, _ = self.atome[b]
        return (x1 + x2) / 2, (y1 + y2) / 2

    # ------------------------------------------------------------ Ladungen
    def teilladung(self, x, y, zeichen):
        self.text(x, y, "δ" + ("+" if zeichen == "+" else "−"), size=self.size * 0.8, farbe=AKZENT)

    def ladung(self, x, y, zeichen, r=7.5):
        self.el.append(f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="none" stroke="{AKZENT}" stroke-width="1.6"/>')
        d = r * 0.55
        self.el.append(f'<line x1="{f(x - d)}" y1="{f(y)}" x2="{f(x + d)}" y2="{f(y)}" stroke="{AKZENT}" stroke-width="1.8"/>')
        if zeichen == "+":
            self.el.append(f'<line x1="{f(x)}" y1="{f(y - d)}" x2="{f(x)}" y2="{f(y + d)}" stroke="{AKZENT}" stroke-width="1.8"/>')

    # ------------------------------------------------------------ Pfeile
    def elektronenpfeil(self, p0, p3, biegung=0.5, seite=1, farbe=BLAU):
        """Gebogener Pfeil von p0 (Elektronenpaar/Bindung) nach p3 (Ziel). biegung: Anteil der
        Länge, um den die Kurve seitlich ausweicht; seite: +1 links der Richtung, −1 rechts."""
        (x0, y0), (x3, y3) = p0, p3
        l = math.hypot(x3 - x0, y3 - y0)
        dx, dy = (x3 - x0) / l, (y3 - y0) / l
        nx, ny = dy * seite, -dx * seite
        b = l * biegung
        c1 = (x0 + dx * l * 0.15 + nx * b, y0 + dy * l * 0.15 + ny * b)
        c2 = (x3 - dx * l * 0.15 + nx * b, y3 - dy * l * 0.15 + ny * b)
        # Pfeilkopf entlang der Tangente am Ende
        tx, ty = x3 - c2[0], y3 - c2[1]
        tl = math.hypot(tx, ty)
        tx, ty = tx / tl, ty / tl
        kl, kb = 10, 4.5
        bx, by = x3 - tx * kl, y3 - ty * kl
        # Linie endet im Pfeilkopf
        ex, ey = x3 - tx * kl * 0.6, y3 - ty * kl * 0.6
        self.el.append(f'<path d="M{f(x0)} {f(y0)}C{f(c1[0])} {f(c1[1])} {f(c2[0])} {f(c2[1])} {f(ex)} {f(ey)}" '
                       f'fill="none" stroke="{farbe}" stroke-width="2"/>')
        self.el.append(f'<path d="M{f(x3)} {f(y3)}L{f(bx - ty * kb)} {f(by + tx * kb)}L{f(bx + ty * kb)} {f(by - tx * kb)}Z" '
                       f'fill="{farbe}"/>')

    def reaktionspfeil(self, x1, x2, y, farbe=SCHWARZ):
        self.el.append(f'<line x1="{f(x1)}" y1="{f(y)}" x2="{f(x2 - 8)}" y2="{f(y)}" stroke="{farbe}" stroke-width="2.4"/>')
        self.el.append(f'<path d="M{f(x2)} {f(y)}L{f(x2 - 12)} {f(y - 6)}L{f(x2 - 12)} {f(y + 6)}Z" fill="{farbe}"/>')

    def gerader_pfeil(self, x1, y1, x2, y2, farbe=AKZENT, breite=1.6):
        l = math.hypot(x2 - x1, y2 - y1)
        dx, dy = (x2 - x1) / l, (y2 - y1) / l
        self.el.append(f'<line x1="{f(x1)}" y1="{f(y1)}" x2="{f(x2 - dx * 6)}" y2="{f(y2 - dy * 6)}" stroke="{farbe}" stroke-width="{breite}"/>')
        bx, by = x2 - dx * 9, y2 - dy * 9
        self.el.append(f'<path d="M{f(x2)} {f(y2)}L{f(bx - dy * 4)} {f(by + dx * 4)}L{f(bx + dy * 4)} {f(by - dx * 4)}Z" fill="{farbe}"/>')

    def roh(self, svg: str):
        self.el.append(svg)

    # ------------------------------------------------------------ Valenzprüfung
    def bindung_zaehlen(self, a, b, ordnung=1, teil=False):
        """Bindung zwischen a und b für die Valenzprüfung zählen, ohne sie zu zeichnen (für Striche, die ein
        Skript selbst zeichnet, z. B. Substituenten mit verschobener Beschriftung). bindung() ruft das selbst auf.
        teil: Teilbindung im Übergangszustand (gestrichelt), sie entsteht oder wird gelöst."""
        for n in (a, b):
            if n in self.elektronen:
                self.elektronen[n]["teilbindungen" if teil else "bindungen"] += ordnung

    def valenz_fehler(self) -> list[str]:
        """Atome, deren Elektronen nicht zum Element passen (z. B. ein vergessenes freies Elektronenpaar).

        Geprüft wird nur eine Valenzstrichformel, d. h. eine Zeichnung, in der mindestens ein Atom freie Paare trägt,
        und nur Atome mit reinem Elementsymbol aus VALENZ. Je Atom muss gelten:
        2 · freie Paare + ungepaarte Elektronen + Bindungen (je Bindungsstrich ein Elektron) = Valenzelektronen − Ladung.
        Beispiel Br–Br mit nur zwei Paaren an einem Br: 2 · 2 + 0 + 1 = 5 ≠ 7.
        Übergangszustand: Eine Teilbindung (gestrichelt) zählt 0 oder 1 Elektron (sie wird gelöst oder entsteht);
        eine Teilladung δ+/δ− am Atom (teilladung=) lässt ein Elektron weniger bzw. mehr zu. Es reicht, wenn ein
        Wert aus dem Bereich passt; ein Atom ganz ohne freie Paare fällt trotzdem auf."""
        if not any(e["paare"] for e in self.elektronen.values()):
            return []
        fehler = []
        for name, e in self.elektronen.items():
            symbol = self.atome[name][2]
            if symbol not in VALENZ:
                continue
            ist = 2 * e["paare"] + e["radikal"] + e["bindungen"]
            ist_bereich = set(range(ist, ist + e["teilbindungen"] + 1))
            soll = VALENZ[symbol] - e["ladung"]
            soll_bereich = {soll, soll + {"+": -1, "-": 1, None: 0}[e["teilladung"]]}
            if not ist_bereich & soll_bereich:
                teil = f" + {e['teilbindungen']} Teilbindungen" if e["teilbindungen"] else ""
                fehler.append(f"{name} ({symbol}): {e['paare']} freie Paare, {e['bindungen']} Bindungen{teil}, "
                              f"{e['radikal']} ungepaarte Elektronen, Ladung {e['ladung']:+d} → {ist} statt {soll} Elektronen")
        return fehler

    # ------------------------------------------------------------ Ausgabe
    def svg(self) -> str:
        for fn in self.vor_ausgabe:
            fn()
        self.vor_ausgabe = []
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{f(self.w)}" height="{f(self.h)}" '
                f'viewBox="0 0 {f(self.w)} {f(self.h)}" font-family="{SCHRIFT}">\n'
                f'<rect width="100%" height="100%" fill="#FFFFFF"/>\n' + "\n".join(self.el) + "\n</svg>\n")

    def speichern(self, pfad: Path):
        fehler = self.valenz_fehler()
        if fehler:
            raise ValueError(f"{Path(pfad).name}: Valenzstrichformel unvollständig\n  " + "\n  ".join(fehler))
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_text(self.svg(), encoding="utf-8")
        return pfad
