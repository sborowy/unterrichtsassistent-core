#!/usr/bin/env python3
"""Modul Lernlandkarten: je UV ein Plakat mit dem roten Faden, für Lernende (Lehrkraft 17. und 19.12.2026).

Eine Lernlandkarte ist ein Bild (SVG), das ein Skript des Fach-Repos unter tools/diagramme/ zeichnet. Sie steht in der UV-Datei:

    lernlandkarte:
      bild: blaetter/<stufe>/<uv>/img/lernlandkarte/<name>.svg
      blaetter: 2            # Druck: so viele Blätter A3 hochkant nebeneinander (Standard 1)
      seite: <ordner>        # Seite für Lernende auf dem Webserver: https://<domain>/<ordner>/ (Wörter aus a-z, 0-9 mit -)
      nur_intern: true       # optional: Seite für Lernende nur auf der internen Website (z. B. bis alle Zustimmungen vorliegen)
      verweise:              # optional: Stationen ohne Arbeitsblatt, die auf eine Adresse zeigen (z. B. freigegebenes Video)
        Video: https://…
      unterwegs:             # optional, nur online: bewegte Bilder an der Strecke (Mitte in mm)
        - {motiv: destillation, x: 289, y: 84, skala: 1}
      reise:                 # optional, nur online: was auf dem Faden wandert; wechselt hinter dem Schild `bis:` die Gestalt
        - {motiv: reise_erdoel, bis: ETHEN}
        - {motiv: reise_ethen}

Daraus entstehen, deterministisch und ohne KI:
- die Seite für Lernende (`seiten()`, gebaut und hochgeladen mit den Klausurseiten, tools/klausurseiten.py): Karte mit klickbaren
  Stationen (Arbeitsblatt in der Vorschau, Knopf zur Lösung), darunter alle Blätter des UV nach Stunden; neben dem Titel die
  Druckversion und der Link zum Teilen. Die Seite ist statisch: Sie zeigt immer alle Stationen, nicht den Stand eines Kurses;
- die Karte oben auf der Seite „Allgemeine Hinweise“ des UV (`baue()`, tools/website.py), ebenfalls mit Druckversion und Link;
- die Druckversion (`druckseite()`): eine Seite A3 hochkant je Blatt, ohne Rand, in Originalgröße.

Vereinbarung für das Bild: Maße in Millimetern (viewBox), Stationen höchstens 6 cm × 6 cm (mit Haftnotizen abdeckbar), keine
Stundenangaben; jede Station ist eine Gruppe `<g data-station="AB 06">`, deren erstes `<rect>` die Kachel ist. Die Kennung ist
die Blattnummer eines Blatts des UV oder ein Schlüssel unter `verweise:`. Bilder, die sich online bewegen sollen, sind Gruppen
`<g data-bild="AB 06" data-motiv="cracken" transform="…">`; der Faden ist ein Pfad `data-faden="1"` in Laufrichtung.

Bewegung (`animiere()`, nur auf der Seite für Lernende; Druck und UV-Seite zeigen immer das Bild selbst): Zu einem Motiv kann im
Fach-Repo site/lernlandkarte/<motiv>.svg liegen (SVG mit SMIL-Animation, dieselben Koordinaten wie die Gruppe im Bild). Beide
Fassungen stehen in der Seite, `.standbild` und `.bewegtbild`; ohne JavaScript, im Druck, bei „Bewegung reduzieren“ und nach
dem Knopf „Animationen aus“ ist das Standbild zu sehen. Motive ohne Datei bleiben stehen.

Anordnung je Gerät (`gliedere()`, nur auf der Seite für Lernende): Das Bild wird in Halte am Faden zerlegt (Station, Kasten, Schild,
Nebenroute, Bild, Ziel). site/templates/_landkarte.js ordnet sie im Browser nach der Breite neu an, zwei Spalten auf dem Handy, mehr
auf Tablet und Laptop; auf breiten Bildschirmen steht das Plakat. Ohne JavaScript und im Druck steht immer das Plakat.

Aufruf:  python3 tools/lernlandkarte.py            Liste aller UVs: mit Karte (Seite, Stationen) und ohne Karte
         python3 tools/lernlandkarte.py --pruefe   Fehler in den Angaben (Exit 1): Bild fehlt, Station ohne Blatt, Ordner doppelt
"""
from __future__ import annotations

import html
import json
import math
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
BEWEGT = "site/lernlandkarte"      # Fach-Repo: je Motiv eine animierte Fassung <motiv>.svg
MOTIV_RE = r"[a-z0-9_]+"
REISE_TEMPO = 20       # mm je Sekunde auf dem Faden
REISE_ABSTAND = 550    # mm Faden je Wanderer (mehrere gleichzeitig, damit auch auf dem Handy einer zu sehen ist)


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
                                "breite": breite, "hoehe": hoehe, "teilen": "" if angabe.get("nur_intern") else adresse(angabe.get("seite")),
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


def _motiv(name: str) -> list[ET.Element] | None:
    """Inhalt der animierten Fassung eines Motivs (ohne <title>), None ohne Datei."""
    datei = ROOT / BEWEGT / f"{name}.svg"
    if not re.fullmatch(MOTIV_RE, name) or not datei.is_file():
        return None
    return [e for e in ET.fromstring(datei.read_text(encoding="utf-8")) if e.tag != f"{{{SVG_NS}}}title"]


def _feld(name: str) -> list[float]:
    """Feld eines Bilds an der Strecke um seinen Ursprung (x, y, Breite, Höhe) aus der viewBox der Datei."""
    m = re.search(r'viewBox="([^"]+)"', (ROOT / BEWEGT / f"{name}.svg").read_text(encoding="utf-8"))
    return [float(x) for x in m.group(1).split()]


def _g(klasse: str = "", **attr) -> ET.Element:
    g = ET.Element(f"{{{SVG_NS}}}g", {k.replace("_", "-"): str(v) for k, v in attr.items()})
    if klasse:
        g.set("class", klasse)
    return g


def _faden(wurzel: ET.Element) -> tuple[str, list[tuple[float, float]]]:
    """Pfad des Fadens (`data-faden="1"`) und seine Eckpunkte (nur M und L)."""
    d = next((p.get("d") or "" for p in wurzel.iter(f"{{{SVG_NS}}}path") if p.get("data-faden")), "")
    if not d or re.search(r"[^MLe\d\s.,-]", d):
        return d, []
    z = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", d)]
    return d, list(zip(z[::2], z[1::2]))


def _schildorte(wurzel: ET.Element, punkte: list[tuple[float, float]]) -> dict[str, float]:
    """Je Schild (`data-schild`) die Stelle des Fadens (0 … 1), an der er hinter dem Schild durchläuft."""
    weg = [0.0]
    for a, b in zip(punkte, punkte[1:]):
        weg.append(weg[-1] + math.dist(a, b))
    aus = {}
    for g in wurzel.iter(f"{{{SVG_NS}}}g"):
        r = g.find(f"{{{SVG_NS}}}rect")
        if not g.get("data-schild") or r is None:
            continue
        mitte = (float(r.get("x")) + float(r.get("width")) / 2, float(r.get("y")) + float(r.get("height")) / 2)
        i = min(range(len(punkte)), key=lambda k: math.dist(punkte[k], mitte))
        aus[g.get("data-schild")] = weg[i] / weg[-1]
    return aus


def _reise(wurzel: ET.Element, reise: list[dict]) -> ET.Element | None:
    """Wanderer auf dem Faden: Jeder trägt alle Gestalten, sichtbar ist die zum Abschnitt passende (`bis:` = Schild)."""
    d, punkte = _faden(wurzel)
    if not reise or len(punkte) < 2:
        return None
    orte, von, abschnitte = _schildorte(wurzel, punkte), 0.0, []
    for e in reise:
        bis = orte.get(str(e.get("bis")), 1.0) if e.get("bis") else 1.0
        abschnitte.append((str(e["motiv"]), von, bis, str(e.get("bis") or "")))
        von = bis
    laenge = sum(math.dist(a, b) for a, b in zip(punkte, punkte[1:]))
    dauer, n = round(laenge / REISE_TEMPO, 1), max(1, round(laenge / REISE_ABSTAND))
    gruppe = _g("bewegtbild", aria_hidden="true", pointer_events="none", data_reise="1")
    for i in range(n):
        beginn = f"{-dauer * i / n:.2f}s"
        wanderer = _g()
        ET.SubElement(wanderer, f"{{{SVG_NS}}}animateMotion", {"path": d, "dur": f"{dauer}s", "begin": beginn,
                                                                  "repeatCount": "indefinite", "calcMode": "paced"})
        for motiv, a, b, schild in abschnitte:
            g = _g(opacity=0, data_bis=schild)
            stufen = [(0.0, 0)] if a > 0 else []
            stufen += [(a, 1)] + ([(b, 0)] if b < 1 else [])
            ET.SubElement(g, f"{{{SVG_NS}}}animate", {
                "attributeName": "opacity", "calcMode": "discrete", "dur": f"{dauer}s", "begin": beginn, "repeatCount": "indefinite",
                "values": ";".join(str(w) for _, w in stufen), "keyTimes": ";".join(f"{t:.4f}" for t, _ in stufen)})
            g.extend(_motiv(motiv) or [])
            wanderer.append(g)
        gruppe.append(wanderer)
    return gruppe


def animiere(svg: str, angabe: dict | None = None) -> tuple[str, bool]:
    """Bewegte Fassung der Karte für die Seite für Lernende: (SVG, ob sich etwas bewegt). Das Bild bleibt als Standbild
    enthalten; Bilder an der Strecke (`unterwegs`) und Wanderer (`reise`) kommen nur als Bewegtbild dazu."""
    ET.register_namespace("", SVG_NS)
    wurzel, bewegt = ET.fromstring(svg), False
    for g in list(wurzel.iter(f"{{{SVG_NS}}}g")):
        inhalt = _motiv(g.get("data-motiv") or "")
        if inhalt is None:
            continue
        stand, neu = _g("standbild"), _g("bewegtbild")
        stand.extend(list(g))
        for kind in list(g):
            g.remove(kind)
        neu.extend(inhalt)
        g.extend([stand, neu])
        bewegt = True
    angabe = angabe or {}
    reise = _reise(wurzel, angabe.get("reise") or [])
    if reise is not None:        # über dem Faden und seinen Pfeilen, unter Kästen, Stationen und Schildern
        eltern = next(e for e in wurzel.iter() if any(k.get("data-faden") for k in e))
        stelle = max(i for i, k in enumerate(eltern) if k.get("data-faden") or k.get("data-pfeil") is not None)
        eltern.insert(stelle + 1, reise)
        bewegt = True
    for e in angabe.get("unterwegs") or []:
        g = _g("bewegtbild", aria_hidden="true", pointer_events="none",
               transform=f"translate({e['x']} {e['y']}) scale({e.get('skala', 1)})", data_unterwegs=e["motiv"])
        g.extend(_motiv(str(e["motiv"])) or [])
        wurzel.append(g)
        bewegt = True
    return ET.tostring(wurzel, encoding="unicode"), bewegt


def _zahl(e: ET.Element, *namen) -> list[float]:
    return [float(e.get(n) or 0) for n in namen]


def _text(e: ET.Element) -> str:
    return "".join(e.itertext()).strip()


def gliedere(svg: str) -> tuple[str, dict]:
    """Karte für die Seite für Lernende: Jeder bewegliche Teil steht in einer Gruppe `data-lk="<nr>"`, alles, was nur zum Plakat
    gehört, in `class="lk-plakat"`; die Halte in der Reihenfolge des Fadens stehen als JSON in `data-landkarte` am Wurzelelement.
    Liefert (SVG, Angaben). Das Plakat sieht unverändert aus; ohne Faden, Etappen oder Stationen bleibt das Bild, wie es ist."""
    ET.register_namespace("", SVG_NS)
    w = ET.fromstring(svg)
    kinder, punkte = list(w), _faden(w)[1]
    name = {id(k): k.tag.split("}")[1] for k in kinder}
    baender = [k for k in kinder if k.get("data-etappe")]
    if len(punkte) < 2 or not baender or not any(k.get("data-station") for k in kinder):
        return svg, {}
    weg = [0.0]
    for a, b in zip(punkte, punkte[1:]):
        weg.append(weg[-1] + math.dist(a, b))

    def treffer(x, y, b, h):                       # Weglänge, bei der der Faden durch das Rechteck läuft (Mitte), sonst None
        drin = [weg[i] for i, (px, py) in enumerate(punkte) if x <= px <= x + b and y <= py <= y + h]
        return (drin[0] + drin[-1]) / 2 if drin else None

    def nah(x, y):
        return weg[min(range(len(punkte)), key=lambda i: math.dist(punkte[i], (x, y)))]

    def band(y):
        return max((i for i, k in enumerate(baender) if float(k.get("y")) <= y), default=0)

    teile, gruppen = [], {}                         # Nummer → Maße; Nummer → Elemente

    def teil(elemente, masse_):
        teile.append([round(z, 2) for z in masse_] if masse_ else None)
        gruppen[len(teile) - 1] = elemente
        return len(teile) - 1

    texte = [k for k in kinder if name[id(k)] == "text"]
    etappen = []
    for k in baender:                               # zwei Texte je Band: „ETAPPE 1“ und Titel
        x, y, b, h = _zahl(k, "x", "y", "width", "height")
        zeile = [_text(e) for e in kinder[kinder.index(k) + 1:kinder.index(k) + 3] if name[id(e)] == "text"]
        etappen.append({"name": zeile[0] if zeile else k.get("data-etappe"), "titel": zeile[1] if len(zeile) > 1 else "", "farbe": k.get("fill")})
    halte = []                                      # (Weglänge, Halt)
    stationen_ = []
    for k in kinder:
        if k.get("data-station"):
            rect = k.find(f"{{{SVG_NS}}}rect")
            stationen_.append((k, _zahl(rect, "x", "y", "width", "height")))
    vergeben = set()
    for k in kinder:                                # Kästen: gestrichelter Rahmen mit Titel
        if name[id(k)] != "rect" or not k.get("stroke-dasharray"):
            continue
        x, y, b, h = _zahl(k, "x", "y", "width", "height")
        drin = [(e, m) for e, m in stationen_ if x <= m[0] and m[0] + m[2] <= x + b and y <= m[1] and m[1] + m[3] <= y + h]
        titel = kinder[kinder.index(k) + 1]
        ort = treffer(x, y, b, h)
        halte.append((ort if ort is not None else nah(x + b / 2, y + h / 2),
                      {"t": "kasten", "e": band(y + h / 2), "titel": _text(titel), "farbe": k.get("stroke"), "hell": k.get("fill"),
                       "spalten": len({round(m[0]) for _, m in drin}), "teile": [teil([e], m) for e, m in drin]}))
        vergeben |= {id(e) for e, _ in drin}
    neben = []
    for e, m in stationen_:
        if id(e) in vergeben:
            continue
        ort = treffer(*m)
        if ort is None:
            neben.append((e, m))
        else:
            halte.append((ort, {"t": "station", "e": band(m[1] + m[3] / 2), "teile": [teil([e], m)]}))
    if neben:                                       # Abstecher: Stationen abseits des Fadens, Titel kursiv
        route = next((k for k in kinder if k.get("data-nebenroute")), None)
        ziffern = [float(z) for z in re.findall(r"-?\d+(?:\.\d+)?", route.get("d"))[:2]] if route is not None else neben[0][1][:2]
        titel = next((_text(k) for k in texte if k.get("font-style") == "italic"), "")
        neben.sort(key=lambda q: math.dist(ziffern, (q[1][0] + q[1][2] / 2, q[1][1] + q[1][3] / 2)))
        halte.append((nah(*ziffern), {"t": "neben", "e": band(neben[0][1][1] + 30), "titel": titel, "farbe": route.get("stroke") if route is not None else "#2F6FB5",
                                      "teile": [teil([e], m) for e, m in neben]}))
    start = next((k for k in kinder if k.get("data-bild") and k.get("data-bild") != "ende"), None)
    schilder = []
    for k in kinder:
        if not k.get("data-schild"):
            continue
        m = _zahl(k.find(f"{{{SVG_NS}}}rect"), "x", "y", "width", "height")
        ort = treffer(*m)
        halt = {"t": "schild", "e": band(m[1] + m[3] / 2), "name": k.get("data-schild"), "teile": [teil([k], m)]}
        if ort is None and start is not None:       # Schild unter dem Startbild
            halt.update(t="start", bild=teil([start], None))
            start = None
            ort = -1.0
        schilder.append((m, halt))
        halte.append((ort if ort is not None else nah(m[0], m[1]), halt))
    if start is not None:
        halte.append((-1.0, {"t": "start", "e": 0, "teile": [], "bild": teil([start], None)}))
    for k in kinder:                                # bewegte Bilder an der Strecke: über einem Schild gehören sie zu ihm
        if not k.get("data-unterwegs"):
            continue
        cx, cy, z = (float(q) for q in re.findall(r"-?\d+(?:\.\d+)?", k.get("transform"))[:3])
        fx, fy, fb, fh = _feld(k.get("data-unterwegs"))
        nr = teil([k], [cx + z * fx, cy + z * fy, z * fb, z * fh])
        halt = next((h for m, h in schilder if h["t"] == "schild" and "wegbild" not in h and m[0] <= cx <= m[0] + m[2] and 0 < m[1] - cy < 60), None)
        if halt:
            halt["wegbild"] = nr
        else:
            halte.append((nah(cx, cy), {"t": "bild", "e": band(cy), "teile": [], "wegbild": nr}))
    letzte = max(i for i, k in enumerate(kinder) if k.get("data-station"))
    fuss = next((k for k in reversed(texte) if "Lernlandkarte zu" in _text(k)), None)
    ziel = [k for k in kinder[letzte + 1:] if k is not fuss and k.get("class") != "bewegtbild"]
    if ziel:
        halte.append((weg[-1] + 1, {"t": "ziel", "e": len(etappen) - 1, "teile": [teil(ziel, None)]}))
    halte.sort(key=lambda q: q[0])
    stufe = 0
    for _, h in halte:                              # Etappen laufen nie zurück
        stufe = h["e"] = max(stufe, h["e"])
    rahmen = next((k for k in kinder if name[id(k)] == "rect" and k.get("opacity") == "0.9"), None)
    legende = {}
    if rahmen is not None:
        x, y, b, h = _zahl(rahmen, "x", "y", "width", "height")
        drin = [k for k in texte if x <= float(k.get("x")) <= x + b and y <= float(k.get("y")) <= y + h]
        arten = [(float(k.get("x")), k.get("stroke")) for k in kinder if name[id(k)] == "rect" and k.get("width") == k.get("height") == "7"]
        legende = {"faden": _text(drin[0]), "schild": _text(drin[1]),
                   "arten": [[_text(k), max((a for a in arten if a[0] <= float(k.get("x"))), default=(0, ""))[1]] for k in drin[2:]]}
    breite, hoehe = masse(svg)
    daten = {"breite": breite, "hoehe": hoehe, "etappen": etappen, "halte": [h for _, h in halte], "teile": teile, "legende": legende,
             "fuss": _text(fuss) if fuss is not None else "", "tempo": REISE_TEMPO, "abstand": REISE_ABSTAND}
    nummer = {id(e): n for n, el in gruppen.items() for e in el}
    for k in kinder:
        w.remove(k)
    offen = None
    for k in kinder:                                # Reihenfolge und damit Überdeckung wie im Plakat
        n = nummer.get(id(k))
        if n is None and (k.get("data-reise") or name[id(k)] in ("title", "desc")):
            w.append(k)
            offen = None
            continue
        if offen is None or offen[0] != n:
            offen = (n, _g("lk-plakat") if n is None else _g(data_lk=n))
            w.append(offen[1])
        offen[1].append(k)
    w.set("data-landkarte", json.dumps(daten, ensure_ascii=False, separators=(",", ":")))
    return ET.tostring(w, encoding="unicode"), daten


def _pruefe_bewegung(name: str, svg: str, a: dict) -> list[str]:
    fehler, (breite, hoehe) = [], masse(svg)
    wurzel = ET.fromstring(svg)
    schilder = set(re.findall(r'data-schild="([^"]+)"', svg))
    for feld in ("unterwegs", "reise"):
        for e in a.get(feld) or []:
            try:
                fehlt = _motiv(str(e["motiv"])) is None
            except ET.ParseError as x:
                fehler.append(f"{name}: {BEWEGT}/{e['motiv']}.svg: {x}")
                continue
            if fehlt:
                fehler.append(f"{name}: {feld}: {BEWEGT}/{e['motiv']}.svg fehlt")
            if feld == "unterwegs" and not (0 <= float(e.get("x", -1)) <= breite and 0 <= float(e.get("y", -1)) <= hoehe):
                fehler.append(f"{name}: unterwegs {e['motiv']}: x und y (Mitte in mm) liegen nicht auf der Karte")
            if feld == "reise" and e.get("bis") and e["bis"] not in schilder:
                fehler.append(f"{name}: reise: Schild „{e['bis']}“ steht nicht auf der Karte")
    if a.get("reise") and len(_faden(wurzel)[1]) < 2:
        fehler.append(f"{name}: reise: Die Karte braucht einen Faden (Pfad data-faden=\"1\", nur M und L)")
    return fehler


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
        fehler += _pruefe_bewegung(name, svg, a)
        seite = a.get("seite")
        if not isinstance(a.get("nur_intern", False), bool):
            fehler.append(f"{name}: nur_intern: true oder false")
        if seite:
            if not re.fullmatch(ORDNER_RE, str(seite)) or len(str(seite)) < 5:
                fehler.append(f"{name}: seite „{seite}“: Wörter aus a-z, 0-9 mit - (z. B. q2-vom-erdoel-zur-plastiktuete)")
            if seite in ordner:
                fehler.append(f"{name}: seite „{seite}“ doppelt (auch {ordner[seite]})")
            ordner[seite] = name
    return fehler


def seiten(stufen, intern: bool = False) -> list[dict]:
    """Seiten für Lernende im Format der Klausurseiten (tools/klausurseiten.py): je UV mit `lernlandkarte.seite` eine Seite mit
    der Karte, den Blättern des UV nach Stunden (ohne Stundenangabe) und den Verweisen."""
    aus = []
    for k in karten(stufen):
        st, uv, a = k["stufe"], k["uv"], k["angabe"]
        if not a or not a.get("seite") or (a.get("nur_intern") and not intern):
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
            "lernlandkarte": str(a["bild"]), "druckblaetter": int(a.get("blaetter", 1)), "teilen": "" if a.get("nur_intern") else adresse(a["seite"]),
            "bewegung": {k: a[k] for k in ("unterwegs", "reise") if a.get(k)},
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
            print(f"mit Karte   {kopf} – {n} Stationen, {'nur interne Website' if a.get('seite') and a.get('nur_intern') else adresse(a.get('seite')) or 'ohne Seite für Lernende'}")
        else:
            print(f"ohne Karte  {kopf}" + ("" if uv.blaetter else " (noch ohne Material)"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
