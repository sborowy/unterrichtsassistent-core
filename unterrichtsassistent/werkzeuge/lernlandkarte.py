#!/usr/bin/env python3
"""Lernlandkarte eines Unterrichtsvorhabens auf der Website (Wunsch der Lehrkraft 17.12.2026).

Eine Lernlandkarte ist ein Plakat (SVG), das den roten Faden eines UV zeigt. Sie steht in der UV-Datei:

    lernlandkarte:
      bild: blaetter/q2/gk_uv06/img/lernlandkarte/q2_uv06_lernlandkarte.svg
      blaetter: 2            # Druck: so viele Blätter A3 hochkant nebeneinander (Standard 1)

Die Website (tools/website.py) kopiert das Bild nach lernlandkarte/, schreibt daneben eine Druckseite (eine Seite A3
hochkant je Blatt, ohne Rand, zum Nebeneinanderhängen) und zeigt die Karte oben auf der Seite „Allgemeine Hinweise“
des UV. Fachneutral: Das Bild selbst zeichnet ein Skript des Fach-Repos unter tools/diagramme/. Deterministisch, ohne KI.

Klickbare Fassung für Lernende (tools/klausurseiten.py, Feld `lernlandkarte:` einer Seite): `klickbar()` macht aus den Stationen
der Karte Verweise auf die Blätter der Seite. Vereinbarung für das Bild: Jede Station ist eine Gruppe `<g data-station="AB 06">`,
deren erstes `<rect>` die Kachel ist. Stationen ohne Blatt auf der Seite (noch nicht im Unterricht behandelt) werden im Bild
durch eine Haftnotiz ersetzt; ihr Inhalt steht dann nicht im HTML.
"""
from __future__ import annotations

import html
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo

SVG_NS = "http://www.w3.org/2000/svg"
HAFTNOTIZ = "#FFE66B"
HAFTNOTIZ_TEXT = "kommt noch"
A3 = (297, 420)        # mm, hochkant


def masse(svg: str) -> tuple[float, float]:
    """Breite und Höhe der Karte in mm aus der viewBox (die Zeichenskripte rechnen in Millimetern)."""
    m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
    if not m:
        raise ValueError("Lernlandkarte ohne viewBox")
    return float(m.group(1)), float(m.group(2))


def druckseite(bild: str, titel: str, breite: float, hoehe: float, blaetter: int) -> str:
    """HTML-Seite zum Drucken: je Blatt eine Seite A3 hochkant mit dem zugehörigen Ausschnitt der Karte."""
    b, h = A3
    skala = min(blaetter * b / breite, h / hoehe)
    seiten = "\n".join(
        f'<div class="blatt"><img src="{html.escape(bild)}" alt="{html.escape(titel)}, Blatt {i + 1} von {blaetter}" '
        f'style="width:{breite * skala:.2f}mm;height:{hoehe * skala:.2f}mm;margin-left:{-i * b:.2f}mm"></div>'
        for i in range(blaetter))
    return f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><title>Lernlandkarte: {html.escape(titel)} (Druck)</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
@page {{ size: {b}mm {h}mm; margin: 0; }}
html, body {{ margin: 0; padding: 0; background: #fff; }}
.blatt {{ width: {b}mm; height: {h}mm; overflow: hidden; page-break-after: always; break-after: page; }}
.blatt:last-of-type {{ page-break-after: auto; break-after: auto; }}
.blatt img {{ display: block; max-width: none; }}
.hinweis {{ font: 14px/1.4 system-ui, sans-serif; padding: 12px 16px; background: #f6f3ec; }}
@media print {{ .hinweis {{ display: none; }} }}
</style></head><body>
<p class="hinweis">Drucken: Papier A3 hochkant, Skalierung 100 % („Tatsächliche Größe“), ohne Kopf- und Fußzeilen.
{blaetter} {"Blätter" if blaetter != 1 else "Blatt"}{", nebeneinander aufhängen" if blaetter > 1 else ""}.</p>
{seiten}
</body></html>
"""


def baue(stufen, out: Path) -> int:
    """Kopiert die Lernlandkarten der UVs nach lernlandkarte/ und setzt uv.lernlandkarte für die UV-Seite."""
    n = 0
    for st in stufen:
        for uv in st.uvs:
            angabe = (uv.meta or {}).get("lernlandkarte")
            if not uv.pfad or not angabe:
                continue
            quelle = ROOT / str(angabe["bild"])
            if not quelle.is_file():
                raise FileNotFoundError(f"{uv.pfad.name}: Lernlandkarte {angabe['bild']} fehlt")
            blaetter = int(angabe.get("blaetter", 1))
            breite, hoehe = masse(quelle.read_text(encoding="utf-8"))
            ziel = out / "lernlandkarte"
            ziel.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(quelle, ziel / quelle.name)
            druck = quelle.stem + "_druck.html"
            (ziel / druck).write_text(druckseite(quelle.name, uv.titel, breite, hoehe, blaetter), encoding="utf-8")
            uv.lernlandkarte = {"bild": f"lernlandkarte/{quelle.name}", "druck": f"lernlandkarte/{druck}", "blaetter": blaetter,
                                "breite": breite, "hoehe": hoehe}
            n += 1
    return n


def stationen(svg: str) -> list[str]:
    """Kennungen der Stationen im Bild (`data-station`), in der Reihenfolge des Bildes."""
    return re.findall(r'<g[^>]*\bdata-station="([^"]+)"', svg)


def klickbar(svg: str, frei: dict[str, dict]) -> str:
    """Karte zum Einbetten in eine Seite: Stationen aus `frei` ({Kennung: {titel, pdf, loesung}}) werden anklickbar
    (`class="station"`, `data-pdf`, `data-loesung`, `data-titel`, mit Tastatur erreichbar); alle anderen Stationen werden
    durch eine Haftnotiz ersetzt. Breite und Höhe entfallen (die Seite skaliert über die viewBox)."""
    ET.register_namespace("", SVG_NS)
    wurzel = ET.fromstring(svg)
    for attr in ("width", "height"):
        wurzel.attrib.pop(attr, None)
    wurzel.set("role", "img")
    for g in wurzel.iter(f"{{{SVG_NS}}}g"):
        kennung = g.get("data-station")
        if not kennung:
            continue
        kachel = g.find(f"{{{SVG_NS}}}rect")
        if kachel is None:
            raise ValueError(f"Lernlandkarte: Station {kennung} ohne Kachel (<rect>)")
        x, y, b, h = (float(kachel.get(k)) for k in ("x", "y", "width", "height"))
        if kennung in frei:
            e = frei[kennung]
            g.set("class", "station")
            g.set("tabindex", "0")
            g.set("role", "link")
            g.set("aria-label", f"{kennung}: {e['titel']} öffnen")
            g.set("data-pdf", e["pdf"])
            g.set("data-loesung", e["loesung"])
            g.set("data-titel", e["titel"])
            continue
        for kind in list(g):
            g.remove(kind)
        g.attrib.pop("data-art", None)
        g.set("class", "verdeckt")
        g.set("aria-label", f"{kennung}: {HAFTNOTIZ_TEXT}")
        rand = 0.06 * b
        dreh = f"rotate({-2 if sum(map(ord, kennung)) % 2 else 2} {x + b / 2:.1f} {y + h / 2:.1f})"
        ET.SubElement(g, f"{{{SVG_NS}}}rect", {"x": f"{x - rand + 0.8:.1f}", "y": f"{y - rand + 1.2:.1f}", "width": f"{b + 2 * rand:.1f}",
                                               "height": f"{h + 2 * rand:.1f}", "fill": "#000000", "opacity": "0.14", "transform": dreh})
        ET.SubElement(g, f"{{{SVG_NS}}}rect", {"x": f"{x - rand:.1f}", "y": f"{y - rand:.1f}", "width": f"{b + 2 * rand:.1f}",
                                               "height": f"{h + 2 * rand:.1f}", "fill": HAFTNOTIZ, "transform": dreh})
        t = ET.SubElement(g, f"{{{SVG_NS}}}text", {"x": f"{x + b / 2:.1f}", "y": f"{y + h / 2 + 0.03 * b:.1f}", "font-size": f"{0.085 * b:.1f}",
                                                   "text-anchor": "middle", "fill": "#6B5B00", "font-style": "italic", "transform": dreh})
        t.text = HAFTNOTIZ_TEXT
    return ET.tostring(wurzel, encoding="unicode")
