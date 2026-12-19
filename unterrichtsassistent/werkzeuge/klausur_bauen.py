#!/usr/bin/env python3
"""Klausur oder Test aus dem Aufgabenpool zusammenstellen (docs/datenformate.md, Abschnitt 9).

Aufruf (Repo-Wurzel):
  python3 tools/klausur_bauen.py --plan pool/bauplaene/<name>.yaml [--pool pool] [--aus export/klausuren]
                                 [--export]
                                 [--datum JJJJ-MM-TT] [--kurs "<Kurs>"]
Ausgabe:  <aus>/<name>.md               Arbeitsblatt im Repo-Format (Schülerfassung; Erwartungshorizont,
                                        Übersicht, Notenschlüssel nur in der Lösungsfassung)
          <aus>/<name>_Rueckgabe.md     nur mit `layout`: Erwartungshorizont für die Lernenden zur Rückgabe mit der
                                        korrigierten Klausur (ohne Korrekturhinweise, mit Notentabelle: Wortnote,
                                        Notenpunkte, BE; Bauplan `rueckgabe: false` schaltet ab), Export nur Schülerfassung
          <aus>/<name>.verwendet.yaml   verwendete Aufgaben-IDs (Übersicht; der Abgleich liest die Baupläne)
          <aus>/img/                    Abbildungen der Materialien
          mit --export zusätzlich über tools/export.sh --docx: <name>.html/.pdf/.docx und
          <name>_Loesung.html/.pdf/.docx, dazu <name>_Rueckgabe.html/.pdf/.docx

Auswahl: je Abschnitt (UV, Punkte) eine Menge von Aufgaben, deren BE das Ziel genau treffen.
Feste Aufgaben (`aufgaben:`) zählen zuerst; Aufgaben mit `setzt_voraus` bringen ihre Voraussetzungen
mit (stehen davor); je `familie` höchstens ein Mitglied; `ohne` schließt Aufgaben-IDs und die Aufgaben
anderer Klausuren aus (Name eines Bauplans in pool/bauplaene/ oder pool/bauplaene/frueher/, ohne .yaml, oder
seine `kennung`; aus Altbeständen auch Kennungen in `verwendet:` der Aufgaben). Unter allen passenden Mengen gewinnt die mit den meisten neuen
Kompetenzerwartungen, dann die mit der kleinsten Abweichung von `afb_anteile`; bei Gleichstand
entscheidet die mit `seed` gemischte Reihenfolge. Gleicher Bauplan + gleicher seed ⇒ byteweise
gleiche Ausgabe. Deterministisch, ohne KI.

Kennzeichen „außerhalb KLP“ (Aufgabenkopf `klp: ausserhalb`, Begründung `klp_hinweis`): Der Bauplan-Schlüssel
`ausserhalb_klp: erlaubt | ausschliessen` (Standard `erlaubt`) steuert, ob die Auswahl solche Aufgaben ziehen darf;
feste `aufgaben:` bleiben immer erlaubt. Enthält die gebaute Klausur solche Aufgaben, steht ein Hinweis in der
Hinweisliste (Konsole und Lösungsteil, nie im Schülertext) und in der Übersicht der Lösungsfassung (Spalte Status).
Ein Abschnitt kann mit `kontext: <schlagwort>` auf Aufgaben mit diesem `kontext:` im Kopf einschränken
(zwei getrennte Kontexte = zwei Abschnitte).

Abgleich vor dem Bau: Der Bauplan wird mit allen anderen Klausuren verglichen (Baupläne in pool/bauplaene/ und
kurze Einträge früherer Klausuren in pool/bauplaene/frueher/: titel, kennung, stufe, typ, aufgaben). Gleiche Auswahl
oder mehr als die Hälfte der Aufgaben gemeinsam mit einer anderen Klausur ist ein Fehler (Ausnahme je Klausur:
`ueberlappung_erlaubt: [<name>]`). So stehen keine Kurs- oder Termindaten im Pool; Kurs und Datum für den Druck
kommen auf Wunsch beim Bauen dazu (`--kurs`, `--datum`), ohne im Bauplan zu stehen.

Das Bauen ändert nie Dateien im Pool. `--verbuchen` (Kennung in `verwendet:` der Aufgaben eintragen) ist veraltet:
der Abgleich über die Baupläne ersetzt es.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import random
import re
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aufgabenpool as ap  # noqa: E402
import fach as fach_mod  # noqa: E402
import layout as lay  # noqa: E402
import pruefe_pool  # noqa: E402

AFB_RANG = {"I": 1, "II": 2, "III": 3}
MAX_LOESUNGEN = 5000
MAX_KNOTEN = 300000

class BauFehler(Exception):
    """Klare deutsche Fehlermeldung für den Aufrufer."""


# ---------------------------------------------------------------- Bauplan

PLAN_SCHLUESSEL = {"titel", "kurs", "datum", "zeit_min", "punkte_gesamt", "abschnitte", "afb_anteile",
                   "ohne", "seed", "aufgaben", "kennung", "hinweise", "nur_geprueft", "typ",
                   "notenschluessel", "gruppe", "stufe", "halbe_punkte", "absenkung_hinweis", "aufbau",
                   "neue_seite_je_aufgabe", "neue_seite_vor_material", "layout", "schule", "fach", "bewertungsbogen", "fusszeile", "ausserhalb_klp",
                   "kompetenzcheck", "transfer_geprueft", "rueckgabe", "ueberlappung_erlaubt"}
# Kurze Einträge früherer Klausuren (pool/bauplaene/frueher/<name>.yaml), nur für `ohne` und den Abgleich
FRUEHER_SCHLUESSEL = {"titel", "kennung", "stufe", "typ", "kurs", "aufgaben", "geschaetzt", "hinweis"}
FRUEHER_ORDNER = "frueher"
MAX_UEBERLAPPUNG = Fraction(1, 2)   # mehr als die Hälfte der Aufgaben gemeinsam: Fehler
# Aufbau der Klausur: `material_zuerst` (bisher: Material vor der ersten Aufgabe, die es nutzt, Aufgaben als Liste)
# oder `auftraege_zuerst` (wie Klausuren und Abitur: je Aufgabe Überschrift, Arbeitsaufträge, dann das Material,
# im Lösungsteil danach der Erwartungshorizont)
AUSSERHALB_KLP = ("erlaubt", "ausschliessen")
AUFBAU = ("material_zuerst", "auftraege_zuerst")
UEBERSCHRIFT_AUFTRAEGE = "Arbeitsaufträge"
UEBERSCHRIFT_MATERIAL = "Material"
BILD = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)(\{[^}]*\})?")


def lies_plan(pfad: Path) -> dict:
    try:
        plan = yaml.safe_load(pfad.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        raise BauFehler(f"Bauplan {pfad} nicht lesbar: {e}") from None
    pflicht = ("titel", "punkte_gesamt", "abschnitte") + (() if plan.get("stufe") else ("zeit_min",))
    fehlt = [k for k in pflicht if plan.get(k) in (None, "", [])]
    if fehlt:
        raise BauFehler(f"Bauplan {pfad.name}: Pflichtangaben fehlen: {', '.join(fehlt)}"
                        + (" (zeit_min darf entfallen, wenn stufe und kurs die Dauer festlegen)" if "zeit_min" in fehlt else ""))
    unbekannt = sorted(set(plan) - PLAN_SCHLUESSEL)
    if unbekannt:
        raise BauFehler(f"Bauplan {pfad.name}: unbekannte Angaben: {', '.join(unbekannt)}")
    gesamt = ap.zahl(plan["punkte_gesamt"])
    if gesamt is None:
        raise BauFehler("punkte_gesamt: ganze oder halbe Zahl angeben")
    summe = Fraction(0)
    for i, a in enumerate(plan["abschnitte"], 1):
        if not isinstance(a, dict) or not a.get("uv") or ap.zahl(a.get("punkte")) is None:
            raise BauFehler(f"Abschnitt {i}: uv und punkte angeben, z. B. {{uv: q2-gk-08, punkte: 20}}")
        summe += ap.zahl(a["punkte"])
        if a.get("kontext") is not None and not (isinstance(a["kontext"], str) and ap.ID_MUSTER.match(a["kontext"])):
            raise BauFehler(f"Abschnitt {i}: kontext „{a['kontext']}“ ist kein Schlagwort (a–z, 0–9, Bindestrich)")
    if "absenkung_hinweis" in plan and not isinstance(plan["absenkung_hinweis"], bool):
        raise BauFehler("absenkung_hinweis: true oder false")
    if plan.get("halbe_punkte") not in (None, "erlaubt"):
        raise BauFehler("halbe_punkte: nur `erlaubt` oder weglassen")
    if plan.get("ausserhalb_klp") not in (None, *AUSSERHALB_KLP):
        raise BauFehler("ausserhalb_klp: `erlaubt` (Standard) oder `ausschliessen`")
    if plan.get("aufbau") not in (None, *AUFBAU):
        raise BauFehler(f"aufbau: {' oder '.join(AUFBAU)} (Standard: {AUFBAU[0]})")
    if "neue_seite_je_aufgabe" in plan and not isinstance(plan["neue_seite_je_aufgabe"], bool):
        raise BauFehler("neue_seite_je_aufgabe: true oder false")
    nsvm = plan.get("neue_seite_vor_material")
    if nsvm is not None and (not isinstance(nsvm, list) or not all(isinstance(x, str) for x in nsvm)):
        raise BauFehler("neue_seite_vor_material: Liste von Aufgaben-IDs, z. B. [steinreiniger-titration]")
    if plan.get("layout") not in (None, *lay.LAYOUTS):
        raise BauFehler(f"layout: {' oder '.join(lay.LAYOUTS)} (ohne layout: Arbeitsblatt-Gestaltung)")
    if "bewertungsbogen" in plan and not isinstance(plan["bewertungsbogen"], bool):
        raise BauFehler("bewertungsbogen: true oder false")
    if "rueckgabe" in plan and not isinstance(plan["rueckgabe"], bool):
        raise BauFehler("rueckgabe: true oder false")
    if "schule" in plan and (not isinstance(plan["schule"], dict)
                             or set(map(str, plan["schule"])) - set(lay.SCHULE_SCHLUESSEL)):
        raise BauFehler(f"schule: nur {', '.join(lay.SCHULE_SCHLUESSEL)}, z. B. schule: {{name: \"…\", wappen: \"\"}}")
    for k in ("fach", "fusszeile"):
        if k in plan and not isinstance(plan[k], str):
            raise BauFehler(f"{k}: Text in Anführungszeichen")
    if summe != gesamt:
        raise BauFehler(f"Die Punkte der Abschnitte ergeben {ap.fmt(summe)} BE, punkte_gesamt ist {ap.fmt(gesamt)}.")
    anteile = plan.get("afb_anteile")
    if anteile:
        if set(map(str, anteile)) - set(AFB_RANG) or sum(float(v) for v in anteile.values()) != 100:
            raise BauFehler("afb_anteile: Prozent für I, II, III, Summe 100, z. B. {I: 30, II: 50, III: 20}")
    return plan


# ---------------------------------------------------------------- Auswahl

def afb_be(a: ap.Aufgabe) -> dict[str, Fraction]:
    """BE je AFB: aus der AFB-Spalte des Erwartungshorizonts, sonst alles auf `afb` der Aufgabe."""
    zeilen, _, _ = ap.erwartungshorizont(a.body)
    eh, _ = ap.eh_tabelle(zeilen)
    erg: dict[str, Fraction] = {}
    if eh and all(z.afb in AFB_RANG and z.be is not None for z in eh):
        for z in eh:
            erg[z.afb] = erg.get(z.afb, Fraction(0)) + z.be
    else:
        erg[a.afb] = a.be or Fraction(0)
    return erg


def huelle(pool: ap.Pool, aid: str) -> list[str]:
    """Aufgabe mit allen Voraussetzungen (nur Aufgaben; Material kommt über `material`)."""
    erg, stapel = [], [aid]
    while stapel:
        x = stapel.pop()
        if x in erg:
            continue
        erg.append(x)
        stapel += [s for s in pool.aufgaben[x].setzt_voraus if s in pool.aufgaben]
    return sorted(erg)


def lies_frueher(pfad: Path) -> dict:
    """Kurzer Eintrag einer früheren Klausur: titel, kennung, aufgaben (Pflicht), dazu stufe, typ, kurs, geschaetzt."""
    try:
        d = yaml.safe_load(pfad.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        raise BauFehler(f"{pfad} nicht lesbar: {e}") from None
    if not isinstance(d, dict):
        raise BauFehler(f"{pfad.name}: Zuordnung erwartet")
    unbekannt = sorted(set(d) - FRUEHER_SCHLUESSEL)
    if unbekannt:
        raise BauFehler(f"{pfad.name}: unbekannte Angaben: {', '.join(unbekannt)} (erlaubt: {', '.join(sorted(FRUEHER_SCHLUESSEL))})")
    fehlt = [k for k in ("titel", "kennung", "aufgaben") if d.get(k) in (None, "", [])]
    if fehlt:
        raise BauFehler(f"{pfad.name}: Pflichtangaben fehlen: {', '.join(fehlt)}")
    if not isinstance(d["aufgaben"], list):
        raise BauFehler(f"{pfad.name}: aufgaben: Liste von Aufgaben-IDs")
    return d


class Klausuren:
    """Alle Klausuren eines Pools (Baupläne und frühere Klausuren) mit ihren Aufgaben, für `ohne` und den Abgleich."""

    def __init__(self, pool: ap.Pool, ordner: Path | None = None):
        self.pool = pool
        self.ordner = ordner if ordner is not None else pool.wurzel / "bauplaene"
        self.dateien: dict[str, tuple[Path, bool]] = {}      # Name -> (Pfad, früher?)
        if self.ordner.is_dir():
            for f in sorted((self.ordner / FRUEHER_ORDNER).glob("*.yaml")):
                self.dateien[f.stem] = (f, True)
            for f in sorted(self.ordner.glob("*.yaml")):
                if f.stem in self.dateien:
                    raise BauFehler(f"Klausurname {f.stem} doppelt (pool/bauplaene/ und {FRUEHER_ORDNER}/)")
                self.dateien[f.stem] = (f, False)
        self._daten: dict[str, dict] = {}
        self._ids: dict[str, set[str]] = {}
        self._in_arbeit: set[str] = set()

    def daten(self, name: str) -> dict:
        if name not in self._daten:
            pfad, frueher = self.dateien[name]
            self._daten[name] = lies_frueher(pfad) if frueher else lies_plan(pfad)
        return self._daten[name]

    def name_von(self, eintrag: str) -> str | None:
        """Name zu einem `ohne`-Eintrag (Dateiname ohne .yaml oder kennung), sonst None."""
        if eintrag in self.dateien:
            return eintrag
        for n in self.dateien:
            if str(self.daten(n).get("kennung") or "") == eintrag:
                return n
        return None

    def ids(self, name: str) -> set[str]:
        """Aufgaben einer Klausur: frühere Klausur wie eingetragen, Bauplan wie ausgewählt (mit Voraussetzungen)."""
        if name not in self._ids:
            if name in self._in_arbeit:
                # Parallelfassungen nennen sich gegenseitig in `ohne`: im Kreis zählen nur die festen Aufgaben
                return {x for f in ap.als_liste(self.daten(name).get("aufgaben")) if str(f) in self.pool.aufgaben
                        for x in huelle(self.pool, str(f))}
            self._in_arbeit.add(name)
            d = self.daten(name)
            if self.dateien[name][1]:
                self._ids[name] = {str(x) for x in d["aufgaben"]}
            else:
                self._ids[name] = {x for _, xs in waehle(self.pool, d, self) for x in xs}
            self._in_arbeit.discard(name)
        return self._ids[name]


def ausgeschlossen(pool: ap.Pool, ohne: list[str], klausuren: "Klausuren | None" = None) -> set[str]:
    ohne = {str(o) for o in ohne}
    raus = {aid for aid, a in pool.aufgaben.items() if aid in ohne or ohne & set(a.verwendet)}
    if klausuren is not None:
        for o in sorted(ohne):
            n = klausuren.name_von(o)
            if n is not None:
                raus |= klausuren.ids(n)
    return raus


def abgleich(name: str | None, ids: list[str], plan: dict, klausuren: Klausuren) -> list[str]:
    """Fehler, wenn eine andere Klausur dieselben oder mehr als die Hälfte der Aufgaben hat."""
    eigen, erlaubt = set(ids), {str(x) for x in ap.als_liste(plan.get("ueberlappung_erlaubt"))}
    fehler = []
    for n in sorted(klausuren.dateien):
        if n == name or n in erlaubt or not eigen:
            continue
        try:
            andere = klausuren.ids(n)
        except BauFehler as e:
            fehler.append(f"Abgleich mit {n} nicht möglich: {e}")
            continue
        gemeinsam = eigen & andere
        kennung = str(klausuren.daten(n).get("kennung") or n)
        if eigen == andere:
            fehler.append(f"gleiche Aufgaben wie „{kennung}“ ({n})")
        elif Fraction(len(gemeinsam), len(eigen)) > MAX_UEBERLAPPUNG:
            fehler.append(f"{len(gemeinsam)} von {len(eigen)} Aufgaben gemeinsam mit „{kennung}“ ({n}): "
                          f"{', '.join(sorted(gemeinsam))} (andere Aufgaben wählen, `ohne: [{n}]` "
                          f"oder `ueberlappung_erlaubt: [{n}]`)")
    return fehler


def _abweichung(afb: dict[str, Fraction], ziel: dict | None) -> Fraction:
    if not ziel:
        return Fraction(0)
    summe = sum(afb.values(), Fraction(0)) or Fraction(1)
    return sum(abs(afb.get(k, Fraction(0)) / summe * 100 - Fraction(str(ziel.get(k, 0)))) for k in AFB_RANG)


def waehle(pool: ap.Pool, plan: dict, klausuren: "Klausuren | None" = None) -> list[tuple[dict, list[str]]]:
    """Liefert je Abschnitt (abschnitt, [Aufgaben-IDs in Reihenfolge]). `ohne` darf andere Klausuren nennen."""
    rng = random.Random(str(plan.get("seed", 0)))
    if klausuren is None:
        klausuren = Klausuren(pool)
    raus = ausgeschlossen(pool, plan.get("ohne") or [], klausuren)
    fest = [str(x) for x in plan.get("aufgaben") or []]
    for f in fest:
        if f not in pool.aufgaben:
            raise BauFehler(f"Feste Aufgabe „{f}“ gibt es im Pool nicht.")
        if f in raus:
            raise BauFehler(f"Feste Aufgabe „{f}“ ist zugleich über `ohne` ausgeschlossen.")
    gewaehlt: list[str] = []
    familien: set[str] = set()
    ke_alt: set[str] = set()
    ziel_afb = {str(k): v for k, v in (plan.get("afb_anteile") or {}).items()}
    erg = []

    def familie_ok(ids, belegt) -> bool:
        neu = [pool.aufgaben[i].familie for i in ids if pool.aufgaben[i].familie]
        return len(neu) == len(set(neu)) and not (set(neu) & belegt)

    ohne_ausserhalb = plan.get("ausserhalb_klp") == "ausschliessen"
    for nr, abschn in enumerate(plan["abschnitte"], 1):
        uv = str(abschn["uv"])
        ziel = ap.zahl(abschn["punkte"])
        kontext = str(abschn.get("kontext") or "")
        if kontext and not any(a.kontext == kontext and uv in a.uv for a in pool.aufgaben.values()):
            raise BauFehler(f"Abschnitt {nr} ({uv}): kein Pool-Eintrag mit kontext „{kontext}“ in diesem UV.")
        hier: list[str] = []
        # feste Aufgaben dieses UV (mit Voraussetzungen); nennt ein Abschnitt dieses UV den Kontext einer festen
        # Aufgabe, zählt sie nur dort (zwei Abschnitte desselben UV mit je einem Kontext)
        for f in fest:
            if f in gewaehlt or f in hier or uv not in pool.aufgaben[f].uv:
                continue
            fk = pool.aufgaben[f].kontext
            if fk and fk != kontext and any(str(x.get("kontext") or "") == fk and str(x["uv"]) in pool.aufgaben[f].uv
                                            for x in plan["abschnitte"]):
                continue
            for x in huelle(pool, f):
                if x not in gewaehlt and x not in hier:
                    hier.append(x)
        if not familie_ok(hier, familien):
            raise BauFehler(f"Abschnitt {nr} ({uv}): feste Aufgaben enthalten zwei Mitglieder derselben familie.")
        fest_be = sum((pool.aufgaben[x].be for x in hier), Fraction(0))
        rest = ziel - fest_be
        if rest < 0:
            raise BauFehler(f"Abschnitt {nr} ({uv}): feste Aufgaben haben {ap.fmt(fest_be)} BE, "
                            f"mehr als die geplanten {ap.fmt(ziel)} BE.")
        belegt = familien | {pool.aufgaben[x].familie for x in hier if pool.aufgaben[x].familie}

        # Kandidaten: Aufgabe + Voraussetzungen als Bündel
        kand = []
        for aid in sorted(pool.aufgaben):
            a = pool.aufgaben[aid]
            if uv not in a.uv or aid in gewaehlt or aid in hier or aid in raus:
                continue
            if plan.get("nur_geprueft") and a.status != "geprüft":
                continue
            if plan.get("typ") and str(a.meta.get("typ")) != str(plan["typ"]):
                continue
            if kontext and a.kontext != kontext:
                continue
            buendel = [x for x in huelle(pool, aid) if x not in gewaehlt and x not in hier]
            if any(x in raus for x in buendel):
                continue
            if ohne_ausserhalb and any(pool.aufgaben[x].klp_ausserhalb for x in buendel):
                continue
            if plan.get("nur_geprueft") and any(pool.aufgaben[x].status != "geprüft" for x in buendel):
                continue
            if not familie_ok(buendel, belegt):
                continue
            kand.append(buendel)
        rng.shuffle(kand)

        loesungen: list[frozenset] = []
        summen: set[Fraction] = set()
        knoten = 0

        def be_von(ids) -> Fraction:
            return sum((pool.aufgaben[x].be for x in ids), Fraction(0))

        def suche(i: int, menge: frozenset, summe: Fraction, fam: frozenset):
            nonlocal knoten
            knoten += 1
            if knoten > MAX_KNOTEN or len(loesungen) >= MAX_LOESUNGEN:
                return
            summen.add(summe)
            if summe == rest:
                loesungen.append(menge)
                return
            for j in range(i, len(kand)):
                neu = [x for x in kand[j] if x not in menge]
                if not neu:
                    continue
                s = summe + be_von(neu)
                if s > rest:
                    continue
                f = [pool.aufgaben[x].familie for x in neu if pool.aufgaben[x].familie]
                if set(f) & fam:
                    continue
                suche(j + 1, menge | frozenset(neu), s, fam | frozenset(f))

        suche(0, frozenset(), Fraction(0), frozenset(belegt))
        if not loesungen:
            liste = ", ".join(f"{b[-1] if len(b) == 1 else '+'.join(b)} ({ap.fmt(be_von(b))} BE)"
                              for b in sorted(kand)) or "keine"
            moeglich = ", ".join(ap.fmt(s + fest_be) for s in sorted(summen) if s > 0) or "keine"
            raise BauFehler(
                f"Abschnitt {nr} ({uv}): {ap.fmt(ziel)} BE sind mit den verfügbaren Aufgaben nicht genau "
                f"erreichbar.\n  Verfügbar (nach ohne, familie, Voraussetzungen): {liste}\n"
                f"  Erreichbare Summen: {moeglich}\n"
                f"  Tipp: Punkte des Abschnitts anpassen, `ohne` lockern oder Aufgaben ergänzen.")

        def bewertung(m: frozenset):
            ids = list(m) + hier
            ke = {ap.norm(k) for x in ids for k in pool.aufgaben[x].ke} - ke_alt
            afb: dict[str, Fraction] = {}
            for x in ids:
                for k, v in afb_be(pool.aufgaben[x]).items():
                    afb[k] = afb.get(k, Fraction(0)) + v
            return (len(ke), -_abweichung(afb, ziel_afb))

        beste, beste_w = None, None
        for m in loesungen:              # Reihenfolge aus dem gemischten Suchlauf: bei Gleichstand gewinnt die erste
            w = bewertung(m)
            if beste_w is None or w > beste_w:
                beste, beste_w = m, w
        ids = hier + sorted(beste)
        ids = ordne(pool, ids)
        gewaehlt += ids
        familien |= {pool.aufgaben[x].familie for x in ids if pool.aufgaben[x].familie}
        ke_alt |= {ap.norm(k) for x in ids for k in pool.aufgaben[x].ke}
        erg.append((abschn, ids))
    return erg


def ordne(pool: ap.Pool, ids: list[str]) -> list[str]:
    """Voraussetzungen zuerst; sonst nach AFB (I vor III), dann ID."""
    rest = sorted(ids, key=lambda x: (AFB_RANG.get(pool.aufgaben[x].afb, 9), x))
    erg: list[str] = []
    while rest:
        for x in rest:
            if all(s not in rest for s in pool.aufgaben[x].setzt_voraus):
                erg.append(x)
                rest.remove(x)
                break
        else:                            # Zyklus (meldet pruefe_pool) – Reihenfolge beibehalten
            erg += rest
            break
    return erg


# ---------------------------------------------------------------- Ausgabe

def trenne_eh(body: str) -> tuple[str, str]:
    """Aufgabentext ohne den Block ::: erwartungshorizont und den Block selbst (leer, wenn es keinen gibt)."""
    zeilen = body.split("\n")
    _, _, start = ap.erwartungshorizont(body)
    if start < 0:
        return body, ""
    ende = start + 1
    while ende < len(zeilen) and not ap.DIV_ENDE.match(zeilen[ende].strip()):
        ende += 1
    return "\n".join(zeilen[:start] + zeilen[ende + 1:]), "\n".join(zeilen[start:ende + 1])


def einruecken(text: str, n: int = 3) -> str:
    return "\n".join((" " * n + z) if z.strip() else "" for z in text.strip("\n").split("\n"))


def lade_notenschluessel(plan: dict, pool_wurzel: Path, bereich: str = "Sek II") -> dict | None:
    """Schema aus `<pool>/notenschluessel/<name>.yaml`, Name oder Pfad im Bauplan. Standard für Sek II
    (EF und Q-Phase): `zentralabitur`. Für Sek I gibt es keinen Standard: None (der Bau warnt und
    druckt keine Tabelle)."""
    name = plan.get("notenschluessel") or ("zentralabitur" if bereich == "Sek II" else None)
    if not name:
        return None
    if not isinstance(name, str):
        raise BauFehler("notenschluessel: Dateiname angeben (pool/notenschluessel/<name>.yaml), "
                        "z. B. notenschluessel: skaleneditor")
    datei = ap.suche_pooldatei(pool_wurzel, f"notenschluessel/{name if name.endswith('.yaml') else name + '.yaml'}")
    if datei is None and Path(name).is_file():
        datei = Path(name)
    if datei is None:
        raise BauFehler(f"Notenschlüssel „{name}“ nicht gefunden (erwartet: pool/notenschluessel/{name}.yaml).")
    try:
        daten = yaml.safe_load(datei.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        raise BauFehler(f"Notenschlüssel {datei} nicht lesbar: {e}") from None
    fehler = pruefe_pool.pruefe_zusatzdatei(datei)
    if fehler:
        raise BauFehler(f"Notenschlüssel {datei.name}: " + "; ".join(fehler))
    daten["datei"] = datei.name
    return daten


def schwellen(gesamt: Fraction, bereich: str, schema: dict) -> tuple[str, list[tuple[int, Fraction, Fraction]]]:
    """Art (`notenpunkte` oder `noten`) und je Stufe (Notenpunkte bzw. Note, Prozent, ab BE), beste Stufe zuerst.
    Absolute Punkte immer auf ganze Punkte aufgerundet (wie die Notensoftware); die unterste Stufe (0 NP bzw. 6) fehlt."""
    art = "notenpunkte" if (bereich == "Sek II" and schema.get("notenpunkte")) or not schema.get("noten") else "noten"
    prozent = {int(k): Fraction(str(v)) for k, v in (schema.get(art) or {}).items()}
    stufen = sorted(prozent.items(), reverse=(art == "notenpunkte"))
    return art, [(k, p, Fraction(math.ceil(p * gesamt / 100))) for k, p in stufen]


def notenschluessel(gesamt: Fraction, plan: dict, bereich: str, schema: dict | None) -> str:
    if schema is None:
        return ("## Notenschlüssel\n\nKein Notenschlüssel gewählt: Im Bauplan `notenschluessel: <name>` "
                "angeben (Dateien in `pool/notenschluessel/`)." + absenkung(plan))
    art = "notenpunkte" if (bereich == "Sek II" and schema.get("notenpunkte")) or not schema.get("noten") else "noten"
    prozent = {int(k): Fraction(str(v)) for k, v in (schema.get(art) or {}).items()}
    status = schema.get("status")

    def ab(p: Fraction) -> str:
        """Absolute Punkte, immer auf ganze Punkte aufgerundet (wie die Notensoftware)."""
        return ap.fmt(Fraction(math.ceil(p * gesamt / 100)))

    zeilen = ["## Notenschlüssel" + (" (Vorschlag)" if status == "ungeprueft" else ""), ""]
    if status == "geprueft":
        zeilen.append(f"Quelle: {schema.get('quelle')} (Datei `{schema['datei']}`).")
    elif status == "lehrkraft":
        zeilen.append(f"**Schlüssel der Lehrkraft (Skaleneditor)**. Quelle: {schema.get('quelle')} "
                      f"(Datei `{schema['datei']}`).")
    else:
        zeilen.append("**Vorschlag, Schwellen noch nicht an der amtlichen Quelle geprüft** "
                      f"(Datei `{schema['datei']}`, status: ungeprueft).")
    if schema.get("hinweis"):
        zeilen.append(str(schema["hinweis"]) + ".")
    zeilen.append(f"Grenzen in Punkten (BE) für {ap.fmt(gesamt)} Punkte, auf ganze Punkte aufgerundet.")
    zeilen.append("")
    if art == "notenpunkte":
        zeilen += ["| Notenpunkte | ab BE | ab Prozent |", "|---|---|---|"]
        for np_, p in sorted(prozent.items(), reverse=True):
            zeilen.append(f"| {np_} | {ab(p)} | {ap.fmt(p)} % |")
        unter = min(prozent.values())
        zeilen.append(f"| 0 | unter {ab(unter)} | unter {ap.fmt(unter)} % |")
    else:
        zeilen += ["| Note | ab BE | ab Prozent |", "|---|---|---|"]
        for n, p in sorted(prozent.items()):
            zeilen.append(f"| {n} | {ab(p)} | {ap.fmt(p)} % |")
        unter = min(prozent.values())
        zeilen.append(f"| 6 | unter {ab(unter)} | unter {ap.fmt(unter)} % |")
    return "\n".join(zeilen) + absenkung(plan)


ABSENKUNG = ("Bei gehäuften Verstößen gegen die sprachliche Richtigkeit und die äußere Form kann die "
             "Bewertung um ein oder zwei Notenpunkte herabgesetzt werden (§ 13 (2) APO-GOSt; "
             "Quelle: Anlage 4 Zentralabitur).")
# EF: amtlich eine Notenstufe (QUA-LiS, Hinweise zur Korrektur von Klausuren Chemie, 02.02.2016)
ABSENKUNG_EF = ("Bei gehäuften Verstößen gegen die sprachliche Richtigkeit und die äußere Form kann die "
                "Bewertung um eine Notenstufe herabgesetzt werden (§ 13 (2) APO-GOSt; "
                "Quelle: QUA-LiS, Hinweise zur Korrektur von Klausuren Chemie).")


def absenkung(plan: dict) -> str:
    """Nur Hinweis, keine Berechnung; Standard an, mit `absenkung_hinweis: false` abschaltbar."""
    if not plan.get("absenkung_hinweis", True):
        return ""
    stufe = str(plan.get("stufe") or plan.get("kurs") or "").strip().lower()
    return "\n\n" + (ABSENKUNG_EF if stufe.startswith("ef") else ABSENKUNG)


def bestimme_zeit(plan: dict, pool_wurzel: Path) -> tuple[int, str | None]:
    """`zeit_min` des Bauplans, sonst Standard aus `klausurzeiten.yaml` nach `stufe` und `kurs`."""
    if plan.get("zeit_min") not in (None, ""):
        try:
            return int(plan["zeit_min"]), None
        except (TypeError, ValueError):
            raise BauFehler("zeit_min: ganze Zahl (Minuten)") from None
    datei = ap.suche_pooldatei(pool_wurzel, "klausurzeiten.yaml")
    if datei is None:
        raise BauFehler("zeit_min fehlt und pool/klausurzeiten.yaml gibt es nicht.")
    daten = yaml.safe_load(datei.read_text(encoding="utf-8")) or {}
    tabelle = daten.get("minuten") or {}
    stufe = str(plan.get("stufe")).lower()
    if stufe not in tabelle:
        raise BauFehler(f"stufe „{plan.get('stufe')}“ unbekannt (klausurzeiten.yaml kennt: {', '.join(tabelle)}).")
    m = re.search(r"\b(gk|lk)\d*\b", str(plan.get("kurs", "")).lower())   # auch „Q1 GK1“, „Q2 LK2“
    kurs = m.group(1) if m else (next(iter(tabelle[stufe])) if len(tabelle[stufe]) == 1 else "")
    if kurs not in tabelle[stufe]:
        raise BauFehler("kurs: GK oder LK angeben (z. B. kurs: \"Q1 GK\"), damit die Dauer aus der Stufe folgt.")
    minuten = tabelle[stufe][kurs]
    if minuten is None:
        raise BauFehler(f"Für {plan.get('stufe')} {kurs.upper()} gibt es keinen festen Wert (Abiturbedingungen); "
                        "zeit_min im Bauplan angeben.")
    return int(minuten), f"Bearbeitungszeit {minuten} min aus {datei.name} ({daten.get('quelle', 'ohne Quelle')})."


def baue(plan: dict, pool: ap.Pool, plan_pfad: Path, aus: Path, name: str) -> tuple[Path, Path, list[str]]:
    """Schreibt <aus>/<name>.md, <aus>/<name>.verwendet.yaml und <aus>/img/. Liefert Pfade und Hinweise."""
    hinweise: list[str] = []
    zeit, zeit_hinweis = bestimme_zeit(plan, pool.wurzel)
    plan = {**plan, "zeit_min": zeit}
    if zeit_hinweis:
        hinweise.append(zeit_hinweis)
    uvs = ap.lade_stufen()
    for a in plan["abschnitte"]:
        if str(a["uv"]) not in uvs:
            raise BauFehler(f"UV „{a['uv']}“ unbekannt (Form <stufe>-<nr>, z. B. q2-gk-08).")
    bereich = uvs[str(plan["abschnitte"][0]["uv"])]["bereich"]
    schema = lade_notenschluessel(plan, pool.wurzel, bereich)
    if schema is None:
        hinweise.append("WARNUNG: Kein Notenschlüssel gewählt; die Klausur druckt keine Notentabelle "
                        "(Bauplan: notenschluessel: <name>, Dateien in pool/notenschluessel/).")
    klausuren = Klausuren(pool)
    auswahl = waehle(pool, plan, klausuren)
    selbst = plan_pfad.stem   # Name der Klausur = Dateiname des Bauplans (eine Kopie gleichen Namens ist dieselbe Klausur)
    doppelt = abgleich(selbst, [x for _, xs in auswahl for x in xs], plan, klausuren)
    if doppelt:
        raise BauFehler("Abgleich mit den anderen Klausuren:\n  " + "\n  ".join(doppelt))
    alle = [x for _, ids in auswahl for x in ids]
    gesamt = ap.zahl(plan["punkte_gesamt"])
    zeit_summe = sum(int(pool.aufgaben[x].meta.get("zeit_min") or 0) for x in alle)
    # `zeit_min` der Aufgaben ist auf ganze Minuten gerundet (höchstens 0,5 min je Aufgabe): Rundung nicht als Überschreitung melden
    if zeit_summe - len(alle) / 2 > int(plan["zeit_min"]):
        hinweise.append(f"Bearbeitungszeit der Aufgaben ({zeit_summe} min) übersteigt zeit_min ({plan['zeit_min']} min).")
    if plan.get("halbe_punkte") != "erlaubt":
        halb = [f"{x} (Teil {', '.join(s for s in st)})" for x in alle if (st := ap.halbe_punkte(pool.aufgaben[x]))]
        if halb:
            hinweise.append("WARNUNG: Die Klausur enthält halbe Punkte (0,5): " + "; ".join(halb)
                            + ". Ganze Punkte sind der Standard (Bauplan: halbe_punkte: erlaubt schaltet die Warnung ab).")
    entwurf = [x for x in alle if pool.aufgaben[x].status != "geprüft"]
    if entwurf:
        hinweise.append("Aufgaben mit Status „Entwurf“ (fachlich noch nicht geprüft): " + ", ".join(entwurf))
    fest = {str(x) for x in plan.get("aufgaben") or []}
    ausserhalb = [x for x in alle if pool.aufgaben[x].klp_ausserhalb]
    if ausserhalb:
        def klp_text(x: str) -> str:
            a = pool.aufgaben[x]
            rest = [a.klp_hinweis] if a.klp_hinweis else []
            if plan.get("ausserhalb_klp") == "ausschliessen" and x in fest:
                rest.append("feste Aufgabe, trotz ausserhalb_klp: ausschliessen übernommen")
            return f"{x} ({'; '.join(rest)})" if rest else x
        hinweise.append("Aufgaben außerhalb des KLP (nicht oder nicht mehr Teil des Kernlehrplans der Stufe; "
                        "Vertiefung, vor dem Einsatz entscheiden): " + "; ".join(klp_text(x) for x in ausserhalb))
    mat_ausserhalb = sorted({m for x in alle for m in pool.aufgaben[x].material if pool.material[m].klp_ausserhalb})
    if mat_ausserhalb:
        hinweise.append("Material außerhalb des KLP: " + "; ".join(
            f"{m} ({pool.material[m].klp_hinweis})" if pool.material[m].klp_hinweis else m for m in mat_ausserhalb))

    # Material nummerieren (Reihenfolge des ersten Auftretens)
    mat_nr: dict[str, str] = {}
    for x in alle:
        for m in pool.aufgaben[x].material:
            mat_nr.setdefault(m, f"M{len(mat_nr) + 1}")

    def ersetze(text: str) -> str:
        return ap.MAT_PLATZHALTER.sub(lambda m: mat_nr.get(m.group(1), m.group(0)), text)

    img_dir = aus / "img"
    abb = 0
    aufbau = plan.get("aufbau") or AUFBAU[0]

    def bilder(text: str, ordner: Path, praefix: str, nummerieren: bool) -> str:
        """Abbildungen nach img/ kopieren (Name mit Präfix der Material- bzw. Aufgaben-ID) und den Pfad umschreiben.
        Material: Bildunterschrift wird „Abbildung n: …“. Abbildungen im Erwartungshorizont (Lösungsbilder) bleiben
        ohne Nummer, damit die Nummern in Schüler- und Lösungsfassung gleich sind."""
        def bild(mo):
            nonlocal abb
            cap, datei, rest = mo.group(1), mo.group(2), mo.group(3) or ""
            ziel = f"{praefix}-{Path(datei).name}" if not Path(datei).name.startswith(praefix) else Path(datei).name
            img_dir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ordner / datei, img_dir / ziel)
            if nummerieren and cap.strip() and not cap.startswith("Abbildung"):
                abb += 1
                cap = f"Abbildung {abb}: {cap}"
            return f"![{cap}](img/{ziel}){rest}"
        return BILD.sub(bild, text)

    def material_md(mid: str, ebene: str = "##", teilbar: bool = False) -> str:
        """Materialblock M1 … . `teilbar`: der Block darf über eine Seite laufen (Abbildungen, Tabellen und die
        Überschrift mit dem ersten Absatz bleiben zusammen), damit unter den Arbeitsaufträgen keine halbe Seite frei bleibt."""
        m = pool.material[mid]
        body = bilder(m.body.strip(), m.pfad.parent, mid, True)
        kopf = "::::: {.klausurmaterial .teilbar}" if teilbar else "::::: klausurmaterial"
        teile = [kopf, f"{ebene} {mat_nr[mid]}: {m.meta.get('titel', mid)}", "", ersetze(body)]
        if m.meta.get("quelle"):
            teile += ["", f"[Quelle: {m.meta['quelle']}]{{.quellenangabe}}"]
        return "\n".join(teile + [":::::"])

    def aufgabe_text(a: ap.Aufgabe) -> str:
        return bilder(ersetze(a.body), a.pfad.parent, a.id, False)

    md: list[str] = []
    aspekt = [str(plan.get("typ") or "Klausur"), f"{plan['zeit_min']} Minuten", f"{ap.fmt(gesamt)} BE"]
    datum = ""
    if plan.get("datum"):
        d = plan["datum"]
        d = d if isinstance(d, dt.date) else dt.date.fromisoformat(str(d))
        datum = d.strftime("%d.%m.%Y")
        aspekt.append(datum)
    fach = str(plan.get("fach") or fach_mod.name())
    kopf = {"fach": fach, "kurs": str(plan.get("kurs", "")), "thema": str(plan["titel"]),
            "aspekt": " – ".join(aspekt), "ab": str(plan.get("typ") or "Klausur"), "titel": str(plan["titel"]),
            "punkte_einheit": "BE"}
    layout = plan.get("layout")
    if layout:
        kopf.update(layout_kopf(plan, fach, datum, img_dir, hinweise))
    md += ["---", yaml.safe_dump(kopf, allow_unicode=True, sort_keys=False).strip(), "---", ""]
    if layout:
        md += titelblock(plan, fach, datum)
    else:
        gruppe = f" gruppe={plan['gruppe']}" if plan.get("gruppe") else ""
        md += [f"::: {{.testkopf{gruppe} punkte={ap.fmt(gesamt).replace(',', '.')}}}", ":::", ""]
    try:
        plan_rel = plan_pfad.resolve().relative_to(ap.ROOT).as_posix()
    except ValueError:
        plan_rel = plan_pfad.name
    md += ["::: loesung",
           f"**Erwartungshorizont und Hinweise für die Lehrkraft.** Zusammengestellt aus dem Aufgabenpool "
           f"mit `tools/klausur_bauen.py` (Bauplan `{plan_rel}`, seed {plan.get('seed', 0)}). "
           f"Die BE je Teilleistung stehen in den Tabellen unter jeder Aufgabe.", ""]
    md += [f"- {h}" for h in hinweise] + [":::", ""]
    hinweis_text = str(plan.get("hinweise") or f"Bearbeitungszeit: {plan['zeit_min']} Minuten. "
                       "Die Bewertungseinheiten (BE) stehen hinter jeder Teilaufgabe.")
    md += ["::: klausurhinweise", hinweis_text, ":::", ""] if layout else [hinweis_text, ""]

    gezeigt: set[str] = set()
    if aufbau == "material_zuerst":
        for _, ids in auswahl:
            for x in ids:
                for m in pool.aufgaben[x].material:
                    if m not in gezeigt:
                        gezeigt.add(m)
                        md += [material_md(m), ""]
            md.append(":::: {.aufgaben kopf=nein}")
            for x in ids:
                a = pool.aufgaben[x]
                body = einruecken(aufgabe_text(a))
                # erste Zeile: Thema der Aufgabe (kursiv), dann Aufgabentext
                md += [f"1. *{a.meta.get('thema', x)}*", "", body, ""]
            md += ["::::", ""]
    else:
        # Wie die Klausuren der Lehrkraft und das Abitur: je Aufgabe Überschrift mit Thema (Kontext),
        # Arbeitsaufträge, danach das Material (nur, was noch nicht gezeigt ist); der Erwartungshorizont folgt
        # im Lösungsteil hinter dem Material.
        for i, x in enumerate(alle, 1):
            a = pool.aufgaben[x]
            text, eh = trenne_eh(aufgabe_text(a))
            klasse = " {.neueseite}" if plan.get("neue_seite_je_aufgabe") and i > 1 else ""
            # Einleitung (Text vor der ersten Teilaufgabe a) steht unter der Überschrift, vor den Arbeitsaufträgen
            zeilen = text.strip().split("\n")
            n = next((k for k, z in enumerate(zeilen) if ap.TEIL_ZEILE.match(z)), 0)
            einleitung, auftraege = "\n".join(zeilen[:n]).strip(), "\n".join(zeilen[n:]).strip()
            md += [f"## Aufgabe {i}: {a.meta.get('thema', x)} ({ap.fmt(a.be)} BE){klasse}", ""]
            if einleitung:
                md += [einleitung, ""]
            md += [f"### {UEBERSCHRIFT_AUFTRAEGE}", "", "::: arbeitsauftraege", auftraege, ":::", ""]
            neu_m = [m for m in a.material if m not in gezeigt]
            if neu_m:
                # optional: Material dieser Aufgabe beginnt auf einer neuen Seite (Bauplan `neue_seite_vor_material`)
                nmk = " {.neueseite}" if x in (plan.get("neue_seite_vor_material") or []) else ""
                md += [f"### {UEBERSCHRIFT_MATERIAL}{nmk}", ""]
                for m in neu_m:
                    gezeigt.add(m)
                    md += [material_md(m, "####", teilbar=True), ""]
            if eh:
                md += [eh.strip(), ""]

    if layout and plan.get("bewertungsbogen", True):
        md += bewertungsbogen(pool, alle, plan, gesamt, datum, ersetze)

    # Lösungsfassung: Übersicht
    nr = {x: i + 1 for i, x in enumerate(alle)}
    ue = []
    ue += ["::: loesung", "## Übersicht der Aufgaben", "",
          "| Nr. | Aufgabe (ID) | UV | AFB | Operatoren | BE | Status |",
          "|---|--------------|-----|-----|--------|--|-----|"]
    for x in alle:
        a = pool.aufgaben[x]
        afb = ", ".join(f"{k} {ap.fmt(v)}" for k, v in sorted(afb_be(a).items(), key=lambda kv: AFB_RANG[kv[0]]))
        ue.append(f"| {nr[x]} | {a.meta.get('thema', x)} ({x}) | {', '.join(a.uv)} | {afb} | "
                  f"{', '.join(a.operatoren)} | {ap.fmt(a.be)} | {a.status}{' · außerhalb KLP' if a.klp_ausserhalb else ''} |")
    ue += [":::", "", "::: loesung", "## Kompetenzerwartungen", "", "| Kompetenzerwartung (KLP, Wortlaut) | Aufgaben |",
           "|------------------------------------------|-----|"]
    ke: dict[str, list] = {}
    for x in alle:
        for k in pool.aufgaben[x].ke:
            ke.setdefault(k, []).append(str(nr[x]))
    for k, n in ke.items():
        ue.append(f"| {k} | {', '.join(n)} |")
    afb_sum: dict[str, Fraction] = {}
    for x in alle:
        for k, v in afb_be(pool.aufgaben[x]).items():
            afb_sum[k] = afb_sum.get(k, Fraction(0)) + v
    ziel = plan.get("afb_anteile") or {}
    ue += [":::", "", "::: loesung", "## Anforderungsbereiche", "", "| AFB | BE | Anteil | Ziel laut Bauplan |", "|---|---|---|---|"]
    for k in AFB_RANG:
        v = afb_sum.get(k, Fraction(0))
        ue.append(f"| {k} | {ap.fmt(v)} | {round(v / gesamt * 100)} % | "
                  f"{(str(ziel[k]) + ' %') if k in ziel else '–'} |")
    ue += [":::", "", "::: loesung", notenschluessel(gesamt, plan, bereich, schema), ":::", ""]
    kennung = str(plan.get("kennung") or plan["titel"])
    verwendet = {"kennung": kennung, "bauplan": plan_rel, "seed": plan.get("seed", 0), "aufgaben": alle}
    vy = ("# Verwendete Aufgaben; den Abgleich mit anderen Klausuren macht der Klausurbau über die Baupläne\n"
          + yaml.safe_dump(verwendet, allow_unicode=True, sort_keys=False))
    ue += ["::: loesung", "## Verwendete Aufgaben", "", "```yaml", vy.strip(), "```", ":::", ""]
    md += ue

    aus.mkdir(parents=True, exist_ok=True)
    ziel_md = aus / f"{name}.md"
    ziel_md.write_text("\n".join(md), encoding="utf-8")
    # Rückgabefassung des Erwartungshorizonts (nur mit layout; Bauplan `rueckgabe: false` schaltet sie ab)
    ziel_rg = rueckgabe_pfad(ziel_md)
    if layout and plan.get("rueckgabe", True):
        rg = rueckgabe(pool, alle, plan, gesamt, bereich, schema, datum, fach, kopf,
                       lambda a: trenne_eh(aufgabe_text(a))[1])
        ziel_rg.write_text("\n".join(rg), encoding="utf-8")
    elif ziel_rg.exists():
        ziel_rg.unlink()
    ziel_v = aus / f"{name}.verwendet.yaml"
    ziel_v.write_text(vy, encoding="utf-8")
    return ziel_md, ziel_v, hinweise


# ---------------------------------------------------------------- Layout klausur_oberstufe (tools/layout.py)

def layout_kopf(plan: dict, fach: str, datum: str, img_dir: Path, hinweise: list[str]) -> dict:
    """Zusätzliche Angaben im YAML-Kopf für das Layout: Kopfzeile (Schule, Wappen, Fach und Kurs) und Fußzeile.
    Das Wappen wird nach img/ kopiert, damit die Klausur ohne Repo-Pfade exportiert werden kann."""
    try:
        schule, s_hinweise = lay.lade_schule(plan.get("schule"))
    except lay.LayoutFehler as e:
        raise BauFehler(str(e)) from None
    hinweise += s_hinweise
    kurs, typ = str(plan.get("kurs", "")).strip(), str(plan.get("typ") or "Klausur")
    # formel_umbruch: lange Reaktionsgleichungen dürfen im schmaleren Satzspiegel umbrechen (filter/arbeitsblatt.lua)
    k = {"layout": str(plan["layout"]), "kopf_rechts": f"{fach} {kurs}".strip(), "formel_umbruch": True}
    if schule["name"]:
        k["schule"] = schule["name"]
    if schule["ort"]:
        k["schule_ort"] = schule["ort"]
    if schule["wappen"] is not None:
        img_dir.mkdir(parents=True, exist_ok=True)
        ziel = f"schule-{schule['wappen'].name}"
        shutil.copyfile(schule["wappen"], img_dir / ziel)
        k["wappen"] = f"img/{ziel}"
        k["wappen_hoehe_mm"] = f"{schule['wappen_hoehe_mm']:g}"
    # Rand oben = Kopfzeile (10 mm Abstand + Wappen bzw. zwei Textzeilen) + Namenszeile (nur Schülerfassung) + Luft
    kopf_mm = max(schule["wappen_hoehe_mm"] if schule["wappen"] is not None else 0, 11)
    k["rand_oben_mm"] = f"{round(10 + kopf_mm + 17)}"
    k["rand_oben_lehrkraft_mm"] = f"{round(10 + kopf_mm + 7)}"
    if datum:
        k["datum_text"] = datum
    k["fusszeile"] = str(plan.get("fusszeile") or " – ".join(x for x in (f"{typ} {kurs}".strip(), datum) if x))
    return k


NAMENSLINIE = "\\_" * 30


def titelblock(plan: dict, fach: str, datum: str) -> list[str]:
    """Titel wie in Abiturklausuren: Balken „Unterlagen für die Lehrkraft“ (nur Lösungsfassung), Titel, Fach und Kurs.
    Die Namenszeile steht im PDF in der Kopfzeile jeder Seite; im Word-Dokument als Absatz (nur Schülerfassung)."""
    unter = ", ".join(x for x in (fach, str(plan.get("kurs", "")).strip()) if x)
    unter += f" – {datum}" if datum else ""
    unter += f" – Gruppe {plan['gruppe']}" if plan.get("gruppe") else ""
    return [":::: klausurtitel", "::: loesung", "::: {.lehrkraftbalken custom-style=\"Lehrkraftbalken\"}",
            "Unterlagen für die Lehrkraft", ":::", ":::", "",
            "::: {.titelzeile custom-style=\"Klausurtitel\"}", str(plan["titel"]), ":::", "",
            "::: {.unterzeile custom-style=\"Klausuruntertitel\"}", unter, ":::", "::::", "",
            ":::: schueler", "::: {.namenszeile custom-style=\"Namenszeile\"}", f"Name: {NAMENSLINIE}", ":::", "::::", ""]


def kurzform(text: str, laenge: int = 70) -> str:
    """Anforderung für den Bewertungsbogen: Text der EH-Zeile bis „z. B.“, ohne Hervorhebung und Formeln, gekürzt."""
    t = re.split(r",?\s+z\.\s?B\.", text, maxsplit=1)[0]
    t = re.sub(r"\$[^$]*\$", "…", t)
    t = re.sub(r"\*\*|__|(?<!\w)\*|\*(?!\w)", "", t)
    t = " ".join(t.replace("|", "/").split()).rstrip(" :;,")
    if len(t) <= laenge:
        return t
    return t[:laenge].rsplit(" ", 1)[0].rstrip(" ,;:") + " …"


def bewertungsbogen(pool: ap.Pool, alle: list[str], plan: dict, gesamt: Fraction, datum: str, ersetze) -> list[str]:
    """Bewertungsbogen (nur Lösungsfassung, neue Seite): je Aufgabe die Zeilen des Erwartungshorizonts mit Teil,
    gekürzter Anforderung und höchster BE-Zahl, eine Spalte für die erreichten BE; danach die Gesamtsumme und die Note."""
    kurs = str(plan.get("kurs", "")).strip()
    zeilen = [":::: {.loesung .bewertungsbogen}", "## Bewertungsbogen {.neueseite}", "",
              f"Name: {NAMENSLINIE}" + (f"\u2003\u2003Kurs: {kurs}" if kurs else "")
              + (f"\u2003\u2003Datum: {datum}" if datum else ""), ""]
    summen = []
    for i, x in enumerate(alle, 1):
        a = pool.aufgaben[x]
        eh, _ = ap.eh_tabelle(ap.erwartungshorizont(ersetze(a.body))[0])
        thema = a.meta.get("thema", x)
        zeilen += [f"### Aufgabe {i}: {thema}", "",
                   "| Teil | Anforderungen: Die Schülerin oder der Schüler … | max. BE | erreicht |",
                   "|---|------------------------------|---|---|"]
        vorher = None
        for z in eh:
            teil = f"{z.teil})" if z.teil and z.teil != vorher else ""
            vorher = z.teil
            zeilen.append(f"| {teil} | {kurzform(z.text)} | {ap.fmt(z.be) if z.be is not None else z.roh_be} | |")
        zeilen += [f"| | **Summe Aufgabe {i}** | **{ap.fmt(a.be)}** | |", ""]
        summen.append((i, a.be))
    zeilen += ["### Gesamt", "", "| | max. BE | erreicht |", "|------------------------------|---|---|"]
    zeilen += [f"| Aufgabe {i} | {ap.fmt(b)} | |" for i, b in summen]
    zeilen += [f"| **Summe** | **{ap.fmt(gesamt)}** | |",
               "| Note (Notenschlüssel unten) | | |"]
    if plan.get("absenkung_hinweis", True):
        zeilen.append("| ggf. Absenkung wegen sprachlicher Richtigkeit und äußerer Form | | |")
    zeilen += ["| Datum, Unterschrift | | |", "::::", ""]
    return zeilen


# ---------------------------------------------------------------- Rückgabefassung des Erwartungshorizonts

# Wortnoten zu Notenpunkten (Sek II, § 16 APO-GOSt) und zu Noten (Sek I)
WORTNOTE_NP = {15: "sehr gut plus", 14: "sehr gut", 13: "sehr gut minus", 12: "gut plus", 11: "gut", 10: "gut minus",
               9: "befriedigend plus", 8: "befriedigend", 7: "befriedigend minus", 6: "ausreichend plus",
               5: "ausreichend", 4: "ausreichend minus", 3: "mangelhaft plus", 2: "mangelhaft", 1: "mangelhaft minus",
               0: "ungenügend"}
WORTNOTE = {1: "sehr gut", 2: "gut", 3: "befriedigend", 4: "ausreichend", 5: "mangelhaft", 6: "ungenügend"}
# Kursive Marken im Erwartungshorizont, deren Abschnitt nur für die Lehrkraft ist (Korrekturhinweise, Teilpunkte)
INTERN_MARKE = ("hinweis", "teilpunkte", "korrektur", "bewertung")
MARKE = re.compile(r"\*([A-ZÄÖÜ][^*|\n]{0,80}?):\*")


def ohne_intern(text: str) -> str:
    """Text einer EH-Zeile oder eines Absatzes ohne die Abschnitte mit interner Marke (`*Hinweis:* …` bis zur nächsten
    Marke oder zum Ende). Andere Marken (`*Gleichwertig:*`, `*Mögliche Ergänzung:*`) bleiben."""
    teile, pos = [], 0
    treffer = list(MARKE.finditer(text))
    if not treffer:
        return text.strip()
    teile.append(text[:treffer[0].start()])
    for i, m in enumerate(treffer):
        ende = treffer[i + 1].start() if i + 1 < len(treffer) else len(text)
        if not m.group(1).strip().lower().startswith(INTERN_MARKE):
            teile.append(text[m.start():ende])
    return " ".join(" ".join(teile).split())


def rueckgabe(pool: ap.Pool, alle: list[str], plan: dict, gesamt: Fraction, bereich: str, schema: dict | None,
              datum: str, fach: str, kopf: dict, eh_text) -> list[str]:
    """Schülerfassung des Erwartungshorizonts zur Rückgabe mit der korrigierten Klausur: je Aufgabe die erwarteten
    Leistungen ohne Korrekturhinweise, mit höchster BE-Zahl und Spalte „erreicht“, Lösungsbilder, dann das Ergebnis
    und die Notentabelle mit Wortnote, Notenpunkten und BE. Ohne Bauplan, Status, AFB und Hinweise für die Lehrkraft."""
    typ, kurs = str(plan.get("typ") or "Klausur"), str(plan.get("kurs", "")).strip()
    k = {**kopf, "ab": "Erwartungshorizont", "thema": f"Erwartungshorizont – {plan['titel']}",
         "titel": f"Erwartungshorizont – {plan['titel']}", "fassungen": ["schueler"]}
    if "fusszeile" in k:
        k["fusszeile"] = " – ".join(x for x in (f"Erwartungshorizont {typ} {kurs}".strip(), datum) if x)
    unter = ", ".join(x for x in (str(plan["titel"]), fach, kurs) if x) + (f" – {datum}" if datum else "")
    unter += f" – Gruppe {plan['gruppe']}" if plan.get("gruppe") else ""
    md = ["---", yaml.safe_dump(k, allow_unicode=True, sort_keys=False).strip(), "---", "",
          ":::: klausurtitel", "::: {.titelzeile custom-style=\"Klausurtitel\"}", "Erwartungshorizont und Bewertung", ":::", "",
          "::: {.unterzeile custom-style=\"Klausuruntertitel\"}", unter, ":::", "::::", "",
          ":::: schueler", "::: {.namenszeile custom-style=\"Namenszeile\"}", f"Name: {NAMENSLINIE}", ":::", "::::", "",
          "Die Tabellen nennen je Teilaufgabe die erwarteten Leistungen und die höchstens erreichbaren "
          "Bewertungseinheiten (BE). Die Beispiele („z. B.“) sind mögliche Lösungen: Andere fachlich richtige "
          "Lösungen werden gleichwertig bewertet.", ""]
    summen = []
    for i, x in enumerate(alle, 1):
        a = pool.aufgaben[x]
        zeilen_eh = ap.erwartungshorizont(eh_text(a))[0]
        eh, _ = ap.eh_tabelle(zeilen_eh)
        md += [f"## Aufgabe {i}: {a.meta.get('thema', x)} ({ap.fmt(a.be)} BE)", "",
               "| Teil | Erwartete Leistung | max. BE | erreicht |", "|---|------------------------------|---|---|"]
        vorher = None
        for z in eh:
            teil = f"{z.teil})" if z.teil and z.teil != vorher else ""
            vorher = z.teil
            md.append(f"| {teil} | {ohne_intern(z.text)} | {ap.fmt(z.be) if z.be is not None else z.roh_be} | |")
        md += [f"| | **Summe Aufgabe {i}** | **{ap.fmt(a.be)}** | |", ""]
        # Absätze und Lösungsbilder nach der Tabelle; Absätze mit interner Marke am Anfang entfallen ganz
        rest = "\n".join(z for z in zeilen_eh if not z.strip().startswith("|"))
        for absatz in re.split(r"\n\s*\n", rest.strip()):
            absatz = absatz.strip()
            if not absatz:
                continue
            if BILD.fullmatch(absatz):
                md += [absatz, ""]
                continue
            t = ohne_intern(absatz)
            if t:
                md += [t, ""]
        summen.append((i, a.be))
    md += ["## Ergebnis {.neueseite}" if len(alle) > 1 else "## Ergebnis", "",
           "| | max. BE | erreicht |", "|------------------------------|---|---|"]
    md += [f"| Aufgabe {i} | {ap.fmt(b)} | |" for i, b in summen]
    md += [f"| **Summe** | **{ap.fmt(gesamt)}** | |"]
    if plan.get("absenkung_hinweis", True):
        md.append("| ggf. Absenkung wegen sprachlicher Richtigkeit und äußerer Form | | |")
    if schema is None:
        md += ["| **Note** | | |", ""]
        return md
    art, stufen = schwellen(gesamt, bereich, schema)
    md += [f"| **{'Note (Notenpunkte)' if art == 'notenpunkte' else 'Note'}** | | |", "",
           "Datum, Unterschrift der Lehrkraft: " + NAMENSLINIE, "", "## Notentabelle", ""]
    schritt = Fraction(1, 2) if plan.get("halbe_punkte") == "erlaubt" else Fraction(1)
    if art == "notenpunkte":
        md += ["| Note | Notenpunkte | BE |", "|------------------|---|------|"]
    else:
        md += ["| Note | BE |", "|------------------|------|"]
    oben = gesamt
    for stufe, _, ab in stufen:
        spanne = f"{ap.fmt(ab)} – {ap.fmt(oben)}" if oben > ab else ap.fmt(ab)
        if art == "notenpunkte":
            md.append(f"| {WORTNOTE_NP.get(stufe, '')} | {stufe} | {spanne} |")
        else:
            md.append(f"| {WORTNOTE.get(stufe, str(stufe))} | {spanne} |")
        oben = ab - schritt
    letzte = "0 – " + ap.fmt(oben) if oben >= 0 else "–"
    md.append(f"| ungenügend | 0 | {letzte} |" if art == "notenpunkte" else f"| ungenügend | {letzte} |")
    md.append(absenkung(plan))
    return md + [""]


def trage_verwendet_ein(text: str, label: str) -> str:
    """Hängt `label` an die Liste `verwendet:` im YAML-Kopf an; sonst bleibt die Datei byteidentisch.
    Gibt `text` unverändert zurück, wenn das Label schon vorkommt."""
    m = re.match(r"^---\n(.*?)\n---(\n|$)", text, re.S)
    if not m:
        raise BauFehler("YAML-Kopf fehlt")
    kopf = m.group(1)
    daten = yaml.safe_load(kopf) or {}
    bisher = daten.get("verwendet")
    if isinstance(bisher, str):
        raise BauFehler("verwendet ist keine Liste")
    if label in [str(v) for v in (bisher or [])]:
        return text
    eintrag = json.dumps(label, ensure_ascii=False)
    zeilen = kopf.split("\n")
    idx = next((n for n, z in enumerate(zeilen) if re.match(r"^verwendet\s*:", z)), None)
    if idx is None:
        zeilen.append(f"verwendet: [{eintrag}]")
    else:
        flow = re.match(r"^(verwendet\s*:\s*\[)(.*)(\])(\s*#.*)?\s*$", zeilen[idx])
        if flow:
            innen = flow.group(2).rstrip()
            zeilen[idx] = flow.group(1) + (innen + ", " if innen.strip() else "") + eintrag + flow.group(3) + (flow.group(4) or "")
        elif bisher:                                  # Blockliste
            letzte = idx
            while letzte + 1 < len(zeilen) and re.match(r"^\s*-\s", zeilen[letzte + 1]):
                letzte += 1
            einzug = re.match(r"^(\s*)", zeilen[letzte]).group(1)
            zeilen.insert(letzte + 1, f"{einzug}- {eintrag}" if letzte > idx else f"  - {eintrag}")
        else:                                         # `verwendet:` leer / null
            zeilen[idx] = f"verwendet: [{eintrag}]"
    return "---\n" + "\n".join(zeilen) + text[m.end(1):]


def verbuchen(vy_pfad: Path, label: str, pool_dir: Path) -> tuple[list[str], list[str]]:
    """Trägt `label` in `verwendet:` aller Aufgaben aus `<name>.verwendet.yaml` ein. Liefert (geändert, schon vorhanden).
    Fehlt eine Aufgabendatei, wird nichts geschrieben."""
    if not label.strip():
        raise BauFehler("--label angeben, z. B. --label \"2026-27 Q2 GK Klausur 2\"")
    try:
        ids = [str(x) for x in (yaml.safe_load(vy_pfad.read_text(encoding="utf-8")) or {}).get("aufgaben", [])]
    except (OSError, yaml.YAMLError, AttributeError) as e:
        raise BauFehler(f"{vy_pfad} nicht lesbar: {e}") from None
    if not ids:
        raise BauFehler(f"{vy_pfad.name} enthält keine Aufgaben (Schlüssel `aufgaben`).")
    pool = ap.lade_pool(pool_dir)
    fehlt = [x for x in ids if x not in pool.aufgaben]
    if fehlt:
        raise BauFehler(f"Aufgabendatei fehlt im Pool {pool_dir}: {', '.join(fehlt)}. Es wurde nichts verbucht.")
    neu: dict[Path, str] = {}
    geaendert, vorhanden = [], []
    for x in ids:
        pfad = pool.aufgaben[x].pfad
        alt = pfad.read_bytes().decode("utf-8")
        try:
            nt = trage_verwendet_ein(alt, label)
        except BauFehler as e:
            raise BauFehler(f"{pfad}: {e}. Es wurde nichts verbucht.") from None
        (vorhanden if nt == alt else geaendert).append(x)
        if nt != alt:
            neu[pfad] = nt
    for pfad, nt in neu.items():
        pfad.write_bytes(nt.encode("utf-8"))
    return geaendert, vorhanden


def kompetenzcheck_hinweise(plan: dict, vy: Path, pool: ap.Pool) -> list[str]:
    """Kompetenzcheck als Obermenge der Klausur und Transfer nicht vorweggenommen (Entscheidungen der Lehrkraft 02.12.2026):
    Meldungen für die gebauten Aufgaben, nur auf der Konsole (die Ausgabe bleibt unverändert); der Bau bricht nicht ab."""
    import kompetenzcheck_abdeckung as kca
    ids = [str(x) for x in (yaml.safe_load(vy.read_text(encoding="utf-8")) or {}).get("aufgaben") or []]
    blaetter = kca.Blaetter()
    f, w, _ = kca.pruefe_plan(plan, ids, pool, blaetter, name="Kompetenzcheck")
    tf, tw, liste = kca.pruefe_transfer(plan, ids, pool, name="Transfer")
    best = plan.get(kca.TRANSFER_SCHLUESSEL) or {}
    # Vorfilter nur für nicht bestätigte Transfers (Hinweis, kein Fehler)
    offen = [x for x in liste if not (isinstance(best.get(x[0]), dict) and x[1] in {str(k) for k in best[x[0]]})]
    return ([f"WARNUNG: {x}" for x in f + w + tf + tw]
            + [f"HINWEIS: {x}" for x in kca.vorfilter(plan, offen, pool, blaetter)])


def rueckgabe_pfad(md: Path) -> Path:
    """<name>_Rueckgabe.md neben der Klausur: Erwartungshorizont für die Lernenden (Export nur als Schülerfassung)."""
    return md.with_name(f"{md.stem}_Rueckgabe.md")


def dateiname(plan_pfad: Path) -> str:
    s = plan_pfad.stem
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("Ä", "Ae"), ("Ö", "Oe"), ("Ü", "Ue"), ("ß", "ss")):
        s = s.replace(a, b)
    return re.sub(r"[^A-Za-z0-9_-]+", "_", s).strip("_") or "Klausur"


def main(argv=None) -> int:
    pa = argparse.ArgumentParser(description="Klausur aus dem Aufgabenpool zusammenstellen")
    pa.add_argument("plan_pos", nargs="?", help=argparse.SUPPRESS)
    pa.add_argument("--plan", help="Bauplan (YAML), z. B. pool/bauplaene/q2gk_klausur2.yaml")
    pa.add_argument("--pool", default=str(ap.ROOT / "pool"), help="Pool-Ordner (Standard: pool/)")
    pa.add_argument("--aus", default=str(ap.ROOT / "export" / "klausuren"), help="Ausgabeordner")
    pa.add_argument("--name", help="Dateiname ohne Endung (Standard: Name des Bauplans)")
    pa.add_argument("--datum", help="Datum für Kopf und Titelblatt (JJJJ-MM-TT), steht nicht im Bauplan")
    pa.add_argument("--kurs", help="Kurs für Kopf und Titelblatt (z. B. \"Q1 GK1\"), überschreibt `kurs:` des Bauplans")
    pa.add_argument("--verbuchen", metavar="<name>.verwendet.yaml",
                    help="veraltet: --label in `verwendet:` aller Aufgaben der Datei eintragen (Abgleich über die Baupläne ersetzt das)")
    pa.add_argument("--label", help="Kennung für --verbuchen, z. B. \"2026-27 Q2 GK Klausur 2\"")
    pa.add_argument("--export", action="store_true", help="danach tools/export.sh --docx aufrufen")
    args = pa.parse_args(argv)
    if args.verbuchen:
        try:
            geaendert, vorhanden = verbuchen(Path(args.verbuchen), args.label or "", Path(args.pool).resolve())
        except BauFehler as e:
            print(f"FEHLER: {e}", file=sys.stderr)
            return 1
        print(f"OK verbucht „{args.label}“: {len(geaendert)} Aufgaben ergänzt"
              + (f" ({', '.join(geaendert)})" if geaendert else "")
              + (f"; schon vorhanden: {', '.join(vorhanden)}" if vorhanden else ""))
        return 0
    plan_arg = args.plan or args.plan_pos
    if not plan_arg:
        pa.error("Bauplan fehlt (--plan <datei.yaml>)")
    plan_pfad = Path(plan_arg)
    try:
        plan = lies_plan(plan_pfad)
        if args.datum:
            try:
                plan["datum"] = dt.date.fromisoformat(args.datum)
            except ValueError:
                raise BauFehler(f"--datum {args.datum}: JJJJ-MM-TT angeben") from None
        if args.kurs:
            plan["kurs"] = args.kurs
        pool_dir = Path(args.pool).resolve()
        fehler, _, pool = pruefe_pool.pruefe(pool_dir)
        if fehler:
            raise BauFehler("Der Pool hat Fehler; zuerst beheben (python3 tools/pruefe_pool.py):\n  "
                            + "\n  ".join(fehler[:20]))
        name = args.name or dateiname(plan_pfad)
        md, vy, hinweise = baue(plan, pool, plan_pfad, Path(args.aus), name)
    except BauFehler as e:
        print(f"FEHLER: {e}", file=sys.stderr)
        return 1
    for h in hinweise:
        print(h if h.startswith("WARNUNG") else f"HINWEIS: {h}")
    for h in kompetenzcheck_hinweise(plan, vy, pool):
        print(h)
    rg = rueckgabe_pfad(md)
    print(f"OK {md}\nOK {vy}" + (f"\nOK {rg}" if rg.exists() else ""))
    if args.export:
        import os
        for datei in [md] + ([rg] if rg.exists() else []):
            rel = datei.resolve()
            try:
                rel = rel.relative_to(ap.ROOT)
            except ValueError:
                pass
            r = subprocess.run(["bash", str(ap.KERN / "werkzeuge" / "export.sh"), str(rel), "--docx"], cwd=ap.ROOT,
                               env={**os.environ, "OUT": str(Path(args.aus).resolve())})
            if r.returncode:
                return r.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
