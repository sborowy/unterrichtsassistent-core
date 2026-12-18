#!/usr/bin/env python3
"""aehnlichkeit.py – Textabdruck und Ähnlichkeit von Dokumenten (deterministisch, ohne KI).

Wird von tools/material_inventar.py (Abdruck je Datei), tools/herkunft_urheber.py (Dubletten,
Ähnlich-Gruppen) und tools/herkunft_paare.py (Bericht) genutzt. Format: docs/datenformate.md,
Abschnitt 8.

Verfahren: One-Permutation-MinHash (Schätzer der Jaccard-Ähnlichkeit) über Wort-3-Gramme.
- Text normalisieren: Unicode NFC, casefold, nur Wörter (Buchstaben/Ziffern), reine Zahlen
  und „Seite 3“ / „Folie 4“ fallen weg (Seitenzahlen, Daten, Nummerierungen).
- Jedes 3-Gramm wird zu 64 Bit gehasht (blake2b); die obersten 6 Bit wählen eines von 64 Fächern,
  je Fach bleibt der kleinste Hashwert, davon die unteren 16 Bit. Ergebnis: 64 Werte à 16 Bit =
  256 Hex-Zeichen (`ffff` = Fach leer).
- Ähnlichkeit = Fächer mit gleichem Wert / Fächer, die in mindestens einem Abdruck belegt sind.
Warum MinHash statt SimHash: Der Wert ist direkt der Anteil gemeinsamer 3-Gramme (Jaccard); zwei
verschiedene Texte zum selben Thema liegen nahe 0, bei SimHash dagegen um 0,5, so dass Schwellen
dort kaum trennen. Kosten: ein Hash je Wort, keine Mehrfachpermutationen.
Der Abdruck enthält keinen Text und keine lesbaren Bruchstücke (nur 16-Bit-Anteile von Hashwerten).
Statistische Genauigkeit: Standardfehler etwa ±0,05 bei 64 Fächern (kürzere Texte größer).
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import defaultdict

FAECHER = 64
BAND = 4                      # Fächer je LSH-Band (16 Bänder)
GRAMM = 3                     # Wörter je Gramm
LEER = 0xFFFF
MIN_WOERTER = 30              # darunter kein Abdruck

# Schwellen (docs/datenformate.md, Abschnitt 8); Vergleich mit dem auf 2 Stellen gerundeten Wert
SCHWELLE_DUBLETTE = 0.90      # >= : gleiches Dokument (evtl. kleine Änderungen)
SCHWELLE_AEHNLICH = 0.70      # >= und < Dublette: vermutlich Fassungen/Varianten
MAX_AEHNLICH = 5              # höchstens so viele Treffer je Eintrag

_WORT = re.compile(r"\w+", re.UNICODE)
_ZAHL = re.compile(r"\d+")
_SEITE = {"seite", "folie", "slide", "page", "s"}


def woerter(text: str) -> list[str]:
    """Normalisierte Wortliste: NFC, casefold, ohne reine Zahlen und „Seite <Zahl>“."""
    toks = _WORT.findall(unicodedata.normalize("NFC", text).casefold())
    erg: list[str] = []
    for i, t in enumerate(toks):
        if t.replace("_", "").isdigit() or _ZAHL.fullmatch(t):
            continue
        if t in _SEITE and i + 1 < len(toks) and _ZAHL.fullmatch(toks[i + 1]):
            continue
        erg.append(t)
    return erg


def abdruck(wortliste: list[str]) -> tuple[str, int] | None:
    """(Abdruck als Hex, Anzahl Wörter) oder None bei weniger als MIN_WOERTER Wörtern."""
    n = len(wortliste)
    if n < MIN_WOERTER:
        return None
    mins = [None] * FAECHER
    for i in range(max(1, n - GRAMM + 1)):
        h = int.from_bytes(hashlib.blake2b(" ".join(wortliste[i:i + GRAMM]).encode("utf-8"),
                                           digest_size=8).digest(), "big")
        fach, rest = h >> 58, h & ((1 << 58) - 1)
        if mins[fach] is None or rest < mins[fach]:
            mins[fach] = rest
    werte = [LEER if m is None else min(m & 0xFFFF, LEER - 1) for m in mins]
    return "".join(f"{w:04x}" for w in werte), n


def _werte(hexa: str) -> list[int]:
    return [int(hexa[i:i + 4], 16) for i in range(0, FAECHER * 4, 4)]


def gueltig(hexa) -> bool:
    return isinstance(hexa, str) and len(hexa) == FAECHER * 4 and re.fullmatch(r"[0-9a-f]+", hexa) is not None


def aehnlichkeit(a: str, b: str) -> float:
    """Ähnlichkeit zweier Abdrücke, 0..1 (Anteil gleicher Fächer unter den belegten)."""
    return _aehnl(_werte(a), _werte(b))


def _aehnl(x: list[int], y: list[int]) -> float:
    gleich = vereint = 0
    for p, q in zip(x, y):
        if p != LEER or q != LEER:
            vereint += 1
            if p == q:
                gleich += 1
    return gleich / vereint if vereint else 0.0


def paare(abdruecke: dict[str, str], minimum: float = SCHWELLE_AEHNLICH) -> list[tuple[str, str, float]]:
    """Alle Paare (a, b, Wert) mit gerundetem Wert >= minimum; a < b; sortiert nach Wert absteigend,
    dann nach Namen. `abdruecke`: Schlüssel (z. B. ID) → Hex. Vorauswahl über LSH-Bänder (gleicher
    Wert in allen Fächern eines Bandes), dann exakte Berechnung: schnell auch bei Tausenden Dateien."""
    werte = {k: _werte(v) for k, v in abdruecke.items()}
    baender: dict[tuple, list[str]] = defaultdict(list)
    for k in sorted(werte):
        w = werte[k]
        for b in range(FAECHER // BAND):
            teil = tuple(w[b * BAND:(b + 1) * BAND])
            if any(v != LEER for v in teil):
                baender[(b, teil)].append(k)
    kandidaten: set[tuple[str, str]] = set()
    for gruppe in baender.values():
        for i, a in enumerate(gruppe):
            for c in gruppe[i + 1:]:
                kandidaten.add((a, c))
    erg = []
    for a, c in kandidaten:
        wert = round(_aehnl(werte[a], werte[c]), 2)
        if wert >= minimum:
            erg.append((a, c, wert))
    erg.sort(key=lambda t: (-t[2], t[0], t[1]))
    return erg
