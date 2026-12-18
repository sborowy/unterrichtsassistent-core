#!/usr/bin/env python3
"""material_inventar.py – Herkunftsverzeichnis einer Materialsammlung (nur lesen).

Aufruf (Repo-Wurzel, auf dem Material-Rechner):

    python3 tools/material_inventar.py /srv/material/12_Q1_Q2_Must [--name q1q2-must] \
        [--out herkunft/q1q2-must.yaml] [--ausschluss herkunft/ausschluss.yaml] \
        [--cache /srv/arbeit/inventar-cache.json] [--personen herkunft/personen.yaml]

Läuft den Ordner nur lesend durch (öffnet Dateien nur zum Lesen, ändert nichts) und schreibt
das Herkunftsverzeichnis (Format: docs/datenformate.md, Abschnitt 8):
- je Inhalt ein Eintrag: id (erste 12 Hex-Zeichen von sha256), Pfad(e), Typ, Größe, Änderungszeit
  der Datei, sha256; bei Office-Dateien (docx, pptx, xlsx) erstellt, geändert, Titel,
  Seiten-/Folienzahl (aus docProps, ohne die Datei zu rendern). Der Titel wird unverändert
  aus der Datei übernommen.
- Urheber/in (`urheber: [<id>]`, `urheber_quelle: kopfzeile|metadaten`): Kopf-/Fußzeilen, erste
  Seite, Folienmaster und die Metadaten dc:creator/cp:lastModifiedBy werden NUR mit der
  Positivliste herkunft/personen.yaml verglichen (tools/personen.py). Geschrieben werden nur IDs
  von Personen der Liste; alle anderen Namen (z. B. von Schüler:innen) werden verworfen, nie
  gespeichert oder ausgegeben.
- Lieferant/in: Ordnerkürzel am Ende des Sammlungsordners, z. B. „12_Q1_Q2_Must“ →
  `lieferant: muster` (ohne bekanntes Kürzel: keine Angabe).
- Danach zweiter Durchgang über alle herkunft/*.yaml (tools/herkunft_urheber.py):
  `urheber_quelle: annahme-duplikat` für Duplikate/namensgleiche Dateien von Material aus
  Sammlungen einer Person mit `urheber_bei_duplikat: true`.
- `freigabe_standard: erteilt` (Entscheidung der Lehrkraft 17.11.: Zustimmung der Kolleg:innen
  liegt für alle Dateien auf dem NAS vor).
- Duplikate (gleicher Inhalt, sha256) sind EIN Eintrag mit mehreren Pfaden.
- Textabdruck (docx, pptx; tools/aehnlichkeit.py): Text (docx inkl. Tabellen, pptx inkl. Notizen)
  wird normalisiert und zu einem MinHash-Abdruck (`textabdruck`, Hex) samt Wortzahl (`woerter`)
  verdichtet; gespeichert wird NUR der Abdruck, nie Text oder lesbare Bruchstücke. Unter 30 Wörtern
  und ohne Text: kein Abdruck. Fehler beim Lesen: kein Abdruck (nie Inhalte oder Meldungen mit
  Text ausgeben). Aus dem Abdruck bestimmt der zweite Durchgang `dubletten` und `aehnlich`.
- Ähnliche Namen („Kopie“, „(alt)“, „copy“, „(2)“) werden als `namensgleich` verknüpft.
- Ausgeschlossene Ordner/Dateien (Muster in herkunft/ausschluss.yaml, z. B. SuS, Facharbeit)
  werden nicht geöffnet und nicht aufgeführt, nur gezählt. Systemdateien (.DS_Store …) ebenso.
Ausgabe sortiert, ohne Zeitpunkt des Laufs: gleiche Dateien → gleiche Ausgabe (diff-freundlich).
Deterministisch, ohne KI. Pfade werden in Unicode-NFC geschrieben (macOS liefert oft NFD).
"""
from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import hashlib
import json
import os
import re
import sys
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aehnlichkeit import abdruck as _abdruck, woerter as _woerter  # noqa: E402
from personen import (FREIGABE_GRUND, FREIGABE_STANDARD, Abgleich,  # noqa: E402
                      lade_personen, lieferant_aus_ordner, sammlung_aus_ordner, urheber_ooxml)

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
AUSSCHLUSS_STANDARD = ROOT / "herkunft" / "ausschluss.yaml"
SYSTEM = {".ds_store", "thumbs.db", "desktop.ini", ".localized"}
OOXML = {"docx", "docm", "dotx", "pptx", "pptm", "potx", "xlsx", "xlsm"}
ABDRUCK_TYPEN = {"docx", "pptx"}      # Textabdruck (xlsx, docm, … und alte Formate: keiner)
ABDRUCK_CACHE = "|ta1"                # Zusatz zum Cache-Schlüssel; bei neuem Verfahren hochzählen
VIDEO = {"mp4", "m4v", "mov", "avi", "mkv", "wmv", "webm", "mpg", "mpeg", "3gp"}
# Kennzeichen für Kopien/alte Fassungen im Datei- oder Ordnernamen
KENNZEICHEN = [
    ("kopie", re.compile(r"(?i)(?:^|[\s_\-(])(kopie|copy)(?:\s*\(?\d+\)?)?(?=$|[\s_\-)])")),
    ("alt", re.compile(r"(?i)\(alt\)|(?:^|[\s_\-])alt(?=$|[\s_\-])")),
    ("nummer", re.compile(r"\s\(\d+\)\s*$")),     # auch „Name (2) .docx“ (Leerzeichen vor der Endung)
]
NS = {
    "cp": "http://schemas.openxmlformats.org/package/2006/metadata/core-properties",
    "dc": "http://purl.org/dc/elements/1.1/",
    "dcterms": "http://purl.org/dc/terms/",
    "ep": "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties",
}


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def kurz_id(sha: str) -> str:
    return sha[:12]


# ---------------------------------------------------------------- Ausschluss

def lade_ausschluss(pfad: Path | None) -> list[str]:
    """Muster aus herkunft/ausschluss.yaml (Schlüssel `muster`)."""
    p = pfad or AUSSCHLUSS_STANDARD
    if not p.is_file():
        return []
    daten = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return [str(m) for m in daten.get("muster") or []]


def ausgeschlossen(teile: list[str], muster: list[str]) -> str | None:
    """Erstes passendes Muster für einen Pfad (Liste der Namen), sonst None.
    Muster ohne * ? [ : Teilzeichenfolge eines Namens; mit: Glob auf einen Namen.
    Groß-/Kleinschreibung egal."""
    for name in teile:
        n = nfc(name).casefold()
        for m in muster:
            mm = nfc(m).casefold()
            if any(c in mm for c in "*?["):
                if fnmatch.fnmatchcase(n, mm):
                    return m
            elif mm in n:
                return m
    return None


def systemdatei(name: str) -> bool:
    n = name.casefold()
    return n in SYSTEM or n.startswith("._") or n.startswith("~$") or n.startswith(".~lock.")


# ---------------------------------------------------------------- Dateien lesen

def sha256_datei(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _datum(s: str | None) -> str | None:
    if not s:
        return None
    s = s.strip()
    try:
        d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return s
    if d.tzinfo:
        d = d.astimezone(dt.timezone.utc).replace(tzinfo=None)
    return d.strftime("%Y-%m-%dT%H:%M:%S")


def office_angaben(p: Path) -> dict:
    """Kerneigenschaften einer OOXML-Datei (docProps/core.xml, app.xml)."""
    erg: dict = {}
    try:
        with zipfile.ZipFile(p) as z:
            namen = set(z.namelist())
            if "docProps/core.xml" in namen:
                core = ET.fromstring(z.read("docProps/core.xml"))
                for schluessel, xp in (("titel", "dc:title"),):
                    e = core.find(xp, NS)
                    if e is not None and (e.text or "").strip():
                        erg[schluessel] = nfc(e.text.strip())
                for schluessel, xp in (("erstellt", "dcterms:created"), ("geaendert", "dcterms:modified")):
                    e = core.find(xp, NS)
                    if e is not None and (e.text or "").strip():
                        erg[schluessel] = _datum(e.text)
            if "docProps/app.xml" in namen:
                app = ET.fromstring(z.read("docProps/app.xml"))
                for schluessel, xp in (("seiten", "ep:Pages"), ("folien", "ep:Slides")):
                    e = app.find(xp, NS)
                    if e is not None and (e.text or "").strip().isdigit() and int(e.text) > 0:
                        erg[schluessel] = int(e.text)
            if "folien" not in erg and any(n.startswith("ppt/slides/slide") for n in namen):
                erg["folien"] = sum(1 for n in namen if re.match(r"ppt/slides/slide\d+\.xml$", n))
    except (zipfile.BadZipFile, ET.ParseError, KeyError, OSError) as e:
        erg["fehler"] = f"nicht lesbar: {type(e).__name__}"
    # feste Reihenfolge der Schlüssel
    reihenfolge = ["titel", "erstellt", "geaendert", "seiten", "folien", "fehler"]
    return {k: erg[k] for k in reihenfolge if k in erg}


XML_MAX = 64 << 20          # größere XML-Teile werden nicht gelesen (kein Abdruck)


def _xml_text(z: zipfile.ZipFile, name: str, absatz: str, text: str, umbruch: tuple[str, ...] = ()) -> list[str]:
    """Absatztexte eines XML-Teils: je Element `absatz` die Texte der Elemente `text` (und
    Tabulatoren/Umbrüche als Leerzeichen), in Dokumentreihenfolge. Nur lesen, nichts ausgeben."""
    info = z.getinfo(name)
    if info.file_size > XML_MAX:
        raise ValueError("zu groß")
    wurzel = ET.fromstring(z.read(name))
    erg = []
    for par in wurzel.iter(absatz):
        erg.append("".join(" " if e.tag in umbruch else (e.text or "")
                           for e in par.iter() if e.tag == text or e.tag in umbruch))
    return erg


def _docx_text(p: Path) -> str:
    """Text eines docx in Dokumentreihenfolge (Absätze, Tabellen, Textfelder); ohne Kopf-/Fußzeilen.
    Liest nur word/document.xml (ohne Bilder zu laden: schneller als python-docx)."""
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(p) as z:
        return "\n".join(_xml_text(z, "word/document.xml", w + "p", w + "t", (w + "tab", w + "br")))


def _pptx_text(p: Path) -> str:
    """Text eines pptx: Folien (Formen, Gruppen, Tabellen) und Notizen, nach Foliennummer sortiert."""
    a = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    with zipfile.ZipFile(p) as z:
        def nummer(n: str) -> int:
            return int(re.search(r"(\d+)\.xml$", n).group(1))
        folien = sorted((n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)), key=nummer)
        notizen = sorted((n for n in z.namelist() if re.fullmatch(r"ppt/notesSlides/notesSlide\d+\.xml", n)), key=nummer)
        teile = []
        for n in [*folien, *notizen]:
            teile += _xml_text(z, n, a + "p", a + "t", (a + "br",))
        return "\n".join(teile)


def text_abdruck(p: Path, typ: str) -> tuple[str, int] | None:
    """(Textabdruck, Wortzahl) einer docx/pptx-Datei oder None (anderer Typ, zu kurz, nicht lesbar).
    Der Text bleibt im Speicher; bei Fehlern wird nichts ausgegeben (keine Inhalte in Meldungen)."""
    if typ not in ABDRUCK_TYPEN:
        return None
    try:
        text = _docx_text(p) if typ == "docx" else _pptx_text(p)
        return _abdruck(_woerter(text))
    except Exception:           # noqa: BLE001 – beliebige Lesefehler: kein Abdruck, keine Meldung mit Inhalt
        return None


def kennzeichen(teile: list[str]) -> list[str]:
    """Kennzeichen (kopie, alt) aus Datei- und Ordnernamen."""
    k = set()
    for i, name in enumerate(teile):
        stamm = Path(name).stem if i == len(teile) - 1 else name
        for art, rx in KENNZEICHEN:
            if rx.search(stamm):
                k.add("kopie" if art == "nummer" else art)
    return sorted(k)


def name_schluessel(dateiname: str) -> str:
    """Dateiname ohne Kennzeichen, für die Suche nach ähnlichen Dateien."""
    p = Path(nfc(dateiname))
    stamm = p.stem
    stamm = re.sub(r"(?i)[\s_\-]*(kopie|copy)(\s*\(?\d+\)?)?\s*$", "", stamm)
    stamm = re.sub(r"(?i)[\s_\-]*\(alt\)|[\s_\-]+alt$", "", stamm)
    stamm = re.sub(r"\s\(\d+\)\s*$", "", stamm)
    stamm = re.sub(r"[\s_\-]+", " ", stamm).strip().casefold()
    return f"{stamm}.{p.suffix.lower().lstrip('.')}"


# ---------------------------------------------------------------- Inventar

# Schlüssel eines Eintrags in fester Reihenfolge
REIHENFOLGE = ["id", "pfad", "weitere_pfade", "typ", "art", "bytes", "geaendert", "sha256",
               "woerter", "textabdruck", "kennzeichen", "namensgleich", "dubletten", "aehnlich",
               "urheber", "urheber_quelle", "aehnlich_zu", "aehnlichkeit", "office"]

def inventar(wurzel: Path, sammlung: str, muster: list[str], cache: dict | None = None,
             personen: list[dict] | None = None, freigabe_standard: str = FREIGABE_STANDARD) -> dict:
    wurzel = wurzel.resolve()
    if not wurzel.is_dir():
        raise SystemExit(f"Kein Ordner: {wurzel}")
    abgleich = Abgleich(personen or [])
    funde: dict[str, dict] = {}       # sha256 -> Eintrag
    aus_dateien = aus_ordner = aus_bytes = system = 0
    treffer_muster: dict[str, int] = {}
    typen: dict[str, int] = {}
    gesamt_bytes = 0
    for ordner, unter, dateien in os.walk(wurzel, followlinks=False):
        rel_ordner = Path(ordner).relative_to(wurzel)
        # ausgeschlossene Ordner nicht betreten (Inhalt nur zählen, nicht öffnen)
        behalten = []
        for u in sorted(unter):
            m = ausgeschlossen([*rel_ordner.parts, u], muster)
            if m:
                aus_ordner += 1
                treffer_muster[m] = treffer_muster.get(m, 0) + 1
                for _o, _u, ds in os.walk(Path(ordner) / u):
                    for d in ds:
                        aus_dateien += 1
                        try:
                            aus_bytes += (Path(_o) / d).lstat().st_size
                        except OSError:
                            pass
            else:
                behalten.append(u)
        unter[:] = behalten
        for d in sorted(dateien):
            p = Path(ordner) / d
            if p.is_symlink() or not p.is_file():
                continue
            if systemdatei(d):
                system += 1
                continue
            teile = [*rel_ordner.parts, d]
            m = ausgeschlossen(teile, muster)
            st = p.stat()
            if m:
                aus_dateien += 1
                aus_bytes += st.st_size
                treffer_muster[m] = treffer_muster.get(m, 0) + 1
                continue
            rel = nfc(Path(*teile).as_posix())
            schl = f"{rel}|{st.st_size}|{int(st.st_mtime)}"
            sha = (cache or {}).get(schl) or sha256_datei(p)
            if cache is not None:
                cache[schl] = sha
            typ = p.suffix.lower().lstrip(".") or "ohne"
            typen[typ] = typen.get(typ, 0) + 1
            gesamt_bytes += st.st_size
            pfad_info = {"pfad": rel,
                         "geaendert": dt.datetime.fromtimestamp(int(st.st_mtime), dt.timezone.utc)
                         .strftime("%Y-%m-%dT%H:%M:%S"),
                         "kennzeichen": kennzeichen(teile)}
            if sha in funde:
                funde[sha]["_pfade"].append(pfad_info)
                continue
            e = {"id": kurz_id(sha), "typ": typ, "bytes": st.st_size, "sha256": sha, "_pfade": [pfad_info]}
            if typ in OOXML:
                e["office"] = office_angaben(p)
                e["urheber"], e["urheber_quelle"] = urheber_ooxml(p, abgleich)
                if typ in ABDRUCK_TYPEN:
                    ta = None
                    zk = schl + ABDRUCK_CACHE
                    if cache is not None and isinstance(cache.get(zk), str):
                        wert = cache[zk]                     # "<hex>:<wörter>" oder "" (kein Abdruck)
                        ta = (wert.split(":")[0], int(wert.split(":")[1])) if wert else None
                    else:
                        ta = text_abdruck(p, typ)
                        if cache is not None:
                            cache[zk] = f"{ta[0]}:{ta[1]}" if ta else ""
                    if ta:
                        e["textabdruck"], e["woerter"] = ta
            elif typ in VIDEO:
                e["art"] = "video"
            funde[sha] = e

    # Pfade je Inhalt sortieren; erster Pfad = Hauptpfad
    eintraege = []
    for e in funde.values():
        pf = sorted(e.pop("_pfade"), key=lambda x: x["pfad"])
        haupt = pf[0]
        neu = {"id": e["id"], "pfad": haupt["pfad"]}
        if len(pf) > 1:
            neu["weitere_pfade"] = [x["pfad"] for x in pf[1:]]
        neu["typ"] = e["typ"]
        if "art" in e:
            neu["art"] = e["art"]
        neu["bytes"] = e["bytes"]
        neu["geaendert"] = haupt["geaendert"]
        neu["sha256"] = e["sha256"]
        if e.get("textabdruck"):
            neu["woerter"] = e["woerter"]
            neu["textabdruck"] = e["textabdruck"]
        kz = sorted({k for x in pf for k in x["kennzeichen"]})
        if kz:
            neu["kennzeichen"] = kz
        if e.get("urheber"):
            neu["urheber"] = e["urheber"]
            neu["urheber_quelle"] = e["urheber_quelle"]
        if e.get("office"):
            neu["office"] = e["office"]
        eintraege.append(neu)
    eintraege.sort(key=lambda x: (x["pfad"], x["id"]))

    # ähnliche Namen: gleicher Namensschlüssel, mindestens einer mit Kennzeichen
    gruppen: dict[str, list[dict]] = {}
    for e in eintraege:
        gruppen.setdefault(name_schluessel(Path(e["pfad"]).name), []).append(e)
    for g in gruppen.values():
        if len(g) > 1 and any(x.get("kennzeichen") for x in g):
            for x in g:
                andere = sorted(y["id"] for y in g if y is not x)
                x["namensgleich"] = andere
    eintraege = [{k: x[k] for k in REIHENFOLGE if k in x} for x in eintraege]

    dateien_gesamt = sum(1 + len(x.get("weitere_pfade", [])) for x in eintraege)
    _, lieferant = lieferant_aus_ordner(wurzel.name, personen or [])
    return {
        "sammlung": sammlung,
        "wurzel": nfc(wurzel.name),
        **lieferant,
        "freigabe_standard": freigabe_standard,
        "erzeugt_mit": "tools/material_inventar.py",
        "ausschluss": {"muster": muster, "dateien": aus_dateien, "ordner": aus_ordner,
                       "bytes": aus_bytes,
                       "treffer": {k: treffer_muster[k] for k in sorted(treffer_muster)}},
        "zusammenfassung": {
            "dateien": dateien_gesamt,
            "inhalte": len(eintraege),
            "duplikate": dateien_gesamt - len(eintraege),
            "bytes": gesamt_bytes,
            "systemdateien": system,
            "mit_urheber": sum(1 for x in eintraege if x.get("urheber")),
            "mit_textabdruck": sum(1 for x in eintraege if x.get("textabdruck")),
            "typen": {k: typen[k] for k in sorted(typen)},
        },
        "dateien": eintraege,
    }


class _Dumper(yaml.SafeDumper):
    pass


def _str(d, s):
    return d.represent_scalar("tag:yaml.org,2002:str", s)


_Dumper.add_representer(str, _str)


def als_yaml(daten: dict) -> str:
    kopf = ("# Herkunftsverzeichnis – erzeugt von tools/material_inventar.py, nicht von Hand ändern.\n"
            "# Format: docs/datenformate.md, Abschnitt 8. Rohdateien liegen NICHT im Repo.\n")
    text = yaml.dump(daten, Dumper=_Dumper, sort_keys=False, allow_unicode=True,
                     width=10_000, default_flow_style=False)
    if daten.get("freigabe_standard") == FREIGABE_STANDARD:
        text = text.replace(f"\nfreigabe_standard: {FREIGABE_STANDARD}\n",
                            f"\nfreigabe_standard: {FREIGABE_STANDARD}  # {FREIGABE_GRUND}: Zustimmung der "
                            "Kolleg:innen liegt für alle Dateien auf dem NAS vor (nicht: Schülerdaten)\n", 1)
    return kopf + text


def lade_verzeichnis(pfad: Path) -> dict:
    return yaml.safe_load(pfad.read_text(encoding="utf-8")) or {}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Herkunftsverzeichnis einer Materialsammlung (nur lesen)")
    ap.add_argument("ordner", help="Wurzel der Sammlung, z. B. /srv/material/12_Q1_Q2")
    ap.add_argument("--name", "--sammlung", dest="sammlung",
                    help="Name der Sammlung (Kleinbuchstaben, Ziffern, - _). Standard: aus dem Ordnernamen, "
                         "z. B. 12_Q1_Q2_Must → q1q2-must")
    ap.add_argument("--out", help="Ausgabe (Standard: herkunft/<sammlung>.yaml)")
    ap.add_argument("--ausschluss", help="Musterdatei (Standard: herkunft/ausschluss.yaml)")
    ap.add_argument("--cache", help="Zwischenspeicher für Prüfsummen (JSON, im Arbeitsordner)")
    ap.add_argument("--personen", help="Positivliste (Standard: herkunft/personen.yaml)")
    ap.add_argument("--freigabe-standard", choices=("erteilt", "offen"), default=FREIGABE_STANDARD,
                    help=f"Freigabe für die ganze Sammlung (Standard: erteilt, {FREIGABE_GRUND})")
    ap.add_argument("--freigabe-ordner", action="append", default=[], metavar="ORDNER/=WERT",
                    help="Freigabe für einen Ordner der Sammlung (WERT: erteilt | offen | nur-vorbild), z. B. "
                         "'Abiturklausuren/=nur-vorbild'; ohne Option werden `freigabe_ordner` und `hinweis` "
                         "einer vorhandenen Ausgabedatei übernommen")
    a = ap.parse_args(argv)
    wurzel = Path(a.ordner).resolve()
    personen = lade_personen(Path(a.personen) if a.personen else None)
    if not a.sammlung:
        a.sammlung = sammlung_aus_ordner(wurzel.name, personen)
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", a.sammlung):
        ap.error("--name: nur Kleinbuchstaben, Ziffern, - und _")
    out = Path(a.out) if a.out else ROOT / "herkunft" / f"{a.sammlung}.yaml"
    if out.resolve().is_relative_to(wurzel):
        ap.error("Die Ausgabe darf nicht im Materialordner liegen (nur lesen).")
    cache = None
    if a.cache:
        cp = Path(a.cache)
        if cp.resolve().is_relative_to(wurzel):
            ap.error("Der Zwischenspeicher darf nicht im Materialordner liegen.")
        cache = json.loads(cp.read_text(encoding="utf-8")) if cp.is_file() else {}
    muster = lade_ausschluss(Path(a.ausschluss) if a.ausschluss else None)
    daten = inventar(wurzel, a.sammlung, muster, cache, personen, a.freigabe_standard)
    alt = lade_verzeichnis(out) if out.is_file() else {}
    ordner_frg = dict(alt.get("freigabe_ordner") or {})
    for opt in a.freigabe_ordner:
        pre, sep, wert = opt.rpartition("=")
        if not sep or not pre or wert not in ("erteilt", "offen", "nur-vorbild"):
            ap.error("--freigabe-ordner: ORDNER/=erteilt|offen|nur-vorbild")
        ordner_frg[pre] = wert
    zusatz = {}
    if ordner_frg:
        zusatz["freigabe_ordner"] = {k: ordner_frg[k] for k in sorted(ordner_frg)}
    if alt.get("hinweis"):
        zusatz["hinweis"] = alt["hinweis"]
    if zusatz:     # direkt nach freigabe_standard einfügen
        daten = {k2: v2 for k, v in daten.items() for k2, v2 in
                 ([(k, v), *zusatz.items()] if k == "freigabe_standard" else [(k, v)])}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(als_yaml(daten), encoding="utf-8")
    if cache is not None:
        Path(a.cache).write_text(json.dumps(cache, sort_keys=True, ensure_ascii=False), encoding="utf-8")
    # zweiter Durchgang über alle Herkunftsverzeichnisse im selben Ordner (Duplikat-Annahme)
    from herkunft_urheber import annahmen
    geaendert = annahmen(out.parent, personen)
    daten = lade_verzeichnis(out)
    z, aus = daten["zusammenfassung"], daten["ausschluss"]
    print(f"OK {out}: {z['dateien']} Dateien ({z['inhalte']} Inhalte, {z['duplikate']} Duplikate), "
          f"{z['bytes'] / 1e6:.1f} MB; ausgeschlossen: {aus['dateien']} Dateien in {aus['ordner']} Ordnern; "
          f"Systemdateien: {z['systemdateien']}; mit Urheber/in: {z['mit_urheber']}"
          + (f"; Annahmen aktualisiert in: {', '.join(geaendert)}" if geaendert else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
