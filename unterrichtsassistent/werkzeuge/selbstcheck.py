#!/usr/bin/env python3
"""Kurztest, Selbsteinschätzung und passende Übung als PDF je Arbeitsblatt (Lehrkraft 26.12.2026; docs/datenformate.md, Abschnitt 17).

Hinter dem QR-Code eines Blatts (https://<domain>/<code>, tools/kurzlinks.py) steht eine Seite im Stil der Lernlandkarte: Ein Kurztest
schätzt jede Kompetenz des Blatts ein (sicher, unsicher, noch nicht), wer mag, schätzt sich selbst ein. Danach setzt die Seite im
Browser eine PDF aus dem Aufgabenvorrat des Blatts zusammen:
  sicher      eine Aufgabe je Kompetenz, ohne Tipps (alles sicher: alle Aufgaben ohne Tipps)
  unsicher    alle Aufgaben der Kompetenz, Tipps auf dem Kopf
  noch nicht  Hinweis, was vorher zu lesen ist; alle Aufgaben der Kompetenz, Tipps offen
und die Lösungen dazu. Nichts wird gespeichert oder verschickt; es läuft keine KI.

Quellen: Kompetenzen aus dem Kompetenzcheck des Blatts, Aufgaben aus seiner individuellen Übung, dazu selbstcheck/<Pfad des
Blatts unter blaetter/>.yaml mit Testfragen und Zusatzaufgaben für Kompetenzen, zu denen das Blatt keine Übung hat:
  blatt: blaetter/…/AB06_….md
  punkte:
  - punkt: "Ich kann …"            # wortgleich wie im Blatt, ohne Verweis
    fragen:
    - {frage: "…", richtig: "…", falsch: ["…", "…"], warum: "…"}     # Markdown mit Formeln; Reihenfolge mischt die Seite
    aufgaben:                      # nur, wenn kein Verweis auf eine Ü-Aufgabe zeigt
    - |
      **Berechne** …
      ::: karo
      :::
      ::: tipp
      …
      :::
      ::: loesung
      …
      :::

Aufruf (Repo-Wurzel):
  python3 tools/selbstcheck.py --pruefen [BLATT|ORDNER …]    Fehler (Exit 1) in den YAML-Dateien; Übersicht, was noch fehlt
  python3 tools/selbstcheck.py --vorlage BLATT               YAML-Gerüst mit den Kompetenzen des Blatts
  python3 tools/selbstcheck.py --baue ZIEL [BLATT …]         Seiten ZIEL/<code>/ (alle Blätter mit Code oder die genannten)
Deterministisch, ohne KI. Der Bau braucht pandoc und node + playwright.
"""
from __future__ import annotations

import functools
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_nummern  # noqa: E402
import fach  # noqa: E402
import individuelle_uebung  # noqa: E402
import pruefe_verweise  # noqa: E402

from pfade import KERN, ROOT  # noqa: E402

ORDNER = "selbstcheck"
ZEICHNEN = re.compile(r"\*\*(Zeichne|Skizziere)\b")    # Zeichnung: die Lösung in Worten sagt nichts über den Platz
ZEICHENFELD = 12       # Karozeilen (6 cm), mindestens
STUFEN = ("sicher", "unsicher", "noch nicht")
CACHE = ROOT / "export" / ".cache" / "selbstcheck"
VENDOR = "vendor/pdf-lib-1.17.1"
PDFJS = "vendor/pdfjs-3.11.174"      # wie site/static/viewer.js
KURZ_MAX = 8            # bis so viele Kompetenzen zwei Fragen je Kompetenz, darüber (Kompetenzcheck eines UV) eine
RE_CHECK = re.compile(r"^(:{3,})\s*(?:\{[^}\n]*\.kompetenzcheck[^\n]*\}|kompetenzcheck)\s*\n(.*?)^\1\s*$", re.S | re.M)
RE_PUNKT = re.compile(r"^[-*] \[ \] (.*(?:\n {2,}\S.*)*)", re.M)
RE_VERWEIS = re.compile(r"^(?P<blatt>.+?), (?P<art>Aufgabe|Schritt|Teil) (?P<g>G?)(?P<von>\d+)(?:[–-]G?(?P<bis>\d+))?$")
RE_AMPELTEXT = re.compile(r"^(?!\s*(?:hinweis|aenderung):).*(?:\bAmpel\b|Selbsteinschätzung[^\"]{0,20} (?:an|ankreuzen)\b)")


def datei(pfad: Path, root: Path = ROOT) -> Path:
    return root / ORDNER / Path(pfad).resolve().relative_to((root / "blaetter").resolve()).with_suffix(".yaml")


def glatt(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\[\]\{#[^}]*\}", "", s)).strip()


def _liste(teile: list[str]) -> str:
    return teile[0] if len(teile) == 1 else ", ".join(teile[:-1]) + " und " + teile[-1]


def punkte(pfad: Path, root: Path = ROOT) -> list[dict]:
    """Kompetenzen des Blatts: text (Markdown), ue (Aufgaben der individuellen Übung), lies (was vorher zu wiederholen ist)."""
    pfad = Path(pfad).resolve()
    b = individuelle_uebung.analyse(pfad, root)
    ab, _, quelle = individuelle_uebung._kopf_ab(pfad, root)
    erg = []
    for block in RE_CHECK.finditer(quelle):
        for m in RE_PUNKT.finditer(block[2]):
            text, _, rest = glatt(m[1]).partition("→")
            ue, lies = [], {}
            for teil in [x.strip() for x in rest.split(";") if x.strip()]:
                v = RE_VERWEIS.match(teil)
                if not v:
                    continue
                nummern = range(int(v["von"]), int(v["bis"] or v["von"]) + 1)
                eigen = v["blatt"] in (ab, b.kennung if b else ab)
                if eigen and v["art"] == "Aufgabe" and not v["g"] and b:
                    ue += [n for n in nummern if n in b.ue_aufgaben]
                    nummern = [n for n in nummern if n not in b.ue_aufgaben]
                wo = lies.setdefault(v["blatt"] if not eigen else ab or "deinem Blatt", {"Schritt": [], "Teil": [], "Aufgabe": []})
                wo[v["art"]] += [f"{v['g']}{n}" for n in nummern]
            erg.append({"text": text.strip(), "ue": sorted(set(ue)), "lies": _lies(lies)})
    return erg


def _lies(lies: dict) -> str:
    """Satz, was vor der Übung zu wiederholen ist („Lies auf AB 06 Schritt 2 und 4. Sieh dir Aufgabe G1 mit der Lösung noch einmal an.“)."""
    saetze = []
    for blatt, arten in lies.items():
        for art in ("Schritt", "Teil"):
            if arten[art]:
                saetze.append(f"Lies auf {blatt} {art} {_liste(arten[art])}.")
        if arten["Aufgabe"]:
            wort = "Aufgabe" if len(arten["Aufgabe"]) == 1 else "die Aufgaben"
            saetze.append(f"Sieh dir auf {blatt} {wort} {_liste(arten['Aufgabe'])} mit der Lösung noch einmal an.")
    return " ".join(saetze)


def lade(pfad: Path, root: Path = ROOT) -> dict:
    f = datei(pfad, root)
    return (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.is_file() else {}


def braucht_seite(pfad: Path, root: Path = ROOT) -> bool:
    """Blatt mit individueller Übung oder mit gedruckt ersetzter Selbsteinschätzung (Ampel)."""
    if individuelle_uebung.hat_uebung(pfad, root):
        return True
    return individuelle_uebung.konfig(root)["selbsteinschaetzung"] == "online" and individuelle_uebung.hat_ampel(pfad, root)


# ---------------------------------------------------------------- Prüfung
def pruefe_blatt(pfad: Path, root: Path = ROOT) -> tuple[list[str], dict]:
    """(Fehler, Zählung) für ein Blatt."""
    d, soll = lade(pfad, root), punkte(pfad, root)
    rel = Path(pfad).resolve().relative_to(root.resolve()).as_posix()
    fehler, zahl = [], {"punkte": len(soll), "fragen": 0, "ohne_fragen": 0, "ohne_aufgabe": 0}
    if d and d.get("blatt") != rel:
        fehler.append(f"blatt: „{d.get('blatt')}“ ist nicht {rel}")
    if soll and len(soll) <= KURZ_MAX and individuelle_uebung.konfig(root)["selbsteinschaetzung"] == "online":
        # Die Ampel ist nicht gedruckt: Kein Auftrag und kein Verlaufsplan darf dazu auffordern, sie anzukreuzen
        for nr, z in enumerate(Path(pfad).read_text(encoding="utf-8").split("\n"), 1):
            if RE_AMPELTEXT.search(z):
                fehler.append(f"Zeile {nr}: „Ampel“ bzw. „Selbsteinschätzung ankreuzen“ (nicht gedruckt; schreibe „Kurztest (QR-Code)“)")
    texte = [glatt(p["text"]) for p in soll]
    eintraege = {}
    for e in d.get("punkte") or []:
        t = glatt(str(e.get("punkt", "")))
        if t not in texte:
            fehler.append(f"Punkt steht so nicht im Blatt: „{t[:80]}“")
        elif t in eintraege:
            fehler.append(f"Punkt doppelt: „{t[:80]}“")
        eintraege[t] = e
    gesehen = set()
    noetig = 2 if len(soll) <= KURZ_MAX else 1
    for p in soll:
        t = glatt(p["text"])
        e = eintraege.get(t, {})
        wo = f"„{t[:60]}“"
        fragen = e.get("fragen") or []
        zahl["fragen"] += len(fragen)
        if not fragen:
            zahl["ohne_fragen"] += 1
        elif len(fragen) < noetig:
            fehler.append(f"{wo}: {len(fragen)} Frage(n), nötig {noetig}")
        for f in fragen:
            fehler += [f"{wo}: {x}" for x in _pruefe_frage(f, gesehen)]
        auf = e.get("aufgaben") or []
        if not p["ue"] and not auf and noetig == 2:     # lange Checkliste eines UV: verweist auf die Blätter
            zahl["ohne_aufgabe"] += 1
            if d:
                fehler.append(f"{wo}: weder Ü-Aufgabe im Blatt noch `aufgaben:`")
        for a in auf:
            a = str(a)
            for block in ("::: loesung", "::: tipp"):
                if block not in a:
                    fehler.append(f"{wo}: Zusatzaufgabe ohne {block}")
            if "::: karo" not in a and "::: freiflaeche" not in a and "{.karo" not in a and "{.freiflaeche" not in a and "{.loesung}" not in a:
                fehler.append(f"{wo}: Zusatzaufgabe ohne Platz zum Schreiben (::: karo)")
            if not re.search(r"\*\*[A-ZÄÖÜ][^*]+\*\*", a):
                fehler.append(f"{wo}: Zusatzaufgabe ohne fetten Operator")
            if a.count(":::") % 2:
                fehler.append(f"{wo}: Zusatzaufgabe: ::: nicht paarweise")
    return [f"{rel}: {x}" for x in fehler], zahl


def _pruefe_frage(f: dict, gesehen: set) -> list[str]:
    frage = glatt(str(f.get("frage", "")))
    kurz = f"Frage „{frage[:50]}“"
    aus = [f"{kurz}: Feld {k} fehlt" for k in ("frage", "richtig", "falsch", "warum") if not f.get(k)]
    if aus:
        return aus
    if frage in gesehen:
        aus.append(f"{kurz}: doppelt")
    gesehen.add(frage)
    falsch = f["falsch"]
    if not isinstance(falsch, list) or not 2 <= len(falsch) <= 3:
        return aus + [f"{kurz}: `falsch` braucht 2 oder 3 Antworten als Liste"]
    alle = [glatt(str(x)) for x in [f["richtig"], *falsch]]
    if len(set(alle)) < len(alle):
        aus.append(f"{kurz}: zwei gleiche Antworten")
    laenge = [len(re.sub(r"[\\${}]|ce|pu", "", x)) for x in alle]
    if laenge[0] > 24 and laenge[0] > 1.6 * max(laenge[1:]):
        aus.append(f"{kurz}: Die richtige Antwort verrät sich durch ihre Länge ({laenge[0]} statt höchstens {max(laenge[1:])} Zeichen)")
    if len(frage) > 260 or max(laenge) > 130:
        aus.append(f"{kurz}: zu lang für das Handy (Frage höchstens 260, Antwort höchstens 130 Zeichen)")
    return aus


# ---------------------------------------------------------------- Bau
def _pandoc(quelle: str, *extra: str) -> str:
    r = subprocess.run(["pandoc", "-f", "markdown", "-t", "html5", "--mathml", *extra], input=quelle, capture_output=True, text=True, cwd=ROOT)
    if r.returncode:
        raise RuntimeError(r.stderr.strip()[-600:])
    return r.stdout


def _fachfilter() -> list[str]:
    return [x for f in fach.fachfilter() for x in ("--lua-filter", str(f))]


def schnipsel(texte: list[str]) -> list[str]:
    """Kurze Markdown-Texte (Fragen, Antworten, Kompetenzen) als HTML ohne Absatz, in einem Pandoc-Lauf."""
    if not texte:
        return []
    h = _pandoc("\n\n".join(f"<!--@-->\n\n{glatt(str(t))}" for t in texte), *_fachfilter())
    return [re.sub(r"^<p>|</p>$", "", x.strip()).strip() for x in h.split("<!--@-->")[1:]]


def motiv(pfad: Path, ab: str, root: Path = ROOT) -> dict:
    """Bild und Farbe der Station auf der Lernlandkarte des UV (Ordner img/lernlandkarte/), animiert, wenn es das Motiv bewegt gibt."""
    import xml.etree.ElementTree as ET
    import lernlandkarte
    ns = f"{{{lernlandkarte.SVG_NS}}}"
    for karte in sorted((Path(pfad).parent / "img" / "lernlandkarte").glob("*.svg")):
        wurzel = ET.fromstring(karte.read_text(encoding="utf-8"))
        for name in (ab, "start"):
            g = next((g for g in wurzel.iter(f"{ns}g") if g.get("data-bild") == name), None)
            if g is None:
                continue
            farbe = "#2F6FB5"
            for s in wurzel.iter(f"{ns}g"):
                if s.get("data-station") == name:
                    farbe = next((r.get("stroke") for r in s.iter(f"{ns}rect") if r.get("data-kachel") or r.get("stroke")), farbe)
            ET.register_namespace("", lernlandkarte.SVG_NS)
            teile = lernlandkarte._motiv(g.get("data-motiv") or "") or list(g)
            bild = "".join(ET.tostring(e, encoding="unicode") for e in teile)
            feld = "-25 -14 50 28" if name != "start" else "-27 -32 54 62"
            return {"bild": f'<svg viewBox="{feld}" aria-hidden="true" font-family="Arial, Helvetica, sans-serif">{bild}</svg>', "farbe": farbe}
    return {"bild": "", "farbe": "#2F6FB5"}


def daten(pfad: Path, root: Path = ROOT) -> dict:
    """Alles für die Seite: Kompetenzen mit Hilfe, Aufgabennummern und Fragen, dazu die Quelle der Zusatzaufgaben."""
    pfad = Path(pfad).resolve()
    ab, kopf, _ = individuelle_uebung._kopf_ab(pfad, root)
    b = individuelle_uebung.analyse(pfad, root)
    eintraege = {glatt(str(e.get("punkt", ""))): e for e in lade(pfad, root).get("punkte") or []}
    alle, vorhanden = punkte(pfad, root), sorted(b.ue_aufgaben) if b else []
    # Zusatzaufgaben zählen hinter allen Aufgaben des Blatts weiter
    gezaehlt = b or pruefe_verweise.Blatt(pfad, Path(root).resolve())      # b fehlt auf Blättern ohne individuelle Übung
    naechste, zusatz, texte, plan = max([0, *gezaehlt.aufgaben]) + 1, [], [], []
    for p in alle:
        e = eintraege.get(glatt(p["text"]), {})
        nummern = list(p["ue"])
        for a in e.get("aufgaben") or []:
            zusatz.append(str(a).strip())
            nummern.append(naechste)
            naechste += 1
        fragen = e.get("fragen") or []
        texte.append(p["text"])
        for f in fragen:
            texte += [f["frage"], f["richtig"], *f["falsch"], f["warum"]]
        plan.append((p, nummern, [len(f["falsch"]) for f in fragen]))
    h = iter(schnipsel(texte))
    aus = []
    for p, nummern, falsch in plan:
        aus.append({"text": next(h), "lies": p["lies"], "aufgaben": nummern, "fragen": [
            {"frage": next(h), "antworten": [next(h) for _ in range(n + 1)], "warum": next(h)} for n in falsch]})
    return {"ab": ab, "titel": str(kopf.get("titel") or ""), "thema": str(kopf.get("thema") or ""), "kurs": str(kopf.get("kurs") or ""),
            "punkte": aus, "weitere": [n for n in vorhanden if not any(n in p["aufgaben"] for p in aus)], "zusatz": zusatz,
            "erste_zusatz": naechste - len(zusatz)}


def _uebungsteil(pfad: Path, d: dict, fassung: str, ordner: Path, root: Path) -> Path:
    """Aufgabenvorrat als HTML: individuelle Übung des Blatts, dahinter die Zusatzaufgaben (gleiche Vorlage wie das Ü-Blatt).

    Die Nummer füllt immer vier Zeichen, passend zur Einrückung der Folgezeilen; sonst stünden die Kästen als Text im Blatt."""
    quelle = ab_nummern.quelltext(pfad, root)
    if d["zusatz"]:
        teile = []
        for i, a in enumerate(d["zusatz"]):
            if ZEICHNEN.search(a):
                a = re.sub(r"^::: karo[ \t]*$", f"::: {{.karo mindestens={ZEICHENFELD}}}", a, flags=re.M)
            zeilen = re.sub(r"\n{3,}", "\n\n", re.sub(r"^(:{3,}.*)$", r"\n\1\n", a, flags=re.M)).strip().splitlines()     # Leerzeile um jeden Block
            teile.append(f"{d['erste_zusatz'] + i}.".ljust(4) + zeilen[0] + "\n" + "\n".join(("    " + z) if z.strip() else "" for z in zeilen[1:]))
        quelle += f'\n\n:::::::: {{.aufgaben kopf="{individuelle_uebung.UE_TITEL}"}}\n\n' + "\n\n".join(teile) + "\n\n::::::::\n"
    qdatei, ziel = ordner / f"{fassung}.md", ordner / f"{fassung}.html"
    qdatei.write_text(quelle, encoding="utf-8")
    meta = individuelle_uebung.metadatei(pfad, "uebung", root)
    r = subprocess.run(["pandoc", str(qdatei), "-f", "markdown", "-t", "html5", *_fachfilter(), "--lua-filter", str(KERN / "filter/arbeitsblatt.lua"),
                        "-M", f"fassung={fassung}", "-M", "blatt_teil=uebung", "--metadata-file", str(meta), "--template",
                        str(KERN / "styles/arbeitsblatt.html"), "--css", str(KERN / "styles/arbeitsblatt.css"), "-M", "pagetitle=Übung", "--mathml",
                        "--embed-resources", "--resource-path", f"{pfad.parent}:{KERN / 'styles'}:.", "-o", str(ziel)],
                       capture_output=True, text=True, cwd=root)
    if r.returncode:
        raise RuntimeError(f"{pfad}: {r.stderr.strip()[-600:]}")
    return ziel


def _stand(pfad: Path, d: dict) -> str:
    h = hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False).encode())
    h.update(ab_nummern.quelltext(pfad, ROOT).encode())
    h.update(individuelle_uebung.metadaten_text(pfad, "uebung").encode())
    for f in (KERN / "filter/arbeitsblatt.lua", KERN / "styles/arbeitsblatt.css", KERN / "styles/arbeitsblatt.html",
              KERN / "werkzeuge/selbstcheck.cjs", Path(__file__)):
        h.update(f.read_bytes())
    for bild in sorted((Path(pfad).parent / "img").glob("*.*")):
        if bild.name in ab_nummern.quelltext(pfad, ROOT):
            h.update(bild.read_bytes())
    return h.hexdigest()[:20]


def tinte_daneben(o: Path) -> list[str]:
    """Druck in vorrat.pdf, der zu keinem Stück aus vorrat.json gehört: Dann stimmen Maße und PDF nicht überein, und die Seite würde
    Zeilen und Bilder zerschneiden. Deterministisch über ein Graustufenbild mit 2 Pixeln je mm."""
    lage = json.loads((o / "vorrat.json").read_text(encoding="utf-8"))
    bild = subprocess.run(["pdftoppm", "-r", "50.8", "-gray", str(o / "vorrat.pdf")], capture_output=True, check=True).stdout
    aus, i = [], 0
    for seite in range(len(lage["bahnen"]) + 1):
        m = re.compile(rb"P5\s+(\d+)\s+(\d+)\s+255\s").match(bild, i)
        b, h = int(m[1]), int(m[2])
        i = m.end()
        if seite:                                            # Seite 0: Köpfe und Kompetenzen, einzeln gemessen
            frei = bytearray(b"\1" * h)
            for a in lage["bahnen"][seite - 1]:
                o1, u1 = max(0, int((a["st"][0][0] - .5) * 2)), int((a["st"][-1][1] + .8) * 2) + 1
                frei[o1:u1] = bytes(max(0, min(u1, h) - o1))
            zeilen = [z for z in range(h) if frei[z] and min(bild[i + z * b + 36:i + (z + 1) * b - 36]) < 170]
            if zeilen:
                aus.append(f"Bahn {seite}: {len(zeilen) / 2:.1f} mm Druck neben den Abschnitten, zuerst bei {zeilen[0] / 2:.0f} mm")
        i += b * h
    return aus


def vorrat(pfade: list[Path], alle: list[dict], root: Path = ROOT) -> list[Path]:
    """Je Blatt vorrat.pdf und vorrat.json (Lage der Aufgaben) im Zwischenspeicher; liefert die Ordner."""
    ordner = [CACHE / _stand(p, d) for p, d in zip(pfade, alle)]
    offen = [(p, d, o) for p, d, o in zip(pfade, alle, ordner) if not (o / "vorrat.json").is_file()]

    def bereite(x):
        p, d, o = x
        o.mkdir(parents=True, exist_ok=True)
        for fassung in ("schueler", "loesung"):
            _uebungsteil(p, d, fassung, o, root)
        titel = schnipsel([d["titel"]])[0]
        (o / "auftrag.json").write_text(json.dumps({
            "titel": titel, "ab": d["ab"], "kurs": f"{fach.name()} {d['kurs']}".strip(), "stufen": STUFEN,
            "punkte": [{"text": p["text"], "lies": html.escape(p["lies"])} for p in d["punkte"]]}, ensure_ascii=False), encoding="utf-8")
        return o

    with ThreadPoolExecutor(4) as ex:
        fertig = list(ex.map(bereite, offen))

    def setze(o):
        r = subprocess.run(["node", str(KERN / "werkzeuge/selbstcheck.cjs"), *map(str, o)], cwd=root, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(r.stderr.strip()[-900:])
        for x in o:
            if befund := tinte_daneben(x):
                (x / "vorrat.json").unlink()
                raise RuntimeError(f"{x}: gemessene Lage passt nicht zur PDF. " + "; ".join(befund))

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(setze, [x for x in (fertig[i::4] for i in range(4)) if x]))
    return ordner


def baue(ziel: Path, eintraege: list[tuple[str, Path]], root: Path = ROOT, dateien: dict | None = None) -> None:
    """Seiten ziel/<code>/ (index.html, vorrat.pdf). dateien: je Code {aufgaben, loesung} mit den PDFs des ganzen Ü-Blatts."""
    from jinja2 import Environment, FileSystemLoader
    env = Environment(loader=FileSystemLoader(KERN / "site/templates"), autoescape=True)
    vorlage = env.get_template("selbstcheck.html")
    mathe = "\n".join(z for z in (KERN / "styles/arbeitsblatt.css").read_text(encoding="utf-8").splitlines() if z.startswith("math"))   # Formelsatz wie im Blatt
    pfade = [p for _, p in eintraege]
    with ThreadPoolExecutor(4) as ex:
        alle = list(ex.map(lambda p: daten(p, root), pfade))
    for (code, pfad), d, o in zip(eintraege, alle, vorrat(pfade, alle, root)):
        wohin = ziel / code
        wohin.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(o / "vorrat.pdf", wohin / "vorrat.pdf")
        lage = json.loads((o / "vorrat.json").read_text(encoding="utf-8"))
        soll = {n for p in d["punkte"] for n in p["aufgaben"]} | set(d["weitere"])
        for bahn in lage["bahnen"]:
            if fehlt := soll - {a["nr"] for a in bahn}:
                raise RuntimeError(f"{pfad}: Aufgaben {sorted(fehlt)} fehlen im gebauten Aufgabenvorrat (Nummern verschoben?)")
        name = re.sub(r"[^A-Za-z0-9]+", "_", f"{d['ab']} Meine Uebung").strip("_")
        js = {"punkte": [{k: p[k] for k in ("text", "lies", "aufgaben", "fragen")} for p in d["punkte"]], "weitere": d["weitere"],
              "lage": lage, "datei": f"{name}.pdf", "proPunkt": 2 if len(d["punkte"]) <= KURZ_MAX else 1,
              "code": code, "sperre": individuelle_uebung.sperre_minuten(root), "alleLoesung": ((dateien or {}).get(code) or {}).get("loesung")}
        (wohin / "index.html").write_text(vorlage.render(
            d=d, titel=schnipsel([d["titel"]])[0], titel_text=re.sub(r"<[^>]+>", "", schnipsel([d["titel"]])[0]), m=motiv(pfad, d["ab"], root),
            fach=fach.name(), mathe=mathe, dateien=(dateien or {}).get(code), vendor=VENDOR, hat_test=all(p["fragen"] for p in d["punkte"]) and bool(d["punkte"]),
            js=json.dumps(js, ensure_ascii=False).replace("</", "<\\/")), encoding="utf-8")
    statisch = KERN / "site/static"
    shutil.copytree(statisch / VENDOR, ziel / VENDOR, dirs_exist_ok=True)
    # Dokument-Viewer der Website, gefüllt von vorschau.js (gleiche Ordnerlage wie dort: dok/ neben viewer.css, viewer.js, vendor/)
    v = ziel / "vorschau"
    (v / "dok").mkdir(parents=True, exist_ok=True)
    shutil.copytree(statisch / PDFJS, v / PDFJS, dirs_exist_ok=True)
    for f in ("site.css", "viewer.css", "viewer.js", "vorschau.js"):
        shutil.copyfile(statisch / f, v / f)
    (v / "dok" / "index.html").write_text(env.get_template("viewer.html").render(
        eingebettet=True, titel="PDF", kennung=fach.name(), fach_titel=fach.name(), fassung="schueler", pdf="#",
        seiten=[{"nr": 1, "breite": 210, "hoehe": 297}]), encoding="utf-8")


def vorlage(pfad: Path) -> str:
    aus = [f"blatt: {Path(pfad).resolve().relative_to(ROOT).as_posix()}", "punkte:"]
    for p in punkte(pfad):
        aus += [f"- punkt: {json.dumps(glatt(p['text']), ensure_ascii=False)}", f"  # Ü-Aufgaben: {_liste(list(map(str, p['ue']))) if p['ue'] else 'keine, aufgaben: nötig'}",
                "  fragen: []"]
        if not p["ue"]:
            aus.append("  aufgaben: []")
    return "\n".join(aus) + "\n"


@functools.lru_cache(maxsize=1)
def blaetter() -> list[Path]:
    return [p for p in sorted((ROOT / "blaetter").rglob("*.md")) if braucht_seite(p)]


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("--pruefen", "--vorlage", "--baue"):
        print(__doc__)
        return 2
    if argv[0] == "--vorlage":
        print(vorlage(Path(argv[1])), end="")
        return 0
    if argv[0] == "--baue":
        import kurzlinks
        nur = {Path(x).resolve() for x in argv[2:]}
        ein = [(c, ROOT / r) for c, r in sorted(kurzlinks.lade().items()) if r and (ROOT / r).is_file() and (not nur or (ROOT / r).resolve() in nur)]
        baue(Path(argv[1]), ein)
        print(f"{len(ein)} Seiten in {argv[1]}")
        return 0
    wahl = [Path(x) for x in argv[1:]]
    liste = blaetter() if not wahl else [q for x in wahl for q in (sorted(x.rglob("*.md")) if x.is_dir() else [x]) if braucht_seite(q)]
    with ThreadPoolExecutor(4) as ex:
        erg = list(ex.map(pruefe_blatt, liste))
    fehler = [f for e, _ in erg for f in e]
    bekannt = {datei(p).resolve() for p in (blaetter() if not wahl else [])}
    if not wahl:
        fehler += [f"{f.relative_to(ROOT)}: kein Blatt dazu (umbenannt?)" for f in sorted((ROOT / ORDNER).rglob("*.yaml")) if f.resolve() not in bekannt]
    for f in fehler:
        print("FEHLER " + f)
    z = {k: sum(e[k] for _, e in erg) for k in ("punkte", "fragen", "ohne_fragen", "ohne_aufgabe")}
    print(f"{len(liste)} Blätter, {z['punkte']} Kompetenzen, {z['fragen']} Fragen; noch ohne Fragen: {z['ohne_fragen']}, "
          f"ohne Übungsaufgabe: {z['ohne_aufgabe']}. {len(fehler)} Fehler.")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
