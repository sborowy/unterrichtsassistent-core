#!/usr/bin/env python3
"""personen.py – Positivliste der Personen (herkunft/personen.yaml) und Abgleich.

Gemeinsam genutzt von tools/material_inventar.py, tools/material_auszug.py und tools/dokumente.py
(Format: docs/datenformate.md, Abschnitt 8).

- Urheber/in: Kopf-/Fußzeilen, erste Seite (docx), Folienmaster/Layouts/Notizen/erste Folie (pptx)
  und die Office-Metadaten dc:creator, cp:lastModifiedBy werden NUR mit der Positivliste
  verglichen (ganzes Wort, Groß-/Kleinschreibung egal, Unicode-normalisiert). Ergebnis sind
  ausschließlich Personen-IDs. Gelesene Texte und Namen werden weder gespeichert noch
  ausgegeben – auch nicht in Fehlermeldungen: Was niemanden trifft, ist spurlos weg (es kann
  der Name einer Schülerin/eines Schülers sein).
- Lieferant/in: Ordnerkürzel am Ende des Ordnernamens der Sammlung (oberste Ebene unter
  /srv/material), z. B. „12_Q1_Q2_Must“ → muster (von der Lehrkraft vergeben, keine Schülerdaten).
  Ohne bekanntes Kürzel keine Lieferant/in (kein Raten).
Deterministisch, ohne KI.
"""
from __future__ import annotations

import re
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import yaml

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
PERSONEN_STANDARD = ROOT / "herkunft" / "personen.yaml"
# Entscheidung der Lehrkraft (17.11.): Für jede Datei auf dem NAS liegt die Zustimmung der
# Kolleg:innen vor. Betrifft nur deren Urheberschaft, NICHT den Ausschluss von Schülerdaten.
FREIGABE_STANDARD = "erteilt"
FREIGABE_GRUND = "Entscheidung der Lehrkraft 17.11."
ID_MUSTER = re.compile(r"[a-z0-9][a-z0-9_-]*")
# letztes „_<4 Buchstaben>“ (5 bei ue/ae/oe statt ü/ä/ö) am Ende des Ordnernamens
ORDNER_SUFFIX = re.compile(r"^(?P<basis>.+)_(?P<kuerzel>[^\W\d_]{4,5})$")
URHEBER_QUELLEN = ("kopfzeile", "metadaten", "annahme-duplikat")

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
CORE_NS = {"cp": "http://schemas.openxmlformats.org/package/2006/metadata/core-properties",
           "dc": "http://purl.org/dc/elements/1.1/"}
WORD = {"docx", "docm", "dotx", "dotm"}
FOLIEN = {"pptx", "pptm", "potx"}
ERSTE_SEITE_ZEICHEN = 4000      # Obergrenze, falls Word keine Seitenumbrüche gespeichert hat


def _ordner_norm(s: str) -> str:
    """Ordnerkürzel vergleichbar machen: NFC, ohne Groß-/Kleinschreibung, ü = ue usw."""
    s = unicodedata.normalize("NFC", str(s)).casefold()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    return s


def norm(s: str) -> str:
    """Für den Vergleich: Unicode NFKC, ohne Groß-/Kleinschreibung, Leerraum zusammengefasst."""
    return " ".join(unicodedata.normalize("NFKC", str(s)).casefold().split())


# ---------------------------------------------------------------- Liste laden und prüfen

def pruefe_personen(daten) -> list[str]:
    """Fehler im Format von herkunft/personen.yaml (leer = in Ordnung). Nennt nur Einträge der
    Liste selbst (von der Lehrkraft gepflegt), nie gelesene Dokumentinhalte."""
    if not isinstance(daten, dict) or not isinstance(daten.get("personen"), list):
        return ["personen.yaml: Schlüssel „personen“ mit einer Liste erwartet"]
    fehler, ids, begriffe, ordner = [], set(), {}, {}
    for i, p in enumerate(daten["personen"], 1):
        wo = f"personen[{i}]"
        if not isinstance(p, dict):
            fehler.append(f"{wo}: Eintrag mit id, name, kuerzel erwartet")
            continue
        for k in p:
            if k not in ("id", "name", "kuerzel", "ordnerkuerzel", "urheber_bei_duplikat", "hinweis", "allgemeine_woerter"):
                fehler.append(f"{wo}: unbekannter Schlüssel „{k}“")
        pid = p.get("id")
        if not isinstance(pid, str) or not ID_MUSTER.fullmatch(pid):
            fehler.append(f"{wo}: id fehlt oder ungültig (Kleinbuchstaben, Ziffern, - und _)")
        elif pid in ids:
            fehler.append(f"{wo}: id „{pid}“ doppelt")
        else:
            ids.add(pid)
        if not str(p.get("name") or "").strip():
            fehler.append(f"{wo}: name fehlt")
        kz = p.get("kuerzel", [])
        if not isinstance(kz, list) or not all(isinstance(k, str) and k.strip() for k in kz):
            fehler.append(f"{wo}: kuerzel muss eine Liste von Wörtern sein")
            kz = []
        for b in {norm(x) for x in [*kz, str(p.get("name") or "")] if str(x).strip()}:
            if b in begriffe and begriffe[b] != pid:
                fehler.append(f"{wo}: „{b}“ gehört schon zu „{begriffe[b]}“")
            begriffe[b] = pid
        ok = p.get("ordnerkuerzel")
        if ok is not None:
            if not isinstance(ok, str) or not re.fullmatch(r"[^\W\d_]{4}", unicodedata.normalize("NFC", ok)):
                fehler.append(f"{wo}: ordnerkuerzel muss aus vier Buchstaben bestehen")
            elif _ordner_norm(ok) in ordner and ordner[_ordner_norm(ok)] != pid:
                fehler.append(f"{wo}: ordnerkuerzel „{ok}“ gehört schon zu „{ordner[_ordner_norm(ok)]}“")
            else:
                ordner[_ordner_norm(ok)] = pid
        aw = p.get("allgemeine_woerter")
        if aw is not None and (not isinstance(aw, list) or not all(isinstance(x, str) and x for x in aw)):
            fehler.append(f"{wo}: allgemeine_woerter muss eine Liste von Wörtern sein")
        if p.get("urheber_bei_duplikat") not in (None, True, False):
            fehler.append(f"{wo}: urheber_bei_duplikat muss true oder false sein")
    return fehler


def lade_personen(pfad: Path | None = None) -> list[dict]:
    """Einträge aus herkunft/personen.yaml; fehlt die Datei: leere Liste (dann wird niemand
    erkannt). Bei Formatfehlern Abbruch mit Meldung."""
    p = pfad or PERSONEN_STANDARD
    if not p.is_file():
        return []
    daten = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    fehler = pruefe_personen(daten)
    if fehler:
        raise SystemExit(f"{p}: " + "; ".join(fehler))
    return daten["personen"]


def anzeigename(pid: str, personen: list[dict]) -> str | None:
    return next((str(p["name"]) for p in personen if p.get("id") == pid), None)


class Abgleich:
    """Vergleicht Texte mit der Positivliste; liefert nur Personen-IDs."""

    def __init__(self, personen: list[dict]):
        self.muster: list[tuple[str, re.Pattern]] = []
        for p in personen:
            begriffe = sorted({norm(x) for x in [*(p.get("kuerzel") or []), p.get("name") or ""] if str(x).strip()})
            for b in begriffe:
                rx = r"(?<!\w)" + r"\s+".join(re.escape(t) for t in b.split()) + r"(?!\w)"
                self.muster.append((p["id"], re.compile(rx)))

    def treffer(self, text: str | None) -> set[str]:
        if not text or not self.muster:
            return set()
        t = norm(text)
        return {pid for pid, rx in self.muster if rx.search(t)}


# ---------------------------------------------------------------- Lieferant/in (Ordnername)

def lieferant_aus_ordner(ordnername: str, personen: list[dict]) -> tuple[str, dict]:
    """(Ordnername ohne Kürzel, Angaben) für „<Ordnername>_<Ordnerkürzel>“, z. B.
    „12_Q1_Q2_Must“ → ("12_Q1_Q2", {"lieferant": "muster"}). Ohne bekanntes Kürzel:
    (Ordnername, {}) – keine Lieferant/in, kein Fehler."""
    name = unicodedata.normalize("NFC", ordnername)
    m = ORDNER_SUFFIX.match(name)
    if m:
        k = _ordner_norm(m.group("kuerzel"))
        for p in personen:
            if p.get("ordnerkuerzel") and _ordner_norm(p["ordnerkuerzel"]) == k:
                return m.group("basis"), {"lieferant": p["id"]}
    return name, {}


def sammlung_aus_ordner(ordnername: str, personen: list[dict]) -> str:
    """Standardname der Sammlung aus dem Ordnernamen: ohne Ordnerkürzel, ohne führende Nummer
    („12_“), Kleinbuchstaben, Umlaute umschrieben, nur a–z/0–9; das Ordnerkürzel als Anhang.
    „12_Q1_Q2_Must“ → „q1q2-must“, „12_Q1_Q2“ → „q1q2“, „EF Organik_Must“ → „eforganik-must“."""
    basis, angaben = lieferant_aus_ordner(ordnername, personen)
    name = re.sub(r"^\d+[\s_-]+", "", _ordner_norm(basis))
    name = re.sub(r"[^a-z0-9]", "", name) or re.sub(r"[^a-z0-9]", "", _ordner_norm(basis)) or "sammlung"
    if angaben.get("lieferant"):
        m = ORDNER_SUFFIX.match(unicodedata.normalize("NFC", ordnername))
        name += "-" + re.sub(r"[^a-z0-9]", "", _ordner_norm(m.group("kuerzel")))
    return name


def anzeige_wurzel(wurzel: str, personen: list[dict]) -> str:
    """Ordnername ohne bekanntes Ordnerkürzel (für die Anzeige)."""
    return lieferant_aus_ordner(str(wurzel), personen)[0]


# ---------------------------------------------------------------- Urheber/in (Dokument)

def _lokal(tag) -> tuple[str, str]:
    if isinstance(tag, str) and tag.startswith("{"):
        ns, _, name = tag[1:].partition("}")
        return ns, name
    return "", str(tag)


def _absatztexte(wurzel, nur_bis_seitenumbruch: bool = False):
    """Text je Absatz (w:p oder a:p); Tabs/Umbrüche als Leerzeichen."""
    gesamt = 0
    for p in wurzel.iter():
        ns, name = _lokal(p.tag)
        if name != "p" or ns not in (W_NS, A_NS):
            continue
        teile, umbruch = [], False
        for el in p.iter():
            ens, en = _lokal(el.tag)
            if ens not in (W_NS, A_NS):
                continue
            if en == "t":
                teile.append(el.text or "")
            elif en in ("tab", "br", "cr"):
                teile.append(" ")
                if en == "br" and el.get(f"{{{W_NS}}}type") == "page":
                    umbruch = True
            elif en in ("lastRenderedPageBreak", "sectPr"):
                umbruch = True
        text = "".join(teile)
        gesamt += len(text)
        yield text
        if nur_bis_seitenumbruch and (umbruch or gesamt >= ERSTE_SEITE_ZEICHEN):
            return


def _teile(namen: list[str], typ: str) -> list[tuple[str, bool]]:
    """(Teil im ZIP, nur erste Seite?) der Stellen, an denen Urheber stehen."""
    if typ in WORD:
        teile = [(n, False) for n in namen if re.fullmatch(r"word/(header|footer)\d*\.xml", n)]
        if "word/document.xml" in namen:
            teile.append(("word/document.xml", True))
        return teile
    if typ in FOLIEN:
        return [(n, False) for n in namen
                if re.fullmatch(r"ppt/(slideMasters/slideMaster|slideLayouts/slideLayout|notesMasters/notesMaster"
                                r"|notesSlides/notesSlide)\d+\.xml|ppt/slides/slide1\.xml", n)]
    return []


def urheber_ooxml(pfad: Path, abgleich: Abgleich) -> tuple[list[str], str | None]:
    """(Personen-IDs sortiert, Quelle), deren Name/Kürzel in Kopf-/Fußzeile, erster Seite,
    Folienmaster/-notizen (Quelle „kopfzeile“) oder nur in dc:creator/cp:lastModifiedBy
    („metadaten“) steht. Gibt NIE gelesenen Text zurück; jede Störung (kaputte Datei, fremdes
    Format) heißt still „keine weiteren Treffer“."""
    if not abgleich.muster:
        return [], None
    typ = pfad.suffix.lower().lstrip(".")
    gefunden: set[str] = set()
    im_text: set[str] = set()
    try:
        with zipfile.ZipFile(pfad) as z:
            namen = sorted(z.namelist())
            if "docProps/core.xml" in namen:
                try:
                    core = ET.fromstring(z.read("docProps/core.xml"))
                    for xp in ("dc:creator", "cp:lastModifiedBy"):
                        e = core.find(xp, CORE_NS)
                        if e is not None:
                            gefunden |= abgleich.treffer(e.text)
                except Exception:  # noqa: BLE001 – still: keine Inhalte in Meldungen
                    pass
            for teil, erste in _teile(namen, typ):
                try:
                    wurzel = ET.fromstring(z.read(teil))
                    for text in _absatztexte(wurzel, erste):
                        im_text |= abgleich.treffer(text)
                except Exception:  # noqa: BLE001
                    pass
    except Exception:  # noqa: BLE001
        pass
    if not gefunden | im_text:
        return [], None
    return sorted(gefunden | im_text), ("kopfzeile" if im_text else "metadaten")
