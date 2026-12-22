#!/usr/bin/env python3
"""Modul Lernlandkarten: je UV ein Plakat mit dem roten Faden, für Lernende (Lehrkraft 17. und 19.12.2026).

Eine Lernlandkarte ist ein Bild (SVG), das ein Skript des Fach-Repos unter tools/diagramme/ zeichnet. Sie steht in der UV-Datei:

    lernlandkarte:
      bild: blaetter/<stufe>/<uv>/img/lernlandkarte/<name>.svg
      blaetter: 2            # Druck: so viele Blätter A3 hochkant nebeneinander (Standard 1)
      seite: <ordner>        # Seite für Lernende auf dem Webserver: https://<domain>/<ordner>/ (Wörter aus a-z, 0-9 mit -)
      verweise:              # optional: Stationen ohne Arbeitsblatt, die auf eine Adresse zeigen (z. B. freigegebenes Video)
        Video: https://…

Daraus entstehen, deterministisch und ohne KI:
- die Seite für Lernende (`seiten()`, gebaut und hochgeladen mit den Klausurseiten, tools/klausurseiten.py): Karte mit klickbaren
  Stationen (Arbeitsblatt in der Vorschau, Knopf zur Lösung), darunter alle Blätter des UV nach Stunden; neben dem Titel die
  Druckversion und der Link zum Teilen. Die Seite ist statisch: Sie zeigt immer alle Stationen, nicht den Stand eines Kurses;
- die Karte oben auf der Seite „Allgemeine Hinweise“ des UV (`baue()`, tools/website.py), ebenfalls mit Druckversion und Link;
- die Druckversion (`druckseite()`): eine Seite A3 hochkant je Blatt, ohne Rand, in Originalgröße.

Vereinbarung für das Bild: Maße in Millimetern (viewBox), Stationen höchstens 6 cm × 6 cm (mit Haftnotizen abdeckbar), keine
Stundenangaben; jede Station ist eine Gruppe `<g data-station="AB 06">`, deren erstes `<rect>` die Kachel ist. Die Kennung ist
die Blattnummer eines Blatts des UV oder ein Schlüssel unter `verweise:`.

Aufruf:  python3 tools/lernlandkarte.py            Liste aller UVs: mit Karte (Seite, Stationen) und ohne Karte
         python3 tools/lernlandkarte.py --pruefe   Fehler in den Angaben (Exit 1): Bild fehlt, Station ohne Blatt, Ordner doppelt
"""
from __future__ import annotations

import html
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo

SVG_NS = "http://www.w3.org/2000/svg"
ORDNER_RE = r"[a-z0-9]+(-[a-z0-9]+)+"
FARBEN = (("#2F6FB5", "#6FA5E0"), ("#D97A00", "#F0A040"), ("#3D8B4F", "#6CC080"), ("#B23A1F", "#E8735A"), ("#6B4FA3", "#A78BDA"))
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


def baue(stufen, out: Path, intern: bool = False) -> int:
    """Kopiert die Lernlandkarten der UVs nach lernlandkarte/ und setzt uv.lernlandkarte für die UV-Seite.
    intern: Die klickbare Seite liegt mit auf der Website (lernende/<seite>/, tools/lernende.py) und wird verlinkt."""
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
                                "breite": breite, "hoehe": hoehe, "teilen": adresse(angabe.get("seite")),
                                "klickbar": f"lernende/{angabe['seite']}/index.html" if intern and angabe.get("seite") else ""}
            n += 1
    return n


def stationen(svg: str) -> list[str]:
    """Kennungen der Stationen im Bild (`data-station`), in der Reihenfolge des Bildes."""
    return re.findall(r'<g[^>]*\bdata-station="([^"]+)"', svg)


def adresse(ordner) -> str:
    """Öffentliche Adresse der Seite für Lernende (leer ohne `seite:`)."""
    import fach
    return f"https://{fach.domain()}/{ordner}/" if ordner else ""


def klickbar(svg: str, ziele: dict[str, dict]) -> str:
    """Karte zum Einbetten in eine Seite: Stationen aus `ziele` werden anklickbar und mit der Tastatur erreichbar.
    {Kennung: {titel, pdf, loesung}} öffnet das Blatt in der Vorschau (`class="station"`), {Kennung: {titel, url}} eine
    Adresse (`class="station extern"`). Alle anderen Stationen bleiben unverändert. Breite und Höhe entfallen."""
    ET.register_namespace("", SVG_NS)
    wurzel = ET.fromstring(svg)
    for attr in ("width", "height"):
        wurzel.attrib.pop(attr, None)
    wurzel.set("role", "img")
    for g in wurzel.iter(f"{{{SVG_NS}}}g"):
        e = ziele.get(g.get("data-station") or "")
        if not e:
            continue
        g.set("tabindex", "0")
        g.set("role", "link")
        g.set("aria-label", f"{g.get('data-station')}: {e['titel']} öffnen")
        g.set("data-titel", e["titel"])
        if e.get("url"):
            g.set("class", "station extern")
            g.set("data-url", e["url"])
        else:
            g.set("class", "station")
            g.set("data-pdf", e["pdf"])
            g.set("data-loesung", e["loesung"])
    return ET.tostring(wurzel, encoding="unicode")


def _ab(ab) -> str:
    ab = str(ab).strip()
    return ab if ab.upper().startswith("AB") else f"AB {ab}"


def karten(stufen) -> list[dict]:
    """Alle UVs mit Datei: {stufe, uv, angabe (Feld lernlandkarte oder None)}."""
    return [{"stufe": st, "uv": uv, "angabe": (uv.meta or {}).get("lernlandkarte")} for st in stufen for uv in st.uvs if uv.pfad]


def pruefe(stufen) -> list[str]:
    fehler, ordner = [], {}
    for k in karten(stufen):
        uv, a = k["uv"], k["angabe"]
        if not a:
            continue
        name = uv.pfad.name
        bild = ROOT / str(a.get("bild", ""))
        if not a.get("bild") or not bild.is_file():
            fehler.append(f"{name}: Lernlandkarte {a.get('bild')} fehlt")
            continue
        svg = bild.read_text(encoding="utf-8")
        try:
            masse(svg)
        except ValueError as e:
            fehler.append(f"{name}: {e}")
        im_bild = stationen(svg)
        if not im_bild:
            fehler.append(f"{name}: Lernlandkarte ohne Stationen (data-station)")
        bekannt = {_ab(b.ab) for b in uv.blaetter if b.ab} | set((a.get("verweise") or {}))
        for kennung in im_bild:
            if kennung.upper().startswith("AB") and kennung not in bekannt:
                fehler.append(f"{name}: Station {kennung} ohne Blatt im UV")
        for kennung in (a.get("verweise") or {}):
            if kennung not in im_bild:
                fehler.append(f"{name}: verweise „{kennung}“ ist keine Station der Karte")
        seite = a.get("seite")
        if seite:
            if not re.fullmatch(ORDNER_RE, str(seite)) or len(str(seite)) < 5:
                fehler.append(f"{name}: seite „{seite}“: Wörter aus a-z, 0-9 mit - (z. B. q2-vom-erdoel-zur-plastiktuete)")
            if seite in ordner:
                fehler.append(f"{name}: seite „{seite}“ doppelt (auch {ordner[seite]})")
            ordner[seite] = name
    return fehler


def seiten(stufen) -> list[dict]:
    """Seiten für Lernende im Format der Klausurseiten (tools/klausurseiten.py): je UV mit `lernlandkarte.seite` eine Seite mit
    der Karte, den Blättern des UV nach Stunden (ohne Stundenangabe) und den Verweisen."""
    aus = []
    for k in karten(stufen):
        st, uv, a = k["stufe"], k["uv"], k["angabe"]
        if not a or not a.get("seite"):
            continue
        gruppen, gesehen = [], set()
        for std in uv.stunden:
            neu = [b for b in std.blaetter if id(b) not in gesehen]
            gesehen.update(id(b) for b in neu)
            if neu:
                gruppen.append((std.titel, str(std.meta.get("leitfrage") or ""), neu))
        rest = [b for b in uv.blaetter if id(b) not in gesehen]
        if rest:
            gruppen.append(("Weitere Blätter", "", rest))
        leit = uv.meta.get("leitfrage")
        leit = " ".join(map(str, leit)) if isinstance(leit, (list, tuple)) else str(leit or "")
        aus.append({
            "ordner": str(a["seite"]), "art": "lernlandkarte", "titel": f"Lernlandkarte: {uv.titel}",
            "untertitel": f"{st.name} · UV {uv.nr}",
            "einleitung": (leit + " " if leit else "") + "Die Karte zeigt den roten Faden: Jede Station ist ein Arbeitsblatt.",
            "lernlandkarte": str(a["bild"]), "druckblaetter": int(a.get("blaetter", 1)), "teilen": adresse(a["seite"]),
            "verweise": {str(n): str(u) for n, u in (a.get("verweise") or {}).items()},
            "stationen": [{"kurz": t[:24], "titel": t, "text": text, "farbe": list(FARBEN[i % len(FARBEN)]),
                           "blaetter": [{"blatt": b.pfad.relative_to(ROOT).as_posix()} for b in bl]}
                          for i, (t, text, bl) in enumerate(gruppen)],
        })
    return aus


def main(argv: list[str]) -> int:
    import website
    stufen, _ = website.lade_daten()
    fehler = pruefe(stufen)
    if "--pruefe" in argv:
        for x in fehler:
            print("FEHLER " + x)
        n = sum(1 for k in karten(stufen) if k["angabe"])
        print(f"{'FEHLER' if fehler else 'OK'}: {n} Lernlandkarten, {len(fehler)} Befund(e)")
        return 1 if fehler else 0
    for k in karten(stufen):
        uv, a = k["uv"], k["angabe"]
        kopf = f"{k['stufe'].name}, UV {uv.nr}: {uv.titel}"
        if a:
            n = len(stationen((ROOT / str(a['bild'])).read_text(encoding='utf-8'))) if (ROOT / str(a.get('bild', ''))).is_file() else 0
            print(f"mit Karte   {kopf} – {n} Stationen, {adresse(a.get('seite')) or 'ohne Seite für Lernende'}")
        else:
            print(f"ohne Karte  {kopf}" + ("" if uv.blaetter else " (noch ohne Material)"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
