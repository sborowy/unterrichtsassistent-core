#!/usr/bin/env python3
"""Klausurzugang nur für Lehrkräfte: Katalog, Pakete und Serverdateien bauen (Konzept: docs/klausurzugang.md).

Aufruf (Repo-Wurzel):
  python3 tools/klausurzugang.py [--liste DATEI] [--stichtag JJJJ-MM-TT] [--pakete] [--schuldaten schuldaten.csv]
                                 [--aus export/klausurzugang]
Daten:    veroeffentlichung/klausurzugang.yaml (Freigabeliste und Einstellungen), pool/bauplaene/, pool/.
Ausgabe:  <aus>/oeffentlich/   → public_html/<ordner>/  Katalog (index.html, katalog.json) und die PHP-Einstiegsskripte
          <aus>/privat/        → ~/klausurzugang/       lib/ (PHP), index.json, einstellungen.json,
                                                         schulnummern.json (mit --schuldaten), dateien/<id>.zip (mit --pakete)
Öffentlich ist nur der Katalog: Titel, Stufe, UV, Kompetenzerwartungen, Operatoren, AFB-Verteilung, BE, Dauer. Kein Aufgaben-
text, kein Material, kein Erwartungshorizont; die Schlussprüfung sucht Sätze aus den Aufgaben im Katalog und bricht bei einem
Fund ab, ebenso bei Befunden der Schlussprüfung der öffentlichen Website (tools/oeffentlich.py).
--pakete baut jede freigegebene Klausur mit tools/klausur_bauen.py --export und packt Aufgaben- und Lösungsfassung (PDF,
optional docx) mit den Nutzungsbedingungen in ein ZIP (feste Zeitstempel, deterministisch). Ohne KI.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import io
import json
import re
import shutil
import subprocess
import sys
import zipfile
from fractions import Fraction
from pathlib import Path

import yaml

import aufgabenpool as ap
import fach
import klausur_bauen as kb
import oeffentlich as oeff

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
LISTE = ROOT / "veroeffentlichung" / "klausurzugang.yaml"
OUT = ROOT / "export" / "klausurzugang"
BAU = ROOT / "export" / ".klausurzugang-bau"
PHP = KERN / "deploy" / "klausurzugang"
ID_MUSTER = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
RECHTE = ("geklaert", "offen")
EINSTELLUNGEN = {"freigabe_an", "absender", "adresse", "ordner", "link_tage", "link_downloads", "anfrage_tage",
                 "protokoll_monate", "grenzen"}
ZIP_ZEIT = (2026, 1, 1, 0, 0, 0)

NUTZUNG = """Nutzungsbedingungen für dieses Klausurpaket

Die Klausur mit Material und Erwartungshorizont darf im eigenen Unterricht und für Prüfungen
genutzt und dafür angepasst werden. Weitergabe nur im Kollegium der eigenen Schule.
Keine Veröffentlichung, auch nicht in Teilen (Website, Lernplattform mit Zugang für Lernende,
Tauschbörsen). Diese Bedingungen gelten abweichend von der Lizenz des übrigen Materials
(CC BY-SA 4.0); die Klausurpakete stehen nicht unter einer offenen Lizenz.

Kontakt und Impressum: {adresse}/impressum.html
"""


class Fehler(Exception):
    pass


# ---------------------------------------------------------------- Freigabeliste

def lade(pfad: Path = LISTE) -> dict:
    try:
        d = yaml.safe_load(pfad.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:
        raise Fehler(f"{pfad} nicht lesbar: {e}") from None
    return d


def datum(v, wo: str) -> dt.date:
    if isinstance(v, dt.date):
        return v
    try:
        return dt.date.fromisoformat(str(v))
    except ValueError:
        raise Fehler(f"{wo}: Datum JJJJ-MM-TT erwartet, nicht „{v}“") from None


def pruefe_liste(d: dict, bauplaene: Path) -> list[str]:
    """Fehler der Freigabeliste (leer = gültig)."""
    fehler: list[str] = []
    e = d.get("einstellungen") or {}
    unbekannt = sorted(set(e) - EINSTELLUNGEN)
    if unbekannt:
        fehler.append(f"einstellungen: unbekannt {', '.join(unbekannt)}")
    for k in ("freigabe_an", "absender"):
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", str(e.get(k, ""))):
            fehler.append(f"einstellungen.{k}: Mailadresse fehlt")
    if not str(e.get("adresse", "")).startswith("https://"):
        fehler.append("einstellungen.adresse: https://… angeben")
    if not ID_MUSTER.match(str(e.get("ordner", ""))):
        fehler.append("einstellungen.ordner: Ordnername (a–z, 0–9, Bindestrich)")
    for k in ("link_tage", "link_downloads", "anfrage_tage", "protokoll_monate"):
        if not (isinstance(e.get(k), int) and e[k] > 0):
            fehler.append(f"einstellungen.{k}: positive ganze Zahl")
    g = e.get("grenzen") or {}
    for k in ("schulnummer", "ip", "gesamt"):
        v = g.get(k)
        if not (isinstance(v, list) and len(v) == 2 and all(isinstance(x, int) and x > 0 for x in v)):
            fehler.append(f"einstellungen.grenzen.{k}: [Anzahl, Stunden]")
    if g.get("gesamt") and isinstance(g["gesamt"], list) and g["gesamt"][1] == 1 and g["gesamt"][0] > 400:
        fehler.append("einstellungen.grenzen.gesamt: Hetzner erlaubt höchstens 500 Mails je Stunde")
    gesehen = set()
    for i, k in enumerate(d.get("klausuren") or [], 1):
        wo = f"klausuren[{i}]"
        if not isinstance(k, dict):
            fehler.append(f"{wo}: Eintrag mit id, bauplan, freigabe_ab, rechte")
            continue
        kid = str(k.get("id", ""))
        wo = f"klausuren[{i}] ({kid or 'ohne id'})"
        if not ID_MUSTER.match(kid):
            fehler.append(f"{wo}: id a–z, 0–9, Bindestrich")
        if kid in gesehen:
            fehler.append(f"{wo}: id doppelt")
        gesehen.add(kid)
        unbekannt = sorted(set(k) - {"id", "bauplan", "titel", "nachschreiben", "freigabe_ab", "vor_termin", "rechte", "rechte_beleg", "docx"})
        if unbekannt:
            fehler.append(f"{wo}: unbekannt {', '.join(unbekannt)}")
        if k.get("rechte") not in RECHTE:
            fehler.append(f"{wo}: rechte: geklaert oder offen")
        if k.get("rechte") == "geklaert" and not str(k.get("rechte_beleg") or "").strip():
            fehler.append(f"{wo}: rechte_beleg fehlt (Verweis auf die Rechteinventur)")
        if "vor_termin" in k and not isinstance(k["vor_termin"], bool):
            fehler.append(f"{wo}: vor_termin: true oder false")
        if "docx" in k and not isinstance(k["docx"], bool):
            fehler.append(f"{wo}: docx: true oder false")
        plan_pfad = bauplaene / f"{k.get('bauplan', '')}.yaml"
        if not plan_pfad.is_file():
            fehler.append(f"{wo}: Bauplan {plan_pfad.name} fehlt")
            continue
        try:
            plan = kb.lies_plan(plan_pfad)
            ab = datum(k.get("freigabe_ab"), f"{wo}.freigabe_ab")
            termine = [datum(plan["datum"], f"{plan_pfad.name}: datum")] if plan.get("datum") else []
            if k.get("nachschreiben") is not None:
                termine.append(datum(k["nachschreiben"], f"{wo}.nachschreiben"))
        except (Fehler, kb.BauFehler) as x:
            fehler.append(f"{wo}: {x}")
            continue
        if not termine:
            fehler.append(f"{wo}: Bauplan ohne datum; Sperrfrist nicht prüfbar")
        elif ab <= max(termine) and k.get("vor_termin") is not True:
            fehler.append(f"{wo}: freigabe_ab {ab} muss nach dem letzten eigenen Termin {max(termine)} liegen "
                          "(oder vor_termin: true, wenn die Lehrkraft Anfragen erst nach dem Termin freigibt)")
    return fehler


def freigegeben(d: dict, stichtag: dt.date) -> tuple[list[dict], list[str]]:
    """Einträge, die heute in den Katalog dürfen, und Hinweise zu den übrigen."""
    ja, hinweise = [], []
    for k in d.get("klausuren") or []:
        if k["rechte"] != "geklaert":
            hinweise.append(f"{k['id']}: Rechte offen, nicht im Katalog")
        elif datum(k["freigabe_ab"], k["id"]) > stichtag:
            hinweise.append(f"{k['id']}: erst ab {k['freigabe_ab']} im Katalog")
        else:
            ja.append(k)
    return ja, hinweise


# ---------------------------------------------------------------- Katalog

def kurs_art(plan: dict) -> str:
    m = re.search(r"\b(gk|lk)\d*\b", str(plan.get("kurs", "")).lower())
    return m.group(1).upper() if m else ""


def katalog_eintrag(k: dict, pool: ap.Pool, bauplaene: Path) -> tuple[dict, list[str]]:
    """Öffentlicher Katalogeintrag und die Aufgaben-IDs (für die Schlussprüfung)."""
    plan_pfad = bauplaene / f"{k['bauplan']}.yaml"
    plan = kb.lies_plan(plan_pfad)
    zeit, _ = kb.bestimme_zeit(plan, pool.wurzel)
    auswahl = kb.waehle(pool, plan)
    ids = [x for _, xs in auswahl for x in xs]
    stufen = ap.lade_stufen()
    uvs, gesehen = [], set()
    for ab, _ in auswahl:
        u = str(ab["uv"])
        if u not in gesehen:
            gesehen.add(u)
            s = stufen.get(u, {})
            uvs.append({"id": u, "nr": s.get("nr"), "titel": s.get("titel", ""), "stufe": s.get("stufe_name", "")})
    afb_summe: dict[str, Fraction] = {}
    aufgaben = []
    for aid in ids:
        a = pool.aufgaben[aid]
        verteilung = kb.afb_be(a)
        for x, v in verteilung.items():
            afb_summe[x] = afb_summe.get(x, Fraction(0)) + v
        aufgaben.append({
            "thema": str(a.meta.get("thema", "")),
            "be": ap.fmt(a.be or 0),
            "afb": {x: ap.fmt(verteilung[x]) for x in kb.AFB_RANG if x in verteilung},
            "kompetenzerwartungen": a.ke,
            "operatoren": a.operatoren,
        })
    eintrag = {
        "id": k["id"],
        "titel": str(k.get("titel") or plan["titel"]),
        "stufe": str(plan.get("stufe", "")).upper(),
        "kurs": kurs_art(plan),
        "schuljahr": str(plan.get("kennung", ""))[:7] if re.match(r"\d{4}-\d{2}", str(plan.get("kennung", ""))) else "",
        "dauer_min": zeit,
        "be": ap.fmt(ap.zahl(plan["punkte_gesamt"])),
        "afb": {x: ap.fmt(afb_summe[x]) for x in kb.AFB_RANG if x in afb_summe},
        "uv": uvs,
        "aufgaben": aufgaben,
    }
    return eintrag, ids


def e(t) -> str:
    return html.escape(str(t), quote=True)


def katalog_html(eintraege: list[dict], einst: dict) -> str:
    teile = []
    for k in eintraege:
        uv = "; ".join(f"UV {u['nr']} {u['titel']}" if u.get("nr") is not None else u["titel"] for u in k["uv"])
        afb = " · ".join(f"AFB {x}: {v} BE" for x, v in k["afb"].items())
        auf = []
        for i, a in enumerate(k["aufgaben"], 1):
            ke = "".join(f"<li>{e(x)}</li>" for x in a["kompetenzerwartungen"])
            ops = ", ".join(a["operatoren"])
            auf.append(f"<li><b>Aufgabe {i}: {e(a['thema'])}</b> ({e(a['be'])} BE)"
                       + (f"<br><span class=klein>Operatoren: {e(ops)}</span>" if ops else "")
                       + (f"<ul class=ke>{ke}</ul>" if ke else "") + "</li>")
        teile.append(f"""<article id="{e(k['id'])}">
<h2>{e(k['titel'])}</h2>
<p class=meta>{e(k['stufe'])} {e(k['kurs'])}{(' · Schuljahr ' + e(k['schuljahr'])) if k['schuljahr'] else ''} · {e(k['dauer_min'])} min · {e(k['be'])} BE · {e(afb)}</p>
<p class=meta>{e(uv)}</p>
<ol class=aufgaben>{''.join(auf)}</ol>
</article>""")
    liste = "\n".join(teile) if teile else "<p>Derzeit ist keine Klausur freigegeben.</p>"
    stufen: dict[str, list[dict]] = {}
    for k in eintraege:
        stufen.setdefault(k["stufe"] or "Weitere", []).append(k)
    gruppen = []
    for st, ks in sorted(stufen.items()):
        boxen = "".join(f'<label class=wahl><input type=checkbox name="klausur[]" value="{e(k["id"])}" data-stufe="{e(st)}"> '
                        f'{e(k["titel"])} <span class=klein>({e(k["kurs"])}, {e(k["be"])} BE)</span></label>' for k in ks)
        gruppen.append(f'<fieldset><legend><label><input type=checkbox class=stufe value="{e(st)}"> alle Klausuren {e(st)}'
                       f'</label></legend>{boxen}</fieldset>')
    formular = "" if not eintraege else f"""<section class=formular>
<h2>Klausuren anfordern</h2>
<form method=post action="anfordern.php" id=anfrage>
<p><label><input type=checkbox name=alle value=1 id=alle> <b>alle Klausuren im Katalog</b></label></p>
{''.join(gruppen)}
<label>Schulnummer (sechs Ziffern) <input name=schulnummer inputmode=numeric pattern="[0-9]{{6}}" maxlength=6 required autocomplete=off></label>
<label class=hp aria-hidden=true>Bitte leer lassen <input name=webseite tabindex=-1 autocomplete=off></label>
<input type=hidden name=dauer value="0">
<button type=submit>Anfordern</button>
</form>
<p class=klein>Eine Anfrage kann beliebig viele Klausuren umfassen. Die Lehrkraft prüft jede Anfrage. Nach der Freigabe geht
<b>eine</b> Mail mit einem Link (gültig {e(einst['link_tage'])} Tage) an das Postfach der Schule
<code>&lt;Schulnummer&gt;@schule.nrw.de</code>; die Mail enthält keine Anhänge, das Sekretariat leitet sie an die Fachschaft
weiter. Hinter dem Link liegt jede Klausur als eigenes ZIP (Aufgaben, Lösung mit Erwartungshorizont). Nutzung nur im
eigenen Unterricht und für Prüfungen, keine Veröffentlichung.</p>
</section>
<script>(function(){{var t=Date.now(),f=document.getElementById('anfrage'),a=document.getElementById('alle');
function boxen(st){{return f.querySelectorAll('input[name="klausur[]"]'+(st?'[data-stufe="'+st+'"]':''));}}
a.addEventListener('change',function(){{boxen().forEach(function(b){{b.checked=a.checked;}});f.querySelectorAll('input.stufe').forEach(function(s){{s.checked=a.checked;}});}});
f.querySelectorAll('input.stufe').forEach(function(s){{s.addEventListener('change',function(){{boxen(s.value).forEach(function(b){{b.checked=s.checked;}});}});}});
f.addEventListener('submit',function(ev){{f.dauer.value=Math.round((Date.now()-t)/1000);
if(!a.checked&&!f.querySelector('input[name="klausur[]"]:checked')){{ev.preventDefault();alert('Bitte mindestens eine Klausur auswählen.');}}}});}})();</script>"""
    return f"""<!DOCTYPE html>
<html lang=de><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Klausuren für Lehrkräfte – {html.escape(fach.name())}</title>
<style>
body{{font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;max-width:52rem;margin:0 auto;padding:1rem 1.2rem 3rem;line-height:1.45;color:#1d2430}}
h1{{font-size:1.6rem}} h2{{font-size:1.2rem;margin:.2rem 0}} article{{border:1px solid #d5dbe3;border-radius:.5rem;padding:.8rem 1rem;margin:1rem 0}}
.meta{{margin:.2rem 0;color:#3d4a5c}} .klein{{font-size:.9rem;color:#3d4a5c}} ul.ke{{margin:.2rem 0 .4rem;font-size:.9rem}}
ol.aufgaben>li{{margin:.4rem 0}} .formular{{background:#f3f6f9;border-radius:.5rem;padding:.8rem 1rem;margin:1.5rem 0}}
label{{display:block;margin:.5rem 0}} label.wahl{{margin:.25rem 0 .25rem 1.2rem}} fieldset{{border:1px solid #d5dbe3;border-radius:.4rem;margin:.6rem 0}} select,input{{font:inherit;padding:.3rem;max-width:100%}} button{{font:inherit;padding:.4rem 1rem}}
.hp{{position:absolute;left:-10000px;width:1px;height:1px;overflow:hidden}} footer{{margin-top:2rem;font-size:.9rem}}
</style></head>
<body>
<h1>Klausuren für Lehrkräfte – {html.escape(fach.name())}</h1>
<p>Hier stehen Klausuren mit Material und Erwartungshorizont, die Lehrkräfte an Schulen in Nordrhein-Westfalen anfordern
können. Gezeigt werden nur Thema, Stufe, Unterrichtsvorhaben, Kompetenzerwartungen, Anforderungsbereiche und Umfang;
die Aufgaben selbst sind nicht öffentlich.</p>
{formular}
{liste}
<footer><a href="/impressum.html">Impressum</a> · <a href="/datenschutz.html">Datenschutz</a></footer>
</body></html>
"""


SATZ = re.compile(r"[^.!?\n|]{40,}")


def saetze(text: str) -> set[str]:
    """Normalisierte Sätze (≥ 40 Zeichen) aus Aufgabentext und Erwartungshorizont."""
    t = re.sub(r"\{\{M:[^}]*\}\}|\[\d+(?:[.,]\d)?\]\{\.punkte\}|[*_`$\\]", " ", text)
    return {ap.norm(s) for s in SATZ.findall(t) if len(ap.norm(s)) >= 40}


def pruefe_katalog(seite: str, pool: ap.Pool, ids: list[str]) -> list[str]:
    """Kein Satz aus Aufgaben, Material oder Erwartungshorizont darf im Katalog stehen."""
    norm_seite = ap.norm(html.unescape(re.sub(r"<[^>]+>", " ", seite)))
    befunde = []
    for aid in ids:
        a = pool.aufgaben[aid]
        texte = [a.body] + [pool.material[m].body for m in a.material if m in getattr(pool, "material", {})]
        for s in sorted(set().union(*(saetze(t) for t in texte))):
            if s in norm_seite:
                befunde.append(f"{aid}: Satz aus der Aufgabe im Katalog: „{s[:60]}…“")
    if "erwartete leistung" in norm_seite:
        befunde.append("Katalog nennt Inhalte des Erwartungshorizonts")
    return befunde


# ---------------------------------------------------------------- Schulnummern

def lies_schuldaten(pfad: Path) -> dict[str, str]:
    """Offene Schuldaten NRW (schuldaten.csv, Datenlizenz Deutschland – Namensnennung 2.0) → {Schulnummer: „Name, Ort“}.
    Kopfzeile wird gesucht (erste Zeile mit „Schulnummer“), Trennzeichen ; und Kodierung (UTF-8 oder Windows-1252)
    werden erkannt."""
    roh = pfad.read_bytes()
    try:
        text = roh.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = roh.decode("cp1252")
    zeilen = text.splitlines()
    kopf = next((i for i, z in enumerate(zeilen) if "schulnummer" in z.lower()), None)
    if kopf is None:
        raise Fehler(f"{pfad.name}: keine Spalte Schulnummer gefunden")
    trenner = ";" if zeilen[kopf].count(";") >= zeilen[kopf].count(",") else ","
    leser = csv.DictReader(io.StringIO("\n".join(zeilen[kopf:])), delimiter=trenner)
    spalten = {s.lower().strip(): s for s in leser.fieldnames or []}
    nr_sp = spalten.get("schulnummer")
    name_sp = [spalten[s] for s in sorted(spalten) if s.startswith("schulbezeichnung")][:2] or \
        [spalten[s] for s in spalten if s in ("name", "bezeichnung")]
    ort_sp = spalten.get("ort")
    erg: dict[str, str] = {}
    for r in leser:
        nr = str(r.get(nr_sp, "")).strip()
        if not re.fullmatch(r"\d{6}", nr):
            continue
        name = " ".join(str(r.get(s) or "").strip() for s in name_sp).strip()
        ort = str(r.get(ort_sp) or "").strip() if ort_sp else ""
        erg[nr] = ", ".join(x for x in (name, ort) if x)
    if len(erg) < 1000:
        raise Fehler(f"{pfad.name}: nur {len(erg)} Schulnummern erkannt; Aufbau der Datei prüfen")
    return dict(sorted(erg.items()))


# ---------------------------------------------------------------- Pakete

def baue_paket(k: dict, plan_pfad: Path, ziel: Path, einst: dict) -> Path:
    bau = BAU / k["id"]
    shutil.rmtree(bau, ignore_errors=True)
    bau.mkdir(parents=True)
    name = kb.dateiname(plan_pfad)
    r = subprocess.run([sys.executable, str(KERN / "werkzeuge" / "klausur_bauen.py"), "--plan", str(plan_pfad),
                        "--aus", str(bau), "--export"], cwd=ROOT)
    if r.returncode:
        raise Fehler(f"{k['id']}: Bau fehlgeschlagen (tools/klausur_bauen.py --plan {plan_pfad})")
    dateien = [bau / f"{name}.pdf", bau / f"{name}_Loesung.pdf"]
    if k.get("docx"):
        dateien += [bau / f"{name}.docx", bau / f"{name}_Loesung.docx"]
    fehlt = [d.name for d in dateien if not d.is_file()]
    if fehlt:
        raise Fehler(f"{k['id']}: nach dem Bau fehlen {', '.join(fehlt)}")
    ziel.mkdir(parents=True, exist_ok=True)
    paket = ziel / f"{k['id']}.zip"
    with zipfile.ZipFile(paket, "w", zipfile.ZIP_DEFLATED) as z:
        for d in dateien:
            info = zipfile.ZipInfo(f"{k['id']}/{d.name}", ZIP_ZEIT)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, d.read_bytes())
        info = zipfile.ZipInfo(f"{k['id']}/NUTZUNG.txt", ZIP_ZEIT)
        info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, NUTZUNG.format(adresse=einst["adresse"]))
    return paket


# ---------------------------------------------------------------- Bau

def baue(liste: Path = LISTE, aus: Path = OUT, stichtag: dt.date | None = None, pakete: bool = False,
         schuldaten: Path | None = None, pool_dir: Path | None = None, freigabe: Path | None = None) -> list[str]:
    """Baut <aus>/oeffentlich und <aus>/privat. Liefert Hinweise; Fehler als Exception."""
    pool_dir = pool_dir or ROOT / "pool"
    bauplaene = pool_dir / "bauplaene"
    d = lade(liste)
    fehler = pruefe_liste(d, bauplaene)
    if fehler:
        raise Fehler("Freigabeliste ungültig:\n  " + "\n  ".join(fehler))
    einst = d["einstellungen"]
    ja, hinweise = freigegeben(d, stichtag or dt.date.today())
    pool = ap.lade_pool(pool_dir)
    eintraege, alle_ids = [], []
    for k in ja:
        eintrag, ids = katalog_eintrag(k, pool, bauplaene)
        eintraege.append(eintrag)
        alle_ids += ids
    shutil.rmtree(aus, ignore_errors=True)
    oeffentlich, privat = aus / "oeffentlich", aus / "privat"
    oeffentlich.mkdir(parents=True)
    seite = katalog_html(eintraege, einst)
    befunde = pruefe_katalog(seite, pool, alle_ids)
    (oeffentlich / "index.html").write_text(seite, encoding="utf-8")
    (oeffentlich / "katalog.json").write_text(json.dumps({"klausuren": eintraege}, ensure_ascii=False, indent=1) + "\n",
                                              encoding="utf-8")
    for p in sorted((PHP / "public").glob("*.php")):
        shutil.copy2(p, oeffentlich / p.name)
    shutil.copy2(PHP / "public" / ".htaccess", oeffentlich / ".htaccess")
    befunde += oeff.pruefe_ausgabe(oeffentlich, oeff.lade(freigabe) if freigabe else oeff.lade())
    if befunde:
        shutil.rmtree(aus, ignore_errors=True)
        raise Fehler("Schlussprüfung des Katalogs:\n  " + "\n  ".join(befunde))
    shutil.copytree(PHP / "lib", privat / "lib")
    index = {k["id"]: {"datei": f"{k['id']}.zip", "titel": eintrag["titel"], "stufe": eintrag["stufe"]}
             for k, eintrag in zip(ja, eintraege)}
    (privat / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    server = {k: einst[k] for k in sorted(EINSTELLUNGEN)} | {"fach": fach.name()}   # Fachname für Mails (fach.yaml)
    (privat / "einstellungen.json").write_text(json.dumps(server, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if schuldaten:
        nummern = lies_schuldaten(schuldaten)
        (privat / "schulnummern.json").write_text(json.dumps(nummern, ensure_ascii=False) + "\n", encoding="utf-8")
        hinweise.append(f"{len(nummern)} Schulnummern aus {schuldaten.name}")
    (privat / "dateien").mkdir()
    if pakete:
        for k in ja:
            baue_paket(k, bauplaene / f"{k['bauplan']}.yaml", privat / "dateien", einst)
        hinweise.append(f"{len(ja)} Pakete gebaut")
    hinweise.append(f"{len(eintraege)} Klausuren im Katalog")
    return hinweise


def main(argv=None) -> int:
    pa = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    pa.add_argument("--liste", default=str(LISTE))
    pa.add_argument("--aus", default=str(OUT))
    pa.add_argument("--stichtag", help="Datum für die Sperrfrist (Standard: heute)")
    pa.add_argument("--pakete", action="store_true", help="Klausuren bauen und als ZIP packen (braucht den Export)")
    pa.add_argument("--schuldaten", help="schuldaten.csv der offenen Schuldaten NRW")
    a = pa.parse_args(argv)
    try:
        hinweise = baue(Path(a.liste), Path(a.aus), datum(a.stichtag, "--stichtag") if a.stichtag else None,
                        a.pakete, Path(a.schuldaten) if a.schuldaten else None)
    except (Fehler, kb.BauFehler) as x:
        print(f"FEHLER: {x}", file=sys.stderr)
        return 1
    for h in hinweise:
        print(f"HINWEIS: {h}")
    print(f"OK {a.aus}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
