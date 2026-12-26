#!/usr/bin/env python3
"""Findet Text für die Lehrkraft und Werkzeugsprache in der Schülerfassung (Lehrkraft 26.12.2026: Ursache abstellen, kein Gefrickel).

Geprüft wird der gebaute Schülertext, nicht der Quelltext: Jedes Blatt unter blaetter/ läuft wie im Export durch die Fachfilter und
filter/arbeitsblatt.lua (fassung=schueler, Hauptblatt und Ü-Blatt). So zählt auch, was der Filter selbst einsetzt, und nichts, was er
in `::: lehrkraft` oder `::: loesung` ausblendet. Anlass: „Vor dem Einsatz prüfen (Gefährdungsbeurteilung …)“ stand auf 14 LK-Blättern
in `::: hinweis`, also bei den Sicherheitsregeln der Lernenden.

Aufruf (Repo-Wurzel): python3 tools/pruefe_schuelertext.py [datei.md ...]      Ohne Dateien: alle Blätter. Exit 1 bei Fehlern.
Behebung: den Satz in `::: lehrkraft` setzen; Sicherheitsregeln für die Lernenden bleiben in `::: hinweis`.
Deterministisch, ohne KI.
"""
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pfade import KERN, ROOT  # noqa: E402
import fach  # noqa: E402

# (Muster, warum es nicht in die Schülerfassung gehört)
MUSTER = [
    (r"Vor dem Einsatz (?:prüfen|erproben)|Gefährdungsbeurteilung|\bGBU\b", "Auftrag an die Lehrkraft vor dem Versuch"),
    (r"(?:Vermerk|Hinweis|Notiz)e? (?:für|an) die Lehrkraft|Lehrkraft-(?:Kasten|Teil|Blatt)|Lehrkraftfassung", "Verweis auf die Lehrkraftfassung"),
    (r"noch nicht (?:von der Lehrkraft )?(?:geprüft|erprobt)|nicht erprobt", "Arbeitsstand"),
    (r"\bRepos?\b|\b(?:tools|blaetter|pool|docs|img)/|\.(?:md|ya?ml|svg|py|toml)\b", "Dateien und Werkzeuge"),
    (r"\bTODO\b|\bToDo\b|Abbildungs-Todo|Medien-Todo|\{\{|:::", "Baustein nicht aufgelöst"),
    (r"Lösung: erwartete?\b|\bErwartet(?:e Antwort)?:|\bImpuls: „", "Erwartung an die Antwort"),
]
REGELN = [(re.compile(m), grund) for m, grund in MUSTER]


class _Sichtbar(HTMLParser):
    """Sammelt sichtbaren Text; Stil, Skript, Formeln, SVG und mit `hidden` verborgene Teile (Bildbeschreibungen) zählen nicht."""
    LEER = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

    def __init__(self):
        super().__init__()
        self.text, self.weg = [], []   # weg: offene Elemente ab dem ersten verborgenen

    def handle_starttag(self, tag, attrs):
        if tag in self.LEER:
            self.text.append(" ")
        elif self.weg or tag in ("style", "script", "math", "svg") or "hidden" in dict(attrs):
            self.weg.append(tag)
        else:
            self.text.append(" ")

    def handle_startendtag(self, tag, attrs):
        self.text.append(" ")

    def handle_endtag(self, tag):
        if tag in self.weg:
            while self.weg.pop() != tag:
                pass
        elif not self.weg:
            self.text.append(" ")

    def handle_data(self, data):
        if not self.weg:
            self.text.append(data)


def text_aus_html(h: str) -> str:
    p = _Sichtbar()
    p.feed(h)
    p.close()
    return re.sub(r"\s+", " ", "".join(p.text).replace("\u00a0", " ").replace("\u00ad", ""))


def schuelertext(quelle: str, teil: str = "haupt", ordner: Path = ROOT) -> str:
    r = subprocess.run(["pandoc", "--from", "markdown", "--to", "html5", *fach.filter_argumente(),
                        "--lua-filter", str(KERN / "filter/arbeitsblatt.lua"), "--mathml",
                        "-M", "fassung=schueler", "-M", f"blatt_teil={teil}", "--resource-path", f"{ordner}:{ROOT}"],
                       input=quelle, capture_output=True, text=True, cwd=ROOT)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return text_aus_html(r.stdout)


def treffer(text: str) -> list[tuple[str, str]]:
    """[(Fundstelle mit Umgebung, Grund)]"""
    return [(text[max(0, m.start() - 40):m.end() + 40].strip(), grund) for rx, grund in REGELN for m in rx.finditer(text)]


def pruefe_blatt(p: Path) -> list[str]:
    quelle, erg = re.sub(r"\{\{ab:[^}]*\}\}", "AB", p.read_text(encoding="utf-8")), []   # Nummern setzt sonst tools/ab_nummern.py
    for teil in ("haupt", "uebung"):
        for stelle, grund in treffer(schuelertext(quelle, teil, p.parent)):
            zeile = f"{p.relative_to(ROOT) if p.is_relative_to(ROOT) else p}: „… {stelle} …“ ({grund})"
            if zeile not in erg:
                erg.append(zeile)
    return erg


def main(argv: list[str]) -> int:
    blaetter = [Path(a).resolve() for a in argv] or sorted((ROOT / "blaetter").rglob("*.md"))
    with ThreadPoolExecutor(os.cpu_count() or 2) as ex:
        fehler = [f for fs in ex.map(pruefe_blatt, blaetter) for f in fs]
    for f in fehler:
        print("FEHLER", f)
    print(f"{'FEHLER' if fehler else 'OK'}: {len(blaetter)} Blätter geprüft, {len(fehler)} Stellen mit Text für die Lehrkraft in der Schülerfassung")
    return bool(fehler)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
