#!/usr/bin/env python3
"""Dokument-Viewer: eine Seite je Dokument (dok/<name>.html) mit Seitenvorschau,
Referenzen und Informationen (docs/datenformate.md, Abschnitt 7).

Wird von tools/website.py aufgerufen:
  baue_dokumente(blaetter, material_dir, ziel_dir, env)      – Arbeitsblätter (alle Fassungen)
Nur für Arbeitsblätter; Übersichtsseiten (Stufe/UV/UStd.) druckt man direkt mit Strg+P.
Fassungen (docs/datenformate.md, Abschnitt „Fassungen“): Schüler, Lösung (für die Lernenden, ohne
::: lehrkraft) und Lehrkraft (nur bei Blättern mit ::: lehrkraft).

Ablage (relativ zur Website):
  dok/<exportname>.html, dok/<exportname>_Loesung.html,
  dok/<exportname>_Lehrkraft.html (nur mit ::: lehrkraft)      – Viewer-Seiten
  dasselbe für das Ü-Blatt der individuellen Übung (Exportname mit „-UE“, tools/individuelle_uebung.py)
  (<exportname> = Kennung + Rest des Quelldateinamens, z. B. QGK-UV06-AB01_Eingangsdiagnose; exportname())
  dok/dateien/<name>.docx                                     – Word-Fassung
  dok/dateien/<exportname>-<datei>                           – Dateien aus `referenzen: datei:`

Seitenvorschau: keine Bilddateien; der Viewer zeichnet die Seiten im Browser mit pdf.js aus der PDF
(site/static/viewer.js). Der Generator liest nur Seitenzahl und Seitengröße (pdfinfo), damit Platz und
Miniaturen schon vor dem Zeichnen stimmen. Per file:// zeigt der Viewer stattdessen einen Hinweis mit Link.

Deterministisch, ohne KI: Word mit Pandoc (SOURCE_DATE_EPOCH = Commit-Zeit der Quelle), Datumsangaben
aus Git statt „jetzt“.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fach  # noqa: E402
import personen as personen_mod  # noqa: E402

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
CACHE = ROOT / "export" / ".cache" / "dok"
VERSION = b"dok-v2"              # bei Änderung der Word-Erzeugung erhöhen (leert den Zwischenspeicher); v2: SVG + PNG-Ersatzbild

# Arten der Referenzen in der Reihenfolge der Anzeige; „loesung“ ergänzt der Generator.
ARTEN = {
    "loesung": "Lösung",
    "uebung": "Individuelle Übung (freiwillig)",
    "video": "Videos zum Versuch",
    "versuchsvorschrift": "Versuchsvorschriften",
    "gefaehrdungsbeurteilung": "Gefährdungsbeurteilungen",
    "kontext": "Kontexte aus dem Alltag (Einstieg)",
    "quelle": "Quellen der Informationen",
    "sonstiges": "Sonstiges",
}
ARTEN_EINGABE = [a for a in ARTEN if a not in ("loesung", "uebung")]   # beide ergänzt der Generator
# Fassungen eines Arbeitsblatts: Schlüssel (Filter-Metadatum fassung) -> (Dateizusatz, Anzeigename)
FASSUNGEN = {
    "schueler": ("", "Schülerfassung"),
    "loesung": ("_Loesung", "Lösung"),
    "lehrkraft": ("_Lehrkraft", "Für Lehrkräfte"),
}
# ::: lehrkraft bzw. ::: {.lehrkraft …} (gleiche Regel wie in tools/export.sh)
# ::: lehrkraft oder ::: {.medien-todo …} (erscheint nur in der Fassung Lehrkraft, docs/medien/medien-todo.md)
LEHRKRAFT_BLOCK = re.compile(r"^:{3,}[ \t]*(lehrkraft(\s|$)|\{[^}\n]*\.(lehrkraft|medien-todo)[\s}])", re.M)
# Diese Dateitypen werden mit ausgeliefert; andere nur als Pfad genannt.
DATEI_KOPIE = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".txt", ".md", ".csv"}
LEER = "Noch keine Angaben hinterlegt."
# Herkunftsverzeichnisse (tools/material_inventar.py, docs/datenformate.md Abschnitt 8)
HERKUNFT = ROOT / "herkunft"
PERSONEN = personen_mod.PERSONEN_STANDARD       # Positivliste (herkunft/personen.yaml)
FREIGABE = ("offen", "erteilt")
# Wert einer Ordnerfreigabe im Herkunftsverzeichnis (`freigabe_ordner:`): zusätzlich „nur-vorbild“ =
# Stilquelle, nie Quelle für Wortlaut (z. B. Abiturklausuren des Landes; Entscheidung der Lehrkraft 01.12.)
NUR_VORBILD = "nur-vorbild"
FREIGABE_ORDNER = (*FREIGABE, NUR_VORBILD)
# Status eines Blatts (Front-Matter `status:`, fehlt = entwurf): Anzeige im Viewer und in den Materiallisten
STATUS = {
    "entwurf": ("", "Entwurf"),
    "release-candidate": ("RC", "Release Candidate: von der Lehrkraft in Durchsicht"),
    "geprueft": ("geprüft", "geprüft: von der Lehrkraft freigegeben"),
}
URSPRUNG_SCHLUESSEL = ("datei", "herkunft", "autor", "erstellt", "geaendert", "aenderung", "freigabe")
SAMMLUNG_MUSTER = re.compile(r"[a-z0-9][a-z0-9_-]*")
_herkunft_cache: dict[str, dict | None] = {}
_personen_cache: dict[str, list] = {}


def _sammlung(sammlung: str) -> dict | None:
    """Inhalt von herkunft/<sammlung>.yaml (mit Index nach ID) oder None."""
    if sammlung not in _herkunft_cache:
        p = HERKUNFT / f"{sammlung}.yaml"
        daten = None
        if SAMMLUNG_MUSTER.fullmatch(sammlung) and p.is_file():
            daten = yaml.load(p.read_text(encoding="utf-8"), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
            if isinstance(daten, dict) and isinstance(daten.get("dateien"), list):
                daten["_index"] = {e.get("id"): e for e in daten["dateien"] if isinstance(e, dict)}
            else:
                daten = None          # z. B. ausschluss.yaml, personen.yaml
        _herkunft_cache[sammlung] = daten
    return _herkunft_cache[sammlung]


def alle_sammlungen() -> list[str]:
    """Namen aller Herkunftsverzeichnisse in herkunft/ (sortiert)."""
    if not HERKUNFT.is_dir():
        return []
    return [p.stem for p in sorted(HERKUNFT.glob("*.yaml")) if _sammlung(p.stem)]


def herkunft_eintrag(ref: str) -> tuple[dict | None, dict | None]:
    """(Sammlung, Eintrag) zu „<sammlung>/<id>“ aus herkunft/<sammlung>.yaml; fehlt etwas: None."""
    sammlung, _, ident = str(ref).partition("/")
    daten = _sammlung(sammlung)
    if not daten:
        return None, None
    return daten, daten["_index"].get(ident)


def herkunft_quellen(ref: str) -> list[tuple[str, dict, dict]]:
    """Alle (Sammlung, Verzeichnis, Eintrag) mit derselben ID wie „<sammlung>/<id>“: Kolleg:innen
    tauschen Material, gleiche Dateien haben in jeder Sammlung dieselbe ID. Die genannte
    Sammlung zuerst, dann die übrigen alphabetisch."""
    genannt, _, ident = str(ref).partition("/")
    erg = []
    for name in [genannt] + [n for n in alle_sammlungen() if n != genannt]:
        daten = _sammlung(name)
        if daten and daten["_index"].get(ident):
            erg.append((name, daten, daten["_index"][ident]))
    return erg


def personen() -> list[dict]:
    """Einträge der Positivliste (leer, wenn die Datei fehlt oder fehlerhaft ist)."""
    schl = str(PERSONEN)
    if schl not in _personen_cache:
        try:
            _personen_cache[schl] = personen_mod.lade_personen(PERSONEN)
        except SystemExit:
            _personen_cache[schl] = []          # Formatfehler meldet pruefe_herkunft()
    return _personen_cache[schl]


def _ids(v) -> list[str]:
    return [str(x) for x in (v if isinstance(v, list) else [v] if v else [])]


def ordner_freigabe(sammlung: dict, eintrag: dict) -> str | None:
    """Wert aus `freigabe_ordner` (Ordnerpräfix → Wert) des Verzeichnisses, wenn ein Pfad des
    Eintrags (`pfad`, `weitere_pfade`) unter einem Präfix liegt; sonst None. Bei mehreren
    Treffern gilt der strengste Wert (nur-vorbild vor offen vor erteilt)."""
    regeln = sammlung.get("freigabe_ordner")
    if not isinstance(regeln, dict) or not isinstance(eintrag, dict):
        return None
    pfade = [str(p) for p in [eintrag.get("pfad"), *(eintrag.get("weitere_pfade") or [])] if p]
    werte = {str(w) for pfad in pfade for pre, w in regeln.items() if pfad.startswith(str(pre))}
    return next((w for w in (NUR_VORBILD, "offen", "erteilt") if w in werte), None)


def freigabe(u: dict) -> tuple[str, str]:
    """(Wert, Grund) der Freigabe eines Ursprungs. Ausdrücklich im Blatt angegeben gilt; sonst bei
    `herkunft` der `freigabe_standard` der Sammlung, ohne diesen „erteilt“ (Entscheidung der
    Lehrkraft 17.11.: Zustimmung für alle Dateien auf dem NAS). Ohne herkunft: ("", "")."""
    if u.get("freigabe"):
        return str(u["freigabe"]), ""
    if not u.get("herkunft"):
        return "", ""
    quellen = herkunft_quellen(str(u["herkunft"]))
    daten = quellen[0][1] if quellen else {}
    for _name, sdaten, eintrag in quellen:        # Ordnerfreigabe vor dem Standard der Sammlung
        w = ordner_freigabe(sdaten, eintrag)
        if w:
            return w, "Ordnerfreigabe der Sammlung"
    wert = str(daten.get("freigabe_standard") or personen_mod.FREIGABE_STANDARD)
    if wert == personen_mod.FREIGABE_STANDARD:
        return wert, personen_mod.FREIGABE_GRUND
    return wert, "Standard der Sammlung"


VERWEIS = re.compile(r"\b([a-z0-9][a-z0-9_-]*)/([0-9a-f]{12})\b")


def verweis_hinweis(ref: str) -> str | None:
    """Hinweis, wenn „<sammlung>/<id>“ nur über die ID in einer anderen Sammlung gefunden wird
    (z. B. nach Umbenennen der Sammlungsordner); None, wenn passend oder gar nicht gefunden."""
    genannt = str(ref).partition("/")[0]
    quellen = herkunft_quellen(ref)
    if not quellen or quellen[0][0] == genannt:
        return None
    grund = "gibt es nicht mehr" if _sammlung(genannt) is None else "enthält die ID nicht"
    return (f"{ref}: Sammlung „{genannt}“ {grund}; ID gefunden in "
            f"{', '.join(n for n, _, _ in quellen)} (Verweis anpassen)")


def herkunft_hinweise(meta: dict) -> list[str]:
    """Hinweise zu `info.ursprung.herkunft` (aufgelöst, aber über eine andere Sammlung)."""
    info = meta.get("info") if isinstance(meta.get("info"), dict) else {}
    u = info.get("ursprung") if isinstance(info.get("ursprung"), dict) else {}
    ref = str(u.get("herkunft") or "")
    h = verweis_hinweis(ref) if VERWEIS.fullmatch(ref) else None
    return [f"info.ursprung.herkunft: {h}"] if h else []


def pruefe_verweise(text: str) -> tuple[list[str], list[str]]:
    """(Fehler, Hinweise) für Verweise „[<sammlung>/<id>]“ in Berichten und im Stilleitfaden:
    Fehler nur, wenn die ID in keinem herkunft/*.yaml steht."""
    fehler, hinweise = [], []
    for s, i in dict.fromkeys(re.findall(r"\[([a-z0-9][a-z0-9_-]*)/([0-9a-f]{12})\]", text)):
        ref = f"{s}/{i}"
        if not herkunft_quellen(ref):
            fehler.append(f"[{ref}]: ID in keinem herkunft/*.yaml")
        elif (h := verweis_hinweis(ref)):
            hinweise.append(h)
    return fehler, hinweise


def offene_freigaben(meta: dict) -> list[str]:
    """herkunft-Verweise, deren Freigabe ausdrücklich `offen` ist (im Blatt oder als
    `freigabe_standard` der Sammlung); vor dem Veröffentlichen klären."""
    info = meta.get("info") if isinstance(meta.get("info"), dict) else {}
    u = info.get("ursprung") if isinstance(info.get("ursprung"), dict) else {}
    return [str(u["herkunft"])] if u.get("herkunft") and freigabe(u)[0] == "offen" else []


def nur_vorbild_verweise(meta: dict) -> list[str]:
    """herkunft-Verweise auf Dateien, die nur als Vorbild dienen (Ordnerfreigabe `nur-vorbild`).
    Ein Blatt darf sich darauf nicht als Herkunft berufen; abgeleitete Aufgaben nennen `quelle:`."""
    info = meta.get("info") if isinstance(meta.get("info"), dict) else {}
    u = info.get("ursprung") if isinstance(info.get("ursprung"), dict) else {}
    # `freigabe:` im Blatt zählt hier nicht: nur-vorbild lässt sich im Blatt nicht freischalten
    return [str(u["herkunft"])] if u.get("herkunft") and freigabe({"herkunft": u["herkunft"]})[0] == NUR_VORBILD else []


def pruefe_herkunft() -> list[str]:
    """Fehler in herkunft/personen.yaml und Personen-IDs (urheber, lieferant) in allen
    Herkunftsverzeichnissen, die nicht auf der Positivliste stehen."""
    fehler = []
    if PERSONEN.is_file():
        try:
            daten = yaml.safe_load(PERSONEN.read_text(encoding="utf-8"))
        except yaml.YAMLError as e:
            return [f"herkunft/personen.yaml nicht lesbar: {type(e).__name__}"]
        fehler += [f"herkunft/personen.yaml: {f}" for f in personen_mod.pruefe_personen(daten)]
    bekannt = {p["id"] for p in personen()}
    for name in alle_sammlungen():
        daten = _sammlung(name)
        unbekannt = {i for i in _ids(daten.get("lieferant")) if i not in bekannt}
        for e in daten["dateien"]:
            if isinstance(e, dict):
                unbekannt |= {i for i in _ids(e.get("urheber")) if i not in bekannt}
                if e.get("urheber") and e.get("urheber_quelle") not in personen_mod.URHEBER_QUELLEN:
                    fehler.append(f"herkunft/{name}.yaml, {e.get('id')}: urheber_quelle fehlt oder ungültig "
                                  f"({' | '.join(personen_mod.URHEBER_QUELLEN)})")
        if daten.get("freigabe_standard") not in (None, *FREIGABE):
            fehler.append(f"herkunft/{name}.yaml: freigabe_standard „{daten['freigabe_standard']}“ nicht erlaubt")
        ordner = daten.get("freigabe_ordner")
        if ordner is not None and not isinstance(ordner, dict):
            fehler.append(f"herkunft/{name}.yaml: freigabe_ordner muss „Ordner/: Wert“ enthalten")
        for pre, w in (ordner or {}).items() if isinstance(ordner, dict) else ():
            if w not in FREIGABE_ORDNER:
                fehler.append(f"herkunft/{name}.yaml: freigabe_ordner „{pre}“: „{w}“ nicht erlaubt "
                              f"({' | '.join(FREIGABE_ORDNER)})")
        for i in sorted(unbekannt):
            fehler.append(f"herkunft/{name}.yaml: Person „{i}“ fehlt in herkunft/personen.yaml "
                          "(Liste ergänzen oder Verzeichnis neu erzeugen)")
    return fehler


# ---------------------------------------------------------------- Fassungen

def hat_lehrkraft(pfad: Path) -> bool:
    """True, wenn das Blatt mindestens einen ::: lehrkraft-Block enthält."""
    return bool(LEHRKRAFT_BLOCK.search(pfad.read_text(encoding="utf-8")))


def fassungen(blatt, teil: str = "haupt") -> list[str]:
    """Fassungen, die es für das Blatt gibt: immer schueler und loesung, lehrkraft nur mit
    ::: lehrkraft (sonst wäre sie gleich der Lösung) bzw. mit dem ToDo der individuellen Übung.
    teil „uebung“: Fassungen des Ü-Blatts der individuellen Übung, leer ohne individuelle Übung
    (tools/individuelle_uebung.py, gleiche Regel wie tools/export.sh)."""
    import individuelle_uebung
    return individuelle_uebung.fassungen(blatt.pfad, teil)


def teile(blatt) -> list[str]:
    """„haupt“ und, wenn das Blatt eine individuelle Übung hat, „uebung“ (Ü-Blatt)."""
    return ["haupt"] + (["uebung"] if fassungen(blatt, "uebung") else [])


def dateiname(blatt, fassung: str, teil: str = "haupt") -> str:
    """<exportname>, <exportname>_Loesung oder <exportname>_Lehrkraft (Exportname: exportname(); Ü-Blatt mit „-UE“)."""
    return exportname(blatt, teil) + FASSUNGEN[fassung][0]


def _fassung(f) -> str:
    """Alte Aufrufe mit loesung=True/False weiter erlauben."""
    return ("loesung" if f else "schueler") if isinstance(f, bool) else str(f)


# ---------------------------------------------------------------- Kennung der Blätter

# Schema in lehrplan/kennung.yaml (einzige Stelle); dieselbe Ableitung in filter/arbeitsblatt.lua
# (kennung()), Gleichheit prüft tests/dokumente/test_kennung.py. docs/datenformate.md, Abschnitt 5.
KENNUNG_DATEI = ROOT / "lehrplan" / "kennung.yaml"
_kennung_muster: list[str] = []


def kennung_muster() -> str:
    """Muster aus lehrplan/kennung.yaml, z. B. „{stufe}{kurs}-UV{uv}-{blatt}“."""
    if not _kennung_muster:
        m = re.search(r'^muster:[ \t]*"([^"]*)"', KENNUNG_DATEI.read_text(encoding="utf-8"), re.M)
        if not m:
            raise ValueError(f"{KENNUNG_DATEI.relative_to(ROOT)}: Zeile muster: \"…\" fehlt")
        _kennung_muster.append(m.group(1))
    return _kennung_muster[0]


def kennung_blatt(ab) -> str:
    """Teil {blatt} aus `ab:`: „AB 01“ -> AB01, „Ü 01“ -> Ü01 (Buchstaben + Zahl: zusammen),
    sonst Wörter mit „-“ verbunden, groß („Test 20 P A“ -> TEST-20-P-A)."""
    w = str(ab or "").split()
    if len(w) == 2 and re.fullmatch(r"[0-9]+", w[1]) and not re.search(r"[0-9\W_]", w[0]):
        return (w[0] + w[1]).upper()
    return "-".join(w).upper()


def kennung_teile(uv) -> dict | None:
    """{stufe, kurs, uv} aus dem Pfad der UV-Datei (`uv:` im Blatt), sonst None. Fälle:
    unterrichtsvorhaben/sek1/jg10_uv01_….md -> J10, ''; ef/uv01_….md -> EF, '';
    q2/gk_uv06_….md -> Q, GK; q1/lk_uv03_….md -> Q, LK (Ziffern am Ordnernamen entfallen, weil die
    UV-Nummern über Q1 und Q2 durchlaufen)."""
    m = re.search(r"(?:^|/)unterrichtsvorhaben/([^/]+)/([^/]+)\.md$", str(uv or "").strip())
    if not m:
        return None
    ordner, datei = m.groups()
    t = re.match(r"^([a-z]+)(\d*)_uv(\d+)_", datei)
    if t:
        praefix, zahl, nr = t.groups()
        if praefix == "jg" and zahl:
            stufe, kurs = "J" + zahl, ""
        elif praefix in ("gk", "lk") and not zahl:
            # Qualifikationsphase: UV-Nummern laufen über Q1 und Q2 durch -> q1, q2 ergeben Q
            stufe, kurs = re.sub(r"[0-9]+$", "", ordner).upper(), praefix.upper()
        else:
            return None
    else:
        t = re.match(r"^uv(\d+)_", datei)
        if not t:
            return None
        stufe, kurs, nr = ordner.upper(), "", t.group(1)
    return {"stufe": stufe, "kurs": kurs, "uv": f"{int(nr):02d}"}


def kennung(ab, uv) -> str:
    """Kennung eines Blatts, z. B. QGK-UV06-AB01. Ohne ableitbares `uv:` die Angabe `ab:`
    unverändert (z. B. „AB 01“), ohne `ab:` leer."""
    ab = re.sub(r"\s+", " ", str(ab or "").replace(" ", " ")).strip()
    teile = kennung_teile(uv)
    if not ab or not teile:
        return ab
    werte = {**teile, "blatt": kennung_blatt(ab)}
    return re.sub(r"\{(stufe|kurs|uv|blatt)\}", lambda m: werte[m.group(1)], kennung_muster())


def blatt_kennung(blatt, teil: str = "haupt") -> str:
    """Kennung eines Blatts (Objekt mit .ab und .meta, z. B. website.Blatt); Ü-Blatt mit „-Ü“ (wie filter/arbeitsblatt.lua)."""
    k = kennung(blatt.ab, blatt.meta.get("uv"))
    return k + _zusatz(teil) if k else k


def anzeige_titel(blatt, teil: str = "haupt") -> str:
    """Titel des Blatts; Ü-Blatt „Individuelle Übung: <Titel>“ (wie filter/arbeitsblatt.lua)."""
    import individuelle_uebung
    return f"{individuelle_uebung.UE_TITEL}: {blatt.titel}" if teil == "uebung" else blatt.titel


# Umlaute in Dateinamen (Kennung „Ü01“) ersetzen: gleich auf jedem Dateisystem und in Links ohne Kodierung
_DATEI_ASCII = str.maketrans({"Ä": "AE", "Ö": "OE", "Ü": "UE", "ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})


def exportname_aus(ab, uv, stamm: str, abgeleitet: bool = False, zusatz: str = "") -> str:
    """Dateiname (ohne Endung und Fassung) der exportierten Dateien: die Kennung, dann der Rest des
    Quelldateinamens ohne dessen Nummernteil: `AB01_Eingangsdiagnose` im UV 6 (Q2 GK) ->
    `QGK-UV06-AB01_Eingangsdiagnose`. Ohne ableitbare Kennung bleibt der Quelldateiname
    (docs/datenformate.md, Abschnitt 5). zusatz hängt an die Kennung (ohne Kennung an den Quelldateinamen), z. B. „-Ü“ für
    das Ü-Blatt der individuellen Übung: `QGK-UV01-AB03-UE_Protolysen_Uebung` (tools/individuelle_uebung.py)."""
    if not kennung_teile(uv) or not str(ab or "").strip():
        return stamm + zusatz.translate(_DATEI_ASCII)
    # abgeleitete Nummer (tools/ab_nummern.py): der Dateiname ist die ID und hat keinen Nummernteil
    rest = stamm if abgeleitet else (stamm.split("_", 1)[1] if "_" in stamm else "")
    return (kennung(ab, uv) + zusatz).translate(_DATEI_ASCII) + (f"_{rest}" if rest else "")


_GBU_INDEX: dict | None = None


def gbu_referenzen(blatt, ziel: Path) -> list[dict]:
    """Freigegebene Gefährdungsbeurteilungen (gbu/, Feld blaetter:) als Referenzen des Blatts (docs/datenformate.md,
    Abschnitt 12). Entwürfe erscheinen nicht. Die GBU wird als eigene HTML-Seite (druckbar) mit ausgeliefert."""
    global _GBU_INDEX
    try:                 # Gefährdungsbeurteilungen sind fachlich (tools/gbu.py im Fach-Repo, z. B. Chemie); ohne: keine
        import gbu as gbu_mod
    except ImportError:
        return []
    if _GBU_INDEX is None:
        _GBU_INDEX = {}
        for pfad in gbu_mod.alle_dateien():
            meta, body = gbu_mod.lies(pfad)
            if (meta.get("freigabe") or {}).get("status") != "freigegeben":
                continue
            if gbu_mod.pruefe(meta, body) and any(s == "Fehler" for s, _ in gbu_mod.pruefe(meta, body)):
                continue          # z. B. nach der Freigabe geändert: meldet tools/gbu.py pruefen
            for b in meta.get("blaetter") or []:
                _GBU_INDEX.setdefault(str(b), []).append((pfad, meta, body))
    erg = []
    for pfad, meta, body in _GBU_INDEX.get(Path(blatt.pfad).stem, []):
        (ziel / "dateien").mkdir(parents=True, exist_ok=True)
        dname = f"{exportname(blatt)}-GBU-{pfad.stem}.html"
        (ziel / "dateien" / dname).write_text(gbu_mod.html_dokument(meta, body), encoding="utf-8")
        fg = meta["freigabe"]
        erg.append({"titel": f"Gefährdungsbeurteilung: {meta.get('titel', '')}",
                    "hinweis": f"freigegeben {fg.get('datum', '')}; zum Drucken öffnen", "href": f"dateien/{dname}",
                    "extern": True, "ort": ""})
    return erg


def exportname(blatt, teil: str = "haupt") -> str:
    """Exportname eines Blatts (Objekt mit .name, .ab, .meta, z. B. website.Blatt); teil „uebung“: Ü-Blatt der
    individuellen Übung (Kennung mit „-UE“, tools/individuelle_uebung.py)."""
    import ab_nummern
    return exportname_aus(blatt.ab, blatt.meta.get("uv"), blatt.name, abgeleitet=ab_nummern.ist_abgeleitet(blatt.pfad),
                          zusatz=_zusatz(teil))


def _zusatz(teil: str) -> str:
    import individuelle_uebung
    return individuelle_uebung.ZUSATZ if teil == "uebung" else ""


def exportname_datei(pfad, teil: str = "haupt") -> str:
    """Exportname für eine Quelldatei (YAML-Kopf lesen); für tools/export.sh."""
    pfad = Path(pfad)
    import ab_nummern
    m = re.match(r"^---\n(.*?)\n---\n", ab_nummern.quelltext(pfad), re.S)
    kopf = yaml.safe_load(m.group(1)) if m else None
    kopf = kopf if isinstance(kopf, dict) else {}
    return exportname_aus(kopf.get("ab"), kopf.get("uv"), pfad.stem, abgeleitet=ab_nummern.ist_abgeleitet(pfad),
                          zusatz=_zusatz(teil))


def doppelte_exportnamen(blaetter) -> list[str]:
    """Meldungen, wenn zwei Blätter denselben Exportnamen bekommen (sie überschrieben sich)."""
    nach: dict[str, list] = {}
    for b in blaetter:
        for t in teile(b):
            nach.setdefault(exportname(b, t).lower(), []).append(b.pfad.relative_to(ROOT).as_posix()
                                                                 + (" (Ü-Blatt)" if t == "uebung" else ""))
    return [f"Exportname „{n}“ mehrfach: {', '.join(v)}" for n, v in nach.items() if len(v) > 1]


# ---------------------------------------------------------------- Prüfung der Angaben

def _datum(v) -> dt.date | None:
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    try:
        return dt.date.fromisoformat(str(v).strip())
    except ValueError:
        return None


def datum_de(v) -> str:
    d = _datum(v)
    return d.strftime("%d.%m.%Y") if d else str(v)


def blatt_status(meta: dict) -> str:
    """Status des Blatts (entwurf | release-candidate | geprueft); fehlt oder unbekannt = entwurf."""
    s = meta.get("status")
    return s if s in STATUS else "entwurf"


def klp_hinweis_blatt(meta: dict) -> str:
    """Begründung, wenn das Blatt `info.klp: ausserhalb` trägt (nicht (mehr) Teil des KLP), sonst ""."""
    info = meta.get("info") if isinstance(meta.get("info"), dict) else {}
    return str(info.get("klp_hinweis") or "") if info.get("klp") == "ausserhalb" else ""


def pruefe_angaben(meta: dict) -> list[str]:
    """Fehler in `status:`, `info:`, `referenzen:` und `verlaufsplan:` eines YAML-Kopfs (leer = in Ordnung)."""
    import verlaufsplan
    fehler = verlaufsplan.pruefe(meta)
    if "status" in meta and meta["status"] not in STATUS:
        fehler.append(f"status: „{meta['status']}“ nicht erlaubt ({' | '.join(STATUS)})")
    info = meta.get("info")
    if info is not None:
        if not isinstance(info, dict):
            fehler.append("info: muss ein Abschnitt mit Schlüsseln sein")
            info = {}
        for k in info:
            if k not in ("erstellt", "ursprung", "klp", "klp_hinweis"):
                fehler.append(f"info: unbekannter Schlüssel „{k}“")
        if "klp" in info and info["klp"] != "ausserhalb":
            fehler.append(f"info.klp: „{info['klp']}“ nicht erlaubt (ausserhalb = nicht (mehr) Teil des KLP)")
        if info.get("klp") == "ausserhalb" and not str(info.get("klp_hinweis") or "").strip():
            fehler.append("info.klp_hinweis fehlt (eine Begründung in einem Satz, Pflicht bei klp: ausserhalb)")
        if "klp_hinweis" in info and "klp" not in info:
            fehler.append("info.klp_hinweis ohne info.klp: ausserhalb")
        if "erstellt" in info and not _datum(info["erstellt"]):
            fehler.append(f"info.erstellt: kein gültiges Datum (JJJJ-MM-TT): {info['erstellt']!r}")
        u = info.get("ursprung")
        if u is not None:
            if not isinstance(u, dict):
                fehler.append("info.ursprung: muss ein Abschnitt mit Schlüsseln sein")
            else:
                for k in u:
                    if k not in URSPRUNG_SCHLUESSEL:
                        fehler.append(f"info.ursprung: unbekannter Schlüssel „{k}“")
                for k in ("erstellt", "geaendert"):
                    if k in u and not _datum(u[k]):
                        fehler.append(f"info.ursprung.{k}: kein gültiges Datum (JJJJ-MM-TT): {u[k]!r}")
                if u.get("datei") and u.get("herkunft"):
                    fehler.append("info.ursprung: nur eines von datei oder herkunft angeben")
                if u.get("datei") and not (ROOT / str(u["datei"])).exists():
                    fehler.append(f"info.ursprung.datei: Datei fehlt im Repo: {u['datei']}")
                if "freigabe" in u and u["freigabe"] not in FREIGABE:
                    fehler.append(f"info.ursprung.freigabe: „{u['freigabe']}“ nicht erlaubt (offen | erteilt)")
                if u.get("herkunft"):
                    # autor und freigabe sind freiwillig: Urheber/innen stehen im Herkunftsverzeichnis,
                    # die Freigabe gilt nach Entscheidung der Lehrkraft (17.11.) als erteilt.
                    ref = str(u["herkunft"])
                    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*/[0-9a-f]{12}", ref):
                        fehler.append(f"info.ursprung.herkunft: Format <sammlung>/<id> (12 Hex-Zeichen): {ref}")
                    else:
                        # aufgelöst wird über die ID in allen herkunft/*.yaml (Sammlung nur Hinweis)
                        if not herkunft_quellen(ref):
                            fehler.append(f"info.ursprung.herkunft: {ref} nicht im Herkunftsverzeichnis "
                                          "(ID in keinem herkunft/*.yaml)")
                        else:
                            bekannt = {p["id"] for p in personen()}
                            for name, d, e in herkunft_quellen(ref):
                                for i in sorted({*_ids(e.get("urheber")), *_ids(d.get("lieferant"))} - bekannt):
                                    fehler.append(f"info.ursprung.herkunft: Person „{i}“ (herkunft/{name}.yaml) "
                                                  "fehlt in herkunft/personen.yaml")
    refs = meta.get("referenzen")
    if refs is not None:
        if not isinstance(refs, list):
            return fehler + ["referenzen: muss eine Liste sein"]
        for i, r in enumerate(refs, 1):
            wo = f"referenzen[{i}]"
            if not isinstance(r, dict):
                fehler.append(f"{wo}: muss ein Eintrag mit art, titel, url/datei sein")
                continue
            art = r.get("art")
            if art in ("loesung", "lehrkraft"):
                fehler.append(f"{wo}: art „{art}“ nicht eintragen – die Fassungen (Lösung, Für Lehrkräfte) "
                              "ergänzt der Generator")
            elif art not in ARTEN_EINGABE:
                fehler.append(f"{wo}: art „{art}“ nicht erlaubt (erlaubt: {', '.join(ARTEN_EINGABE)})")
            if not str(r.get("titel") or "").strip():
                fehler.append(f"{wo}: titel fehlt")
            for k in r:
                if k not in ("art", "titel", "url", "datei", "hinweis"):
                    fehler.append(f"{wo}: unbekannter Schlüssel „{k}“")
            url, datei = r.get("url"), r.get("datei")
            if url and datei:
                fehler.append(f"{wo}: nur eines von url oder datei angeben")
            elif not url and not datei and art != "quelle":
                # Ohne Link nur für Quellen ohne Fundstelle im Netz (z. B. Schulbuch mit Seitenzahl)
                fehler.append(f"{wo}: url oder datei angeben (ohne beides nur bei art „quelle“)")
            if url and not re.match(r"^https?://\S+$", str(url)):
                fehler.append(f"{wo}: url muss mit http:// oder https:// beginnen: {url}")
            if datei and not (ROOT / str(datei)).is_file():
                fehler.append(f"{wo}: Datei fehlt im Repo: {datei}")
    return fehler


# ---------------------------------------------------------------- Git, Seitenbilder, Word

_git_cache: dict[str, tuple[str, int] | None] = {}


def git_stand(rel: str) -> tuple[str, int] | None:
    """(Datum JJJJ-MM-TT, Unix-Zeit) des letzten Commits, der die Datei geändert hat."""
    if rel not in _git_cache:
        r = subprocess.run(["git", "log", "-1", "--format=%cs %ct", "--", rel],
                           cwd=ROOT, capture_output=True, text=True)
        t = r.stdout.split()
        _git_cache[rel] = (t[0], int(t[1])) if r.returncode == 0 and len(t) == 2 else None
    return _git_cache[rel]


def seiten(pdf: Path) -> list[dict]:
    """Seiten der PDF für den Viewer: [{nr, breite, hoehe}] (Größe in pt, gerundet; pdfinfo).
    Keine Bilddateien: die Seiten zeichnet der Browser mit pdf.js (site/static/viewer.js)."""
    if not pdf.exists():
        return []
    r = subprocess.run(["pdfinfo", "-f", "1", "-l", "100000", str(pdf)], capture_output=True, text=True, check=True)
    erg = []
    for m in re.finditer(r"^Page\s+(\d+) size:\s+([\d.]+) x ([\d.]+)", r.stdout, re.M):
        erg.append({"nr": int(m.group(1)), "breite": round(float(m.group(2))), "hoehe": round(float(m.group(3)))})
    if not erg:                                   # ältere pdfinfo ohne Seitenliste: Seitenzahl, A4
        m = re.search(r"^Pages:\s+(\d+)", r.stdout, re.M)
        erg = [{"nr": n, "breite": 595, "hoehe": 842} for n in range(1, int(m.group(1)) + 1)] if m else []
    return erg


def word(blatt, fassung, ziel: Path, teil: str = "haupt", oeffentlich: bool = False) -> Path:
    """Word-Fassung über Pandoc (gleiche Filter wie export.sh). fassung: schueler | loesung |
    lehrkraft (True/False wie früher: Lösung/Schüler); teil: haupt | uebung (Ü-Blatt der individuellen
    Übung). Deterministisch durch SOURCE_DATE_EPOCH = Commit-Zeit der Quelle (ohne Commit: 0)."""
    import individuelle_uebung
    fassung = _fassung(fassung)
    rel = blatt.pfad.relative_to(ROOT).as_posix()
    name = dateiname(blatt, fassung, teil)
    stand = git_stand(rel)
    epoche = str(stand[1]) if stand else "0"
    titel = " – ".join(x for x in (blatt_kennung(blatt, teil), anzeige_titel(blatt, teil)) if x)
    if fassung == "loesung":
        titel += " – Lösung"
    elif fassung == "lehrkraft":
        titel += " – Lösung für Lehrkräfte"
    import ab_nummern
    quelle = ab_nummern.aufgeloest_pfad(blatt.pfad)
    meta = individuelle_uebung.metadatei(blatt.pfad, teil)
    quellen = ab_nummern.quelltext(blatt.pfad).encode() + fach.filter_bytes() \
        + (KERN / "filter" / "arbeitsblatt.lua").read_bytes() + teil.encode() + meta.read_bytes()
    if oeffentlich:      # ohne interne Herkunftsangaben (filter/oeffentlich.lua)
        quellen += b"oeffentlich" + (KERN / "filter" / "oeffentlich.lua").read_bytes()
    for p in sorted((blatt.pfad.parent / "img").glob("*")) if (blatt.pfad.parent / "img").is_dir() else []:
        if p.is_file():          # Unterordner (z. B. img/projektion/ mit Folien) gehören nicht zum Blatt
            quellen += p.name.encode() + p.read_bytes()
    schluessel = hashlib.sha256(VERSION + quellen + f"{fassung}|{epoche}|{titel}".encode()).hexdigest()
    cf = CACHE / f"{schluessel}.docx"
    if not cf.exists():
        if not shutil.which("rsvg-convert"):     # sonst SVG ohne PNG-Ersatzbild (ältere Programme zeigen nichts)
            raise RuntimeError("rsvg-convert fehlt (Paket librsvg2-bin): Pandoc braucht es für das PNG-Ersatzbild der SVG in Word")
        CACHE.mkdir(parents=True, exist_ok=True)
        cmd = ["pandoc", str(quelle), "--from", "markdown", "--to", "docx",
               *fach.filter_argumente(relativ=True), "--lua-filter", str(KERN / "filter" / "arbeitsblatt.lua"),
               "--metadata", f"title={titel}",
               "--resource-path", f"{blatt.pfad.parent.relative_to(ROOT).as_posix()}:{KERN / 'styles'}:.",
               "-o", str(cf)]
        cmd[4:4] = ["-M", f"fassung={fassung}", "-M", f"blatt_teil={teil}", "--metadata-file", str(meta)]
        if oeffentlich:
            cmd[4:4] = ["--lua-filter", str(KERN / "filter" / "oeffentlich.lua")]
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                           env={**os.environ, "SOURCE_DATE_EPOCH": epoche})
        if r.returncode != 0:
            raise RuntimeError(f"Pandoc (docx) für {rel}: {r.stderr.strip()}")
    (ziel / "dateien").mkdir(parents=True, exist_ok=True)
    aus = ziel / "dateien" / f"{name}.docx"
    shutil.copyfile(cf, aus)
    return aus


# ---------------------------------------------------------------- Inhalte der Seitenleiste

HINWEIS_UEBUNG = {
    "uebung": "Aufgaben der individuellen Übung auf einem eigenen Blatt, freiwillig",
    "haupt": "Arbeitsblatt mit Erarbeitung, Basisübung und Selbsteinschätzung",
}

HINWEIS_FASSUNG = {
    "schueler": "Fassung ohne Lösungen",
    "loesung": "Lösung bzw. Erwartungshorizont, zum Weitergeben an die Lernenden (Selbstkontrolle)",
    "lehrkraft": "Lösung mit den gelben Hinweiskästen für die Lehrkraft – nicht an die Lernenden",
}


def _referenzen(blatt, fassung, ziel: Path, vorhanden: list[str] | None = None, teil: str = "haupt") -> list[dict]:
    """Gruppen [{art, titel, eintraege, leer}] in der Reihenfolge von ARTEN. Die erste Gruppe
    verweist auf die anderen Fassungen (vorhanden: Fassungen des Blatts, Standard fassungen()).
    Gruppe „uebung“ (nur bei individueller Übung): auf dem Hauptblatt die Fassungen des Ü-Blatts, auf dem Ü-Blatt
    die des Hauptblatts (Lehrkraft-Fassung nur von einer Lehrkraft-Seite aus)."""
    fassung = _fassung(fassung)
    vorhanden = vorhanden if vorhanden is not None else fassungen(blatt, teil)
    gruppen = {a: [] for a in ARTEN}
    namen = {"schueler": "Schülerfassung", "loesung": "Lösung", "lehrkraft": "Für Lehrkräfte"}
    for f in vorhanden:
        if f == fassung:
            continue
        gruppen["loesung"].append({"titel": f"{namen[f]} {blatt_kennung(blatt, teil)}".strip(),
                                   "href": f"{dateiname(blatt, f, teil)}.html", "extern": False, "hinweis": HINWEIS_FASSUNG[f]})
    anderer = "uebung" if teil == "haupt" else "haupt"
    andere = fassungen(blatt, anderer)
    for f in andere if andere and (anderer == "haupt" or "uebung" in teile(blatt)) else []:
        if f == "lehrkraft" and fassung != "lehrkraft":
            continue
        art = "Ü-Blatt" if anderer == "uebung" else "Arbeitsblatt"
        gruppen["uebung"].append({"titel": f"{art} {blatt_kennung(blatt, anderer)}, {namen[f]}".strip(),
                                  "href": f"{dateiname(blatt, f, anderer)}.html", "extern": False,
                                  "hinweis": HINWEIS_UEBUNG[anderer] if f == "schueler" else ""})
    if teil == "haupt":
        gruppen["gefaehrdungsbeurteilung"].extend(gbu_referenzen(blatt, ziel))
    refs = blatt.meta.get("referenzen")
    for r in refs if isinstance(refs, list) else []:
        if not isinstance(r, dict) or r.get("art") not in ARTEN_EINGABE or not r.get("titel"):
            continue          # ungültig: meldet tools/pruefe_dokumente.py
        e = {"titel": str(r["titel"]), "hinweis": str(r.get("hinweis") or ""), "href": "", "extern": False,
             "ort": ""}
        if r.get("url"):
            e["href"], e["extern"] = str(r["url"]), True
            m = re.match(r"^https?://([^/]+)", e["href"])
            e["ort"] = m.group(1) if m else ""
        elif r.get("datei"):
            quelle = ROOT / str(r["datei"])
            if quelle.is_file() and quelle.suffix.lower() in DATEI_KOPIE:
                (ziel / "dateien").mkdir(parents=True, exist_ok=True)
                dname = f"{exportname(blatt)}-{quelle.name}"
                shutil.copyfile(quelle, ziel / "dateien" / dname)
                e["href"], e["extern"] = f"dateien/{dname}", True
            e["ort"] = f"Datei im Repo: {r['datei']}" if not e["href"] else ""
        gruppen[r["art"]].append(e)
    erg = []
    for art, titel in ARTEN.items():
        if art in ("sonstiges", "uebung") and not gruppen[art]:
            continue
        if art == "uebung" and teil == "uebung":
            titel = "Zum Arbeitsblatt"
        if art == "loesung" and fassung != "schueler":
            titel = "Weitere Fassungen"
        erg.append({"art": art, "titel": titel, "eintraege": gruppen[art]})
    return erg


def _uv_name(rel: str) -> str:
    """„Q2 GK, UV 8: Titel“ aus dem YAML-Kopf der UV-Datei, sonst der Pfad."""
    p = ROOT / rel
    if p.is_file():
        m = re.match(r"^---\n(.*?)\n---\n", p.read_text(encoding="utf-8"), re.S)
        kopf = yaml.safe_load(m.group(1)) if m else None
        if isinstance(kopf, dict) and kopf.get("titel"):
            stufe = " ".join(str(kopf[k]) for k in ("stufe", "kurs") if kopf.get(k))
            return f"{stufe}, UV {kopf.get('uv', '?')}: {kopf['titel']}".lstrip(", ")
    return rel


def _info_blatt(blatt, fassung, seiten: int, teil: str = "haupt", oeffentlich: bool = False) -> list[dict]:
    fassung = _fassung(fassung)
    rel = blatt.pfad.relative_to(ROOT).as_posix()
    info = blatt.meta.get("info") if isinstance(blatt.meta.get("info"), dict) else {}
    stand = git_stand(rel)
    zeilen = [("Fassung", {"schueler": "Schülerfassung",
                           "loesung": "Lösung (für die Lernenden, ohne Hinweise für die Lehrkraft)",
                           "lehrkraft": "Für Lehrkräfte (Lösung mit Hinweisen für die Lehrkraft)"}[fassung])]
    if blatt.ab:
        k = blatt_kennung(blatt, teil)
        kurz = blatt.ab + (_zusatz(teil) if teil == "uebung" else "")
        zeilen.append(("Nummer", k if k == kurz else f"{k} (im UV: {kurz})"))
    if teil == "uebung":
        zeilen.append(("Teil", f"Individuelle Übung (freiwillig), eigenes Blatt zu {blatt_kennung(blatt) or blatt.ab or blatt.titel}; "
                               "Aufgabennummern wie im Arbeitsblatt"))
    if blatt.stunden:
        zeilen.append(("Stunden", blatt.stunden))
    if blatt.meta.get("uv"):
        zeilen.append(("Unterrichtsvorhaben", _uv_name(str(blatt.meta["uv"]))))
    if seiten:
        zeilen.append(("Seiten", str(seiten)))
    zeilen.append(("Erstellt", datum_de(info["erstellt"]) if info.get("erstellt") else "nicht angegeben"))
    zeilen.append(("Letzte Änderung", f"{datum_de(stand[0])} (Commit der Quelle)" if stand else "noch nicht eingecheckt"))
    zeilen.append(("Quelle im Repo", rel))
    gruppen = [{"titel": "Dieses Dokument", "zeilen": zeilen}]
    if oeffentlich:
        return gruppen
    u = info.get("ursprung") if isinstance(info.get("ursprung"), dict) else None
    uz = ursprung_zeilen(u) if u else []
    gruppen.append({"titel": "Ursprüngliches Material", "zeilen": uz,
                    "hinweis": "Dieses Blatt ist ein Nachbau bzw. eine überarbeitete Kopie." if uz else ""})
    return gruppen


def _sammlung_anzeige(name: str, daten: dict) -> str:
    w = personen_mod.anzeige_wurzel(daten["wurzel"], personen()) if daten.get("wurzel") else ""
    return f"{name} ({w})" if w else name


def _namen(ids: list[str]) -> list[str]:
    """Anzeigenamen zu Personen-IDs (ohne Doppelte); IDs ohne Eintrag in der Liste werden nicht
    angezeigt (meldet pruefe_herkunft)."""
    erg = []
    for i in ids:
        n = personen_mod.anzeigename(i, personen())
        if n and n not in erg:
            erg.append(n)
    return erg


def _gruppe_zeile(liste) -> str:
    """„N: Dateiname (Wert; Lieferant/in), …“ zu einer Liste `{id: <sammlung>/<id>, wert}` aus dem
    Herkunftsverzeichnis (nur Dateinamen, keine Pfade; Lieferant/innen aus allen Sammlungen mit der ID)."""
    teile = []
    for t in liste:
        if not isinstance(t, dict) or not t.get("id"):
            continue
        quellen = herkunft_quellen(str(t["id"]))
        name = Path(str(quellen[0][2].get("pfad", ""))).name if quellen else "(Eintrag fehlt)"
        lief = []
        for _, d, _ in quellen:
            lief += [n for n in _namen(_ids(d.get("lieferant"))) if n not in lief]
        zusatz = [f"{float(t['wert']):.2f}".replace(".", ",")] if isinstance(t.get("wert"), (int, float)) else []
        teile.append(f"{name} ({'; '.join(zusatz + lief)})" if zusatz + lief else name)
    return f"{len(teile)}: " + ", ".join(teile)


def ursprung_zeilen(u: dict) -> list[tuple[str, str]]:
    """Zeilen „Ursprüngliches Material“: aus dem YAML-Kopf, bei `herkunft` ergänzt um Sammlung(en),
    Originaldatei, Urheber/in, Lieferant/in, Datum und Prüfsumme aus allen Herkunftsverzeichnissen
    mit derselben ID (nie erfunden; Namen nur aus herkunft/personen.yaml)."""
    z: list[tuple[str, str]] = []
    if u.get("herkunft"):
        quellen = herkunft_quellen(str(u["herkunft"]))
        sammlung = str(u["herkunft"]).split("/")[0]
        e = quellen[0][2] if quellen else None
        if quellen:
            z.append(("Sammlung", "; ".join(_sammlung_anzeige(n, d) for n, d, _ in quellen)))
            z.append(("Originaldatei", Path(str(e.get("pfad", ""))).name))
        else:
            z.append(("Sammlung", f"{sammlung} (Eintrag fehlt im Herkunftsverzeichnis)"))
        office = (e or {}).get("office") or {}
        # sicher, wenn in irgendeiner Sammlung echt erkannt; sonst „vermutlich“ (Duplikat-Annahme)
        sicher = {i for _, _, x in quellen if x.get("urheber_quelle") != "annahme-duplikat"
                  for i in _ids(x.get("urheber"))}
        ids = list(dict.fromkeys(i for _, _, x in quellen for i in _ids(x.get("urheber"))))
        urheber = _namen(ids)
        anzeige = [n if i in sicher else f"{n} (vermutlich)"
                   for i in ids if (n := personen_mod.anzeigename(i, personen()))]
        if anzeige:
            z.append(("Urheber/in", ", ".join(anzeige)))
        # von Hand im Blatt (nie aus Office-Metadaten); nur, wenn nicht schon als Urheber/in genannt
        if u.get("autor") and personen_mod.norm(u["autor"]) not in {personen_mod.norm(n) for n in urheber}:
            z.append(("Autor/in", str(u["autor"])))
        lieferant: list[str] = []
        for _, d, _ in quellen:
            for n in _namen(_ids(d.get("lieferant"))):
                if n not in lieferant:
                    lieferant.append(n)
        if lieferant:
            z.append(("Lieferant/in", ", ".join(lieferant)))
        for schluessel, titel in (("dubletten", "Dubletten in der Sammlung"),
                                  ("aehnlich", "Ähnliche Fassungen in der Sammlung")):
            liste = next((x[schluessel] for _, _, x in quellen
                          if isinstance(x.get(schluessel), list) and x[schluessel]), None)
            if liste:
                z.append((titel, _gruppe_zeile(liste)))
        datum = u.get("geaendert") or office.get("geaendert") or (e or {}).get("geaendert")
        if datum:
            z.append(("Stand des Originals", datum_de(str(datum)[:10])))
        if e and e.get("sha256"):
            z.append(("Prüfsumme", f"sha256 {e['sha256'][:12]}…"))
    else:
        for k, t in (("datei", "Datei"), ("autor", "Autor/in")):
            if u.get(k):
                z.append((t, str(u[k])))
    for k, t in (("erstellt", "Erstellt"), ("geaendert", "Geändert")):
        if u.get(k) and not u.get("herkunft"):
            z.append((t, datum_de(u[k])))
    if u.get("aenderung"):
        z.append(("Änderung", str(u["aenderung"])))
    wert, grund = freigabe(u)
    if wert == "erteilt":
        z.append(("Freigabe", f"erteilt ({grund})" if grund else "erteilt"))
    elif wert == NUR_VORBILD:
        z.append(("Freigabe", "nur Vorbild (kein Wortlaut, keine Abbildungen übernehmen)"))
    elif wert:
        z.append(("Freigabe", "offen (vor dem Weitergeben klären)"))
    return z


# ---------------------------------------------------------------- Seiten schreiben

def _schreibe(env, ziel: Path, name: str, **ctx) -> Path:
    html = env.get_template("viewer.html").render(**ctx)
    p = ziel / f"{name}.html"
    p.write_text(html, encoding="utf-8")
    return p


def baue_dokumente(blaetter, material_dir: Path, ziel_dir: Path, env, oeffentlich: bool = False) -> dict:
    """Viewer-Seiten aller Arbeitsblätter (alle Fassungen, siehe fassungen()) nach ziel_dir.
    oeffentlich: ohne die Gruppe „Ursprüngliches Material“ (Herkunft, Personen; tools/oeffentlich.py).
    Leert ziel_dir vorher (Word-Dateien kommen aus dem Zwischenspeicher).
    Das Menü „Exportieren“ jeder Seite bietet PDF und Word aller Fassungen des Blatts."""
    import pdf_kurzlinks
    if ziel_dir.exists():
        shutil.rmtree(ziel_dir)
    ziel_dir.mkdir(parents=True)
    anzahl = 0
    for b in blaetter:
        for fehler in pruefe_angaben(b.meta) + herkunft_hinweise(b.meta):
            print(f"  Hinweis {b.pfad.relative_to(ROOT).as_posix()}: {fehler}")
        for teil in teile(b):        # Hauptblatt und ggf. Ü-Blatt der individuellen Übung
            vorhanden = fassungen(b, teil)
            export = []
            for f in vorhanden:
                name = dateiname(b, f, teil)
                pdf = material_dir / f"{name}.pdf"
                docx = word(b, f, ziel_dir, teil, oeffentlich)
                export.append({"fassung": f, "titel": FASSUNGEN[f][1], "name": name, "pdf_datei": pdf,
                               "pdf": f"../{material_dir.name}/{name}.pdf" if pdf.exists() else "",
                               "docx": {"pfad": f"dateien/{docx.name}", "name": docx.name}})
            for e in export:
                f, name = e["fassung"], e["name"]
                seitenliste = seiten(e["pdf_datei"])
                zusatz = {"schueler": "", "loesung": "Lösung", "lehrkraft": "Für Lehrkräfte"}[f]
                _schreibe(env, ziel_dir, name,
                          titel=anzeige_titel(b, teil), kennung=" · ".join(x for x in (blatt_kennung(b, teil), zusatz) if x),
                          kurz=b.ab + (_zusatz(teil) if b.ab and teil == "uebung" else ""),
                          status=blatt_status(b.meta), status_kurz=STATUS[blatt_status(b.meta)][0],
                          status_titel=STATUS[blatt_status(b.meta)][1],
                          klp_hinweis=klp_hinweis_blatt(b.meta),
                          fassung=f, seiten=seitenliste, pdf=e["pdf"], docx=e["docx"],
                          kurzlink=pdf_kurzlinks.fuer_viewer(b.pfad, f, teil, blatt_kennung(b, teil), anzeige_titel(b, teil),
                                                             oeffentlich) if e["pdf"] else None,
                          fassungen=[{**x, "aktuell": x is e} for x in export],
                          referenzen=_referenzen(b, f, ziel_dir, vorhanden, teil),
                          info=_info_blatt(b, f, len(seitenliste), teil, oeffentlich), leer=LEER)
                anzahl += 1
    return {"dokumente": anzahl, **_zaehle(ziel_dir)}


def _zaehle(ordner: Path) -> dict:
    dateien = [p for p in ordner.rglob("*") if p.is_file()]
    return {"dateien": len(dateien), "bytes": sum(p.stat().st_size for p in dateien)}


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--exportname":
        print(exportname_datei(sys.argv[2]))      # für tools/export.sh
    else:
        sys.exit("Aufruf: python3 tools/dokumente.py --exportname <Blatt.md>")
