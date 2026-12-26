#!/usr/bin/env python3
"""Klausurseiten für Lernende bauen (Nacharbeiten, Klausurvorbereitung), zum Hochladen auf den eigenen Webspace.

Aufruf (Repo-Wurzel):  python3 tools/klausurseiten.py [--freigabe LISTE] [--ohne-pdf]
Daten:    veroeffentlichung/klausurseiten.yaml (Seiten, Stationen, Blätter); Impressum, Datenschutz, verbotene Wörter und
          erlaubte Personen aus der Freigabeliste veroeffentlichung/oeffentlich.yaml (tools/oeffentlich.py).
Ausgabe:  export/klausurseiten/ mit index.html (Liste der Seiten), impressum.html, datenschutz.html, vendor/pdfjs/ und
          je Seite <ordner>/index.html und <ordner>/pdf/<Exportname>.pdf bzw. _Loesung.pdf.
PDFs entstehen wie auf der Website über tools/export.sh (Zwischenspeicher export/.klausurseiten-cache/, nur neu, wenn sich
die Quelle geändert hat). Zum Schluss die Schlussprüfung der öffentlichen Website (Personen, Herkunftsverweise, verbotene
Wörter, auch im Text der PDFs); ein Befund bricht ab. Keine fremden Server: Systemschrift, pdf.js liegt mit auf dem Webspace.
--ohne-pdf: nur Seiten (Tests); dann fehlen pdf/ und die Prüfung der PDFs. Deterministisch, ohne KI.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
from pathlib import Path

import yaml
from markupsafe import Markup

import dokumente
import lernlandkarte
import oeffentlich as oeff
import website

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
DATEN = ROOT / "veroeffentlichung" / "klausurseiten.yaml"
OUT = ROOT / "export" / "klausurseiten"
CACHE = ROOT / "export" / ".klausurseiten-cache"
PDFJS = KERN / "site" / "static" / "vendor" / "pdfjs-3.11.174"


def fett(text: str) -> str:
    """**fett** → <b>…</b>, sonst escaped."""
    return Markup(re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(str(text), quote=False)))


def lade(pfad: Path = DATEN) -> dict:
    return yaml.safe_load(pfad.read_text(encoding="utf-8"))


def _ab(ab) -> str:
    """„05“ oder „AB 05“ → „AB 05“ (die Blattnummer trägt das Präfix teils schon)."""
    ab = str(ab).strip()
    return ab if ab.upper().startswith("AB") else f"AB {ab}"


def blatt_eintrag(e: dict, blaetter: dict) -> dict:
    """{blatt, titel, zusatz} → {datei (Exportname), titel, kenn „UV n · AB nn“, blatt}."""
    b = blaetter.get(str(e["blatt"]))
    if b is None:
        raise ValueError(f"Blatt {e['blatt']} nicht gefunden (Pfad prüfen)")
    m = re.search(r"uv0*(\d+)", str(b.meta.get("uv", "")))
    kenn = " · ".join(x for x in ((f"UV {m.group(1)}" if m else ""), (_ab(b.ab) if b.ab else ""),
                                  str(e.get("zusatz") or "")) if x)
    return {"datei": dokumente.exportname(b), "titel": str(e.get("titel") or b.titel), "kenn": kenn, "blatt": b,
            "ab": _ab(b.ab) if b.ab else ""}


def pruefe_daten(d: dict, blaetter: dict) -> list[str]:
    fehler = []
    ordner = [s.get("ordner") for s in d.get("seiten") or []]
    if len(ordner) != len(set(ordner)):
        fehler.append("doppelter Ordner")
    for s in d.get("seiten") or []:
        if s.get("art") == "lernlandkarte":      # Seite aus tools/lernlandkarte.py (geprüft dort), Ordner ohne Klausurdatum
            pass
        elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}-[a-z0-9-]+", str(s.get("ordner", ""))):
            fehler.append(f"{s.get('ordner')}: Ordnername „JJJJ-MM-TT-name“ (Klausurdatum vorn), nur a-z, 0-9 und -")
        if not s.get("stationen"):
            fehler.append(f"{s.get('ordner')}: keine Stationen")
        for st in s.get("stationen") or []:
            if not (isinstance(st.get("farbe"), list) and len(st["farbe"]) == 2):
                fehler.append(f"{s.get('ordner')}/{st.get('kurz')}: farbe braucht [hell, dunkel]")
        for e in (s.get("ueberblick") or []) + [b for st in s.get("stationen") or [] for b in st.get("blaetter") or []]:
            if str(e.get("blatt")) not in blaetter:
                fehler.append(f"{s.get('ordner')}: Blatt {e.get('blatt')} nicht gefunden")
    return fehler


def bauen(daten: dict, freigabe: oeff.Freigabe, out: Path = OUT, mit_pdf: bool = True, material: Path | None = None,
          schlusspruefung: bool = True) -> list[str]:
    """Baut alle Seiten nach out; liefert die Befunde der Schlussprüfung (leer = in Ordnung).
    material: Ordner mit schon exportierten PDFs (interne Website, tools/lernende.py), dann kein eigener Export.
    schlusspruefung=False nur für die interne Website; vor jedem Upload läuft sie immer."""
    stufen, blaetter = website.lade_daten()
    alle = {b.pfad.relative_to(ROOT).as_posix(): b for b in blaetter}
    daten = dict(daten, seiten=list(daten.get("seiten") or []) + lernlandkarte.seiten(stufen, intern=not schlusspruefung))   # je UV mit Lernlandkarte eine Seite; `nur_intern` nie öffentlich
    fehler = lernlandkarte.pruefe(stufen) + pruefe_daten(daten, alle)
    if fehler:
        return fehler
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    env = website.neue_umgebung()
    env.filters["fett"] = fett
    # Klausurseiten hängen an der Lernlandkarte ihres UV (Lehrkraft 19.12.2026): gemeinsames Blatt → gegenseitiger Verweis;
    # die Startseite nennt nur noch Klausurseiten ohne Karte.
    def pfade(s):
        return {str(e["blatt"]) for e in (s.get("ueberblick") or []) + [b for st in s["stationen"] for b in st.get("blaetter") or []]}

    def ist_karte(s):
        return s.get("art") == "lernlandkarte"

    nachbarn = {s["ordner"]: [{"ordner": x["ordner"], "titel": x["titel"]} for x in daten["seiten"]
                              if ist_karte(x) != ist_karte(s) and pfade(x) & pfade(s)] for s in daten["seiten"]}
    seiten = []
    for s in daten["seiten"]:
        s = dict(s, nachbarn=nachbarn[s["ordner"]])
        s["ueberblick"] = [blatt_eintrag(e, alle) for e in s.get("ueberblick") or []]
        s["stationen"] = [dict(st, blaetter=[blatt_eintrag(e, alle) for e in st.get("blaetter") or []])
                          for st in s["stationen"]]
        eintraege = s["ueberblick"] + [b for st in s["stationen"] for b in st["blaetter"]]
        ziel = out / s["ordner"]
        (ziel / "pdf").mkdir(parents=True)
        if mit_pdf:
            benoetigt = list({id(e["blatt"]): e["blatt"] for e in eintraege}.values())
            if material is None:
                website.baue_material(benoetigt, CACHE)
            for e in eintraege:
                for name in (e["datei"], e["datei"] + "_Loesung"):
                    quelle = (material or CACHE) / f"{name}.pdf"
                    if not quelle.is_file():
                        fehler.append(f"{s['ordner']}: PDF {name}.pdf fehlt nach dem Export")
                        continue
                    shutil.copyfile(quelle, ziel / "pdf" / f"{name}.pdf")
        stationen_json = json.dumps([{"kurz": st["kurz"], "titel": st["titel"]} for st in s["stationen"]],
                                    ensure_ascii=False).replace("</", "<\\/")
        karte, angaben = None, {}
        if s.get("lernlandkarte"):     # klickbare Lernlandkarte statt des Linienplans, dazu Bild und Druckversion im Ordner
            ziele = {n: {"titel": n, "url": u} for n, u in (s.get("verweise") or {}).items()}
            for e in eintraege:
                if e["ab"]:
                    ziele.setdefault(e["ab"], {"titel": e["titel"], "pdf": f"pdf/{e['datei']}.pdf", "loesung": f"pdf/{e['datei']}_Loesung.pdf"})
            quelle = ROOT / str(s["lernlandkarte"])
            svg = quelle.read_text(encoding="utf-8")
            bewegt_svg, s["bewegt"] = lernlandkarte.animiere(svg, s.get("bewegung"))
            gegliedert, angaben = lernlandkarte.gliedere(bewegt_svg)
            karte = Markup(lernlandkarte.klickbar(gegliedert, ziele))
            shutil.copyfile(quelle, ziel / quelle.name)
            (ziel / "druck.html").write_text(lernlandkarte.druckseite(quelle.name, s["titel"], *lernlandkarte.masse(svg),
                                                                      int(s.get("druckblaetter", 1))), encoding="utf-8")
        (ziel / "index.html").write_text(env.get_template("klausurseite.html").render(s=s, stationen_json=stationen_json, karte=karte,
                                                                                legende=angaben.get("legende"), fuss=angaben.get("fuss")),
                                         encoding="utf-8")
        seiten.append(s)
    # Startseite, Pflichtseiten, pdf.js
    (out / "index.html").write_text(env.get_template("klausurseiten_index.html").render(
        d=daten, start=daten.get("startseite") or {}, seiten=[x for x in seiten if x.get("art") != "lernlandkarte" and not x["nachbarn"]],
        karten=[x for x in seiten if x.get("art") == "lernlandkarte"]),
                                    encoding="utf-8")
    for name, titel in (("impressum", "Impressum"), ("datenschutz", "Datenschutzerklärung")):
        _, body = website.lies_markdown(ROOT / getattr(freigabe, name))
        (out / f"{name}.html").write_text(env.get_template("rechtliches_seite.html").render(
            titel=titel, inhalt=website.md2html(body), f=freigabe, css=False), encoding="utf-8")
    (out / "vendor" / "pdfjs").mkdir(parents=True)
    for datei in ("pdf.min.js", "pdf.worker.min.js"):
        shutil.copyfile(PDFJS / datei, out / "vendor" / "pdfjs" / datei)
    for lizenz in PDFJS.glob("LICENSE*"):
        shutil.copyfile(lizenz, out / "vendor" / "pdfjs" / lizenz.name)
    return fehler + (oeff.pruefe_ausgabe(out, freigabe) if schlusspruefung else [])


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--freigabe", default=str(oeff.FREIGABE))
    ap.add_argument("--daten", default=str(DATEN))
    ap.add_argument("--ohne-pdf", action="store_true")
    args = ap.parse_args(argv)
    freigabe = oeff.lade(Path(args.freigabe))
    fehler = [x for x in oeff.pruefe_freigabe(freigabe) if x.startswith("seiten.")]
    if fehler:
        print("FEHLER Freigabeliste:\n  " + "\n  ".join(fehler))
        return 1
    befunde = bauen(lade(Path(args.daten)), freigabe, mit_pdf=not args.ohne_pdf)
    if befunde:
        print("FEHLER Klausurseiten (nichts davon hochladen):")
        for b in befunde:
            print("  " + b)
        return 1
    n = len(list(OUT.glob("*/index.html")))
    print(f"OK: {n} Klausurseiten in {OUT.relative_to(ROOT)}/, Schlussprüfung ohne Befund")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
