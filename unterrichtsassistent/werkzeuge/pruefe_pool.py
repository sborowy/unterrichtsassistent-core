#!/usr/bin/env python3
"""Prüft den Aufgabenpool (docs/datenformate.md, Abschnitt 9).

Aufruf (Repo-Wurzel):  python3 tools/pruefe_pool.py [--pool <ordner>]   (Standard: pool/)

Fehler (Exit-Code 1):
  Pflichtschlüssel fehlen; ID nicht ASCII/klein oder ungleich Dateiname; IDs doppelt (Aufgaben und
  Material teilen sich einen Namensraum); Datei liegt nicht im Ordner ihres ersten UV; UV unbekannt
  (lehrplan/stufen.yaml); `stufe` passt nicht zu den UV; Kompetenzerwartung nicht wörtlich im KLP
  der Stufe; Operator nicht in der Operatorenliste (fach.yaml, operatoren/<fach>.yaml); typ, afb, status ungültig; BE keine ganze
  oder halbe Zahl; Summe der Teilaufgaben ([n]{.punkte}) oder des Erwartungshorizonts ≠ `be`, auch
  je Teilaufgabe; Erwartungshorizont fehlt; Material fehlt oder ist im Text nicht verwendet
  ({{M:id}}) bzw. verwendet, aber nicht angegeben; Abbildung des Materials fehlt; `setzt_voraus`
  nicht auflösbar oder zyklisch; Mitglieder einer `familie` mit verschiedenen `be` oder `afb`;
  status `geprüft` ohne `geprueft_von`/`geprueft_am`; `klp` (Aufgabe und Material) mit unbekanntem
  Wert (erlaubt: `ausserhalb`) oder `klp: ausserhalb` ohne `klp_hinweis`; `kontext` kein Schlagwort
  (a–z, 0–9, Bindestrich).
Kompetenzcheck als Obermenge der Klausur (Entscheidung der Lehrkraft 02.12.2026, tools/kompetenzcheck_abdeckung.py):
  Fehler, wenn ein Verweis in `kompetenzcheck:` nicht auflöst (Kennung, Punkt, Stichwort) oder eine Teilaufgabe eines
  Bauplans mit festen `aufgaben:` auf keinen Punkt im Kompetenzcheck der Klausur verweist; Warnung für bekannte Lücken
  (`fehlt: …`) und für feste Aufgaben ohne `kompetenzcheck:` (Bestand). Transfer (`transfer:`) ohne Bestätigung im Bauplan
  (`transfer_geprueft:`, Entscheidung der Lehrkraft 02.12.2026): Warnung; Bestätigung in falscher Form: Fehler.
Warnungen: halbe Punkte (0,5) – ganze Punkte sind der Standard, halbe nur als Ausnahme (Datei und Teil
  genannt); Operator, den docs/sprachregeln.md vermeiden lässt; Kompetenzerwartung gehört nicht zum
  UV; unbekannte Schlüssel; Material ohne Aufgabe; Herkunft nicht im Herkunftsverzeichnis.
Leerer Pool (nur README.md): keine Fehler. Deterministisch, ohne KI.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aufgabenpool as ap  # noqa: E402
import fach  # noqa: E402
import kompetenzcheck_abdeckung as kca  # noqa: E402

PFLICHT = ["id", "uv", "stufe", "thema", "typ", "kompetenzerwartungen", "operatoren", "afb", "be",
           "zeit_min", "status"]
OPTIONAL = ["material", "familie", "setzt_voraus", "herkunft", "urheber", "lieferant", "freigabe",
            "geprueft_von", "geprueft_am", "verwendet", "quelle", "hinweis", "klp", "klp_hinweis", "kontext", "kompetenzcheck"]
TYPEN = ["Klausur", "Test", "Übung"]
AFB = ["I", "II", "III"]
STATUS = ["Entwurf", "geprüft"]
MAT_PFLICHT = ["id", "titel"]
MAT_OPTIONAL = ["art", "quelle", "herkunft", "urheber", "lieferant", "freigabe", "hinweis", "klp", "klp_hinweis"]
BILD = re.compile(r"!\[[^\]]*\]\(([^)\s]+)")


def _datum(v) -> bool:
    if isinstance(v, dt.date):
        return True
    try:
        dt.date.fromisoformat(str(v))
        return True
    except ValueError:
        return False


def _herkunft_bekannt(ref: str) -> bool | None:
    """True/False, wenn herkunft/<sammlung>.yaml existiert; None, wenn kein prüfbarer Verweis."""
    m = re.fullmatch(r"([a-z0-9_-]+)/([0-9a-f]{6,64})", ref.strip())
    if not m:
        return None
    ids = _herkunft_ids(ap.ROOT / "herkunft" / f"{m.group(1)}.yaml")
    if ids is None:
        return False
    return any(a.startswith(m.group(2)) or m.group(2).startswith(b) for a, b in ids)


_herkunft_cache: dict[Path, list[tuple[str, str]] | None] = {}


def _herkunft_ids(datei: Path) -> list[tuple[str, str]] | None:
    """IDs der Einträge in herkunft/<sammlung>.yaml (None, wenn die Datei fehlt). Je Datei nur einmal gelesen: die
    Verzeichnisse sind groß, und jede Pool-Datei mit `herkunft` fragt sie ab (sonst dauert die Prüfung Minuten)."""
    if datei not in _herkunft_cache:
        if not datei.exists():
            _herkunft_cache[datei] = None
        else:
            daten = yaml.load(datei.read_text(encoding="utf-8"), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)) or {}
            _herkunft_cache[datei] = [(str(d.get("id", "")), str(d.get("id", "x"))) for d in daten.get("dateien", []) or []]
    return _herkunft_cache[datei]


def _nur_vorbild(ref: str) -> bool:
    """True, wenn der Verweis auf eine Datei zeigt, die nur Vorbild ist (Ordnerfreigabe `nur-vorbild`)."""
    from dokumente import NUR_VORBILD, freigabe
    return freigabe({"herkunft": str(ref).strip()})[0] == NUR_VORBILD


_NUR_VORBILD_TEXT = ("herkunft „{}“ ist nur Vorbild (Abiturklausur o. Ä.): kein herkunft-Verweis; stattdessen "
                     "das Vorbild in quelle nennen: „Abitur " + fach.name() + " <GK|LK> <Jahr>, Aufgabe <n>, abgewandelt“")


def pruefe_klp(meta: dict) -> list[str]:
    """Kennzeichen `klp` / `klp_hinweis` (Aufgabe und Material): Wert, Pflicht-Hinweis. Liefert Fehlertexte."""
    fehler: list[str] = []
    klp = meta.get("klp")
    hinweis = meta.get("klp_hinweis")
    if "klp" in meta and str(klp) not in ap.KLP_WERTE:
        fehler.append(f"klp „{klp}“: erlaubt {', '.join(ap.KLP_WERTE)} (Schlüssel weglassen = Teil des KLP)")
    elif str(klp) == ap.KLP_AUSSERHALB and not str(hinweis or "").strip():
        fehler.append("klp: ausserhalb ohne klp_hinweis (Begründung in einem Satz, z. B. Vertiefung oder in den LK verschoben)")
    if hinweis is not None and not isinstance(hinweis, str):
        fehler.append("klp_hinweis: Text (ein Satz)")
    return fehler


def pruefe_zusatzdatei(pfad: Path) -> list[str]:
    """Notenschlüssel (`notenschluessel/*.yaml`) und `klausurzeiten.yaml`: Form prüfen."""
    try:
        d = yaml.safe_load(pfad.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        return [f"nicht lesbar: {e}"]
    if not isinstance(d, dict):
        return ["keine Zuordnung (Schlüssel: Wert)"]
    fehler: list[str] = []
    if pfad.name == "klausurzeiten.yaml":
        if not d.get("quelle"):
            fehler.append("quelle fehlt")
        for stufe, kurse in (d.get("minuten") or {}).items():
            for kurs, m in (kurse or {}).items():
                if m is not None and (not isinstance(m, int) or isinstance(m, bool) or m <= 0):
                    fehler.append(f"minuten.{stufe}.{kurs}: ganze Zahl > 0 oder leer")
        return fehler
    if d.get("status") not in ("ungeprueft", "geprueft", "lehrkraft"):
        fehler.append("status: ungeprueft, geprueft oder lehrkraft")
    if d.get("status") in ("geprueft", "lehrkraft") and not str(d.get("quelle") or "").strip():
        fehler.append("status geprueft/lehrkraft ohne quelle")
    if d.get("sha256") and not re.fullmatch(r"[0-9a-f]{64}", str(d["sha256"])):
        fehler.append("sha256: 64 Hexzeichen (Prüfsumme der Quelldatei)")
    if not (d.get("notenpunkte") or d.get("noten")):
        fehler.append("weder notenpunkte noch noten angegeben")
    for art in ("notenpunkte", "noten"):
        werte = d.get(art) or {}
        try:
            proz = [float(v) for _, v in sorted(werte.items(), key=lambda kv: int(kv[0]), reverse=(art == "notenpunkte"))]
        except (TypeError, ValueError, AttributeError):
            fehler.append(f"{art}: Zuordnung Note -> Prozent erwartet")
            continue
        if proz != sorted(proz, reverse=True) or any(not 0 < v <= 100 for v in proz):
            fehler.append(f"{art}: Prozentgrenzen müssen mit besserer Note fallen und zwischen 0 und 100 liegen")
    return fehler


def pruefe(pool_dir: Path, blaetter_wurzel: Path | None = None) -> tuple[list[str], list[str], ap.Pool]:
    """blaetter_wurzel: Wurzel mit blaetter/ für die Verweise `kompetenzcheck:` (Standard: Repo)."""
    fehler: list[str] = []
    warn: list[str] = []
    pool = ap.lade_pool(pool_dir)

    def rel(p: Path) -> str:
        try:
            return p.relative_to(ap.ROOT).as_posix()
        except ValueError:
            return str(p)

    def F(p, t):
        fehler.append(f"{rel(p)}: {t}")

    def W(p, t):
        warn.append(f"{rel(p)}: {t}")

    for p, t in pool.ladefehler:
        F(p, t)
    for aid, p, erster in pool.doppelt:
        F(p, f"ID „{aid}“ doppelt (schon in {rel(erster)})")

    uvs = ap.lade_stufen()
    ops = ap.operatoren_liste()
    ops_klein = {o.lower(): o for o in ops}
    vermeiden = {v.lower() for v in ap.zu_vermeiden()}
    klp_cache: dict[str, dict] = {}

    # ---- Material
    for mid, m in pool.material.items():
        for k in MAT_PFLICHT:
            if not m.meta.get(k):
                F(m.pfad, f"Pflichtschlüssel „{k}“ fehlt")
        for k in m.meta:
            if k not in MAT_PFLICHT + MAT_OPTIONAL:
                W(m.pfad, f"unbekannter Schlüssel „{k}“")
        if not ap.ID_MUSTER.match(mid):
            F(m.pfad, f"ID „{mid}“: nur a–z, 0–9 und Bindestrich")
        if mid != m.pfad.stem:
            F(m.pfad, f"ID „{mid}“ ≠ Dateiname „{m.pfad.stem}“")
        if mid in pool.aufgaben:
            F(m.pfad, f"ID „{mid}“ ist auch eine Aufgabe")
        for b in BILD.findall(m.body):
            if "://" in b:
                F(m.pfad, f"Abbildung mit externer Adresse: {b}")
            elif not (m.pfad.parent / b).is_file():
                F(m.pfad, f"Abbildung fehlt: {b}")
        for t_ in pruefe_klp(m.meta):
            F(m.pfad, t_)
        if re.search(r"!\[\s*Abbildung\s+\d+:", m.body):
            W(m.pfad, "Bildunterschrift ohne „Abbildung n:“ schreiben – die Klausur nummeriert selbst")
        h = m.meta.get("herkunft")
        if h and _herkunft_bekannt(str(h)) is False:
            W(m.pfad, f"herkunft „{h}“ nicht im Herkunftsverzeichnis gefunden")
        for r in ap.als_liste(h):
            if _nur_vorbild(r):
                F(m.pfad, _NUR_VORBILD_TEXT.format(r))

    # ---- Aufgaben
    benutzt_material: set[str] = set()
    for aid, a in sorted(pool.aufgaben.items()):
        p, meta = a.pfad, a.meta
        for k in PFLICHT:
            if meta.get(k) in (None, "", []):
                F(p, f"Pflichtschlüssel „{k}“ fehlt")
        for k in meta:
            if k not in PFLICHT + OPTIONAL:
                W(p, f"unbekannter Schlüssel „{k}“")
        if not ap.ID_MUSTER.match(aid):
            F(p, f"ID „{aid}“: nur a–z, 0–9 und Bindestrich (ASCII, klein)")
        if aid != p.stem:
            F(p, f"ID „{aid}“ ≠ Dateiname „{p.stem}“")

        # UV und Stufe
        for u in a.uv:
            if u not in uvs:
                F(p, f"UV „{u}“ unbekannt (Form <stufe>-<nr>, z. B. q2-gk-08; lehrplan/stufen.yaml)")
        if a.uv and p.parent.name != a.uv[0]:
            F(p, f"Datei liegt in „{p.parent.name}/“, erstes UV ist „{a.uv[0]}“")
        stufen = [str(s) for s in ap.als_liste(meta.get("stufe"))]
        for u in a.uv:
            if u in uvs and stufen and uvs[u]["stufe"] not in stufen:
                F(p, f"stufe {stufen} passt nicht zu UV „{u}“ (Stufe {uvs[u]['stufe']})")

        # Kompetenzerwartungen
        uv_ke = {ap.norm(k) for u in a.uv if u in uvs for k in uvs[u]["ke"]}
        for ke in a.ke:
            gefunden = False
            for u in a.uv:
                klp = uvs.get(u, {}).get("klp")
                if not klp:
                    continue
                if klp not in klp_cache:
                    klp_cache[klp] = ap.klp_texte(klp)
                if ap.norm(ke) in klp_cache[klp]:
                    gefunden = True
            if not gefunden:
                F(p, f"Kompetenzerwartung nicht wörtlich im KLP: „{ke[:70]}…“")
            elif ap.norm(ke) not in uv_ke:
                W(p, f"Kompetenzerwartung gehört nicht zum UV {a.uv}: „{ke[:60]}…“")

        # Operatoren
        for o in a.operatoren:
            if o.lower() in ops_klein:
                continue
            if o.lower() in vermeiden:
                W(p, f"Operator „{o}“ laut docs/sprachregeln.md vermeiden")
            else:
                F(p, f"Operator „{o}“ nicht in {fach.operatoren_rel()}")

        # typ, afb, status, Zeit
        if meta.get("typ") and str(meta["typ"]) not in TYPEN:
            F(p, f"typ „{meta['typ']}“: erlaubt {', '.join(TYPEN)}")
        if meta.get("afb") and a.afb not in AFB:
            F(p, f"afb „{a.afb}“: erlaubt I, II, III")
        st = a.status
        if st and st not in STATUS:
            F(p, f"status „{st}“: erlaubt Entwurf, geprüft")
        if st == "geprüft":
            if not meta.get("geprueft_von"):
                F(p, "status geprüft ohne geprueft_von")
            if not meta.get("geprueft_am") or not _datum(meta.get("geprueft_am")):
                F(p, "status geprüft ohne gültiges geprueft_am (JJJJ-MM-TT)")
        z = meta.get("zeit_min")
        if z is not None and (not isinstance(z, int) or isinstance(z, bool) or z <= 0):
            F(p, f"zeit_min „{z}“: ganze Zahl > 0")
        for t_ in pruefe_klp(meta):
            F(p, t_)
        if meta.get("kontext") is not None and not (isinstance(meta["kontext"], str) and ap.ID_MUSTER.match(meta["kontext"])):
            F(p, f"kontext „{meta['kontext']}“: nur a–z, 0–9 und Bindestrich (Schlagwort, z. B. dampfreformierung)")
        if not isinstance(meta.get("verwendet", []), (list, type(None))):
            F(p, "verwendet: Liste von Kennungen, z. B. [\"2026-27 Q2 GK Klausur 1\"]")
        h = meta.get("herkunft")
        for r in ap.als_liste(h):
            if _herkunft_bekannt(str(r)) is False:
                W(p, f"herkunft „{r}“ nicht im Herkunftsverzeichnis gefunden")
            if _nur_vorbild(str(r)):
                F(p, _NUR_VORBILD_TEXT.format(r))

        # Punkte
        if meta.get("be") is not None and a.be is None:
            F(p, f"be „{meta['be']}“: ganze oder halbe Zahl")
        teile, tf = ap.teilaufgaben(a.body)
        for t in tf:
            F(p, t)
        eh_zeilen, bloecke, _ = ap.erwartungshorizont(a.body)
        if bloecke == 0:
            F(p, "Erwartungshorizont fehlt (::: erwartungshorizont)")
        elif bloecke > 1:
            F(p, f"{bloecke} Erwartungshorizonte; erlaubt ist einer")
        else:
            eh_start = ap.erwartungshorizont(a.body)[2]
            if ap.block_ende(a.body.split("\n"), eh_start) == len(a.body.split("\n")):
                F(p, "Erwartungshorizont ist nicht geschlossen (::: fehlt); der Rest der Datei gälte als Lösung")
        eh, ef = ap.eh_tabelle(eh_zeilen) if bloecke else ([], [])
        for t in ef:
            F(p, t)
        summe_text = sum(teile.values(), ap.Fraction(0))
        if not teile:
            F(p, "keine BE im Aufgabentext ([n]{.punkte} hinter jeder Teilaufgabe)")
        elif a.be is not None and summe_text != a.be:
            F(p, f"Summe der Teilaufgaben {ap.fmt(summe_text)} BE ≠ be {ap.fmt(a.be)}")
        for t, n in teile.items():
            if t and n == 0:
                F(p, f"Teilaufgabe {t}) ohne BE ([n]{{.punkte}})")
        if eh:
            summe_eh = sum((z.be for z in eh if z.be is not None), ap.Fraction(0))
            if a.be is not None and summe_eh != a.be:
                F(p, f"Summe im Erwartungshorizont {ap.fmt(summe_eh)} BE ≠ be {ap.fmt(a.be)}")
            je_teil: dict[str, ap.Fraction] = {}
            for z in eh:
                je_teil[z.teil] = je_teil.get(z.teil, ap.Fraction(0)) + (z.be or 0)
                if z.afb and z.afb not in AFB:
                    F(p, f"Erwartungshorizont: AFB „{z.afb}“ ungültig")
            if any(teile) and set(je_teil) != set(teile):
                F(p, f"Teilaufgaben im Text {sorted(teile)} ≠ im Erwartungshorizont {sorted(je_teil)}")
            else:
                for t in sorted(teile):
                    if t in je_teil and je_teil[t] != teile[t]:
                        F(p, f"Teilaufgabe {t or '–'}): Text {ap.fmt(teile[t])} BE, "
                             f"Erwartungshorizont {ap.fmt(je_teil[t])} BE")

        for stelle in ap.halbe_punkte(a):
            W(p, "halbe Punkte (0,5) in " + (f"Teil {stelle}" if stelle != "be" else "der Gesamt-BE")
                 + ": ganze Punkte sind der Standard, halbe nur als Ausnahme")

        # Material
        im_text = set(ap.MAT_PLATZHALTER.findall(a.body))
        for mid in a.material:
            benutzt_material.add(mid)
            if mid not in pool.material:
                F(p, f"Material „{mid}“ fehlt (pool/material/{mid}.md)")
            if mid not in im_text:
                F(p, f"Material „{mid}“ angegeben, aber im Text nicht verwendet ({{{{M:{mid}}}}})")
        for mid in sorted(im_text - set(a.material)):
            F(p, f"{{{{M:{mid}}}}} im Text, aber nicht unter material angegeben")

        # Abbildungen im Aufgabentext (z. B. Lösungsbilder im Erwartungshorizont): liegen neben der Aufgabe
        for b in BILD.findall(a.body):
            if "://" in b:
                F(p, f"Abbildung mit externer Adresse: {b}")
            elif not (p.parent / b).is_file():
                F(p, f"Abbildung fehlt: {b}")

        # setzt_voraus
        for s in a.setzt_voraus:
            if s == aid:
                F(p, "setzt_voraus verweist auf die Aufgabe selbst")
            elif s not in pool.aufgaben and s not in pool.material:
                F(p, f"setzt_voraus „{s}“ ist weder Aufgabe noch Material im Pool")

    # Zyklen in setzt_voraus
    def zyklus(start: str) -> bool:
        stapel, gesehen = [start], set()
        while stapel:
            x = stapel.pop()
            for s in pool.aufgaben[x].setzt_voraus if x in pool.aufgaben else []:
                if s == start:
                    return True
                if s not in gesehen:
                    gesehen.add(s)
                    stapel.append(s)
        return False
    for aid in sorted(pool.aufgaben):
        if zyklus(aid):
            F(pool.aufgaben[aid].pfad, "setzt_voraus bildet einen Zyklus")

    # Familien
    fam: dict[str, list] = {}
    for a in pool.aufgaben.values():
        if a.familie:
            fam.setdefault(a.familie, []).append(a)
    for name, glieder in sorted(fam.items()):
        if name in pool.aufgaben or name in pool.material:
            F(glieder[0].pfad, f"familie „{name}“ ist zugleich eine ID")
        if len({g.be for g in glieder}) > 1 or len({g.afb for g in glieder}) > 1:
            werte = ", ".join(f"{g.id}: {ap.fmt(g.be or 0)} BE/AFB {g.afb}" for g in sorted(glieder, key=lambda g: g.id))
            F(glieder[0].pfad, f"familie „{name}“: be und afb müssen gleich sein ({werte})")
        if len(glieder) == 1:
            W(glieder[0].pfad, f"familie „{name}“ hat nur ein Mitglied")

    zusatz = [ap.suche_pooldatei(pool_dir, "klausurzeiten.yaml")]
    nsdir = pool_dir / "notenschluessel"
    zusatz += sorted(nsdir.glob("*.yaml")) if nsdir.is_dir() else [ap.suche_pooldatei(pool_dir, "notenschluessel/zentralabitur.yaml")]
    for d in zusatz:
        if d is not None:
            for t in pruefe_zusatzdatei(d):
                F(d, t)

    for mid, m in sorted(pool.material.items()):
        if mid not in benutzt_material:
            W(m.pfad, "Material wird von keiner Aufgabe verwendet")

    # Kompetenzcheck als Obermenge der Klausur (Entscheidung der Lehrkraft 02.12.2026): Verweise je Teilaufgabe,
    # Baupläne mit festen Aufgaben (tools/kompetenzcheck_abdeckung.py)
    plaene = sorted((pool_dir / "bauplaene").glob("*.yaml")) if (pool_dir / "bauplaene").is_dir() else []
    plaene = [(pf, kca.lies_plan(pf)) for pf in plaene]
    plaene = [(pf, pl) for pf, pl in plaene if pl.get("aufgaben") or pl.get(kca.SCHLUESSEL) or pl.get(kca.TRANSFER_SCHLUESSEL)]
    if plaene or any(kca.SCHLUESSEL in a.meta for a in pool.aufgaben.values()):
        blaetter = kca.Blaetter(blaetter_wurzel)
        for aid, a in sorted(pool.aufgaben.items()):
            f_, w_, _ = kca.pruefe_aufgabe(a, blaetter)
            for t in f_:
                F(a.pfad, t)
            for t in w_:
                W(a.pfad, t)
        for pf, pl in plaene:
            ids = [str(x) for x in ap.als_liste(pl.get("aufgaben")) if str(x) in pool.aufgaben]
            f_, w_, _ = kca.pruefe_plan(pl, ids, pool, blaetter, name="Kompetenzcheck", mit_luecken=False)
            for t in f_:
                F(pf, t)
            for t in w_:
                W(pf, t)
            f_, w_, _ = kca.pruefe_transfer(pl, ids, pool, name="Transfer")
            for t in f_:
                F(pf, t)
            for t in w_:
                W(pf, t)
    # Frühere Klausuren (pool/bauplaene/frueher/): nur Kennung und Aufgaben, für `ohne` und den Abgleich beim Klausurbau
    frueher = pool_dir / "bauplaene" / "frueher"
    if frueher.is_dir():
        import klausur_bauen as kb   # erst hier: klausur_bauen importiert dieses Modul
        kennungen: dict[str, Path] = {}
        for pf in sorted(frueher.glob("*.yaml")):
            try:
                d = kb.lies_frueher(pf)
            except kb.BauFehler as e:
                F(pf, str(e))
                continue
            for x in d["aufgaben"]:
                if str(x) not in pool.aufgaben:
                    F(pf, f"Aufgabe „{x}“ gibt es im Pool nicht")
            k = str(d["kennung"])
            if k in kennungen:
                F(pf, f"kennung „{k}“ auch in {kennungen[k].name}")
            kennungen[k] = pf
    return fehler, warn, pool


def main(argv=None) -> int:
    pa = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    pa.add_argument("--pool", default=str(ap.ROOT / "pool"), help="Pool-Ordner (Standard: pool/)")
    args = pa.parse_args(argv)
    fehler, warn, pool = pruefe(Path(args.pool).resolve())
    for w in warn:
        print(f"WARNUNG {w}")
    for f in fehler:
        print(f"FEHLER  {f}")
    print(f"{'OK' if not fehler else 'FEHLER'}: {len(pool.aufgaben)} Aufgaben, {len(pool.material)} Materialien, "
          f"{len(fehler)} Fehler, {len(warn)} Warnungen")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
