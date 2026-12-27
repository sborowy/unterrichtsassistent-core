#!/usr/bin/env python3
"""testgenerator.py – Testgenerator: je Teststelle eine Seite, die im Browser Tests aus dem Aufgabenpool zusammenstellt.

Wunsch der Lehrkraft 27.12.2026 (docs/datenformate.md, Abschnitt 19). Je Eintrag in testgenerator/teststellen.yaml:
  testgenerator/<nr>.html   Seite mit allen Aufgaben der Teststelle, fertig gesetzt wie im Klausurbau. Ein Knopf wählt eine
                            Zusammenstellung mit den richtigen Punkten, Anforderungsbereichen und Themen, dazu eine gleich gebaute Gruppe B.
                            Test und Lösung sehen aus wie die gebauten Tests; Druck bzw. PDF über den Browser. Ohne KI, ohne Server.
  testgenerator/index.html  Einstieg: Materialdatei, Instruktion, Feld für den TESTCODE. In der öffentlichen Fassung der einzige Weg zu einem Test:
                            Die Seiten je Teststelle setzen dort nur eine eingefügte Auswahl und schlagen nichts vor.
Dazu für einen KI-Assistenten, den nur Lehrkräfte öffnen können (z. B. AIS.chat):
  testgenerator/<material>  alle Aufgaben mit Erwartungshorizont als Markdown (Hintergrundwissen)
  Instruktion               testgenerator/instruktion.md mit dem Katalog der Aufgaben an der Stelle {{KATALOG}}
Der Assistent wählt aus und antwortet mit einer Zeile „TESTCODE <nr> | A: … | B: …“; die Seite baut daraus den Test.

Aufruf (Repo-Wurzel):
  python3 tools/testgenerator.py --pruefe                    Teststellen, Verweise, Zeichengrenze der Instruktion prüfen
  python3 tools/testgenerator.py [--ziel export/testgenerator] [--nur 9-5]   Seiten, Materialdatei und Instruktion schreiben
Die Website (tools/website.py) baut dasselbe nach testgenerator/. Deterministisch, ohne KI.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path

import yaml
from jinja2 import Environment

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aufgabenpool as ap  # noqa: E402
import fach  # noqa: E402
import individuelle_uebung  # noqa: E402
import klausur_bauen as kb  # noqa: E402

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo

ORDNER = "testgenerator"                               # Pfad in der Website
STELLEN = ROOT / "testgenerator" / "teststellen.yaml"
INSTRUKTION = ROOT / "testgenerator" / "instruktion.md"
ARBEIT = ROOT / "export" / ".cache" / "testgenerator"
VORLAGE = KERN / "site" / "templates" / "testgenerator.html"
EINSTIEG = KERN / "site" / "templates" / "testgenerator_start.html"
MARKE = "tg-schnitt"                                   # HTML-Kommentare zwischen den Teilen des gesetzten Dokuments
PLATZ = 9000                                           # M9001, Abbildung 9001 …: Platzhalter, die Seite nummeriert neu
STELLEN_FELDER = {"nr", "titel", "klasse", "uv", "bauplaene", "weitere"}


class GeneratorFehler(Exception):
    """Klare deutsche Meldung für den Aufrufer."""


# ---------------------------------------------------------------- Daten

def lade() -> dict:
    """testgenerator/teststellen.yaml: {assistent, stellen}. Fehlt die Datei, gibt es keinen Testgenerator."""
    if not STELLEN.is_file():
        return {"assistent": {}, "stellen": []}
    d = yaml.safe_load(STELLEN.read_text(encoding="utf-8")) or {}
    return {"assistent": d.get("assistent") or {}, "stellen": d.get("stellen") or []}


def stelle_zu(bauplan: str, daten: dict | None = None) -> str | None:
    """Nummer der Teststelle, zu der ein Bauplan gehört (für den Link auf der Stundenseite)."""
    name = Path(bauplan).stem
    return next((str(s["nr"]) for s in (daten or lade())["stellen"] if name in s["bauplaene"]), None)


def _plan(name: str) -> dict:
    return kb.lies_plan(ROOT / "pool" / "bauplaene" / f"{name}.yaml")


def aufgaben(stelle: dict, pool: ap.Pool) -> list[str]:
    """Alle Aufgaben der Teststelle: jede Aufgabe, deren Familie in einem der Baupläne vorkommt (neue Fassungen kommen
    von selbst dazu), und die unter `weitere:` genannten."""
    fest = [str(a) for b in stelle["bauplaene"] for a in _plan(b).get("aufgaben") or []]
    familien = {pool.aufgaben[a].familie for a in fest if pool.aufgaben[a].familie}
    uvs = {str(a["uv"]) for b in stelle["bauplaene"] for a in _plan(b)["abschnitte"]}
    ids = set(fest) | {str(x) for x in stelle.get("weitere") or []} \
        | {i for i, a in pool.aufgaben.items() if a.familie in familien and uvs & set(a.uv) and str(a.meta.get("typ")) == "Test"}
    return sorted(ids, key=lambda x: (kb.AFB_RANG.get(pool.aufgaben[x].afb, 9), x))


def pruefe() -> list[str]:
    """Fehler in testgenerator/teststellen.yaml und in der Instruktion."""
    fehler, d = [], lade()
    if not d["stellen"]:
        return []
    pool, gesehen = ap.lade_pool(ROOT / "pool"), set()
    for s in d["stellen"]:
        nr = str(s.get("nr"))
        if set(s) - STELLEN_FELDER or not all(s.get(k) for k in ("nr", "titel", "klasse", "uv", "bauplaene")):
            fehler.append(f"Teststelle {nr}: Felder nr, titel, klasse, uv, bauplaene (Pflicht), weitere")
            continue
        if nr in gesehen or not re.fullmatch(r"\d+-\d+", nr):
            fehler.append(f"Teststelle {nr}: Nummer doppelt oder nicht in der Form 9-5")
        gesehen.add(nr)
        fehlt = [b for b in s["bauplaene"] if not (ROOT / "pool" / "bauplaene" / f"{b}.yaml").is_file()]
        fehlt += [a for a in s.get("weitere") or [] if a not in pool.aufgaben]
        if fehlt:
            fehler.append(f"Teststelle {nr}: nicht gefunden: {', '.join(fehlt)}")
            continue
        fehler += [f"Teststelle {nr}: {a} setzt andere Aufgaben voraus, das kann der Testgenerator nicht"
                   for a in aufgaben(s, pool) if pool.aufgaben[a].setzt_voraus]
        punkte = {str(_plan(b)["punkte_gesamt"]) for b in s["bauplaene"]}
        if len(punkte) > 1:
            fehler.append(f"Teststelle {nr}: Baupläne mit verschiedenen Punktzahlen")
    alle = [b for s in d["stellen"] for b in s.get("bauplaene") or []]
    fehler += [f"Bauplan {b} steht bei zwei Teststellen" for b in sorted({b for b in alle if alle.count(b) > 1})]
    if not fehler:
        grenze = int(d["assistent"].get("zeichen_max") or 50000)
        if not INSTRUKTION.is_file():
            fehler.append(f"{INSTRUKTION.relative_to(ROOT)} fehlt")
        elif len(instruktion(d, pool)) > grenze:
            fehler.append(f"Instruktion mit Katalog: {len(instruktion(d, pool))} Zeichen, erlaubt sind {grenze}")
    return fehler


# ---------------------------------------------------------------- Gesetzte Teile je Teststelle

def _markdown(stelle: dict, ids: list[str], pool: ap.Pool, ordner: Path) -> tuple[str, list[str]]:
    """Ein Dokument mit Kopf, allen Materialien und allen Aufgaben (jede in eigener Liste), aufgebaut wie in klausur_bauen.baue,
    getrennt durch HTML-Kommentare. Liefert den Text und die Material-IDs in der Reihenfolge der Platzhalter M9001 …"""
    plan = _plan(stelle["bauplaene"][0])
    mats = list(dict.fromkeys(m for x in ids for m in pool.aufgaben[x].material))
    nr = {m: f"M{PLATZ + i}" for i, m in enumerate(mats, 1)}
    abb = 0

    def bilder(text: str, quelle: Path, praefix: str, nummerieren: bool) -> str:
        def bild(mo):
            nonlocal abb
            cap, datei, rest = mo.group(1), mo.group(2), mo.group(3) or ""
            name = Path(datei).name
            ziel = name if name.startswith(praefix) else f"{praefix}-{name}"
            (ordner / "img").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(quelle / datei, ordner / "img" / ziel)
            if nummerieren and cap.strip() and not cap.startswith("Abbildung"):
                abb += 1
                cap = f"Abbildung {PLATZ + abb}: {cap}"
            return f"![{cap}](img/{ziel}){rest}"
        return kb.BILD.sub(bild, text)

    def ersetze(text: str) -> str:
        return ap.MAT_PLATZHALTER.sub(lambda m: nr.get(m.group(1), m.group(0)), text)

    gesamt, zeit = ap.fmt(ap.zahl(plan["punkte_gesamt"])), plan["zeit_min"]
    kopf = {"fach": fach.name(), "kurs": "", "thema": str(plan["titel"]), "aspekt": f"Test – {zeit} Minuten – {gesamt} BE",
            "ab": "Test", "titel": str(plan["titel"]), "punkte_einheit": "BE"}
    md = ["---", yaml.safe_dump(kopf, allow_unicode=True, sort_keys=False).strip(), "---", "",
          "::: {.testkopf gruppe=A}", ":::", "", str(plan.get("hinweise") or ""), ""]
    for m in mats:
        x = pool.material[m]
        teile = ["::::: klausurmaterial", f"## {nr[m]}: {x.meta.get('titel', m)}", "",
                 ersetze(bilder(x.body.strip(), x.pfad.parent, m, True))]
        if x.meta.get("quelle"):
            teile += ["", f"[Quelle: {x.meta['quelle']}]{{.quellenangabe}}"]
        md += [f"<!--{MARKE} m {m}-->", "", *teile, ":::::", ""]
    for i in ids:
        a = pool.aufgaben[i]
        body = kb.einruecken(bilder(ersetze(a.body), a.pfad.parent, a.id, False))
        md += [f"<!--{MARKE} a {i}-->", "", ":::: {.aufgaben kopf=nein nummer=neu}", f"1. *{a.meta.get('thema', i)}*", "", body, "", "::::", ""]
    return "\n".join(md + [f"<!--{MARKE} ende x-->", ""]), mats


def _html(md: Path, ziel: Path, fassung: str) -> None:
    """HTML einer Fassung, gleicher Pandoc-Aufruf wie in tools/export.sh, ohne PDF und Word. Eigener Aufruf statt eines Schalters in
    export.sh, weil jede Änderung dort alle Arbeitsblätter neu exportiert; tests/testgenerator/ im Fach-Repo prüft die Gleichheit."""
    r = subprocess.run(
        ["pandoc", str(md), "--from", "markdown", "--to", "html5",
         *fach.filter_argumente(), "--lua-filter", str(KERN / "filter" / "arbeitsblatt.lua"),
         "-M", f"fassung={fassung}", "-M", "blatt_teil=haupt", "--metadata-file", str(individuelle_uebung.metadatei(md, "haupt")),
         "--template", str(KERN / "styles" / "arbeitsblatt.html"), "--css", str(KERN / "styles" / "arbeitsblatt.css"),
         *(x for f in fach.fachstil() for x in ("--css", str(f))), "--metadata", "pagetitle=test", "--mathml", "--embed-resources",
         "--resource-path", f"{md.parent}:{KERN / 'styles'}:.", "-o", str(ziel)],
        cwd=ROOT, capture_output=True, text=True, env={**os.environ, "UA_FACH": str(ROOT)})
    if r.returncode or not ziel.is_file():
        raise GeneratorFehler(f"{md.relative_to(ROOT)}: Pandoc gescheitert:\n{r.stderr.strip()[-1500:]}")


def _setze(stelle: dict, ids: list[str], pool: ap.Pool) -> dict[str, str]:
    """{schueler, loesung}: HTML des Dokuments mit allen Teilen; nur neu, wenn sich Text, Bilder oder Werkzeuge geändert haben."""
    import klausur_viewer                                # Liste der Werkzeuge, die das Aussehen bestimmen
    ordner = ARBEIT / str(stelle["nr"])
    if (ordner / "img").exists():
        shutil.rmtree(ordner / "img")
    ordner.mkdir(parents=True, exist_ok=True)
    md = ordner / "test.md"
    md.write_text(_markdown(stelle, ids, pool, ordner)[0], encoding="utf-8")
    h = hashlib.sha256()
    for p in [md, *sorted((ordner / "img").glob("*")), *klausur_viewer.WERKZEUGE, *sorted((KERN / "styles").rglob("*"))]:
        if p.is_file():
            h.update(p.name.encode() + b"\0" + p.read_bytes())
    ziel = {"schueler": ordner / "test.html", "loesung": ordner / "test_Loesung.html"}
    stempel = ordner / "test.quelle"
    if not (stempel.is_file() and stempel.read_text() == h.hexdigest() and all(z.is_file() for z in ziel.values())):
        for f, z in ziel.items():
            _html(md, z, f)
        stempel.write_text(h.hexdigest())
    return {k: z.read_text(encoding="utf-8") for k, z in ziel.items()}


def _zerlege(html: str) -> dict:
    """Gesetztes Dokument in Rahmen (Kopf bis Hinweistext, mit Platzhaltern) und Teile {m:<id>, a:<id>} zerlegen."""
    teile = re.split(rf"<!--\s*{MARKE} (\w+) ([\w-]+)\s*-->", html)
    kopf = teile[0]
    # Abstände im Kopf können geschützte Leerzeichen sein; „von …“ zählt hier die Punkte aller Aufgaben der Teststelle
    for muster, neu in ((r"\d+(\s)Minuten – [\d,]+(\s)BE(?=</div>)", r"⟦MIN⟧\1Minuten – ⟦BE⟧\2BE"), (r"(Gruppe:\s)A(?=<)", r"\1⟦GRUPPE⟧"),
                        (r"(von\s)[\d,]+(?=</td>)", r"\1⟦BE⟧")):
        kopf, n = re.subn(muster, neu, kopf)
        if n != 1:
            raise GeneratorFehler(f"Kopf des Tests: „{muster}“ {n}-mal statt einmal gefunden")
    erg = {}
    for art, i, inhalt in zip(teile[1::3], teile[2::3], teile[3::3]):
        if art == "m":
            erg[f"m:{i}"] = inhalt.strip()
        elif art == "a":
            m = re.fullmatch(r'\s*<div class="aufgaben">\s*<ol[^>]*>\s*(<li>.*</li>)\s*</ol>\s*</div>\s*', inhalt, re.S)
            if not m:
                raise GeneratorFehler(f"Aufgabe {i}: unerwarteter Aufbau im gesetzten Text")
            erg[f"a:{i}"] = m.group(1)
    return {"kopf": kopf, "teile": erg}


def _afb(a: ap.Aufgabe) -> dict[str, float]:
    return {k: float(v) for k, v in sorted(kb.afb_be(a).items())}


def _satz_js() -> str:
    """Funktionen aus html2pdf.cjs, die Karofelder am Seitenende auffüllen: gleiche Rechnung im Browser wie beim PDF-Export."""
    q = (KERN / "werkzeuge" / "html2pdf.cjs").read_text(encoding="utf-8")
    teile = [re.search(rf"^function {n}\(.*?^}}\n", q, re.S | re.M) for n in ("hilfen", "messen", "verlaengern")]
    masse = re.search(r"^const MM = .*?^const RESERVE = [^\n]*\n", q, re.S | re.M)
    if not all(teile) or not masse:
        raise GeneratorFehler("html2pdf.cjs: Funktionen hilfen, messen, verlaengern oder die Maße nicht gefunden")
    return masse.group(0) + "".join(t.group(0) for t in teile)


def seitendaten(stelle: dict, pool: ap.Pool, oeffentlich: bool = False) -> dict:
    """oeffentlich: ohne die Aufgabenlisten der fertigen Tests (`vorgaben`), damit niemand sieht, was in welchem Test steht."""
    ids = aufgaben(stelle, pool)
    plan = _plan(stelle["bauplaene"][0])
    html = _setze(stelle, ids, pool)
    satz = {f: _zerlege(h) for f, h in html.items()}
    schema = kb.lade_notenschluessel(plan, ROOT / "pool", "Sek I") or {}
    nach_familie = {}
    for i in ids:
        nach_familie.setdefault(pool.aufgaben[i].familie or i, []).append(i)
    vorgaben = [[x for _, xs in kb.waehle(pool, _plan(b)) for x in xs] for b in stelle["bauplaene"]]
    summe: dict[str, Fraction] = {}
    for x in vorgaben[0]:
        for k, v in kb.afb_be(pool.aufgaben[x]).items():
            summe[k] = summe.get(k, Fraction(0)) + v
    gesamt = ap.zahl(plan["punkte_gesamt"])
    return {
        "nr": str(stelle["nr"]), "titel": stelle["titel"], "klasse": stelle["klasse"], "uv": stelle["uv"],
        "be": float(gesamt), "min": int(plan["zeit_min"]), "ziel": {k: round(float(v / gesamt * 100)) for k, v in sorted(summe.items())},
        "abschnitte": [str(a["uv"]) for a in plan["abschnitte"]], "vorgaben": [] if oeffentlich else vorgaben,
        "oeffentlich": oeffentlich,
        "familien": nach_familie, "kern": sorted({pool.aufgaben[x].familie or x for x in vorgaben[0]}),
        "noten": [[int(k), float(v)] for k, v in sorted((schema.get("noten") or {}).items())], "notenhinweis": str(schema.get("hinweis") or ""),
        "aufgaben": {i: {"thema": str(a.meta.get("thema", i)), "be": float(a.be), "min": int(a.meta.get("zeit_min") or 0), "afb": _afb(a),
                         "rang": kb.AFB_RANG.get(a.afb, 9), "familie": a.familie or i, "uv": a.uv, "material": a.material, "ke": a.ke,
                         "operatoren": a.operatoren, "status": a.status + (" · außerhalb KLP" if a.klp_ausserhalb else "")}
                     for i in ids for a in [pool.aufgaben[i]]},
        "materialien": list(dict.fromkeys(m for x in ids for m in pool.aufgaben[x].material)),   # Reihenfolge der Platzhalter M9001 …
        "satz": satz,
    }


# ---------------------------------------------------------------- Assistent: Materialdatei und Instruktion

def _zahl(z) -> str:
    return ap.fmt(Fraction(str(z)))


def katalog(daten: dict, pool: ap.Pool) -> str:
    """Kurzer Katalog für die Instruktion: je Teststelle die Familien mit ihren Fassungen. Steht in der Instruktion, weil ein
    Assistent aus einer langen Wissensdatei nur Ausschnitte liest und sonst Aufgaben übersieht."""
    zeilen = []
    for s in daten["stellen"]:
        plan, ids = _plan(s["bauplaene"][0]), aufgaben(s, pool)
        kern = {pool.aufgaben[str(a)].familie for a in plan["aufgaben"]}
        summe: dict[str, Fraction] = {}
        for a in plan["aufgaben"]:
            for k, v in kb.afb_be(pool.aufgaben[str(a)]).items():
                summe[k] = summe.get(k, Fraction(0)) + v
        gesamt = ap.zahl(plan["punkte_gesamt"])
        afb = ", ".join(f"{k} {round(float(v / gesamt * 100))} %" for k, v in sorted(summe.items()))
        zeilen += [f"=== TEST {s['nr']} | {s['titel']} | Klasse {s['klasse']} | {s['uv']} | {ap.fmt(gesamt)} BE | {plan['zeit_min']} min | {afb} ==="]
        for i in ids:
            a = pool.aufgaben[i]
            art = f"Familie {a.familie}" if a.familie in kern else "Zusatz"
            zeilen.append(f"{i} | {art} | {a.meta.get('thema', i)} | {ap.fmt(a.be)} BE | "
                          + ", ".join(f"{k} {ap.fmt(v)}" for k, v in sorted(kb.afb_be(a).items())) + f" | {a.meta.get('zeit_min')} min")
        zeilen.append("")
    return "\n".join(zeilen).strip()


def instruktion(daten: dict, pool: ap.Pool) -> str:
    text = re.sub(r"\A---\n.*?\n---\n", "", INSTRUKTION.read_text(encoding="utf-8"), flags=re.S).strip()
    if "{{KATALOG}}" not in text:
        raise GeneratorFehler(f"{INSTRUKTION.relative_to(ROOT)}: Platzhalter {{{{KATALOG}}}} fehlt")
    return text.replace("{{KATALOG}}", katalog(daten, pool))


def _klartext(body: str, pool: ap.Pool) -> str:
    """Aufgabentext als schlichtes Markdown: Blöcke ohne Auszeichnung, Schreibfelder und Abbildungen benannt."""
    t = ap.MAT_PLATZHALTER.sub(lambda m: f"Material „{pool.material[m.group(1)].meta.get('titel', m.group(1))}“" if m.group(1) in pool.material else m.group(0), body)
    t = re.sub(r"^:{3,}\s*\{?\.?(?:karo|freiflaeche)[^\n]*\n(?:\s*\n)*:{3,}\s*$", "(Schreibfeld)", t, flags=re.M)
    t = re.sub(r"^:{3,}\s*erwartungshorizont\s*$", "**Erwartungshorizont**\n", t, flags=re.M)
    t = re.sub(r"^:{3,}[^\n]*$", "", t, flags=re.M)
    t = kb.BILD.sub(lambda m: f"(Abbildung{': ' + m.group(1) if m.group(1) else ''})", t)
    t = re.sub(r"\[([\d,.]+)\]\{\.punkte\}", r"(\1 BE)", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def materialdatei(daten: dict, pool: ap.Pool) -> str:
    """Alle Aufgaben aller Teststellen mit Kopfdaten, Material und Erwartungshorizont in einer Markdown-Datei."""
    md = [f"# Testaufgaben {fach.name()}", "", "Für Lehrkräfte: enthält alle Aufgaben des Testpools mit Erwartungshorizont.",
          "Jede Aufgabe beginnt mit ihrer ID. BE = Bewertungseinheiten, AFB = Anforderungsbereich. Aufgaben derselben Familie prüfen dasselbe mit "
          "anderen Stoffen oder Werten: höchstens eine davon je Test.", ""]
    for s in daten["stellen"]:
        ids, plan = aufgaben(s, pool), _plan(s["bauplaene"][0])
        md += [f"# TEST {s['nr']}: {s['titel']} (Klasse {s['klasse']}, {s['uv']})", "",
               f"Umfang: {ap.fmt(ap.zahl(plan['punkte_gesamt']))} BE, {plan['zeit_min']} Minuten. {plan.get('hinweise') or ''}".strip(), ""]
        for m in dict.fromkeys(m for x in ids for m in pool.aufgaben[x].material):
            x = pool.material[m]
            md += [f"## Material „{x.meta.get('titel', m)}“ (Test {s['nr']})", "", _klartext(x.body, pool), ""]
        for i in ids:
            a = pool.aufgaben[i]
            md += [f"## {i}: {a.meta.get('thema', i)}", "",
                   f"Test {s['nr']} · Familie {a.familie or '–'} · {ap.fmt(a.be)} BE · AFB " + ", ".join(f"{k}: {ap.fmt(v)} BE" for k, v in sorted(kb.afb_be(a).items()))
                   + f" · {a.meta.get('zeit_min')} min · Operatoren: {', '.join(a.operatoren)}", "",
                   "Kompetenzerwartung: " + "; ".join(a.ke), "", _klartext(a.body, pool), ""]
    return "\n".join(md)


# ---------------------------------------------------------------- Ausgabe

def _js(v) -> str:
    return json.dumps(v, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\!--")


def baue(ziel: Path, nur: str | None = None, zurueck: bool = True, oeffentlich: bool = False) -> list[dict]:
    """Seiten, Materialdatei und Instruktion nach `ziel` (wird geleert). Liefert [{nr, titel, klasse, uv, seite, aufgaben}]."""
    daten = lade()
    fehler = pruefe()
    if fehler:
        raise GeneratorFehler("\n".join(fehler))
    if ziel.exists():
        shutil.rmtree(ziel)
    if not daten["stellen"]:
        return []
    ziel.mkdir(parents=True)
    pool, assi = ap.lade_pool(ROOT / "pool"), daten["assistent"]
    stellen = [s for s in daten["stellen"] if nur in (None, str(s["nr"]))]
    material, text = str(assi.get("materialdatei") or "Testaufgaben.md"), instruktion(daten, pool)
    (ziel / material).write_text(materialdatei(daten, pool), encoding="utf-8")
    (ziel / "Instruktion.txt").write_text(text, encoding="utf-8")
    env = Environment(trim_blocks=True, lstrip_blocks=True, autoescape=True)
    vorlage, einstieg = (env.from_string(v.read_text(encoding="utf-8")) for v in (VORLAGE, EINSTIEG))
    material_kb = max(1, round((ziel / material).stat().st_size / 1000))
    with ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as ex:
        alle = list(ex.map(lambda s: seitendaten(s, pool, oeffentlich), stellen))
    satz_js, erg = _satz_js(), []
    for d in alle:
        (ziel / f"{d['nr']}.html").write_text(vorlage.render(
            d=d, daten=_js(d), satz_js=satz_js, fach=fach.name(), assistent=assi, material=material, instruktion=text, zurueck=zurueck,
            oeffentlich=oeffentlich, material_kb=material_kb), encoding="utf-8")
        erg.append({"nr": d["nr"], "titel": d["titel"], "klasse": d["klasse"], "uv": d["uv"], "seite": f"{ORDNER}/{d['nr']}.html",
                    "aufgaben": len(d["aufgaben"])})
    (ziel / "index.html").write_text(einstieg.render(
        fach=fach.name(), assistent=assi, material=material, material_kb=material_kb, instruktion=text, zurueck=zurueck, stellen=alle,
        nummern=_js([d["nr"] for d in alle]), anzahl=len({i for s in daten["stellen"] for i in aufgaben(s, pool)})), encoding="utf-8")
    return erg


def main() -> int:
    p = argparse.ArgumentParser(description="Testgenerator bauen oder prüfen (docs/datenformate.md, Abschnitt 19)")
    p.add_argument("--pruefe", action="store_true")
    p.add_argument("--ziel", default="export/testgenerator")
    p.add_argument("--nur", help="nur eine Teststelle, z. B. 9-5")
    a = p.parse_args()
    if a.pruefe:
        fehler = pruefe()
        for f in fehler:
            print("FEHLER " + f)
        if not fehler:
            print(f"OK: {len(lade()['stellen'])} Teststellen")
        return 1 if fehler else 0
    try:
        erg = baue(ROOT / a.ziel, a.nur, zurueck=False)
    except (GeneratorFehler, kb.BauFehler) as e:
        print(f"FEHLER {e}", file=sys.stderr)
        return 1
    print(f"OK: {len(erg)} Seiten, Materialdatei und Instruktion in {a.ziel}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
