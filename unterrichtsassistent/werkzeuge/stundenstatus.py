"""Kennzeichen (Badges) einer Stunde und Tests der Stunde. Spec: docs/datenformate.md, Abschnitt 4.

Gemeinsam genutzt von tools/pruefe_ustd.py (Prüfung) und tools/website.py (Anzeige oben rechts auf der
Stundenseite). Deterministisch, ohne KI.

Zwei unabhängige Kennzeichen (Front-Matter der Stundendatei, beide optional, Wert = Datum JJJJ-MM-TT):
  durchgesehen   von der Lehrkraft angesehen, keine grundsätzlichen Bedenken (Lesebrille)
  erprobt        im Unterricht durchgeführt und danach überarbeitet (Eule)

Die früheren Stufen (`status:` ungeplant | planung | geplant | geprueft, mit `freigegeben_von/_am`) sind
entfallen (Lehrkraft 28.12.2026); stehen die Felder noch in einer Datei, meldet pruefe() nur eine Warnung.
"""
from __future__ import annotations

import datetime
import re

# Reihenfolge = Reihenfolge der Anzeige. Anderes Symbol: hier `bild` ändern (Datei unter site/static/).
BADGES = {
    "durchgesehen": {
        "bild": "brille.svg",
        "text": "Von der Lehrkraft durchgesehen, keine grundsätzlichen Bedenken (Stand: {datum})",
    },
    "erprobt": {
        "bild": "eule.svg",
        "text": "Im Unterricht erprobt und auf Grundlage der Durchführung überarbeitet (Stand: {datum})",
    },
}
VERALTET = ("status", "freigegeben_von", "freigegeben_am")
DATUM_MUSTER = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# Platzhalter im Verlaufsplan, die bei einer Stunde mit Kennzeichen nicht mehr stehen sollten
OFFEN_MUSTER = re.compile(r"zu prüfen|Material nicht im Repo|kein Material", re.I)


def datum(wert) -> str | None:
    """ISO-Datum (JJJJ-MM-TT) aus YAML-Wert (date oder str). None, wenn leer; ValueError, wenn ungültig."""
    if wert in (None, ""):
        return None
    if isinstance(wert, datetime.datetime):
        raise ValueError("Datum ohne Uhrzeit erwartet")
    if isinstance(wert, datetime.date):
        return wert.isoformat()
    s = str(wert).strip()
    if not DATUM_MUSTER.match(s):
        raise ValueError(f"{s!r} entspricht nicht JJJJ-MM-TT")
    datetime.date.fromisoformat(s)         # wirft ValueError bei 2026-13-40
    return s


def datum_de(iso: str) -> str:
    """2026-11-18 -> 18.11.2026"""
    j, m, t = iso.split("-")
    return f"{t}.{m}.{j}"


def tests(meta: dict) -> list[dict]:
    """Tests der Stunde aus dem Aufgabenpool (Feld `tests:`): [{titel, bauplan}], nur wohlgeformte Einträge."""
    liste = meta.get("tests")
    return [t for t in liste if isinstance(t, dict) and isinstance(t.get("titel"), str) and isinstance(t.get("bauplan"), str)] \
        if isinstance(liste, list) else []


def pruefe_tests(meta: dict, root) -> list[str]:
    """Fehler im Feld `tests:` (Form, Bauplan vorhanden und unter pool/bauplaene/)."""
    if "tests" not in meta:
        return []
    if not isinstance(meta["tests"], list) or not meta["tests"] or len(tests(meta)) != len(meta["tests"]):
        return ["tests: Liste von {titel, bauplan} erwartet"]
    return [f"tests: Bauplan nicht gefunden (pool/bauplaene/…): {t['bauplan']}" for t in tests(meta)
            if not re.fullmatch(r"pool/bauplaene/[^/]+\.yaml", t["bauplan"]) or not (root / t["bauplan"]).is_file()]


def badges(meta: dict) -> list[dict]:
    """Kennzeichen einer Stunde in Anzeigereihenfolge: [{art, datum (ISO), bild, text}]. Ungültige Werte zählen
    nicht; gemeldet werden sie in pruefe()."""
    erg = []
    for art, b in BADGES.items():
        try:
            d = datum(meta.get(art))
        except ValueError:
            d = None
        if d:
            erg.append({"art": art, "datum": d, "bild": b["bild"], "text": b["text"].format(datum=datum_de(d))})
    return erg


def pruefe(meta: dict, hat_material: bool, verlauf: str = "") -> tuple[list, list]:
    """Prüft die Kennzeichen einer Stundendatei. Gibt (Fehler, Warnungen) als Texte ohne Dateipfad zurück."""
    fehler, warn = [], []
    for art in BADGES:
        if art not in meta:
            continue
        try:
            if datum(meta[art]) is None:
                fehler.append(f"{art}: leer (Datum JJJJ-MM-TT oder Feld weglassen)")
        except ValueError as e:
            fehler.append(f"{art}: {e}")
    alt = [k for k in VERALTET if k in meta]
    if alt:
        warn.append(f"{', '.join(alt)}: entfallen und ohne Wirkung, Feld löschen (Kennzeichen: {', '.join(BADGES)})")
    arten = " und ".join(b["art"] for b in badges(meta))
    if arten and not hat_material:
        warn.append(f"{arten}, aber kein Material im Repo (Blatt unter material:)")
    treffer = sorted({m.group(0).lower() for m in OFFEN_MUSTER.finditer(verlauf)}) if arten else []
    if treffer:
        warn.append(f"{arten}, aber der Verlaufsplan enthält noch „" + "“, „".join(treffer) + "“")
    return fehler, warn
