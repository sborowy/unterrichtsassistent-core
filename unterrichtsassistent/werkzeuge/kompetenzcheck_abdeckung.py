#!/usr/bin/env python3
"""Kompetenzcheck als Obermenge der Klausur (Entscheidung der Lehrkraft 02.12.2026; docs/datenformate.md, Abschnitt 9).

Regel: „Der Kompetenzcheck enthält eine Obermenge der für die Klausur relevanten Kompetenzen.“ Alles, was eine Klausur
im AFB I und II verlangt, steht als Punkt im Kompetenzcheck der betroffenen UV, damit sich die Lernenden damit vorbereiten
können. Anforderungen im AFB III (Transfer) brauchen keinen Punkt, sondern den Marker `transfer:`; AFB-III-Übungen sind
erlaubt, der Transfer der Klausur darf aber nicht genau so schon geübt worden sein (siehe unten).

Daten: optionaler Schlüssel `kompetenzcheck:` im Kopf einer Pool-Aufgabe, je Teilaufgabe eine Liste von Einträgen
  kompetenzcheck:
    a: ["QGK-UV08-AB11, Punkt 1 (Fettmolekül)"]
    d: ["QGK-UV08-AB11, Punkt iodzahl", "transfer: Werbeaussage mit dem Messergebnis beurteilen"]
  * `<Kennung>, Punkt <n>`: n-ter Punkt (gezählt über alle Kompetenzcheck-Listen des Blatts, wie im Lehrkraft-Kasten);
    `<Kennung>, Punkt <id>`: Punkt mit stabiler ID (`- [ ] []{#id}Ich kann …`, unsichtbarer Anker im Blatt).
    Optional in Klammern Stichwörter, die im Wortlaut des Punkts stehen müssen (Schutz gegen Umnummerieren).
  * `transfer: <kurz>`: Arbeitsauftrag im AFB III, braucht keinen Punkt (keine Meldung). Plausibilität: hat die
    Teilaufgabe im Erwartungshorizont keine Zeile im AFB III, WARNUNG.
  * `fehlt: <Kompetenz>`: bekannte Lücke im AFB I/II (Vorschlag an die Lehrkraft); WARNUNG, bis der Punkt ergänzt ist.
  Ohne Teilaufgaben a), b) … steht statt der Zuordnung eine Liste.
Bauplan: optional `kompetenzcheck: [QGK-UV08-AB11]` (Kennungen der Blätter mit dem Kompetenzcheck zur Klausur); ohne
  den Schlüssel zählen alle Kompetenzchecks in Blättern der UV aus `abschnitte` (YAML `uv:` des Blatts =
  `datei` des UV in lehrplan/stufen.yaml).

Prüfung (deterministisch, ohne KI):
  pruefe_aufgabe   Form, Teilaufgaben, Verweis auflösbar, Stichwörter im Punkt (FEHLER); `fehlt:` (WARNUNG);
                   `transfer:` ohne AFB-III-Zeile im Erwartungshorizont (WARNUNG).
  pruefe_plan      je Teilaufgabe der Aufgaben eines Bauplans: kein Verweis auf einen Punkt im Kompetenzcheck der
                   Klausur (FEHLER), außer die Teilaufgabe ist mit `transfer:` markiert und hat im Erwartungshorizont
                   nur Zeilen im AFB III; Aufgabe ohne `kompetenzcheck:` (Bestand, WARNUNG); bekannte Lücken (WARNUNG).
Ob der Punkt inhaltlich trägt, prüft die KI-Gegenprüfung im Prüfbericht (CLAUDE.md), nicht dieses Skript.

Transfer nicht vorweggenommen (Entscheidung der Lehrkraft 02.12.2026): Eine `transfer:`-Teilaufgabe darf nicht genau so
(gleicher Kontext, gleiche Fragestellung) schon als Übung oder in einem Arbeitsblatt vorgekommen sein. Der Bauplan bestätigt
das je Transfer:
  transfer_geprueft:
    <aufgaben-id>:
      d: {am: 2026-12-02, beleg: "nicht als Übung vorgekommen (Prüfbericht …)"}
  pruefe_transfer  listet die Transfers; fehlt die Bestätigung: WARNUNG; Form falsch: FEHLER; Bestätigung ohne
                   `transfer:`-Teilaufgabe: WARNUNG.
  vorfilter        Hinweisliste (nie Fehler): Absätze in Blättern der UV des Bauplans und Pool-Aufgaben vom Typ „Übung“, in
                   denen mindestens zwei Schlüsselwörter der Transfer-Teilaufgabe vorkommen (Wörter ab 5 Buchstaben aus
                   Teilaufgabe, Marker und Materialtiteln, ohne Operatoren der Operatorenliste und ohne Funktionswörter).

Aufruf (Repo-Wurzel):  python3 tools/kompetenzcheck_abdeckung.py --plan pool/bauplaene/<name>.yaml [--pool pool]
  druckt je Teilaufgabe der festen Aufgaben die Punkte mit Wortlaut (Grundlage für den Prüfbericht) und die Meldungen.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_nummern  # noqa: E402
import aufgabenpool as ap  # noqa: E402
import dokumente  # noqa: E402
import pruefe_verweise as pv  # noqa: E402

SCHLUESSEL = "kompetenzcheck"
RE_VERWEIS = re.compile(r"^(?P<kennung>[^\s,;]+), Punkt (?P<punkt>\d+|[A-Za-z][\w-]*)(?: \((?P<stich>[^()]+)\))?$")
RE_FEHLT = re.compile(r"^fehlt: *(?P<text>\S.*)$")
RE_TRANSFER = re.compile(r"^transfer: *(?P<text>\S.*)$")


def afb_je_teil(a: ap.Aufgabe) -> dict[str, set[str]]:
    """AFB der Zeilen des Erwartungshorizonts je Teilaufgabe ('' = ohne Angabe)."""
    zeilen, bloecke, _ = ap.erwartungshorizont(a.body)
    if not bloecke:
        return {}
    eh, _ = ap.eh_tabelle(zeilen)
    erg: dict[str, set[str]] = {}
    for z in eh:
        erg.setdefault(z.teil, set()).add(z.afb or "")
    return erg


class Blaetter:
    """Blätter unter <wurzel>/blaetter, nach Kennung; Checklisten werden erst bei Bedarf (Pandoc) gelesen."""

    def __init__(self, wurzel: Path | None = None):
        self.wurzel = Path(wurzel or ap.ROOT)
        self.pfade: dict[str, list[Path]] = {}
        self.uv: dict[Path, str] = {}
        self._blatt: dict[Path, pv.Blatt] = {}
        for p in sorted((self.wurzel / "blaetter").rglob("*.md")):
            try:
                meta = pv.kopf(ab_nummern.quelltext(p, self.wurzel))
            except (OSError, ValueError):
                continue
            if not meta.get("ab"):
                continue
            k = dokumente.kennung(meta["ab"], meta.get("uv"))
            self.pfade.setdefault(k, []).append(p)
            self.uv[p] = pv.norm(str(meta.get("uv") or ""))

    def blatt(self, kennung: str) -> tuple[pv.Blatt | None, str]:
        """(Blatt, Fehlertext)."""
        pfade = self.pfade.get(kennung, [])
        if not pfade:
            return None, f"Kennung „{kennung}“ gehört zu keinem Blatt unter blaetter/"
        if len(pfade) > 1:
            return None, f"Kennung „{kennung}“ mehrdeutig ({', '.join(p.name for p in pfade)})"
        p = pfade[0]
        if p not in self._blatt:
            self._blatt[p] = pv.Blatt(p, self.wurzel)
        return self._blatt[p], ""

    def punkte(self, kennung: str) -> list[dict]:
        """Kompetenzcheck-Punkte des Blatts in Reihenfolge, je {nr, id, text}; leer, wenn unbekannt."""
        b, _ = self.blatt(kennung)
        if b is None:
            return []
        erg = []
        for p in b.punkte:
            if p["check"]:
                # Wortlaut ohne die Verweise hinter „→“ (Stichwörter prüfen nur das „Ich kann …“)
                erg.append({"nr": len(erg) + 1, "id": p.get("id", ""), "text": p["text"].split("→")[0].strip()})
        return erg


def eintraege(meta: dict, teile: list[str]) -> tuple[dict[str, list[str]], list[str]]:
    """Einträge je Teilaufgabe aus `kompetenzcheck:` ('' = ungeteilte Aufgabe) und Formfehler."""
    roh = meta.get(SCHLUESSEL)
    fehler: list[str] = []
    erg: dict[str, list[str]] = {}
    geteilt = any(teile)
    if isinstance(roh, dict):
        if not geteilt:
            return {}, [f"{SCHLUESSEL}: Aufgabe ohne Teilaufgaben – Liste statt Zuordnung angeben"]
        for k, v in roh.items():
            t = str(k).strip().rstrip(")")
            if t not in teile:
                fehler.append(f"{SCHLUESSEL}: Teilaufgabe „{k}“ gibt es nicht (vorhanden: {', '.join(teile)})")
                continue
            erg[t] = [str(x) for x in ap.als_liste(v)]
    elif isinstance(roh, (list, str)):
        if geteilt:
            return {}, [f"{SCHLUESSEL}: je Teilaufgabe angeben (a: […], b: […])"]
        erg[""] = [str(x) for x in ap.als_liste(roh)]
    else:
        return {}, [f"{SCHLUESSEL}: Zuordnung Teilaufgabe -> Liste von Verweisen („<Kennung>, Punkt n“)"]
    for t in teile:
        if not erg.get(t):
            fehler.append(f"{SCHLUESSEL}: Teilaufgabe {t + ')' if t else '(ganze Aufgabe)'} ohne Eintrag "
                          "(Verweis „<Kennung>, Punkt n“, „transfer: …“ oder „fehlt: …“)")
    return erg, fehler


def loese(eintrag: str, blaetter: Blaetter) -> tuple[dict | None, str]:
    """Verweis auflösen: ({kennung, nr, id, text, uv}, '') oder (None, Fehlertext)."""
    m = RE_VERWEIS.match(pv.norm(eintrag))
    if not m:
        return None, (f"„{eintrag}“ entspricht nicht der Form „<Kennung>, Punkt <n|id> (Stichwort)“ "
                      "oder „transfer: <kurz>“ bzw. „fehlt: <Kompetenz>“")
    kennung, punkt, stich = m.group("kennung"), m.group("punkt"), m.group("stich")
    b, f = blaetter.blatt(kennung)
    if b is None:
        return None, f
    punkte = blaetter.punkte(kennung)
    if not punkte:
        return None, f"„{kennung}“ hat keinen Kompetenzcheck (::: kompetenzcheck)"
    if punkt.isdigit():
        treffer = [p for p in punkte if p["nr"] == int(punkt)]
        if not treffer:
            return None, f"„{kennung}“ hat keinen Punkt {punkt} (Punkte 1 bis {len(punkte)})"
    else:
        treffer = [p for p in punkte if p["id"] == punkt]
        if not treffer:
            return None, f"„{kennung}“ hat keinen Punkt mit der ID „{punkt}“ ([]{{#{punkt}}} im Punkt)"
    p = treffer[0]
    if stich:
        klein = p["text"].lower()
        fehlt = [w for w in re.split(r"[,\s]+", stich) if w and w.lower() not in klein]
        if fehlt:
            return None, (f"„{kennung}, Punkt {punkt}“: Stichwort {', '.join('„' + w + '“' for w in fehlt)} nicht im "
                          f"Wortlaut des Punkts („{p['text'][:70]}…“) – umnummeriert?")
    return {"kennung": kennung, "nr": p["nr"], "id": p["id"], "text": p["text"],
            "uv": blaetter.uv.get(b.pfad, "")}, ""


def pruefe_aufgabe(a: ap.Aufgabe, blaetter: Blaetter) -> tuple[list[str], list[str], dict[str, list]]:
    """(Fehler, Warnungen, aufgelöst je Teilaufgabe: Liste von Punkt-Dicts bzw. {'fehlt': text} / {'transfer': text})."""
    if SCHLUESSEL not in a.meta:
        return [], [], {}
    teile_be, _ = ap.teilaufgaben(a.body)
    teile = sorted(teile_be) or [""]
    erg, fehler = eintraege(a.meta, teile)
    warn: list[str] = []
    aufgeloest: dict[str, list] = {}
    afb = afb_je_teil(a)
    for t, liste in sorted(erg.items()):
        name = f"Teilaufgabe {t})" if t else "Aufgabe"
        aufgeloest[t] = []
        for e in liste:
            mf = RE_FEHLT.match(e.strip())
            if mf:
                warn.append(f"{SCHLUESSEL}: {name}: Lücke im Kompetenzcheck: {mf.group('text')}")
                aufgeloest[t].append({"fehlt": mf.group("text")})
                continue
            mt = RE_TRANSFER.match(e.strip())
            if mt:
                aufgeloest[t].append({"transfer": mt.group("text")})
                if "III" not in afb.get(t, set()):
                    warn.append(f"{SCHLUESSEL}: {name}: als transfer markiert, aber im Erwartungshorizont keine Zeile im "
                                "AFB III (transfer: gilt nur für Anforderungen im AFB III)")
                continue
            r, f = loese(e, blaetter)
            if r is None:
                fehler.append(f"{SCHLUESSEL}: {name}: {f}")
            else:
                aufgeloest[t].append(r)
    return fehler, warn, aufgeloest


def bereich_plan(plan: dict, blaetter: Blaetter) -> tuple[set[str] | None, set[str], list[str]]:
    """(erlaubte Kennungen oder None, erlaubte UV-Dateien, Fehler). Bauplan-Schlüssel `kompetenzcheck` vor den UV."""
    fehler: list[str] = []
    kennungen = [str(k) for k in ap.als_liste(plan.get(SCHLUESSEL))]
    for k in kennungen:
        b, f = blaetter.blatt(k)
        if b is None:
            fehler.append(f"{SCHLUESSEL}: {f}")
        elif not blaetter.punkte(k):
            fehler.append(f"{SCHLUESSEL}: „{k}“ hat keinen Kompetenzcheck (::: kompetenzcheck)")
    uvs = ap.lade_stufen()
    dateien = {pv.norm(str(uvs[str(x["uv"])]["datei"] or "")) for x in plan.get("abschnitte") or []
               if isinstance(x, dict) and str(x.get("uv")) in uvs}
    return (set(kennungen) if kennungen else None), dateien - {""}, fehler


def pruefe_plan(plan: dict, ids: list[str], pool: ap.Pool, blaetter: Blaetter,
                name: str = "Bauplan", mit_luecken: bool = True) -> tuple[list[str], list[str], dict]:
    """Abdeckung der Aufgaben `ids` eines Bauplans durch den Kompetenzcheck. (Fehler, Warnungen, Zuordnung
    {aufgabe: {teil: [Punkte]}}) – Zuordnung für Bericht und KI-Gegenprüfung. mit_luecken=False: die Lücken
    (`fehlt:`) nicht noch einmal melden (pruefe_pool meldet sie schon je Aufgabe)."""
    erlaubt, uv_dateien, fehler = bereich_plan(plan, blaetter)
    fehler = [f"{name}: {f}" for f in fehler]
    warn: list[str] = []
    zuordnung: dict[str, dict] = {}
    ziel = (", ".join(sorted(erlaubt)) if erlaubt is not None
            else "Kompetenzcheck der UV " + ", ".join(str(x.get("uv")) for x in plan.get("abschnitte") or []))
    for aid in ids:
        a = pool.aufgaben.get(aid)
        if a is None:
            continue
        if SCHLUESSEL not in a.meta:
            warn.append(f"{name}: {aid}: keine Angabe `{SCHLUESSEL}:` (Bestandsaufgabe) – ob der Kompetenzcheck "
                        "alle Arbeitsaufträge abdeckt, ist ungeprüft")
            continue
        _, w, aufgeloest = pruefe_aufgabe(a, blaetter)
        if mit_luecken:
            warn += [f"{name}: {aid}: {x.removeprefix(SCHLUESSEL + ': ')}" for x in w]
        zuordnung[aid] = aufgeloest
        afb = afb_je_teil(a)
        for t, punkte in sorted(aufgeloest.items()):
            treffer = [p for p in punkte if "kennung" in p
                       and (p["kennung"] in erlaubt if erlaubt is not None else p["uv"] in uv_dateien)]
            if treffer:
                continue
            teil = f"{aid}, {'Teilaufgabe ' + t + ')' if t else 'Aufgabe'}"
            stufen = afb.get(t, set())
            if any("transfer" in p for p in punkte):
                if stufen and stufen <= {"III"}:
                    continue
                fehler.append(f"{name}: {teil}: als transfer markiert, hat aber Anforderungen im AFB I/II "
                              f"(Erwartungshorizont); sie brauchen einen Punkt im Kompetenzcheck der Klausur ({ziel})")
            else:
                fehler.append(f"{name}: {teil}: verweist auf keinen Punkt im Kompetenzcheck der Klausur ({ziel}); "
                              "Anforderungen nur im AFB III mit „transfer: …“ markieren")
    return fehler, warn, zuordnung


TRANSFER_SCHLUESSEL = "transfer_geprueft"
FUNKTIONSWOERTER = set("""aber alle allem allen aller alles also anderen andere anderer auch beide beiden beim dabei dadurch
damit dann darauf daraus darin davon dazu deine deinen deiner deines denen deren derselben dessen diese diesem diesen dieser
dieses durch eigene einem einen einer eines etwas gegen haben hätte immer indem jeder jedes jetzt kann können könnte machen
nicht noch ohne sein seine seiner sich sind sowie über unter viele vielen warum weil welche welchen welcher welches wenn
werden wieder wird wurde würde zwischen zwei drei ändern ändert bitte jeweils sodass statt
aussage aussagen besteht direkt gleichen schreibt zusätzliche informationen""".split())


def teil_text(a: ap.Aufgabe, teil: str) -> str:
    """Text einer Teilaufgabe (ohne Erwartungshorizont); '' = ganze Aufgabe."""
    _, _, start = ap.erwartungshorizont(a.body)
    zeilen = a.body.split("\n")[: start if start >= 0 else None]
    if not teil:
        return "\n".join(zeilen)
    erg, an = [], False
    for z in zeilen:
        m = ap.TEIL_ZEILE.match(z)
        if m:
            an = m.group(1) == teil
        if an:
            erg.append(z)
    return "\n".join(erg)


def schluesselwoerter(text: str) -> list[str]:
    """Wörter ab 5 Buchstaben (klein), ohne Operatoren und Funktionswörter; Abkürzungen in Großbuchstaben ab 3."""
    # Operatoren stehen fett (**Beurteile**, **Stelle** … **auf**), Formeln, Materialverweise und BE zählen nicht
    text = re.sub(r"\*\*[^*]+\*\*|\{\{M:[^}]*\}\}|\$[^$]*\$|\[[0-9.,]+\]\{\.punkte\}", " ", text)
    stämme = []
    for o in ap.operatoren_liste():
        for w in str(o).lower().split():
            s = w[:-2] if w.endswith("en") else w[:-1]
            if len(s) >= 4:
                stämme.append(s)
    erg: list[str] = []
    for w in re.findall(r"[A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß-]*", text):
        w = w.strip("-")
        k = w.lower()
        if not (len(w) >= 5 or (len(w) >= 3 and w.isupper())):
            continue
        if k in FUNKTIONSWOERTER or any(k.startswith(s) for s in stämme) or k in erg:
            continue
        erg.append(k)
    return erg


def transfers(ids: list[str], pool: ap.Pool) -> list[tuple[str, str, str]]:
    """(Aufgabe, Teil, Kurztext) aller `transfer:`-Einträge der Aufgaben."""
    erg = []
    for aid in ids:
        a = pool.aufgaben.get(aid)
        if a is None or SCHLUESSEL not in a.meta:
            continue
        teile = sorted(ap.teilaufgaben(a.body)[0]) or [""]
        eint, _ = eintraege(a.meta, teile)
        for t, liste in sorted(eint.items()):
            for e in liste:
                m = RE_TRANSFER.match(e.strip())
                if m:
                    erg.append((aid, t, m.group("text")))
    return erg


def pruefe_transfer(plan: dict, ids: list[str], pool: ap.Pool, name: str = "Bauplan") -> tuple[list[str], list[str], list]:
    """Bestätigung je Transfer im Bauplan (`transfer_geprueft:`). (Fehler, Warnungen, Transfers)."""
    fehler: list[str] = []
    warn: list[str] = []
    liste = transfers(ids, pool)
    roh = plan.get(TRANSFER_SCHLUESSEL)
    best: dict[tuple[str, str], dict] = {}
    if roh is not None and not isinstance(roh, dict):
        fehler.append(f"{name}: {TRANSFER_SCHLUESSEL}: Zuordnung <aufgabe>: {{<teil>: {{am: JJJJ-MM-TT, beleg: \"…\"}}}}")
        roh = {}
    for aid, teile in (roh or {}).items():
        if not isinstance(teile, dict):
            fehler.append(f"{name}: {TRANSFER_SCHLUESSEL}.{aid}: je Teilaufgabe angeben, z. B. d: {{am: …, beleg: …}}")
            continue
        for t, v in teile.items():
            t = str(t).strip().rstrip(")")
            ort = f"{TRANSFER_SCHLUESSEL}.{aid}.{t}"
            if not isinstance(v, dict) or not str(v.get("beleg") or "").strip():
                fehler.append(f"{name}: {ort}: beleg fehlt (Kurzbegründung oder Verweis auf den Prüfbericht)")
                continue
            try:
                import datetime as _dt
                am = v.get("am")
                if not isinstance(am, _dt.date):
                    _dt.date.fromisoformat(str(am))
            except ValueError:
                fehler.append(f"{name}: {ort}: am „{v.get('am')}“ ist kein Datum (JJJJ-MM-TT)")
                continue
            best[(str(aid), t)] = v
    for aid, t, text in liste:
        if (aid, t) not in best:
            warn.append(f"{name}: {aid}, Teilaufgabe {t}) ist Transfer („{text}“): nicht bestätigt, dass sie nicht genau so "
                        f"schon als Übung oder in einem Blatt vorkam ({TRANSFER_SCHLUESSEL}.{aid}.{t}: {{am: …, beleg: …}})")
    for aid, t in sorted(set(best) - {(x, y) for x, y, _ in liste}):
        warn.append(f"{name}: {TRANSFER_SCHLUESSEL}.{aid}.{t}: bestätigt, aber keine `transfer:`-Teilaufgabe in dieser Klausur")
    return fehler, warn, liste


def _stamm(w: str) -> str:
    """Einfacher Wortstamm für den Vorfilter: Endung kürzen (Labors -> labor, Herstellers -> herstell)."""
    return w[: max(5, len(w) - 2)] if len(w) > 5 else w


def _abschnitte(text: str) -> list[tuple[int, str, str]]:
    """(Zeile, Überschrift, Text) je Abschnitt unter einer Markdown-Überschrift; YAML-Kopf entfällt."""
    zeilen = text.split("\n")
    i = 0
    if zeilen and zeilen[0].strip() == "---":
        i = next((k for k in range(1, len(zeilen)) if zeilen[k].strip() == "---"), 0) + 1
    erg, kopf, start, puffer = [], "(Anfang)", i + 1, []
    for k in range(i, len(zeilen)):
        z = zeilen[k]
        if re.match(r"^#{1,6} ", z):
            if puffer:
                erg.append((start, kopf, "\n".join(puffer)))
            kopf, start, puffer = z.lstrip("# ").strip(), k + 1, []
        else:
            puffer.append(z)
    if puffer:
        erg.append((start, kopf, "\n".join(puffer)))
    return erg


def vorfilter(plan: dict, liste: list, pool: ap.Pool, blaetter: Blaetter, max_treffer: int = 5,
              mindestens: int = 3) -> list[str]:
    """Hinweise (deterministisch, nie Fehler): Abschnitte (unter einer Überschrift) in Blättern der UV des Bauplans und
    Pool-Aufgaben vom Typ „Übung“ dieser UV, in denen mindestens `mindestens` Schlüsselwörter (Stämme) eines Transfers
    vorkommen. Wörter, die in mehr als der Hälfte der Quellen stehen, zählen nicht (zu allgemein für das UV)."""
    _, uv_dateien, _ = bereich_plan({"abschnitte": plan.get("abschnitte")}, blaetter)
    uv_ids = {str(x.get("uv")) for x in plan.get("abschnitte") or [] if isinstance(x, dict)}
    quellen: list[tuple[str, list]] = []
    for k, pfade in sorted(blaetter.pfade.items()):
        for p in pfade:
            if blaetter.uv.get(p) in uv_dateien:
                quellen.append((k, _abschnitte(p.read_text(encoding="utf-8"))))
    for aid, a in sorted(pool.aufgaben.items()):
        if str(a.meta.get("typ")) == "Übung" and set(a.uv) & uv_ids:
            quellen.append((f"Pool-Übung {aid}", _abschnitte(a.pfad.read_text(encoding="utf-8"))))
    gesamt = [" ".join(x[2] for x in abschn).lower() for _, abschn in quellen]
    hinweise: list[str] = []
    for aid, t, text in liste:
        a = pool.aufgaben[aid]
        titel = " ".join(str(pool.material[m].meta.get("titel", "")) for m in a.material
                         if m in pool.material and f"{{{{M:{m}}}}}" in teil_text(a, t))
        staemme = []
        for w in schluesselwoerter(teil_text(a, t) + " " + text + " " + titel):
            s = _stamm(w)
            if s not in staemme and sum(s in g for g in gesamt) * 2 <= max(len(gesamt), 1):
                staemme.append(s)
        treffer = []
        for name, abschn in quellen:
            for zeile, kopf, inhalt in abschn:
                klein = inhalt.lower() + " " + kopf.lower()
                gef = [s for s in staemme if s in klein]
                if len(gef) >= mindestens:
                    treffer.append((-len(gef), name, zeile, kopf, gef))
        treffer.sort(key=lambda x: (x[0], x[1], x[2]))
        teil = f"{aid}, Teilaufgabe {t})"
        if not treffer:
            hinweise.append(f"Transfer {teil}: kein Abschnitt mit {mindestens} oder mehr Schlüsselwörtern "
                            f"({', '.join(staemme) or '–'})")
        for _, name, zeile, kopf, gef in treffer[:max_treffer]:
            hinweise.append(f"Transfer {teil}: ähnlich? {name}, Zeile {zeile} „{kopf[:50]}“: {', '.join(gef)}")
    return hinweise


def lies_plan(pfad: Path) -> dict:
    try:
        d = yaml.safe_load(pfad.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}
    return d if isinstance(d, dict) else {}


def main(argv=None) -> int:
    pa = argparse.ArgumentParser(description="Kompetenzcheck als Obermenge einer Klausur prüfen")
    pa.add_argument("--plan", required=True, help="Bauplan (YAML)")
    pa.add_argument("--pool", default=str(ap.ROOT / "pool"), help="Pool-Ordner (Standard: pool/)")
    pa.add_argument("--aufgaben", nargs="*", help="Aufgaben-IDs (Standard: feste `aufgaben:` des Bauplans)")
    args = pa.parse_args(argv)
    plan = lies_plan(Path(args.plan))
    pool = ap.lade_pool(Path(args.pool).resolve())
    ids = args.aufgaben or [str(x) for x in ap.als_liste(plan.get("aufgaben"))]
    unbekannt = [x for x in ids if x not in pool.aufgaben]
    if unbekannt:
        print(f"FEHLER  Aufgaben nicht im Pool: {', '.join(unbekannt)}")
        return 1
    fehler, warn, zuordnung = pruefe_plan(plan, ids, pool, Blaetter(), Path(args.plan).name)
    for aid, teile in zuordnung.items():
        print(f"{aid}")
        for t, punkte in sorted(teile.items()):
            for p in punkte:
                ziel = (f"FEHLT: {p['fehlt']}" if "fehlt" in p else f"TRANSFER (AFB III): {p['transfer']}" if "transfer" in p
                        else f"{p['kennung']}, Punkt {p['nr']}" + (f" [{p['id']}]" if p["id"] else "") + f": {p['text']}")
                print(f"  {t + ')' if t else '–'} {ziel}")
    tf, tw, liste = pruefe_transfer(plan, ids, pool, Path(args.plan).name)
    fehler += tf
    warn += tw
    best = plan.get(TRANSFER_SCHLUESSEL) or {}
    for aid, t, text in liste:
        b = (best.get(aid) or {}).get(t) if isinstance(best.get(aid), dict) else None
        print(f"TRANSFER {aid}, Teilaufgabe {t}): {text} – " + (f"bestätigt am {b.get('am')}: {b.get('beleg')}"
                                                                  if isinstance(b, dict) else "nicht bestätigt"))
    for h in vorfilter(plan, liste, pool, Blaetter()):
        print(f"HINWEIS {h}")
    for w in warn:
        print(f"WARNUNG {w}")
    for f in fehler:
        print(f"FEHLER  {f}")
    print(f"{'OK' if not fehler else 'FEHLER'}: {len(ids)} Aufgaben, {len(fehler)} Fehler, {len(warn)} Warnungen")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
