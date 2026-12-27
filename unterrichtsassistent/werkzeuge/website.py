#!/usr/bin/env python3
"""Website des Unterrichtsassistenten (Beta; Titel und Fach aus fach.yaml, tools/fach.py) aus den Repo-Dateien erzeugen.

Aufruf (Repo-Wurzel):  python3 tools/website.py [--ohne-material] [--oeffentlich [FREIGABELISTE]]
Öffentliche Fassung:   --oeffentlich baut nach export/site-oeffentlich/ nur, was in veroeffentlichung/oeffentlich.yaml
                       freigegeben ist (ohne Pool, Klausuren, Kurse, Herkunft), mit Impressum und Datenschutzerklärung,
                       und bricht ab, wenn die Schlussprüfung (tools/oeffentlich.py) etwas findet.
Ausgabe:               export/site/ – statische Website, läuft auf jedem Webserver unter jedem Pfad
                       (nur relative Adressen) und auch per file://:
                         index.html (Ein-Seiten-Hauptseite), seiten/<name>.html (Seitenbausteine,
                         Navigation über den Anker, z. B. #uv-q2-gk-08), seiten.js (dieselben
                         Bausteine für den Aufruf per file://), daten.js (Kompaktwoche), Skripte/CSS,
                         vendor/ (mammoth, pdf.js), material/ (Arbeitsblätter HTML/PDF in den
                         Fassungen Schüler, Lösung, Lehrkraft), dok/ (Dokument-Viewer),
                         (ZIP aller Arbeitsblätter eines UV setzt der Browser beim Klick zusammen, zip_listen),
                         material-index.json (Material mit stabilen IDs für den Kursplaner, nur interne Website;
                         tools/material_index.py),
                         klausuren/ (Klausur-Viewer der Baupläne in pool/bauplaene/, nur interne Website;
                         Schalter KLAUSUR_VIEWER, tools/klausur_viewer.py),
                         lernszenario/ (Wissensdatei je UV für das Lernszenario einer KI-Lernumgebung wie AIS.chat,
                         auch öffentlich für freigegebene UVs; tools/lernszenario.py, docs/lernszenario.md),
                         lernende/, <code>/, ar/ (Seiten für Lernende: Lernlandkarten, Klausurseiten, Kurzpfade,
                         AR-Modelle; nur interne Website, tools/lernende.py),
                         seiten/medien.html (Seite „Medien freigeben“: alle Medien-Todos mit Freigabe-Knopf,
                         nur interne Website; tools/medien_todos.py, docs/medien/medien-todo.md)

Liest Dateien im Repo (docs/datenformate.md): lehrplan/stufen.yaml, klp/*.yaml,
unterrichtsvorhaben/**, blaetter/**, pool/bauplaene/. Kurse, Kursbuch und Kalender führt der Kursplaner
(eigenes Projekt, Issue #106), nicht diese Website. Deterministisch, ohne KI. Markdown-Inhalte werden mit
Pandoc (Fachfilter aus fach.yaml) nach HTML mit MathML umgewandelt; Arbeitsblätter über
tools/export.sh. Übersichtsseiten werden nicht als PDF vorab erzeugt: Drucken mit Strg+P
(Druck-Stylesheet in site.css).
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

import ab_nummern
import aufgabenpool
import dokumente
import fach
import folien
import individuelle_uebung
import klausur_viewer
import lernende
import lernlandkarte
import lernszenario
import material_index
import medien_todos
import oeffentlich as oeff
import pdf_kurzlinks
import stundenstatus
import testgenerator  # noqa: E402
import verlaufsplan

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
OUT = ROOT / "export" / "site"
CACHE = ROOT / "export" / ".cache"
# Klausur-Viewer (Baupläne in pool/bauplaene/): baut die Klausuren aus dem Aufgabenpool nach klausuren/ und verlinkt sie auf
# der Seite „Prüfungen“. Nur für die interne Website; hier False setzen (oder --ohne-klausuren): dann gibt es weder den
# Ordner klausuren/ noch Klausur-Links.
KLAUSUR_VIEWER = True


# ---------------------------------------------------------------- Hilfsfunktionen

def lies_markdown(pfad: Path) -> tuple[dict, str]:
    """YAML-Kopf und Text einer Markdown-Datei."""
    text = ab_nummern.quelltext(pfad)          # abgeleitete Blattnummern aufgelöst (tools/ab_nummern.py)
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        return {}, text
    return yaml.safe_load(m.group(1)) or {}, m.group(2)


def md2html(text: str) -> str:
    """Markdown -> HTML-Fragment (Pandoc, Fachfilter, MathML). Ergebnis wird zwischengespeichert."""
    if not text.strip():
        return ""
    filt = fach.filter_bytes()
    key = hashlib.sha256(filt + text.encode()).hexdigest()
    cf = CACHE / f"{key}.html"
    if cf.exists():
        return cf.read_text(encoding="utf-8")
    r = subprocess.run(
        ["pandoc", "--from", "markdown", "--to", "html5", "--mathml", *fach.filter_argumente()],
        input=text, capture_output=True, text=True, cwd=ROOT, check=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    cf.write_text(r.stdout, encoding="utf-8")
    return r.stdout


def md_inline(text: str) -> str:
    """Kurzer Text (eine Zeile) -> HTML ohne umschließendes <p>."""
    h = md2html(text).strip()
    return re.sub(r"^<p>(.*)</p>$", r"\1", h, flags=re.S)


def norm(s: str) -> str:
    """Für den Textvergleich mit dem KLP: Leerraum, Anführungszeichen, Bindestriche."""
    s = s.replace("­", "").replace("–", "-").replace("„", '"').replace("“", '"')
    return re.sub(r"\s+", " ", s).strip().lower()


def slug(s: str) -> str:
    s = s.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


# ---------------------------------------------------------------- Datenmodell

@dataclass
class Blatt:
    pfad: Path
    meta: dict
    name: str                      # Dateiname ohne .md
    titel: str
    ab: str
    stunden: str

    @property
    def export(self) -> str:
        """Exportname (Kennung + Rest des Dateinamens), mit dem alle Ausgabedateien beginnen."""
        return dokumente.exportname(self)


@dataclass
class Stunde:
    pfad: Path
    meta: dict
    body: str
    stunden: str
    titel: str
    seite: str = ""
    blaetter: list = field(default_factory=list)
    fehlend: list = field(default_factory=list)   # Material ohne Datei
    status: dict = field(default_factory=dict)    # Status der Stunde (tools/stundenstatus.py)
    verlauf: dict = field(default_factory=dict)   # Verlaufsplan aus den Blättern (verlaufsplan_der_stunde)
    tests: list = field(default_factory=list)     # Tests aus dem Aufgabenpool (`tests:`); Links nur intern (test_links)


@dataclass
class UV:
    nr: int
    pfad: Path | None
    meta: dict
    body: str
    titel: str
    stufe_id: str
    seite: str = ""
    stunden: list = field(default_factory=list)
    blaetter: list = field(default_factory=list)
    ke_anderswo: dict = field(default_factory=dict)   # KE ohne eigene Stunde -> [(UV, Stunde)] anderer UV derselben Stufe
    lernszenario: dict | None = None                    # Lernszenario der UV-Seite (baue_lernszenarien)
    lernlandkarte: dict | None = None                   # Lernlandkarte der UV-Seite (tools/lernlandkarte.py)


@dataclass
class Stufe:
    id: str
    name: str
    bereich: str
    niveau: str
    klp_pfad: str | None
    klp_abschnitt: str | None
    uvs: list = field(default_factory=list)
    seite: str = ""
    kompaktwoche: bool = False     # Eintrag „Kompaktwoche“ nach dem letzten UV (Navigation)


def lade_blaetter() -> list[Blatt]:
    erg = []
    for p in sorted((ROOT / "blaetter").rglob("*.md")):
        meta, _ = lies_markdown(p)
        if not meta:
            continue
        erg.append(Blatt(p, meta, p.stem, str(meta.get("titel", p.stem)),
                         str(meta.get("ab", "")), str(meta.get("stunden", ""))))
    return erg


def anzahl_stunden(stunden: str) -> int:
    m = re.match(r"\s*(\d+)\s*(?:[–-]\s*(\d+))?", stunden or "")
    return int(m.group(2) or m.group(1)) - int(m.group(1)) + 1 if m else 1


def verlaufsplan_der_stunde(std: "Stunde", mehrfach: tuple = ()) -> dict:
    """Verlaufsplan der Stunde aus den Feldern `verlaufsplan:` ihrer Blätter (tools/verlaufsplan.py), Reihenfolge wie
    in `material:`. Stunde ohne jedes Material (Teststunde, Reserve): `eigen` = Tabelle „## Verlauf“ der Stundendatei. {bloecke: [{blatt, minuten, phasen}], ohne_plan: [Blatt], minuten, soll, puffer, vollstaendig}."""
    bloecke = [{"blatt": b, "minuten": verlaufsplan.summe(b.meta), "phasen": verlaufsplan.phasen(b.meta)}
               for b in std.blaetter]
    erg = verlaufsplan.stundenplan([b.meta for b in std.blaetter], anzahl_stunden(std.stunden),
                                   mehrfach=len(std.blaetter) == 1 and std.blaetter[0] in mehrfach)
    erg["bloecke"] = [x for x in bloecke if x["phasen"]]
    erg["ohne_plan"] = [x["blatt"] for x in bloecke if not x["phasen"]]
    ohne_material = not any((ROOT / str(x)).is_file() for x in std.meta.get("material") or [])
    # Der Text ist nach bereinige_seiten leer: dann den schon gelesenen Verlauf behalten (öffentliche Fassung)
    erg["eigen"] = (verlaufsplan.aus_tabelle(std.body) or std.verlauf.get("eigen", [])) if ohne_material else []
    return erg


def test_links(bauplan: str) -> dict[str, str]:
    """Seiten des Klausur-Viewers zu einem Bauplan (klausur_viewer.baue): {schueler, loesung} und die PDFs dazu {schueler_pdf, loesung_pdf},
    relativ zur Website-Wurzel; generator: Seite des Testgenerators dieser Teststelle oder ""."""
    name, erg = klausur_viewer.name_von(bauplan), {}
    for f in ("schueler", "loesung"):
        datei = name + dokumente.FASSUNGEN[f][0]
        erg[f], erg[f"{f}_pdf"] = f"{klausur_viewer.ORDNER}/{datei}.html", f"{klausur_viewer.ORDNER}/pdf/{datei}.pdf"
    nr = testgenerator.stelle_zu(bauplan)
    return {**erg, "generator": f"{testgenerator.ORDNER}/{nr}.html" if nr else ""}


def ke_in_anderen_uvs(st: Stufe) -> None:
    """Kompetenzerwartung eines UV ohne eigene Stunde, die eine Stunde eines anderen UV derselben Stufe abdeckt
    (z. B. Energetik aus SiLP-UV I in ein eigenes UV ausgegliedert): auf der UV-Seite als „behandelt in UV …“ statt Lücke."""
    for uv in st.uvs:
        for k in uv.meta.get("kompetenzerwartungen") or []:
            t = norm(str(k))
            if any(norm(str(x)) == t for s in uv.stunden for x in s.meta.get("kompetenzerwartungen") or []):
                continue
            treffer = [(u, s) for u in st.uvs if u is not uv for s in u.stunden
                       if any(norm(str(x)) == t for x in s.meta.get("kompetenzerwartungen") or [])]
            if treffer:
                uv.ke_anderswo[k] = treffer


def lade_daten():
    cfg = yaml.safe_load((ROOT / "lehrplan" / "stufen.yaml").read_text(encoding="utf-8"))
    blaetter = lade_blaetter()
    stufen = []
    for s in cfg["stufen"]:
        st = Stufe(s["id"], s["name"], s.get("bereich", ""), s.get("niveau", ""),
                   s.get("klp"), s.get("klp_abschnitt"))
        st.seite = f"stufe-{st.id}.html"
        st.kompaktwoche = bool(s.get("kompaktwoche", False))
        for u in s.get("uv", []):
            pfad = ROOT / u["datei"] if u.get("datei") else None
            if pfad and pfad.exists():
                meta, body = lies_markdown(pfad)
                uv = UV(int(u["nr"]), pfad, meta, body, str(meta.get("titel", "")), st.id)
            else:
                uv = UV(int(u["nr"]), None, {}, "", u.get("titel", "noch nicht erfasst"), st.id)
            uv.seite = f"uv-{st.id}-{uv.nr:02d}.html"
            if uv.pfad:
                rel = uv.pfad.relative_to(ROOT).as_posix()
                uv.blaetter = sorted([b for b in blaetter if b.meta.get("uv") == rel],
                                     key=lambda b: b.name)
                # Stundenordner laut docs/datenformate.md: <kurs>_uvNN/ (ohne Thema)
                m_uv = re.match(r"(.*?uv\d+)", uv.pfad.stem)
                ordner = uv.pfad.parent / (m_uv.group(1) if m_uv else uv.pfad.stem)
                for sp in sorted(ordner.glob("std*.md")) if ordner.is_dir() else []:
                    m, body = lies_markdown(sp)
                    std = Stunde(sp, m, body, str(m.get("stunden", "")), str(m.get("titel", sp.stem)))
                    std.seite = f"ustd-{st.id}-{uv.nr:02d}-{slug(std.stunden)}.html"
                    for mat in m.get("material", []) or []:
                        mp = ROOT / str(mat)
                        b = next((b for b in blaetter if b.pfad == mp), None)
                        (std.blaetter if b else std.fehlend).append(b or str(mat))
                    std.tests = [t for t in stundenstatus.tests(m) if (ROOT / t["bauplan"]).is_file()]
                    hat_material = bool(std.blaetter or std.tests) or any((ROOT / str(x)).is_file() for x in m.get("material") or [])
                    std.status = stundenstatus.status_ermitteln(m, hat_material)
                    uv.stunden.append(std)
                for std in uv.stunden:
                    andere = [b for s2 in uv.stunden if s2 is not std for b in s2.blaetter]
                    std.verlauf = verlaufsplan_der_stunde(std, tuple(b for b in std.blaetter if b in andere))
            st.uvs.append(uv)
        ke_in_anderen_uvs(st)
        stufen.append(st)
    bereinige_seiten(stufen)     # beide Fassungen und der Material-Index: ohne Herkunft und Notizen
    return stufen, blaetter


def lade_klp(stufe: Stufe):
    """Liefert (Liste von Inhaltsfeldern, Hinweis). Inhaltsfeld: dict mit name, schwerpunkte, ke."""
    if not stufe.klp_pfad or not (ROOT / stufe.klp_pfad).exists():
        return None, f"KLP-Daten ({stufe.klp_pfad or 'keine Angabe'}) liegen noch nicht vor."
    daten = yaml.safe_load((ROOT / stufe.klp_pfad).read_text(encoding="utf-8"))
    abschnitte = daten.get("abschnitte", [])
    if stufe.klp_abschnitt:
        ab = next((a for a in abschnitte if a.get("id") == stufe.klp_abschnitt), None)
    else:
        # Sek I: Abschnitt, dessen Name die Jahrgangsstufe nennt, sonst alle
        nr = re.sub(r"\D", "", stufe.id)
        ab = next((a for a in abschnitte if nr and nr in str(a.get("name", ""))), None)
    if ab is None:
        return None, "KLP-Abschnitt für diese Stufe ist in den KLP-Daten noch nicht zugeordnet."
    felder = []
    for f in ab.get("inhaltsfelder", []):
        felder.append({"id": f.get("id", ""), "name": f.get("name", ""),
                       "schwerpunkte": f.get("schwerpunkte", []) or [],
                       "ke": f.get("kompetenzerwartungen", []) or []})
    return felder, ""


def ke_liste(stufe: Stufe, uv_nr=None) -> tuple[list[dict], str]:
    """Kompetenzerwartungen (id, text) und Kontext für die Kompaktwoche (daten.js).
    Wirft ValueError, wenn nichts vorliegt."""
    if uv_nr:
        uv = next((u for u in stufe.uvs if str(u.nr) == str(uv_nr) and u.pfad), None)
        if uv is None:
            raise ValueError("Unterrichtsvorhaben nicht gefunden oder nicht erfasst.")
        texte = uv.meta.get("kompetenzerwartungen") or []
        ke = [{"id": f"uv{uv.nr}-k{i + 1}", "text": str(t)} for i, t in enumerate(texte)]
        kontext = f"{stufe.name}, UV {uv.nr}: {uv.titel}"
    else:
        felder, hinweis = lade_klp(stufe)
        if not felder:
            raise ValueError(hinweis or "Keine KLP-Daten für diese Stufe.")
        alle = [k for f in felder for k in f["ke"]]
        ke = [{"id": str(k.get("id") or f"k{i + 1}"), "text": k["text"]} for i, k in enumerate(alle)]
        kontext = f"{stufe.name}, alle Kompetenzerwartungen des Kernlehrplans"
    if not ke:
        raise ValueError("Keine Kompetenzerwartungen gefunden.")
    return ke, kontext


# ---------------------------------------------------------------- Abdeckung

def deckung(stufe: Stufe, felder, stufen):
    """Je Kompetenzerwartung des KLP: in welchen UV und UStd. sie vorkommt (Textvergleich).
    Stufen mit demselben KLP-Abschnitt zählen zusammen (Sek I: Zweite Stufe = Jg. 9 und 10)."""
    gruppe = [s for s in stufen if s.klp_pfad == stufe.klp_pfad and s.klp_abschnitt == stufe.klp_abschnitt]
    alle_uvs = [u for s in gruppe for u in s.uvs]
    zeilen = []
    for f in felder or []:
        for ke in f["ke"]:
            t = norm(ke.get("text", ""))
            uvs = [u for u in alle_uvs if any(norm(x) == t for x in u.meta.get("kompetenzerwartungen", []) or [])]
            # Abweichender Wortlaut (z. B. „chem.“ statt „chemische“): ähnlicher Text, gelb markiert
            aehnlich = [] if uvs else [u for u in alle_uvs if any(
                difflib.SequenceMatcher(None, norm(x), t).ratio() >= 0.85
                for x in u.meta.get("kompetenzerwartungen", []) or [])]
            stds = [(u, s) for u in alle_uvs for s in u.stunden
                    if any(norm(x) == t for x in s.meta.get("kompetenzerwartungen", []) or [])]
            zeilen.append({"feld": f["name"], "ke": ke, "uvs": uvs, "aehnlich": aehnlich, "stds": stds})
    return zeilen


# ---------------------------------------------------------------- Material und PDFs

def baue_material(blaetter: list[Blatt], ziel: Path, oeffentlich: bool = False) -> None:
    """Arbeitsblätter (Fassungen Schüler/Lösung/Lehrkraft, HTML/PDF) über tools/export.sh.
    oeffentlich: ohne interne Herkunftsangaben (filter/oeffentlich.lua)."""
    ziel.mkdir(parents=True, exist_ok=True)
    namen = tuple(dokumente.exportname(b, t) for b in blaetter for t in dokumente.teile(b))   # mit Ü-Blättern
    for alt in ziel.iterdir():       # Dateien unter früheren Namen (z. B. nach dem Quelldateinamen) entfernen
        if alt.is_file() and not alt.name.startswith(namen):
            alt.unlink()
    for b in blaetter:
        rel = b.pfad.relative_to(ROOT).as_posix()
        stempel = ziel / f"{b.export}.quelle"
        quelle = ab_nummern.quelltext(b.pfad).encode() + (KERN / "styles" / "arbeitsblatt.css").read_bytes() \
            + fach.stil_bytes() + fach.filter_bytes() \
            + (KERN / "filter" / "arbeitsblatt.lua").read_bytes() \
            + (KERN / "styles" / "arbeitsblatt.html").read_bytes() + (KERN / "werkzeuge" / "export.sh").read_bytes() \
            + (KERN / "werkzeuge" / "html2pdf.cjs").read_bytes() + (KERN / "werkzeuge" / "individuelle_uebung.py").read_bytes() \
            + "".join(individuelle_uebung.metadaten_text(b.pfad, t) for t in individuelle_uebung.TEILE).encode()
        # Blatt mit `layout:` im YAML-Kopf (tools/export.sh): Vorlage und CSS des Layouts zählen mit
        m = re.match(r"^---\n(?:(?!---\n).*\n)*?layout:[ \t]*[\"']?([a-z0-9_]+)", ab_nummern.quelltext(b.pfad))
        if m:
            quelle += b"".join(f.read_bytes() for f in sorted((KERN / "styles").glob(m.group(1) + ".*")))
        if oeffentlich:
            quelle += b"oeffentlich" + (KERN / "filter" / "oeffentlich.lua").read_bytes()
        h = hashlib.sha256(quelle).hexdigest()
        if stempel.exists() and stempel.read_text() == h and (ziel / f"{b.export}.pdf").exists():
            continue
        print(f"  Material: {rel}", flush=True)
        subprocess.run(["bash", str(KERN / "werkzeuge" / "export.sh"), rel], cwd=ROOT, check=True,
                       env={**__import__("os").environ, "OUT": str(ziel), "OEFFENTLICH": "1" if oeffentlich else ""},
                       stdout=subprocess.DEVNULL)
        stempel.write_text(h)


def material_links(b: Blatt) -> dict:
    """Ein Link je Dokument: der Dokument-Viewer dok/<exportname>.html (öffnet in neuem Tab).
    kennung: z. B. QGK-UV06-AB01 (Anzeige), ab: Kurzform „AB 01“ (Tooltip).
    Lösung und Formate (PDF, docx) sind dort erreichbar, nicht mehr auf den Seiten.
    uebung: Link auf das Ü-Blatt der individuellen Übung (freiwillig, eigener Viewer), None ohne."""
    status = dokumente.blatt_status(b.meta)
    uebung = None
    if "uebung" in dokumente.teile(b):
        name = dokumente.exportname(b, "uebung")
        uebung = {"dok": f"dok/{name}.html", "kennung": dokumente.blatt_kennung(b, "uebung"), "name": name,
                  "titel": "Individuelle Übung (freiwillig)"}
    return {"titel": b.titel, "ab": b.ab, "kennung": dokumente.blatt_kennung(b), "name": b.export,
            "status": status, "status_kurz": dokumente.STATUS[status][0],
            "status_titel": dokumente.STATUS[status][1],
            "dok": f"dok/{b.export}.html", "uebung": uebung,
            "quelle": b.pfad.relative_to(ROOT).as_posix()}


ZIP_ORDNER = {"schueler": "Schueler", "loesung": "Loesung", "lehrkraft": "Lehrkraft"}


def zip_listen(stufen, out: Path = OUT) -> dict[str, str]:
    """Je UV mit Material die Dateiliste für das ZIP aller Blätter, als JSON für data-dateien auf der UV-Seite:
    [[Pfad im ZIP, Adresse relativ zur Website], …] mit <uv-seite>/Schueler/<exportname>.*,
    <uv-seite>/Loesung/<exportname>_Loesung.*, <uv-seite>/Lehrkraft/<exportname>_Lehrkraft.* (PDF und Word;
    Lehrkraft nur für Blätter mit ::: lehrkraft). Das ZIP setzt erst der Browser beim Klick zusammen (app.js,
    vendor/fflate), damit keine Kopien der Dateien auf dem Server liegen. Feste Reihenfolge.
    Liefert {uv-seite ohne .html: JSON}, nur für UV, zu denen es Dateien gibt."""
    erg = {}
    for st in stufen:
        for uv in st.uvs:
            name = uv.seite[:-5]
            dateien = []
            for fassung, ordner in ZIP_ORDNER.items():
                for b in uv.blaetter:
                    for teil in dokumente.teile(b):          # Ü-Blatt der individuellen Übung gleich nach dem Blatt
                        if fassung not in dokumente.fassungen(b, teil):
                            continue
                        n = dokumente.dateiname(b, fassung, teil)
                        for adresse in (f"material/{n}.pdf", f"dok/dateien/{n}.docx"):
                            if (out / adresse).is_file():
                                dateien.append([f"{name}/{ordner}/{adresse.rsplit('/', 1)[1]}", adresse])
            if dateien:
                erg[name] = json.dumps(dateien, ensure_ascii=False, separators=(",", ":"))
    return erg


# ---------------------------------------------------------------- Seiten

def neue_umgebung() -> Environment:
    env = Environment(loader=FileSystemLoader(KERN / "site" / "templates"),
                      autoescape=select_autoescape(["html"]))
    env.filters["md"] = md2html
    env.filters["mdi"] = md_inline
    env.filters["liste"] = lambda v, sep=" · ": sep.join(map(str, v)) if isinstance(v, (list, tuple)) else (v or "")
    env.globals.update(material_links=material_links, folien_link=folien.link, stufen_status=stundenstatus.STUFEN,
                       stufen_reihenfolge=stundenstatus.REIHENFOLGE, datum_de=stundenstatus.datum_de,
                       fach_name=fach.name(), fach_titel=fach.titel(), schule_name=schule_name())
    return env


def schule_name() -> str:
    """Schulname aus schule/schule.yaml (leer, wenn nicht gesetzt)."""
    p = ROOT / "schule" / "schule.yaml"
    return str((yaml.safe_load(p.read_text(encoding="utf-8")) or {}).get("name") or "") if p.is_file() else ""


def pool_uebersicht(pool_dir: Path = ROOT / "pool") -> dict | None:
    """Kopfdaten des Aufgabenpools je UV für die Seite „Aufgabenpool“ (ohne Aufgabentexte).
    None, wenn der Pool keine Aufgaben enthält (dann gibt es die Seite nicht). Aufgaben mit
    `freigabe: offen` werden nur gezählt."""
    if not aufgabenpool.aufgaben_dateien(pool_dir):
        return None
    pool = aufgabenpool.lade_pool(pool_dir)
    uvs = aufgabenpool.lade_stufen()
    gruppen: dict[str, dict] = {}
    ohne_freigabe = 0
    for a in sorted(pool.aufgaben.values(), key=lambda a: a.id):
        if str(a.meta.get("freigabe", "")) == "offen":
            ohne_freigabe += 1
            continue
        uid = a.uv[0] if a.uv else "ohne-uv"
        u = uvs.get(uid)
        g = gruppen.setdefault(uid, {"name": f"{u['stufe_name']}, UV {u['nr']}: {u['titel']}" if u else uid,
                                     "aufgaben": []})
        g["aufgaben"].append({"id": a.id, "thema": str(a.meta.get("thema", "")), "typ": str(a.meta.get("typ", "")),
                              "be": aufgabenpool.fmt(a.be) if a.be is not None else "?", "afb": a.afb,
                              "operatoren": a.operatoren, "familie": a.familie, "status": a.status,
                              "klp_ausserhalb": a.klp_ausserhalb, "klp_hinweis": a.klp_hinweis})
    return {"gruppen": [gruppen[k] for k in sorted(gruppen)], "ohne_freigabe": ohne_freigabe}


# Abschnitte der Stundendateien, die nur intern gelten (Verweise auf die Materialsammlung der Lehrkraft):
# fehlen auf der öffentlichen Website.
INTERNE_ABSCHNITTE = ("Material aus der Sammlung",)
# Herkunftsverweis in material: („q1q2-must/7930a3213ca1 Dateiname“); erscheint auf keiner Seite.
HERKUNFT_VERWEIS = re.compile(r"^[a-z0-9][a-z0-9_-]*/[0-9a-f]{12}\b")
# UV-Seite (beide Fassungen): nur diese Abschnitte der UV-Datei. Offene Punkte, Stundeneinteilungen und Notizen der
# Lehrkraft (Kursstand, Entscheidungen mit Datum) gehören in den Kursplaner bzw. bleiben im privaten Repo
# (Lehrkraft 08.12.2026).
OEFFENTLICHE_UV_ABSCHNITTE = ("Sequenz", "Hinweise aus dem SiLP")


def ohne_abschnitte(body: str, titel: tuple[str, ...]) -> str:
    """Markdown ohne die Abschnitte (## Titel bis zur nächsten Überschrift gleicher oder höherer Ebene)."""
    aus, ebene = [], 0
    for zeile in body.splitlines(keepends=True):
        m = re.match(r"^(#{1,6})\s+(.*?)\s*$", zeile)
        if m and ebene and len(m.group(1)) <= ebene:
            ebene = 0
        if m and not ebene and m.group(2) in titel:
            ebene = len(m.group(1))
        if not ebene:
            aus.append(zeile)
    return "".join(aus)


def nur_abschnitte(body: str, titel: tuple[str, ...]) -> str:
    """Nur die genannten ##-Abschnitte (mit ihren Unterabschnitten); Text vor der ersten Überschrift entfällt."""
    aus, behalten = [], False
    for zeile in body.splitlines(keepends=True):
        m = re.match(r"^##\s+(.*?)\s*$", zeile)
        if m:
            behalten = m.group(1) in titel
        if behalten:
            aus.append(zeile)
    return "".join(aus)


# Klammerzusätze mit internen Angaben (Herkunftskürzel wie „10-02B“ oder „Q-03A“, Notizen mit Datum, Entwurf/Annahme,
# Skriptfundstellen): fallen öffentlich weg (Lehrkraft 08.12.2026).
INTERN_KLAMMER = re.compile(r"\s*\((?=[^()]*(?:\b\d{1,2}-\d{2}[A-Z]?\b|\bQ-\d{2}[A-Z]?\b|\b\d{1,2}\.\d{1,2}\.(?:\d{2,4})?|"
                            r"Lehrkraft|Entwurf|Annahme|Skript|Vorlage|Original|Sammlung|Unterrichtsentwurf))[^()]*\)")


def ohne_skriptverweis(text: str) -> str:
    """Entfernt Fundstellen im Unterrichtsskript („Skript Q1G1 S. 28“) und Klammerzusätze mit internen Angaben
    (INTERN_KLAMMER) aus einem Text; leere Klammern fallen weg."""
    t = INTERN_KLAMMER.sub("", text)
    t = re.sub(r"\s*\b(?:aus|in|nach) (?:Q-|\d{1,2}-)\d{2}[A-Z]?\b", "", t)          # „Aufgaben aus Q-05B“
    t = re.sub(r",?\s*Links? (?:der|von der) Lehrkraft[^;]*", "", t)
    teile = [x for x in re.split(r";\s*", t) if not re.search(r"Lehrkraft|nicht geprüft|docs/|Annahme|Entwurf", x)]
    t = "; ".join(teile)
    t = re.sub(r"Skript [^;,)]*?S\. [0-9–, ]+(?:;\s*)?", "", t)
    t = re.sub(r"\s*\(\s*\)", "", t)
    return re.sub(r"\(\s*", "(", t).strip()


def bereinige_seiten(stufen) -> None:
    """Für BEIDE Fassungen der Website (VM und öffentlich; Lehrkraft 08.12.2026: keine zwei Varianten pflegen):
    Herkunft, Genese des Materials, Kursnotizen und Querbezüge stehen nur in den Dateien im Repo, nicht auf der Seite.
    Die Stundenseite zeigt Kopf, Ziele, Material, Versuche und den Verlaufsplan aus den Blättern; Text und `hinweis`
    der Stundendatei bleiben in der Datei. Die UV-Seite zeigt nur OEFFENTLICHE_UV_ABSCHNITTE."""
    for st in stufen:
        for uv in st.uvs:
            for s in uv.stunden:
                # Material ohne Datei: nur der neutrale Satz, keine Angaben zu Sammlungen oder Vorlagen
                s.fehlend = (["Noch kein Material im Repo"] if any(not HERKUNFT_VERWEIS.match(str(x)) for x in s.fehlend)
                             and not s.blaetter else [])
                s.body = ""
                s.meta = {k: v for k, v in s.meta.items() if k != "hinweis"}
                if s.meta.get("hausaufgabe"):
                    s.meta["hausaufgabe"] = ohne_skriptverweis(str(s.meta["hausaufgabe"]))
                if s.meta.get("versuche"):   # Sicherung: interne Klammerzusätze und Skriptfundstellen
                    s.meta["versuche"] = [x for x in (ohne_skriptverweis(str(v)) for v in s.meta["versuche"])
                                          if x and not re.match(r"(?i)kein(e)? versuch", x)]
            if uv.pfad:
                uv.body = nur_abschnitte(uv.body, OEFFENTLICHE_UV_ABSCHNITTE)


def filtere_oeffentlich(stufen, blaetter, f: "oeff.Freigabe"):
    """Nur Freigegebenes: Blätter, UV-Dateien und Stunden laut Freigabeliste. Ein UV ohne Freigabe bleibt mit
    Nummer und Titel aus lehrplan/stufen.yaml stehen (wie „noch nicht erfasst“), ohne Inhalt und Stunden."""
    frei = [b for b in blaetter if f.erlaubt("blaetter", b.pfad)]
    for st in stufen:
        st.kompaktwoche = st.kompaktwoche and f.kompaktwoche
        for i, uv in enumerate(st.uvs):
            if uv.pfad and not f.erlaubt("unterrichtsvorhaben", uv.pfad):
                leer = UV(uv.nr, None, {}, "", uv.titel, st.id)
                leer.seite = uv.seite
                st.uvs[i] = uv = leer
            uv.blaetter = [b for b in uv.blaetter if b in frei]
            uv.stunden = [s for s in uv.stunden if f.erlaubt("stunden", s.pfad)]
            for s in uv.stunden:
                s.blaetter = [b for b in s.blaetter if b in frei]
                s.fehlend = []
                andere = [b for s2 in uv.stunden if s2 is not s for b in s2.blaetter]
                s.verlauf = verlaufsplan_der_stunde(s, tuple(b for b in s.blaetter if b in andere))
    bereinige_seiten(stufen)
    return stufen, frei


def baue_rechtsseiten(env, f: "oeff.Freigabe", ziel: Path) -> None:
    """Impressum und Datenschutzerklärung: als Seitenbaustein (seiten/) und als eigenständige Seite im Wurzelordner,
    die auch ohne JavaScript erreichbar ist."""
    for name, titel in (("impressum", "Impressum"), ("datenschutz", "Datenschutzerklärung")):
        _, body = lies_markdown(ROOT / getattr(f, name))
        html = md2html(body)
        (ziel / "seiten" / f"{name}.html").write_text(
            env.get_template("rechtliches.html").render(seite=name, titel=titel, inhalt=html, stufen=[], zips={}),
            encoding="utf-8")
        (ziel / f"{name}.html").write_text(
            env.get_template("rechtliches_seite.html").render(titel=titel, inhalt=html, f=f), encoding="utf-8")


def baue_lernszenarien(stufen, out: Path, oeffentlich: bool = False) -> int:
    """Lernszenario für eine KI-Lernumgebung je UV mit Material (tools/lernszenario.py, docs/lernszenario.md):
    lernszenario/<UV-Kennung>_Wissensdatei.md und uv.lernszenario für die UV-Seite. Öffentliche Website (Lehrkraft
    16.12.2026: „Das kann auch auf die öffentliche Seite.“): nur freigegebene UVs und Blätter, ohne Herkunftsangaben."""
    ziel = out / "lernszenario"
    ziel.mkdir(parents=True, exist_ok=True)
    n = 0
    for st, uv in lernszenario.mit_material(stufen):
        ls = lernszenario.lernszenario(stufen, st, uv)
        datei = ziel / ls["datei"]
        datei.write_text(lernszenario.wissensdatei(stufen, st, uv, oeffentlich), encoding="utf-8")
        ls["kb"] = max(1, round(datei.stat().st_size / 1000))
        uv.lernszenario = ls
        n += 1
    return n


def baue_seiten(env, stufen, ziel: Path, zips: set[str], freigabe: "oeff.Freigabe | None" = None,
                blaetter: list | None = None, mit_klausuren: bool = False) -> int:
    """Seitenbausteine seiten/<name>.html (Start, Stufen, UV, UStd., Kompaktwoche).
    zips: {UV-Seite: Dateiliste als JSON} für den Knopf „Alle Arbeitsblätter herunterladen“ (zip_listen).
    mit_klausuren: Teststunden verlinken Test und Lösung im Klausur-Viewer; in der öffentlichen
    Fassung nie, dort höchstens (`testgenerator: true` in der Freigabeliste) den Einstieg in den Testgenerator."""
    (ziel / "seiten").mkdir(parents=True, exist_ok=True)
    n = 0

    def schreibe(name: str, vorlage: str, **ctx):
        nonlocal n
        html = env.get_template(vorlage).render(stufen=stufen, seite=name, zips=zips, **ctx)
        (ziel / "seiten" / f"{name}.html").write_text(html, encoding="utf-8")
        n += 1

    pool = None if freigabe else pool_uebersicht()
    schreibe("start", "index.html", pool=pool, medien=not freigabe, testpool=bool(freigabe and freigabe.testgenerator and mit_klausuren))
    if pool:
        schreibe("aufgabenpool", "aufgabenpool.html", pool=pool)
    for st in stufen:
        felder, hinweis = lade_klp(st)
        if freigabe and not freigabe.kernlehrplan:
            felder, hinweis = None, "Die Kompetenzerwartungen des Kernlehrplans stehen beim Ministerium für Schule und Bildung NRW."
        schreibe(st.seite[:-5], "stufe.html", stufe=st, felder=felder, klp_hinweis=hinweis,
                 deckung=deckung(st, felder, stufen))
        for uv in st.uvs:
            schreibe(uv.seite[:-5], "uv.html", stufe=st, uv=uv)
            for std in uv.stunden:
                schreibe(std.seite[:-5], "ustd.html", stufe=st, uv=uv, std=std,
                        test_links=test_links if mit_klausuren and not freigabe else None,
                        testpool=bool(freigabe and freigabe.testgenerator and mit_klausuren))
    if not freigabe or freigabe.kompaktwoche:
        schreibe("kompaktwoche", "kompaktwoche.html")
    if not freigabe:
        schreibe("medien", "medien.html", medien=medien_uebersicht(stufen, blaetter or [], ziel))
    return n


PROMPT_KOPF = ("Medien-Freigabe von der Seite „Medien freigeben“ ({titel}, {datum}). "
               "Bitte im Repo {repo} umsetzen (Ablauf docs/medien/medien-todo.md):")
PROMPT_FUSS = ("Für jede Freigabe `python3 tools/medien_todos.py freigeben <id> <nr> --datum {iso}` ausführen "
               "(Anmerkungen der Lehrkraft als --haltepunkte bzw. --notiz übernehmen), für jedes „Keiner passt“ neue "
               "Vorschläge nach docs/material-agent.md („Videos und andere Medien suchen“) in das Todo schreiben; dann "
               "`python3 tools/medien_todos.py --pruefe` und in den nächsten Sammel-PR.")


def _seite_im_pdf(pdf: Path, kennung: str) -> int | None:
    """Seite (ab 1) der Lehrkraft-PDF, auf der die Kennung des Medien-Todos steht (pdftotext), sonst None."""
    if not pdf.exists():
        return None
    try:
        text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    for i, seite in enumerate(text.split("\f"), 1):
        if "Kennung:" + kennung in re.sub(r"\s+", "", seite):
            return i
    return None


def medien_uebersicht(stufen, blaetter, out: Path = OUT) -> dict:
    """Daten der Seite „Medien freigeben“: Medien-Todos nach Stufe und UV, je Todo Link auf die Stelle in der
    Lehrkraftfassung (dok/<exportname>_Lehrkraft.html#seite-N) und je Vorschlag der Prompt für die Freigabe."""
    todos = medien_todos.alle_todos()
    nach_pfad = {b.pfad.relative_to(ROOT).as_posix(): b for b in blaetter}
    ort = {}                                   # Blattpfad -> (Stufe, UV, Stunden)
    for st in stufen:
        for uv in st.uvs:
            for b in uv.blaetter:
                ort.setdefault(b.pfad.relative_to(ROOT).as_posix(), [st, uv, []])
            for std in uv.stunden:
                for b in std.blaetter:
                    o = ort.setdefault(b.pfad.relative_to(ROOT).as_posix(), [st, uv, []])
                    o[2].append(std.stunden)
    gruppen: dict[str, dict] = {}
    for t in todos:
        b = nach_pfad.get(t.datei)
        st, uv, stds = ort.get(t.datei, [None, None, []])
        gname = f"{st.name}, UV {uv.nr}: {uv.titel}" if uv else "ohne Unterrichtsvorhaben"
        g = gruppen.setdefault(gname, {"name": gname, "seite": uv.seite if uv else "", "todos": []})
        kennung = dokumente.blatt_kennung(b) if b else Path(t.datei).stem
        seite = _seite_im_pdf(out / "material" / f"{b.export}_Lehrkraft.pdf", t.id) if b else None
        link = f"dok/{b.export}_Lehrkraft.html" + (f"#seite-{seite}" if seite else "") if b else ""
        stelle = f"{kennung} „{b.titel if b else t.datei}“, {t.attr.get('einsatz', '')}"
        vorschlaege = []
        for v in t.vorschlaege:
            angaben = ", ".join(x for x in (v.kanal, v.dauer) if x)
            zeile = (f"- Freigegeben: Todo `{t.id}` ({stelle}), Vorschlag {v.nr}: „{v.titel}“"
                     + (f" ({angaben})" if angaben else "") + f", {v.url}")
            vorschlaege.append({**v.__dict__, "prompt": zeile})
        g["todos"].append({"id": t.id, "art": medien_todos.ARTEN.get(t.art, (t.art,))[0], "kennung": kennung,
                           "titel": b.titel if b else t.datei, "stunden": ", ".join(stds), "seite": seite,
                           "link": link, "quelle": t.datei, "zweck": t.attr.get("zweck", ""),
                           "einsatz": t.attr.get("einsatz", ""), "medienwunsch": t.attr.get("medienwunsch", ""),
                           "notizen": t.notizen, "vorschlaege": vorschlaege,
                           "ablehnen": f"- Keiner passt: Todo `{t.id}` ({stelle}): bitte neue Vorschläge suchen."})
    return {"gruppen": list(gruppen.values()), "anzahl": len(todos),
            "kopf": PROMPT_KOPF.replace("{titel}", fach.titel()).replace("{repo}", fach.repo()), "fuss": PROMPT_FUSS}


def _datei(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def prompts() -> dict:
    """Prompts der Kompaktwoche aus site/prompts/ki.yaml, wie sie die Seite als
    window.ASSISTENT_PROMPTS bekommt. Im Material-Prompt werden nur die bekannten Platzhalter
    ersetzt ({…} in \\ce{…} bleibt unberührt); {niveau} und {nr} setzt der Browser ein. Fach und Rolle ({fach},
    {fachberatung}) und das Beispielblatt kommen aus fach.yaml."""
    p = yaml.safe_load((KERN / "site" / "prompts" / "ki.yaml").read_text(encoding="utf-8"))
    ops = fach.operatoren()
    werte = {"sprachregeln": _datei("docs/sprachregeln.md"),
             "operatoren": ", ".join(o["name"] for o in ops),
             "bausteine": (KERN / "docs" / "formatspezifikation.md").read_text(encoding="utf-8").split("---")[0],
             "beispiel": _datei(fach.wert("beispielblatt")),
             "fach": fach.name(), "fachberatung": fach.wert("fachberatung")}
    ersetze = lambda t: re.sub(r"\{(" + "|".join(werte) + r")\}", lambda m: werte[m.group(1)], t)  # noqa: E731
    system = ersetze(p["material"]["system"])
    abgleich = {**p["abgleich"], "system": p["abgleich"]["system"].replace("{fachberatung}", werte["fachberatung"])}
    return {"abgleich": abgleich, "material": {"system": system, "schema": p["material"]["schema"]}}


def schreibe_daten(ziel: Path, stufen, mit_prompts: bool = True) -> None:
    """daten.js für die Kompaktwoche: Prompts (site/prompts/ki.yaml) und Kompetenzerwartungen."""
    (ziel / "daten.js").write_text(
        "// Erzeugt von tools/website.py. Nicht von Hand ändern.\n"
        f"window.ASSISTENT_PROMPTS = {_js(prompts() if mit_prompts else None)};\n"
        f"window.ASSISTENT_DATEN = {_js(browser_daten(stufen))};\n", encoding="utf-8")


def baue_klausuren(env, ziel: Path) -> dict[str, str]:
    """Klausur-Viewer für alle Baupläne in pool/bauplaene/ (tools/klausur_viewer.py) nach ziel/.
    Bricht mit einer klaren Meldung ab, wenn eine Klausur nicht gebaut werden kann (kein stilles Weglassen)."""
    try:
        return klausur_viewer.baue(klausur_viewer.alle_eintraege(), ziel, env)
    except klausur_viewer.KlausurFehler as e:
        sys.exit(f"FEHLER Klausur-Viewer: {e}\n(Bauplan oder Pool korrigieren; ohne Klausuren bauen: --ohne-klausuren)")


def pruefungen_uebersicht(stufen, klausur_links: dict[str, str]) -> dict:
    """Daten der Seite „Prüfungen“ (nur interne Website): Klausuren aus den Bauplänen (Viewer in klausuren/, neueste zuerst),
    Tests (Blätter, deren `ab:` mit „Test“ beginnt) nach Stufe und UV, dazu der Aufgabenpool."""
    klausuren = []
    for bp in sorted(set(klausur_links) | {e["bauplan"] for e in klausur_viewer.alle_eintraege()}):
        k = klausur_viewer.plan_kopf(bp)
        klausuren.append({**k, "datum_de": dokumente.datum_de(k["datum"]) if k["datum"] else "",
                          "link": klausur_links.get(bp, ""), "bauplan": bp})
    klausuren.sort(key=lambda k: (k["datum"], k["kennung"]), reverse=True)
    tests = []
    for st in stufen:
        for uv in st.uvs:
            liste = [material_links(b) for b in uv.blaetter if b.ab.startswith("Test")]
            if liste:
                tests.append({"name": f"{st.name}, UV {uv.nr}: {uv.titel}", "seite": uv.seite, "blaetter": liste})
    return {"klausuren": klausuren, "tests": tests, "pool": bool(pool_uebersicht())}


def baue_testgenerator(out: Path, oeffentlich: bool = False) -> list[dict]:
    try:
        erg = testgenerator.baue(out / testgenerator.ORDNER, oeffentlich=oeffentlich)
    except testgenerator.GeneratorFehler as e:
        sys.exit(f"FEHLER Testgenerator: {e}")
    print(f"OK: Testgenerator für {len(erg)} Tests in {testgenerator.ORDNER}/")
    return erg


def baue_interne_teile(env, stufen, out: Path, mit_klausuren: bool, mit_material: bool = True) -> None:
    """Teile nur der internen Website: Klausur-Viewer (klausuren/), Seite „Prüfungen“ (Klausuren, Tests, Aufgabenpool),
    Seite „Für Lernende“ (tools/lernende.py) und index.html mit den Einträgen „Prüfungen“, „Für Lernende“ und „Medien freigeben“ (mit der Zahl der offenen Medien-Todos)."""
    ordner = out / klausur_viewer.ORDNER
    if ordner.exists():
        shutil.rmtree(ordner)
    klausur_links, generatoren = {}, []
    if mit_klausuren:
        klausur_links = baue_klausuren(env, ordner)
        print(f"OK: Viewer für {len(klausur_links)} Klausuren in {klausur_viewer.ORDNER}/")
        generatoren = baue_testgenerator(out)
    html = env.get_template("pruefungen.html").render(stufen=stufen, seite="pruefungen", zips={},
                                                      pruefungen=pruefungen_uebersicht(stufen, klausur_links),
                                                      generatoren=generatoren)
    (out / "seiten" / "pruefungen.html").write_text(html, encoding="utf-8")
    print(f"OK: {pdf_kurzlinks.seiten(out, out)} Kurzlinks für PDFs (<code>/)")
    teile = lernende.baue(stufen, out, mit_material)
    (out / "seiten" / "lernende.html").write_text(
        env.get_template("lernende.html").render(stufen=stufen, seite="lernende", zips={}, lernende=teile), encoding="utf-8")
    print(f"OK: Für Lernende: {len(teile['seiten'])} Seiten in lernende/, {len(teile['kurzpfade'])} Kurzpfade, {len(teile['ar'])} AR-Modelle")
    schreibe_seiten_js(out)
    shell = env.get_template("shell.html").render(stufen=stufen, seite="", aktiv={}, freigabe=None,
                                                 medien_offen=len(medien_todos.alle_todos()), pruefungen=True, lernende=True)
    (out / "index.html").write_text(shell, encoding="utf-8")


def schreibe_seiten_js(ziel: Path) -> None:
    """seiten.js: alle Seitenbausteine in einer Datei. app.js lädt sie nur beim Aufruf per file://,
    weil der Browser dort seiten/*.html nicht mit fetch lesen darf."""
    seiten = {p.stem: p.read_text(encoding="utf-8") for p in sorted((ziel / "seiten").glob("*.html"))}
    (ziel / "seiten.js").write_text(
        "// Erzeugt von tools/website.py. Nur für den Aufruf per file:// (siehe app.js).\n"
        f"window.ASSISTENT_SEITEN = {_js(seiten)};\n", encoding="utf-8")


def _js(v) -> str:
    return json.dumps(v, ensure_ascii=False, sort_keys=False).replace("</", "<\\/")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ohne-material", action="store_true", help="Arbeitsblätter nicht exportieren")
    ap.add_argument("--ohne-klausuren", action="store_true",
                    help="keine Klausur-Viewer (klausuren/) und keine Klausur-Links (wie KLAUSUR_VIEWER = False)")
    ap.add_argument("--oeffentlich", nargs="?", const=str(oeff.FREIGABE), default=None, metavar="FREIGABELISTE",
                    help="öffentliche Fassung nach export/site-oeffentlich/ (nur Freigegebenes, Schlussprüfung)")
    args = ap.parse_args()

    freigabe = None
    out = OUT
    if args.oeffentlich:
        freigabe = oeff.lade(Path(args.oeffentlich))
        fehler = oeff.pruefe_freigabe(freigabe)
        if fehler:
            sys.exit("FEHLER Freigabeliste:\n  " + "\n  ".join(fehler))
        out = ROOT / "export" / "site-oeffentlich"
    stufen, blaetter = lade_daten()
    if freigabe:
        stufen, blaetter = filtere_oeffentlich(stufen, blaetter, freigabe)
    doppelt = dokumente.doppelte_exportnamen(blaetter)
    if doppelt:
        sys.exit("\n".join(doppelt))
    out.mkdir(parents=True, exist_ok=True)
    for p in out.iterdir():          # alte Ausgabe entfernen; material/ ist Zwischenspeicher (.quelle)
        if p.name != "material":
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    shutil.copytree(KERN / "site" / "static", out, dirs_exist_ok=True)   # Skripte, CSS, vendor/
    if (ROOT / "site" / "static").is_dir():   # fach-eigene statische Dateien (z. B. 3D-Moleküle in Chemie), ergänzen den Kern
        shutil.copytree(ROOT / "site" / "static", out, dirs_exist_ok=True)
    if not args.ohne_material:
        baue_material(blaetter, out / "material", oeffentlich=bool(freigabe))

    env = neue_umgebung()
    # Dokument-Viewer: dok/<blattname>.html, dok/<blattname>_Loesung.html und (nur mit ::: lehrkraft)
    # dok/<blattname>_Lehrkraft.html (tools/dokumente.py)
    st_dok = dokumente.baue_dokumente(blaetter, out / "material", out / "dok", env, oeffentlich=bool(freigabe))
    print(f"OK: Viewer für {st_dok['dokumente']} Dokumente in dok/ ({st_dok['dateien']} Dateien, "
          f"{st_dok['bytes'] / 1e6:.1f} MB)")
    n_folien = folien.baue(blaetter, out / "material", out / "dok", env, not args.ohne_material)
    print(f"OK: Einstiegsfolien zu {n_folien} Blättern (PDF und Viewer)")
    zips = zip_listen(stufen, out)
    print(f"OK: {baue_lernszenarien(stufen, out, oeffentlich=bool(freigabe))} Lernszenarien (Wissensdatei und Instruktionen) in lernszenario/")
    print(f"OK: {lernlandkarte.baue(stufen, out, intern=not freigabe)} Lernlandkarten in lernlandkarte/")
    mit_klausuren = KLAUSUR_VIEWER and not args.ohne_klausuren
    n = baue_seiten(env, stufen, out, zips, freigabe, blaetter, mit_klausuren)
    if freigabe:
        baue_rechtsseiten(env, freigabe, out)
    schreibe_seiten_js(out)
    schreibe_daten(out, stufen, mit_prompts=not freigabe or freigabe.kompaktwoche)
    if freigabe:
        testpool = freigabe.testgenerator and mit_klausuren and bool(baue_testgenerator(out, oeffentlich=True))
        shell = env.get_template("shell.html").render(stufen=stufen, seite="", aktiv={}, freigabe=freigabe, testpool=testpool)
        (out / "index.html").write_text(shell, encoding="utf-8")
    else:
        baue_interne_teile(env, stufen, out, mit_klausuren, not args.ohne_material)
        # Material-Index für den Kursplaner (tools/material_index.py, docs/datenformate.md Abschnitt 11)
        idx = material_index.baue(stufen, material_links)
        fehler = material_index.pruefe(idx)
        if fehler:
            sys.exit("FEHLER Material-Index:\n  " + "\n  ".join(fehler))
        (out / material_index.DATEINAME).write_text(json.dumps(idx, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"OK: {n} Seiten, {len(zips)} UV mit ZIP-Knopf in {out.relative_to(ROOT)}/")
    if freigabe:
        print(f"Herkunftsverweise entfernt in {oeff.bereinige_ausgabe(out)} Dateien")
        befunde = oeff.pruefe_ausgabe(out, freigabe)
        if befunde:
            print("FEHLER Schlussprüfung der öffentlichen Website (nichts davon darf hochgeladen werden):")
            for b in befunde:
                print("  " + b)
            return 1
        print(f"OK: Schlussprüfung ohne Befund ({len(blaetter)} freigegebene Blätter)")
    return 0


def browser_daten(stufen) -> dict:
    """Kompetenzerwartungen je Stufe und UV für die Kompaktwoche im Browser (daten.js)."""
    daten = []
    for st in stufen:
        try:
            klp, _ = ke_liste(st)
        except ValueError:
            klp = []
        uvs = []
        for uv in st.uvs:
            try:
                ke, _ = ke_liste(st, uv.nr)
            except ValueError:
                continue
            uvs.append({"nr": uv.nr, "titel": uv.titel, "ke": [k["text"] for k in ke]})
        daten.append({"id": st.id, "name": st.name, "niveau": st.niveau, "klp_ke": klp, "uvs": uvs})
    return {"stufen": daten}


if __name__ == "__main__":
    sys.exit(main())
