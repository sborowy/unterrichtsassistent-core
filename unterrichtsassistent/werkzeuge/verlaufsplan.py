"""Intendierter Verlaufsplan je Arbeitsblatt (Wunsch der Lehrkraft 08.12.2026).

Jedes Arbeitsblatt kann im YAML-Kopf einen kurzen Verlaufsplan mit der klassischen dreigliedrigen Struktur tragen:

    verlaufsplan:
      einstieg:
        - {zeit: 12, selbststaendig: 8, inhalt: "Eingangsdiagnose (Aufgabe 1) allein, dann Vergleich im Plenum"}
      erarbeitung:
        - abschnitt: "Gemeinsam an der Tafel"
          schritte:
            - {zeit: 10, inhalt: "Schritt 1: Ionengitter und Sprödigkeit (Freifläche), Vergleich"}
            - {zeit: 5, selbststaendig: 5, inhalt: "Schritt 2 allein lesen"}
        - {zeit: 10, selbststaendig: 10, inhalt: "Aufgaben 2 und 3 allein mit Selbstkontrolle"}
      sicherung:
        - {zeit: 5, inhalt: "Häufige Fehler kurz im Plenum"}

Jede Phase ist eine Liste von Schritten (Lehrkraft 14.12.2026: je Tätigkeit ein Schritt mit eigener Zeit und
Sozialform im Text); ein Eintrag kann ein Abschnitt mit eigener Überschrift und Unterschritten sein (eine Ebene).
Eine Phase aus nur einem Schritt darf auch direkt `{zeit, inhalt, selbststaendig}` sein. Zeiten in Minuten; die
Zeit einer Phase ist die Summe ihrer Schritte. Je Schritt optional `selbststaendig: N`: so viele Minuten der Phase arbeiten die Lernenden selbst
(allein, zu zweit oder in Gruppen) mit Material, Versuch oder Aufgaben, nicht im Plenum. Ziel (Lehrkraft 08.12.2026):
15 bis 20 Minuten je 45 Minuten (schule/schule.yaml, `verlaufsplan.selbststaendig`). Optional `parallel: "<Gruppe>"`: Blätter derselben Gruppe laufen in der Stunde gleichzeitig
(Expertengruppen, Testfassungen A/B) und zählen nur einmal (das längste). Die Stundenseite der Website setzt die Pläne der Blätter einer Stunde (Reihenfolge wie in
`material:`) zu einem Verlaufsplan zusammen und weist den Rest der Stundenzeit als Puffer aus. Geplant wird mit
Puffer statt Überziehen (Lehrkraft 08.12.2026: 5 Minuten je 45, also 10 je 90): je 45 Minuten bleiben `puffer.min` bis `puffer.max` Minuten frei
(schule/schule.yaml, `verlaufsplan`). Didaktische Hinweise gehören nicht hierher, sondern in die Lehrkraftfassung
des Blatts (::: lehrkraft).

Fachneutral: Phasen, Beschriftungen und Puffer kommen aus dieser Datei bzw. schule/schule.yaml.
"""
from __future__ import annotations

from pathlib import Path

import re
import yaml

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
PHASEN = (("einstieg", "Einstieg"), ("erarbeitung", "Erarbeitung"), ("sicherung", "Sicherung"))
MIN_PRO_STUNDE = 45
PUFFER_STANDARD = {"min": 5, "max": 10}
SELBST_STANDARD = {"min": 15, "max": 20}


def puffer(root: Path = ROOT) -> dict:
    """Puffer je 45 Minuten aus schule/schule.yaml (`verlaufsplan: {puffer: {min, max}}`)."""
    p = root / "schule" / "schule.yaml"
    cfg = (yaml.safe_load(p.read_text(encoding="utf-8")) or {}) if p.is_file() else {}
    return {**PUFFER_STANDARD, **(((cfg.get("verlaufsplan") or {}).get("puffer")) or {})}


def selbst_ziel(root: Path = ROOT) -> dict:
    """Selbstständige Arbeit je 45 Minuten aus schule/schule.yaml (`verlaufsplan: {selbststaendig: {min, max}}`)."""
    p = root / "schule" / "schule.yaml"
    cfg = (yaml.safe_load(p.read_text(encoding="utf-8")) or {}) if p.is_file() else {}
    return {**SELBST_STANDARD, **(((cfg.get("verlaufsplan") or {}).get("selbststaendig")) or {})}


MAX_ZEICHEN = 160   # längerer Text in einem Schritt: in mehrere Schritte teilen (Lehrkraft 14.12.2026)


def _ganz(x, null_ok=False) -> bool:
    return isinstance(x, int) and not isinstance(x, bool) and (x >= 0 if null_ok else x > 0)


def _pruefe_schritt(st, ort: str) -> list[str]:
    if not isinstance(st, dict):
        return [f"{ort}: Schritt als Abschnitt mit zeit und inhalt erwartet"]
    f = []
    for s in st:
        if s not in ("zeit", "inhalt", "selbststaendig"):
            f.append(f"{ort}: unbekannter Schlüssel „{s}“")
    z = st.get("zeit")
    if not _ganz(z):
        f.append(f"{ort}.zeit: ganze Zahl von Minuten größer 0 erwartet ({z!r})")
    if "selbststaendig" in st:
        se = st["selbststaendig"]
        if not _ganz(se, null_ok=True):
            f.append(f"{ort}.selbststaendig: ganze Zahl von Minuten erwartet ({se!r})")
        elif _ganz(z) and se > z:
            f.append(f"{ort}.selbststaendig: {se} min, mehr als der Schritt ({z} min)")
    text = str(st.get("inhalt") or "").strip()
    if not text:
        f.append(f"{ort}.inhalt: fehlt")
    elif len(text) > MAX_ZEICHEN:
        f.append(f"{ort}.inhalt: {len(text)} Zeichen; in mehrere Schritte mit eigener Zeit teilen (höchstens {MAX_ZEICHEN})")
    return f


def _pruefe_phase(ph, k: str) -> list[str]:
    """Phase: ein Schritt (Abschnitt mit zeit, inhalt, selbststaendig) oder eine Liste von Schritten; ein Eintrag der
    Liste kann auch ein Abschnitt `{abschnitt: "Gemeinsam an der Tafel", schritte: [...]}` sein (eine Ebene)."""
    ort = f"verlaufsplan.{k}"
    if isinstance(ph, dict):
        return _pruefe_schritt(ph, ort)
    if not isinstance(ph, list) or not ph:
        return [f"{ort}: fehlt (Schritte mit zeit und inhalt)"]
    f = []
    for i, st in enumerate(ph, 1):
        if isinstance(st, dict) and "abschnitt" in st:
            o = f"{ort}[{i}]"
            for s in st:
                if s not in ("abschnitt", "schritte"):
                    f.append(f"{o}: unbekannter Schlüssel „{s}“ (Abschnitt: abschnitt, schritte)")
            if not str(st.get("abschnitt") or "").strip():
                f.append(f"{o}.abschnitt: Überschrift fehlt")
            unter = st.get("schritte")
            if not isinstance(unter, list) or not unter:
                f.append(f"{o}.schritte: Liste von Schritten erwartet")
                continue
            for j, u in enumerate(unter, 1):
                f += _pruefe_schritt(u, f"{o}.schritte[{j}]")
        else:
            f += _pruefe_schritt(st, f"{ort}[{i}]")
    return f


def pruefe(meta: dict) -> list[str]:
    """Fehler im Feld `verlaufsplan:` eines Blattkopfs (leer = in Ordnung oder Feld fehlt)."""
    if "verlaufsplan" not in meta:
        return []
    vp = meta["verlaufsplan"]
    if not isinstance(vp, dict):
        return ["verlaufsplan: muss ein Abschnitt mit einstieg, erarbeitung und sicherung sein"]
    fehler = []
    namen = [k for k, _ in PHASEN]
    if "parallel" in vp and not (isinstance(vp["parallel"], str) and vp["parallel"].strip()):
        fehler.append("verlaufsplan.parallel: Name der Gruppe als Text erwartet")
    for k in vp:
        if k not in namen and k != "parallel":
            fehler.append(f"verlaufsplan: unbekannte Phase „{k}“ (erlaubt: {', '.join(namen)})")
    for k in namen:
        if k not in vp:
            fehler.append(f"verlaufsplan.{k}: fehlt (Schritte mit zeit und inhalt)")
            continue
        fehler += _pruefe_phase(vp[k], k)
    return fehler


def schritte(ph) -> list[dict]:
    """Zeilen einer (gültigen) Phase: [{zeit, selbststaendig, inhalt, abschnitt, eingerueckt}]; eine Abschnittszeile
    hat abschnitt=True und die Summe ihrer Schritte als zeit."""
    def zeile(st, ein=False):
        return {"zeit": st["zeit"], "selbststaendig": int(st.get("selbststaendig") or 0),
                "inhalt": str(st["inhalt"]).strip(), "abschnitt": False, "eingerueckt": ein}
    if isinstance(ph, dict):
        return [zeile(ph)]
    rows = []
    for st in ph:
        if "abschnitt" in st:
            unter = [zeile(u, True) for u in st["schritte"]]
            rows.append({"zeit": sum(u["zeit"] for u in unter), "selbststaendig": sum(u["selbststaendig"] for u in unter),
                         "inhalt": str(st["abschnitt"]).strip(), "abschnitt": True, "eingerueckt": False})
            rows += unter
        else:
            rows.append(zeile(st))
    return rows


def _phase_summen(ph) -> tuple[int, int]:
    z = [r for r in schritte(ph) if not r["abschnitt"]]
    return sum(r["zeit"] for r in z), sum(r["selbststaendig"] for r in z)


def summe(meta: dict) -> int | None:
    """Minuten des Blatts (None ohne gültigen Verlaufsplan)."""
    if "verlaufsplan" not in meta or pruefe(meta):
        return None
    return sum(_phase_summen(meta["verlaufsplan"][k])[0] for k, _ in PHASEN)


def selbst(meta: dict) -> int | None:
    """Minuten selbstständiger Arbeit des Blatts (None ohne gültigen Plan)."""
    if summe(meta) is None:
        return None
    return sum(_phase_summen(meta["verlaufsplan"][k])[1] for k, _ in PHASEN)


def phasen(meta: dict) -> list[dict]:
    """[{name, titel, zeit, selbststaendig, schritte}] in fester Reihenfolge (leer ohne gültigen Plan)."""
    if summe(meta) is None:
        return []
    out = []
    for k, t in PHASEN:
        ph = meta["verlaufsplan"][k]
        z, se = _phase_summen(ph)
        out.append({"name": k, "titel": t, "zeit": z, "selbststaendig": se, "schritte": schritte(ph)})
    return out


def parallel(meta: dict) -> str:
    """Name der Parallelgruppe (leer, wenn das Blatt nicht parallel zu anderen läuft)."""
    vp = meta.get("verlaufsplan")
    return str(vp.get("parallel") or "").strip() if isinstance(vp, dict) else ""


def aus_tabelle(text: str) -> list[dict]:
    """Verlauf einer Stunde ohne Arbeitsblatt (Teststunde, Reserve): Zeilen der Tabelle im Abschnitt „## Verlauf“ der Stundendatei.
    Spalten nach Überschrift: Phase, Zeit, Inhalt… und Sozialform/Arbeitsform; andere Spalten werden nicht angezeigt.
    [{phase, zeit (min), inhalt, form}]; leer ohne solche Tabelle."""
    m = re.search(r"^## Verlauf\s*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    zeilen = [[z.strip() for z in l.strip().strip("|").split("|")]
              for l in (m.group(1) if m else "").splitlines() if l.strip().startswith("|")]
    if len(zeilen) < 3:
        return []
    kopf = zeilen[0]
    spalte = {k: next((i for i, t in enumerate(kopf) if t.lower().startswith(w)), None)
              for k, w in (("phase", "phase"), ("zeit", "zeit"), ("inhalt", "inhalt"), ("form", ("sozialform", "arbeitsform")))}
    if None in (spalte["phase"], spalte["zeit"], spalte["inhalt"]):
        return []
    erg = []
    for z in zeilen[2:]:
        zeit = re.match(r"(\d+) min$", z[spalte["zeit"]]) if len(z) == len(kopf) else None
        if not zeit:
            continue
        wert = {k: "" if i is None or z[i] in ("–", "-") else z[i] for k, i in spalte.items()}
        erg.append({**wert, "zeit": int(zeit.group(1))})
    return erg


def stunden_anzahl(stunden: str) -> int | None:
    import re
    m = re.match(r"\s*(\d+)\s*(?:[–-]\s*(\d+))?\s*$", str(stunden or ""))
    return int(m.group(2) or m.group(1)) - int(m.group(1)) + 1 if m else None


def stundenplan(blatt_metas: list[dict], anzahl_stunden: int, root: Path = ROOT, mehrfach: bool = False) -> dict:
    """Plan einer Stunde aus den Blättern: {minuten, soll, puffer, vollstaendig, warnung}.
    vollstaendig: alle Blätter haben einen gültigen Plan (und es gibt mindestens eines).
    Parallelgruppen zählen mit ihrem längsten Blatt. mehrfach: Das einzige Blatt der Stunde steht auch in weiteren
    Stundendateien (eine Einheit über zwei Einzelstunden); dann gilt seine eigene Stundenzahl (`stunden:` des Blatts)."""
    if len(blatt_metas) == 1 and mehrfach:
        anzahl_stunden = max(anzahl_stunden, stunden_anzahl(blatt_metas[0].get("stunden")) or 0)
    soll = anzahl_stunden * MIN_PRO_STUNDE
    s = [summe(m) for m in blatt_metas]
    vollst = bool(s) and all(x is not None for x in s)
    gruppen: dict[str, tuple[int, int]] = {}
    minuten = eigen = 0
    for m, x in zip(blatt_metas, s):
        if x is None:
            continue
        g = parallel(m)
        if g:
            gruppen[g] = max(gruppen.get(g, (0, 0)), (x, selbst(m) or 0))
        else:
            minuten += x
            eigen += selbst(m) or 0
    minuten += sum(x for x, _ in gruppen.values())
    eigen += sum(y for _, y in gruppen.values())
    p = puffer(root)
    warnung = ""
    if vollst:
        lo, hi = soll - anzahl_stunden * p["max"], soll - anzahl_stunden * p["min"]
        if minuten > soll:
            warnung = f"Verlaufspläne der Blätter {minuten} min, mehr als die Stundenzeit {soll} min"
        elif not lo <= minuten <= hi:
            spanne = f"{lo} min" if lo == hi else f"{lo} bis {hi} min"
            puf = f"{p['min']}" if p["min"] == p["max"] else f"{p['min']} bis {p['max']}"
            warnung = (f"Verlaufspläne der Blätter {minuten} min; geplant werden {spanne} "
                       f"(Puffer {puf} min je 45 min, schule/schule.yaml)")
    warnung_selbst = ""
    if vollst:
        z = selbst_ziel(root)
        lo, hi = anzahl_stunden * z["min"], anzahl_stunden * z["max"]
        # Nur zu wenig eigene Arbeit ist ein Mangel; Übungs-, Test- und Gruppenstunden dürfen darüber liegen.
        if eigen < lo:
            warnung_selbst = (f"selbstständige Arbeit {eigen} min; Ziel {lo} bis {hi} min "
                              f"({z['min']} bis {z['max']} min je 45 min, schule/schule.yaml): zu viel Plenum")
    return {"minuten": minuten, "selbststaendig": eigen, "warnung_selbst": warnung_selbst,
            "soll": soll, "stunden": anzahl_stunden, "puffer": soll - minuten, "vollstaendig": vollst, "warnung": warnung}
