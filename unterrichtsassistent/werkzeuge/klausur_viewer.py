#!/usr/bin/env python3
"""Klausur-Viewer für die interne Website: je Bauplan in pool/bauplaene/ die Klausur aus dem Aufgabenpool bauen und als
Viewer-Seiten ablegen (Seite „Prüfungen“), mit denselben
Mitteln wie die Arbeitsblätter (tools/dokumente.py: Seitenvorschau mit pdf.js, Fassungen, PDF- und Word-Download).

Wird von tools/website.py aufgerufen (Schalter KLAUSUR_VIEWER dort; aus = keine Klausurseiten, keine Schaltflächen):
  baue(eintraege, ziel_dir, env) -> {bauplan: "klausuren/<name>.html"}

Ablage (relativ zur Website), alles Klausurbezogene unter klausuren/ (für eine spätere öffentliche Website ohne Klausuren
genügt es, diesen Ordner wegzulassen):
  klausuren/<name>.html, klausuren/<name>_Loesung.html       Viewer-Seiten (Schülerfassung, Lösung mit Erwartungshorizont)
  klausuren/pdf/<name>.pdf, klausuren/dateien/<name>.docx    Downloads je Fassung
  (<name> = Dateiname des Bauplans wie bei tools/klausur_bauen.py, z. B. 2026-27-q2-gk-klausur2)

Arbeitsverzeichnis (nicht im Repo): export/.cache/klausuren/<name>/ – bau/ (Ausgabe von klausur_bauen.py: .md,
.verwendet.yaml, img/), export/ (HTML, PDF, Word von tools/export.sh --docx und der Stempel <name>.quelle). Der Export
läuft nur, wenn sich die gebaute Klausur oder die Werkzeuge geändert haben (gleicher Zwischenspeicher-Gedanke wie bei den
Blättern in tools/website.py). Gleicher Bauplan + gleicher seed ⇒ gleiche Ausgabe; der Pool wird nie geändert
(klausur_bauen.py verbucht nichts). Deterministisch, ohne KI.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dokumente  # noqa: E402
import fach  # noqa: E402
import klausur_bauen  # noqa: E402
import pdf_kurzlinks  # noqa: E402

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
ORDNER = "klausuren"                                  # Pfad der Klausurseiten in der Website
ARBEIT = ROOT / "export" / ".cache" / "klausuren"     # Arbeitsverzeichnis für Bau und Export
FASSUNGEN = {"schueler": "Schülerfassung", "loesung": "Lösung mit Erwartungshorizont", "lehrkraft": "Für Lehrkräfte"}
HINWEIS = {"schueler": "Fassung ohne Lösungen, wie sie die Schülerinnen und Schüler bekommen",
           "loesung": "Erwartungshorizont, Übersicht, Notenschlüssel und Bewertungsbogen – Unterlagen für die Lehrkraft",
           "lehrkraft": "Lösung mit den Hinweisen für die Lehrkraft"}
# Werkzeuge, deren Änderung einen neuen Export auslöst (zusätzlich alle Dateien in styles/ und schule/)
WERKZEUGE = [KERN / "werkzeuge" / w for w in ("export.sh", "html2pdf.cjs", "layout.py", "dokumente.py", "ab_nummern.py")] \
    + [KERN / "filter" / "arbeitsblatt.lua"] + fach.fachfilter()     # Fachfilter aus fach.yaml (z. B. filter/mhchem.lua)


class KlausurFehler(Exception):
    """Bau oder Export einer Klausur ist gescheitert (klare Meldung für tools/website.py)."""


def alle_eintraege(ordner: Path | None = None) -> list[dict]:
    """Alle Klausuren: jeder Bauplan in pool/bauplaene/ (Kurs aus `kurs:` des Bauplans), in fester Reihenfolge.
    Seite „Prüfungen“ der internen Website. Die Kursdaten führt der Kursplaner (Issue #106)."""
    ordner = ordner or ROOT / "pool" / "bauplaene"
    erg = {}
    for p in sorted(ordner.glob("*.yaml")) if ordner.is_dir() else []:
        rel = p.relative_to(ROOT).as_posix()
        plan = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        erg[rel] = {"bauplan": rel, "kurs": str(plan.get("kurs") or "")}
    return [erg[b] for b in sorted(erg)]


def plan_kopf(bauplan: str) -> dict:
    """Kopfangaben eines Bauplans für Übersichten: titel, kennung, kurs, datum (ISO-Text oder leer)."""
    plan = yaml.safe_load((ROOT / bauplan).read_text(encoding="utf-8")) or {}
    return {"titel": str(plan.get("titel") or name_von(bauplan)), "kennung": str(plan.get("kennung") or ""),
            "kurs": str(plan.get("kurs") or ""), "datum": str(plan.get("datum") or "")}


def name_von(bauplan: str) -> str:
    return klausur_bauen.dateiname(Path(bauplan))


def _stempel(md: Path) -> str:
    """Hash über die gebaute Klausur (Markdown und Abbildungen) und die Werkzeuge des Exports."""
    h = hashlib.sha256(b"klausur-v1")
    dateien = [md] + sorted(p for p in (md.parent / "img").rglob("*") if p.is_file()) \
        + WERKZEUGE + sorted(p for p in (KERN / "styles").rglob("*") if p.is_file()) \
        + sorted(p for p in (ROOT / "schule").rglob("*") if p.is_file())
    for p in dateien:
        rel = p.relative_to(md.parent) if p.is_relative_to(md.parent) else \
            p.relative_to(ROOT) if p.is_relative_to(ROOT) else Path("kern") / p.relative_to(KERN)
        h.update(rel.as_posix().encode() + b"\0" + (p.read_bytes() if p.exists() else b"") + b"\0")
    return h.hexdigest()


def _rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else str(p)


def bauen(bauplan: str) -> dict:
    """Klausur bauen (tools/klausur_bauen.py) und, wenn nötig, exportieren (tools/export.sh --docx).
    Liefert {name, md, export_dir, fassungen, plan, aufgaben}. Wirft KlausurFehler mit der Meldung des Werkzeugs."""
    name = name_von(bauplan)
    arbeit = ARBEIT / name
    bau, export = arbeit / "bau", arbeit / "export"
    if bau.exists():
        shutil.rmtree(bau)                     # keine Abbildungen früherer Bauten mitschleppen
    r = subprocess.run([sys.executable, str(KERN / "werkzeuge" / "klausur_bauen.py"), "--plan", bauplan, "--aus", _rel(bau), "--name", name],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        raise KlausurFehler(f"{bauplan}: klausur_bauen.py bricht ab:\n{(r.stderr or r.stdout).strip()}")
    md = bau / f"{name}.md"
    fassungen = ["schueler", "loesung"] + (["lehrkraft"] if dokumente.LEHRKRAFT_BLOCK.search(md.read_text(encoding="utf-8")) else [])
    stempel = export / f"{name}.quelle"
    h = _stempel(md)
    ziel = [export / f"{name}{dokumente.FASSUNGEN[f][0]}.{e}" for f in fassungen for e in ("pdf", "docx")]
    if not (stempel.exists() and stempel.read_text() == h and all(p.is_file() for p in ziel)):
        print(f"  Klausur: {bauplan}", flush=True)
        if export.exists():
            shutil.rmtree(export)
        export.mkdir(parents=True)
        r = subprocess.run(["bash", str(KERN / "werkzeuge" / "export.sh"), _rel(md), "--docx"], cwd=ROOT, capture_output=True, text=True,
                           env={**os.environ, "OUT": str(export), "SOURCE_DATE_EPOCH": "0"})
        fehlt = [p.name for p in ziel if not p.is_file()]
        if r.returncode != 0 or fehlt:
            raise KlausurFehler(f"{bauplan}: Export (tools/export.sh) gescheitert"
                                + (f", es fehlen {', '.join(fehlt)}" if fehlt else "") + f":\n{(r.stderr or r.stdout).strip()[-2000:]}")
        stempel.write_text(h)
    plan = yaml.safe_load((ROOT / bauplan).read_text(encoding="utf-8")) or {}
    verwendet = yaml.safe_load((bau / f"{name}.verwendet.yaml").read_text(encoding="utf-8")) or {}
    return {"name": name, "md": md, "export": export, "fassungen": fassungen, "plan": plan,
            "aufgaben": [str(x) for x in verwendet.get("aufgaben") or []]}


def _info(e: dict, k: dict, fassung: str, seiten: int) -> list[dict]:
    plan = e["plan"]
    zeilen = [("Fassung", FASSUNGEN[fassung])] + ([("Kurs", k["kurs"])] if k["kurs"] else [])
    if plan.get("datum"):
        zeilen.append(("Datum", dokumente.datum_de(plan["datum"])))
    if seiten:
        zeilen.append(("Seiten", str(seiten)))
    zeilen.append(("Aufgaben", f"{len(e['aufgaben'])}: {', '.join(e['aufgaben'])}"))
    zeilen.append(("Bauplan", f"{k['bauplan']} (seed {plan.get('seed', 0)})"))
    stand = dokumente.git_stand(k["bauplan"])
    zeilen.append(("Letzte Änderung", f"{dokumente.datum_de(stand[0])} (Commit des Bauplans)" if stand else "noch nicht eingecheckt"))
    return [{"titel": "Diese Klausur", "zeilen": zeilen,
             "hinweis": "Zusammengestellt aus dem Aufgabenpool mit tools/klausur_bauen.py; die Rotation (verwendet) "
                        "wird erst nach dem Stellen der Klausur ausdrücklich verbucht."}]


def baue(liste: list[dict], ziel_dir: Path, env) -> dict[str, str]:
    """Baut alle Klausuren aus `liste` (eintraege()) und schreibt die Viewer-Seiten nach ziel_dir (wird geleert).
    Liefert {bauplan: "<ORDNER>/<name>.html"} (Link relativ zur Website-Wurzel). Bricht mit KlausurFehler ab."""
    if ziel_dir.exists():
        shutil.rmtree(ziel_dir)
    if not liste:
        return {}
    # Bau und Export parallel (je Klausur Pandoc und zweimal Chromium); Reihenfolge der Ergebnisse fest
    with ThreadPoolExecutor(max_workers=min(len(liste), os.cpu_count() or 1)) as ex:
        gebaut = list(ex.map(lambda k: bauen(k["bauplan"]), liste))
    ziel_dir.mkdir(parents=True)
    links = {}
    for k, e in zip(liste, gebaut):
        name, plan = e["name"], e["plan"]
        export = []
        for f in e["fassungen"]:
            datei = name + dokumente.FASSUNGEN[f][0]
            for unter, endung in (("pdf", "pdf"), ("dateien", "docx")):
                (ziel_dir / unter).mkdir(exist_ok=True)
                shutil.copyfile(e["export"] / f"{datei}.{endung}", ziel_dir / unter / f"{datei}.{endung}")
            export.append({"fassung": f, "titel": FASSUNGEN[f], "name": datei, "pdf_datei": ziel_dir / "pdf" / f"{datei}.pdf",
                           "pdf": f"pdf/{datei}.pdf", "docx": {"pfad": f"dateien/{datei}.docx", "name": f"{datei}.docx"}})
        titel = str(plan.get("titel") or name)
        for x in export:
            seiten = dokumente.seiten(x["pdf_datei"])
            andere = [{"titel": y["titel"], "href": f"{y['name']}.html", "extern": False, "hinweis": HINWEIS[y["fassung"]]}
                      for y in export if y is not x]
            kennung = " · ".join(s for s in (str(plan.get("kennung") or ""), "" if x["fassung"] == "schueler" else x["titel"]) if s)
            dokumente._schreibe(env, ziel_dir, x["name"], titel=titel, kennung=kennung, kurz="", status="", status_kurz="",
                                status_titel="", klp_hinweis="", fassung=x["fassung"], seiten=seiten, pdf=x["pdf"],
                                kurzlink=pdf_kurzlinks.fuer_viewer(k["bauplan"], x["fassung"], "haupt", str(plan.get("kennung") or ""), titel),
                                docx=x["docx"], fassungen=[{**y, "aktuell": y is x} for y in export],
                                referenzen=[{"art": "loesung", "titel": "Weitere Fassungen", "eintraege": andere}],
                                info=_info(e, k, x["fassung"], len(seiten)), leer=dokumente.LEER)
        links[k["bauplan"]] = f"{ORDNER}/{name}.html"
    return links
