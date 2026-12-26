#!/usr/bin/env python3
"""Prüft Muster im Quelltext der Arbeitsblätter, die Lernende beim Lesen aufhalten oder ihnen die Antwort vorwegnehmen.

Ursachenregeln aus dem Schülertest (23.–26.12.2026, Lehrkraft 26.12.: „kein Gefrickel“ – die Ursache abstellen, nicht das einzelne
Blatt nachbessern). Geprüft wird nur, was die Schülerfassung zeigt. Reihungen „A: … B: …“, „(1) … (2) …“ und Ketten von
Arbeitsanweisungen setzt filter/arbeitsblatt.lua selbst untereinander; sie brauchen keine Prüfung.

Aufruf (Repo-Wurzel):  python3 tools/pruefe_blattsatz.py [--regel NAME …] [datei.md …]
Ohne Dateien: alle blaetter/**/*.md. Nur Hinweise, Exit immer 0.

HINWEIS (Vorfilter, die Entscheidung bleibt bei der Durchsicht)
  * werte      fünf oder mehr Messwerte bzw. vier oder mehr mit Semikolon getrennte Angaben in einem Satz (Tabelle oder Liste).
  * zaehlung   „Schritt n“ zählt auf einem Blatt zweierlei: Abschnitte (Überschrift) und Rechenschritte (Beispiel).
  * verrat     ein Satz des Blatts enthält die Lösung einer Aufgabe schon fast wörtlich.
Begründete Ausnahme für einen Absatz: <!-- blattsatz: Grund --> direkt davor.
Deterministisch, ohne KI.
"""
from __future__ import annotations

import argparse
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pfade import ROOT  # noqa: E402

REGELN = ("werte", "zaehlung", "verrat")
VERBORGEN = {"loesung", "lehrkraft", "erwartungshorizont", "abbildung-todo", "abbildung-beschreibung", "medien-todo"}
RE_WERT = re.compile(r"\\pu\{|(?<![\w,])\d+(?:,\d+)?\s?(?:°C|%|g|kg|mg|mL|L|mol|kJ|J|V|A|cm|mm|min|s|h|bar|Pa)\b")
STOPP = set("aber als am an auch auf aus bei beim bis das dass dem den der des die dies diese dieser dieses durch ein eine einem einen einer "
            "eines er es für hat haben ihr im in ist je kann man mehr mit nach nicht nur oder sich sie sind so um und unter vom von vor "
            "wenn werden wie wird zu zum zur also dabei darum deshalb daher weil noch schon sehr viel".split())


def klar(t: str) -> str:
    t = re.sub(r"!\[.*?\]\([^)]*\)(\{[^}]*\})?", "", t)
    t = re.sub(r"\[[^\]]*\]\{[^}]*\.loesung[^}]*\}", "", t)
    t = re.sub(r"\[([^\]]*)\]\{[^}]*\}", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


def absaetze(quelle: str):
    """Absätze der Quelle: (Zeile, Klassen der umschließenden Blöcke, Art, Text). Art: text, liste, tabelle, kopf, ausnahme."""
    zeilen = quelle.split("\n")
    start = 0
    if zeilen and zeilen[0].strip() == "---":
        start = next((i for i in range(1, len(zeilen)) if zeilen[i].strip() in ("---", "...")), 0) + 1
    stapel: list[set[str]] = []
    puffer: list[str] = []
    anfang = 0
    ausnahme = False

    def fertig():
        nonlocal puffer, ausnahme
        if not puffer:
            return None
        t = "\n".join(puffer)
        s = t.lstrip()
        art = ("tabelle" if s.startswith("|") else "kopf" if s.startswith("#") else
               "liste" if re.match(r"([-*]|\d+\.|[a-z]\\?\))\s", s) else "text")
        if ausnahme:
            art = "ausnahme"
        puffer, ausnahme = [], False
        return anfang + 1, set().union(*stapel) if stapel else set(), art, t

    for i in range(start, len(zeilen)):
        z = zeilen[i]
        s = z.strip()
        zaun = re.match(r":::+\s*(.*)$", s)
        neu = not s or zaun or s.startswith("<!--") or re.match(r"([-*]|\d+\.|[a-z]\\?\))\s", s) or s.startswith("#")
        if neu:
            a = fertig()
            if a:
                yield a
        if zaun:
            attr = zaun[1].strip()
            if attr:
                stapel.append(set(re.findall(r"\.([\w-]+)", attr)) if attr.startswith("{") else {attr.split()[0]})
                titel = re.search(r'titel="([^"]*)"', attr)
                if titel:
                    yield i + 1, set().union(*stapel), "titel", titel[1]
            elif stapel:
                stapel.pop()
        elif s.startswith("<!--"):
            ausnahme = "blattsatz:" in s
        elif s:
            if not puffer:
                anfang = i
            puffer.append(z)
    a = fertig()
    if a:
        yield a


def saetze(t: str) -> list[str]:
    t = re.sub(r"\b(z|u|d|s|o)\.\s?(B|a|h|o|ä)\.", r"\1\2", t)
    t = re.sub(r"\b(Abb|Tab|ca|bzw|usw|Nr|Std|vgl|etwa|S)\.", r"\1", t)
    return [s.strip() for s in re.split(r"(?<=[.!?:])\**\s+(?=\W*[A-ZÄÖÜ])", t) if s.strip()]


def woerter(t: str) -> set[str]:
    return {w for w in re.findall(r"[a-zäöüß]{4,}|\d+(?:,\d+)?", re.sub(r"\\[a-zA-Z]+|[{}$_^*]", " ", t).lower()) if w not in STOPP}


def pruefe(pfad: Path) -> list[tuple[str, int, str]]:
    erg: list[tuple[str, int, str]] = []
    quelle = pfad.read_text(encoding="utf-8")
    alle = list(absaetze(quelle))
    abschnitte, rechenschritte = [], []
    sichtbar: list[tuple[int, str, set[str]]] = []
    for nr, klassen, art, roh in alle:
        if klassen & VERBORGEN:
            continue
        t = klar(roh)
        if art == "kopf" and re.match(r"#+\s*Schritt \d", t):
            abschnitte.append(nr)
        if "beispiel" in klassen and re.match(r"\**Schritt \d", t):
            rechenschritte.append(nr)
        if art in ("text", "liste", "titel"):
            for s in saetze(t):
                w = woerter(s)
                if len(w) >= 4 and "?" not in s:
                    sichtbar.append((nr, s, w))
        if art not in ("text", "liste") or "{{ab:" in t or "kompetenzcheck" in klassen:
            continue
        for s in saetze(t):
            if len(RE_WERT.findall(s)) >= 5 and "=" not in s or re.sub(r"\([^)]*\)", "", s).count("; ") >= 3:
                erg.append(("werte", nr, s[:110]))
                break
    if abschnitte and rechenschritte:
        erg.append(("zaehlung", rechenschritte[0], f"{len(abschnitte)} Abschnitte und {len(rechenschritte)} Rechenschritte heißen „Schritt n“"))
    for nr, klassen, art, roh in alle:
        if "loesung" not in klassen or not klassen & {"aufgaben", "gemeinsam"} or art == "tabelle":
            continue
        for s in saetze(re.sub(r"\[([^\]]*)\]\{[^}]*\}", r"\1", roh).replace("\n", " ")):
            w = woerter(s)
            if len(w) < 6:
                continue
            treffer = next((x for x in sichtbar if len(w & x[2]) / len(w) >= 0.8), None)
            if treffer:
                erg.append(("verrat", nr, f"Lösung „{s[:70]} …“ steht schon in Zeile {treffer[0]}: „{treffer[1][:70]} …“"))
                break
    return erg


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--regel", action="append", choices=REGELN)
    ap.add_argument("dateien", nargs="*", type=Path)
    a = ap.parse_args()
    dateien = [p.resolve() for p in a.dateien] or sorted((ROOT / "blaetter").rglob("*.md"))
    regeln = a.regel or REGELN
    zahl = dict.fromkeys(regeln, 0)
    with ThreadPoolExecutor() as ex:
        for p, funde in zip(dateien, ex.map(pruefe, dateien)):
            rel = p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else str(p)
            for regel, nr, info in funde:
                if regel in zahl:
                    zahl[regel] += 1
                    print(f"HINWEIS {rel}:{nr} [{regel}] {info}")
    print(f"{len(dateien)} Blätter geprüft; " + ", ".join(f"{k} {v}" for k, v in zahl.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
