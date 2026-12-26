"""Teile für Lernende auf der internen Website (Lehrkraft 22.12.2026): dieselben Seiten, die sonst nur öffentlich liegen.

tools/website.py ruft `baue()` nur für die interne Fassung auf. Es entstehen in export/site/:
- lernende/            klickbare Lernlandkarten und Klausurseiten (tools/klausurseiten.py), lernende/index.html als Übersicht;
- <code>/              Kurzpfade der Ü-Blätter (tools/kurzlinks.py), je Code eine Seite mit Ü-Blatt und Lösung;
- ar/                  USDZ der AR-Modelle, wenn das Fach-Repo tools/ar_modelle.py hat und ar/ausgabe/ gebaut ist;
- seiten/lernende.html die Übersicht „Für Lernende“ in der Website (Vorlage lernende.html).
Die PDFs kommen aus export/site/material/ desselben Laufs, es wird nichts doppelt exportiert. Gedruckte QR-Codes und „Link
teilen“ zeigen weiter auf die öffentliche Domain. Der Klausurzugang (PHP, Mailversand) bleibt nur öffentlich.
Deterministisch, ohne KI.
"""
from __future__ import annotations

import sys
from pathlib import Path

import kurzlinks
import lernlandkarte
import oeffentlich as oeff

from pfade import ROOT

ORDNER = "lernende"


def _klausurseiten(stufen, out: Path, mit_material: bool) -> list[dict]:
    """Baut lernende/ und liefert die Seiten für die Übersicht (leer, wenn das Fach weder Klausurseiten noch Karten hat)."""
    import klausurseiten          # erst hier: klausurseiten importiert website
    daten = klausurseiten.lade() if klausurseiten.DATEN.is_file() else {}
    karten = lernlandkarte.seiten(stufen, intern=True)
    if not (daten.get("seiten") or karten) or not oeff.FREIGABE.is_file():
        return []
    daten = {k: v for k, v in daten.items() if k != "startseite"}     # Startseite der Domain: verweist auf öffentliche Ordner
    daten.setdefault("titel", "Klausuren nacharbeiten")
    fehler = klausurseiten.bauen(daten, oeff.lade(oeff.FREIGABE), out / ORDNER, mit_pdf=mit_material,
                                 material=out / "material", schlusspruefung=False)
    if fehler:
        sys.exit("FEHLER Seiten für Lernende:\n  " + "\n  ".join(fehler))
    return [{"titel": s["titel"], "untertitel": s.get("untertitel", ""), "karte": s.get("art") == "lernlandkarte",
             "link": f"{ORDNER}/{s['ordner']}/index.html"} for s in karten + list(daten.get("seiten") or [])]


def _kurzpfade(out: Path) -> list[dict]:
    fehler = kurzlinks.seiten(out / "material", out)
    if fehler:
        sys.exit("FEHLER Kurzpfade:\n  " + "\n  ".join(fehler))
    import pruefe_verweise
    aus = []
    for code, rel in kurzlinks.lade().items():
        if rel and (out / code / "index.html").is_file():
            b = pruefe_verweise.Blatt(ROOT / rel, ROOT)
            aus.append({"code": code, "link": f"{code}/index.html", "kennung": b.kennung or "", "titel": str(b.meta.get("titel", ""))})
    return sorted(aus, key=lambda e: (e["kennung"], e["code"]))


def _ar_modelle(out: Path) -> list[dict]:
    """Fachwerkzeug tools/ar_modelle.py (z. B. Chemie); ohne gebaute USDZ keine Einträge."""
    ausgabe = ROOT / "ar" / "ausgabe"
    if not any(ausgabe.glob("*.usdz")):
        return []
    try:
        import ar_modelle
    except ModuleNotFoundError:
        return []
    if ar_modelle.seiten(ausgabe, out / "ar"):
        sys.exit("FEHLER AR-Modelle (siehe oben)")
    return [{"code": c, "modell": m, "link": f"ar/{c}.usdz"} for c, m in sorted(ar_modelle.lade_kurz().items()) if m]


def baue(stufen, out: Path, mit_material: bool) -> dict:
    """Baut alle Teile nach out; liefert die Daten für die Übersicht seiten/lernende.html."""
    return {"seiten": _klausurseiten(stufen, out, mit_material),
            "kurzpfade": _kurzpfade(out) if mit_material else [],
            "ar": _ar_modelle(out)}
