"""Status einer Stunde (Doppelstunde): Stufen, Ableitung und Prüfung. Spec: docs/datenformate.md, Abschnitt 4.

Gemeinsam genutzt von tools/pruefe_ustd.py (Prüfung) und tools/website.py (Anzeige: Regler,
Symbole, Eule). Deterministisch, ohne KI.

Vier Stufen (Front-Matter `status:` der Stundendatei, optional):
  ungeplant   angelegt, noch nicht dran
  planung     Planung in Arbeit (mindestens ein Blatt/eine Datei als Material im Repo oder ein Test aus dem Pool)
  geplant     so weit, dass es zur Durchführung taugt; Freigabe einer Lehrkraft (freigegeben_von/_am)
  geprueft    durch Fachlehrer geprüft und freigegeben; Material gilt als final

Fehlt `status:`, wird abgeleitet: weder Material noch Test (`tests:`) im Repo -> ungeplant, sonst planung.
`geplant` und `geprueft` gibt es nur ausdrücklich, mit `freigegeben_von` und `freigegeben_am`.
`erprobt: JJJJ-MM-TT` (durchgeführt und danach überarbeitet) gilt automatisch als `geprueft`,
ohne weitere Freigabe.
"""
from __future__ import annotations

import datetime
import re

# Reihenfolge = Position des Reglers (0 ganz links)
STUFEN = {
    "ungeplant": {
        "kurz": "Ungeplant",
        "symbol": "❌",
        "text": "Ungeplant: Die Stunde ist angelegt, aber noch nicht dran.",
    },
    "planung": {
        "kurz": "Planung in Arbeit",
        "symbol": "🟡",
        "text": "Planung in Arbeit: Mindestens ein Arbeitsblatt oder ein Test liegt als Material vor.",
    },
    "geplant": {
        "kurz": "Geplant",
        "symbol": "🟡",
        "text": ("Geplant: Die Stunde ist so weit vorbereitet, dass sie sich durchführen lässt. "
                 "Nicht perfekt, aber mit Abstrichen einsatzbereit; eine Lehrkraft hat sie freigegeben."),
    },
    "geprueft": {
        "kurz": "Durch Fachlehrer geprüft",
        "symbol": "✅",
        "text": ("Durch Fachlehrer geprüft: Intensiv geprüft und freigegeben, das Material gilt als final. "
                 "Der Verlaufsplan kann noch angepasst werden."),
    },
}
REIHENFOLGE = list(STUFEN)
EXPLIZIT = {"geplant", "geprueft"}          # nur mit Freigabe
# Rollen, die ohne Eintrag in herkunft/personen.yaml als Freigebende zulässig sind (keine Personennamen erfinden)
ROLLEN = {"Lehrkraft", "Fachlehrkraft", "Fachkonferenz"}
DATUM_MUSTER = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# Platzhalter im Verlaufsplan, die bei einer als geprüft geltenden Stunde nicht mehr stehen sollten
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


def status_ermitteln(meta: dict, hat_material: bool) -> dict:
    """Wirksamer Status einer Stunde. Rückgabe: stufe, nr (0..3), quelle (explizit | abgeleitet | erprobt),
    erprobt (ISO oder None), freigegeben_von/_am. Ungültige Werte werden hier nicht gemeldet (pruefe())."""
    try:
        erprobt = datum(meta.get("erprobt"))
    except ValueError:
        erprobt = None
    expl = meta.get("status")
    if erprobt:
        stufe, quelle = "geprueft", "erprobt"
    elif expl in STUFEN:
        stufe, quelle = expl, "explizit"
    else:
        stufe, quelle = ("planung" if hat_material else "ungeplant"), "abgeleitet"
    try:
        am = datum(meta.get("freigegeben_am"))
    except ValueError:
        am = None
    s = {"stufe": stufe, "nr": REIHENFOLGE.index(stufe), "quelle": quelle, "erprobt": erprobt,
         "freigegeben_von": meta.get("freigegeben_von"), "freigegeben_am": am}
    s.update({k: STUFEN[stufe][k] for k in ("kurz", "symbol", "text")})
    s["erprobt_text"] = (f"Im Unterricht erprobt und auf Grundlage der Durchführung überarbeitet "
                         f"(Stand: {datum_de(erprobt)})") if erprobt else ""
    return s


def pruefe(meta: dict, hat_material: bool, verlauf: str = "", personen: set | None = None) -> tuple[list, list]:
    """Prüft die Statusfelder einer Stundendatei. Gibt (Fehler, Warnungen) als Texte ohne Dateipfad zurück."""
    fehler, warn = [], []
    expl = meta.get("status")
    if "status" in meta and expl not in STUFEN:
        fehler.append(f"status: {expl!r} nicht erlaubt ({' | '.join(STUFEN)})")
    erprobt = None
    if "erprobt" in meta:
        try:
            erprobt = datum(meta["erprobt"])
        except ValueError as e:
            fehler.append(f"erprobt: {e}")
        else:
            if erprobt is None:
                fehler.append("erprobt: leer (Datum JJJJ-MM-TT oder Feld weglassen)")
    am = None
    if "freigegeben_am" in meta:
        try:
            am = datum(meta["freigegeben_am"])
        except ValueError as e:
            fehler.append(f"freigegeben_am: {e}")
    von = meta.get("freigegeben_von")
    if "freigegeben_von" in meta and (not isinstance(von, str) or not von.strip()):
        fehler.append("freigegeben_von: leer oder kein Text")
    elif isinstance(von, str) and von.strip():
        erlaubt = ROLLEN | (personen or set())
        if von.strip() not in erlaubt:
            fehler.append(f"freigegeben_von: {von!r} ist weder Rolle ({', '.join(sorted(ROLLEN))}) "
                          "noch Name aus herkunft/personen.yaml")
    if expl in EXPLIZIT and not erprobt:
        if not (isinstance(von, str) and von.strip()):
            fehler.append(f"status {expl}: freigegeben_von fehlt (Pflicht, Rolle „Lehrkraft“ oder Name aus der Positivliste)")
        if not am:
            fehler.append(f"status {expl}: freigegeben_am fehlt (Pflicht, JJJJ-MM-TT)")
    if expl in EXPLIZIT and not hat_material:
        warn.append(f"status {expl}, aber kein Material im Repo (Blatt unter material:)")
    if erprobt and expl in STUFEN and expl != "geprueft":
        warn.append(f"erprobt gesetzt: Stunde gilt als geprüft, status: {expl} wird übergangen")
    wirksam = status_ermitteln(meta, hat_material)["stufe"]
    if wirksam == "geprueft":
        treffer = sorted({m.group(0).lower() for m in OFFEN_MUSTER.finditer(verlauf)})
        if treffer:
            warn.append("als geprüft geltende Stunde, aber der Verlaufsplan enthält noch „"
                        + "“, „".join(treffer) + "“")
    return fehler, warn
