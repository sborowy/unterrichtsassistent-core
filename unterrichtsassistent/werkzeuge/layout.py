#!/usr/bin/env python3
"""Wählbare Layouts für Klausuren und die Schulangaben dazu (docs/datenformate.md, Abschnitt 9, „Layout klausur_oberstufe“).

- `LAYOUTS`: Namen, die ein Bauplan unter `layout:` wählen kann. Zu jedem Layout gehören `styles/<layout>.html`
  (Pandoc-Vorlage) und `styles/<layout>.css` (zusätzlich zu `styles/arbeitsblatt.css`); `tools/export.sh` wählt sie,
  wenn der YAML-Kopf eines Blatts `layout: <name>` trägt.
- `lade_schule()`: Schulname, Ort und Wappen aus `schule/schule.yaml` (eine andere Schule ändert nur diese Datei),
  einzelne Werte im Bauplan mit `schule:` überschreibbar. Fehlende Werte: Kopfzeile ohne Name bzw. Wappen.
- Word: `python3 tools/layout.py --referenz-docx <blatt.md> <ziel.docx>` erzeugt das Referenzdokument für
  `pandoc --reference-doc` (Seitenränder, Schriften, Überschriften, Kopfzeile mit Wappen, Schulname, Fach und Kurs,
  Seitenzahl „Seite x von y“, Fußzeile) aus dem YAML-Kopf des Blatts. `tools/export.sh` ruft das auf.

Fachneutral: Fach, Kurs und Schule kommen aus Bauplan und Konfiguration. Deterministisch, ohne KI.
"""
from __future__ import annotations

import argparse
import io
import re
import subprocess
import sys
from pathlib import Path

import yaml

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
LAYOUTS = ("klausur_oberstufe",)
SCHULE_DATEI = ROOT / "schule" / "schule.yaml"
SCHULE_SCHLUESSEL = ("name", "ort", "wappen", "wappen_hoehe_mm")
WAPPEN_HOEHE_MM = 17.0


class LayoutFehler(Exception):
    """Klare deutsche Fehlermeldung für den Aufrufer."""


def lade_schule(ueber: dict | None = None, datei: Path | None = None) -> tuple[dict, list[str]]:
    """Schulangaben: {name, ort, wappen (Path oder None), wappen_hoehe_mm} und Hinweise.
    `datei` (Standard `schule/schule.yaml`) darf fehlen; `ueber` (Bauplan `schule:`) überschreibt einzelne Werte,
    ein Wappenpfad dort gilt relativ zur Repo-Wurzel. Ein angegebenes, aber fehlendes Wappen ist ein Hinweis, kein Fehler."""
    datei = datei or SCHULE_DATEI
    daten: dict = {}
    if datei.is_file():
        try:
            daten = yaml.safe_load(datei.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError as e:
            raise LayoutFehler(f"{datei} nicht lesbar: {e}") from None
        if not isinstance(daten, dict):
            raise LayoutFehler(f"{datei}: Schlüssel {', '.join(SCHULE_SCHLUESSEL)} erwartet")
    wappen_basis = {k: datei.parent for k in daten}
    if ueber is not None:
        if not isinstance(ueber, dict) or set(map(str, ueber)) - set(SCHULE_SCHLUESSEL):
            raise LayoutFehler(f"schule: nur {', '.join(SCHULE_SCHLUESSEL)} (z. B. schule: {{name: \"…\", wappen: \"\"}})")
        daten = {**daten, **ueber}
        wappen_basis.update({k: ROOT for k in ueber})
    hinweise: list[str] = []
    wappen = None
    w = daten.get("wappen")
    if w not in (None, ""):
        pfad = Path(str(w))
        pfad = pfad if pfad.is_absolute() else wappen_basis.get("wappen", ROOT) / pfad
        if pfad.is_file():
            wappen = pfad
        else:
            hinweise.append(f"Wappen {pfad} nicht gefunden: Kopfzeile ohne Wappen.")
    try:
        hoehe = float(daten.get("wappen_hoehe_mm") or WAPPEN_HOEHE_MM)
    except (TypeError, ValueError):
        raise LayoutFehler("wappen_hoehe_mm: Zahl in Millimetern, z. B. 17") from None
    if not 5 <= hoehe <= 30:
        raise LayoutFehler("wappen_hoehe_mm: zwischen 5 und 30 (Millimeter)")
    text = lambda k: str(daten.get(k) or "").strip()  # noqa: E731
    return {"name": text("name"), "ort": text("ort"), "wappen": wappen, "wappen_hoehe_mm": hoehe}, hinweise


# ---------------------------------------------------------------- Word-Referenzdokument

def yaml_kopf(md: Path) -> dict:
    m = re.match(r"^---\n(.*?)\n---\n", md.read_text(encoding="utf-8"), re.S)
    return (yaml.safe_load(m.group(1)) or {}) if m else {}


def _feld(par, anweisung: str, groesse=None):
    """Word-Feld (PAGE, NUMPAGES) als einfaches Feld mit Platzhalterwert."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), anweisung)
    r = OxmlElement("w:r")
    if groesse:
        rpr = OxmlElement("w:rPr")
        for tag in ("w:sz", "w:szCs"):
            sz = OxmlElement(tag)
            sz.set(qn("w:val"), str(int(groesse * 2)))
            rpr.append(sz)
        r.append(rpr)
    t = OxmlElement("w:t")
    t.text = "1"
    r.append(t)
    fld.append(r)
    par._p.append(fld)


def _schrift(stil, name: str, pt: float, fett: bool | None = None, kursiv: bool | None = None):
    from docx.shared import Pt, RGBColor
    stil.font.name = name
    stil.font.size = Pt(pt)
    stil.font.color.rgb = RGBColor(0, 0, 0)
    if fett is not None:
        stil.font.bold = fett
    if kursiv is not None:
        stil.font.italic = kursiv
    # auch für Text in anderen Schriftsystemen (sonst greift das Theme)
    rpr = stil.element.get_or_add_rPr()
    rfonts = rpr.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}rFonts")
    if rfonts is not None:
        for a in list(rfonts.attrib):
            if a.endswith("Theme"):
                del rfonts.attrib[a]
        rfonts.set("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}eastAsia", name)
        rfonts.set("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}cs", name)


SERIF, SANS = "Times New Roman", "Arial"   # in LibreOffice/Linux: Liberation Serif/Sans (gleiche Laufweite)


def referenz_docx(md: Path, ziel: Path) -> None:
    """Referenzdokument für das Layout im YAML-Kopf von `md` (Werte: layout, kopf_rechts, schule, schule_ort, wappen,
    wappen_hoehe_mm, fusszeile). Grundlage ist das Standard-Referenzdokument von Pandoc, damit alle Pandoc-Stile da sind."""
    import docx
    from docx.enum.section import WD_ORIENT
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Mm, Pt

    meta = yaml_kopf(md)
    layout = str(meta.get("layout") or "")
    if layout not in LAYOUTS:
        raise LayoutFehler(f"layout „{layout}“ unbekannt ({', '.join(LAYOUTS)})")
    roh = subprocess.run(["pandoc", "--print-default-data-file", "reference.docx"], capture_output=True, check=True).stdout
    doc = docx.Document(io.BytesIO(roh))

    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.PORTRAIT
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.left_margin = sec.right_margin = Mm(27)
    sec.top_margin, sec.bottom_margin = Mm(34), Mm(25)
    sec.header_distance, sec.footer_distance = Mm(10), Mm(12)

    # Pandoc schreibt „Heading 1“ statt „heading 1“; python-docx übersetzt beim Nachschlagen, daher nach Namen suchen
    st = {s.name: s for s in doc.styles}
    for name in ("Normal", "Body Text", "First Paragraph", "Compact", "Block Text"):
        if name in st:
            _schrift(st[name], SERIF, 12)
    for name in ("Body Text", "First Paragraph"):
        pf = st[name].paragraph_format
        pf.space_before, pf.space_after, pf.line_spacing = Pt(0), Pt(10), 1.15
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    groessen = {"Heading 1": (SANS, 16), "Heading 2": (SANS, 13), "Heading 3": (SANS, 12), "Heading 4": (SERIF, 12)}
    for name, (schrift, pt) in groessen.items():
        _schrift(st[name], schrift, pt, fett=True, kursiv=False)
        st[name].paragraph_format.space_before = Pt(14 if name != "Heading 4" else 12)
        st[name].paragraph_format.space_after = Pt(4)
    for name in ("Image Caption", "Table Caption", "Caption"):
        if name in st:
            _schrift(st[name], SERIF, 10, kursiv=False)
            st[name].paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    # eigene Absatzstile für Titelblock und Namenszeile (Pandoc: custom-style)
    from docx.enum.style import WD_STYLE_TYPE
    for name, schrift, pt, fett, kursiv in (("Klausurtitel", SANS, 20, True, False),
                                             ("Klausuruntertitel", SANS, 16, False, True),
                                             ("Lehrkraftbalken", SANS, 16, False, True),
                                             ("Namenszeile", SERIF, 12, False, False)):
        s = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        s.base_style = st["Normal"]
        _schrift(s, schrift, pt, fett, kursiv)
        s.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT if name == "Namenszeile" else WD_ALIGN_PARAGRAPH.CENTER
        s.paragraph_format.space_after = Pt(6)

    # Kopfzeile: Wappen | Schulname, Ort | Fach Kurs, Seite x von y
    kopf = sec.header
    kopf.is_linked_to_previous = False
    tab = kopf.add_table(rows=1, cols=3, width=Mm(156))
    tab.alignment = WD_TABLE_ALIGNMENT.CENTER
    breiten = (Mm(24), Mm(72), Mm(60))
    for z, b in zip(tab.rows[0].cells, breiten):
        z.width = b
    links, mitte, rechts = tab.rows[0].cells
    wappen = meta.get("wappen")
    if wappen and (md.parent / str(wappen)).is_file():
        hoehe = float(meta.get("wappen_hoehe_mm") or WAPPEN_HOEHE_MM)
        links.paragraphs[0].add_run().add_picture(str(md.parent / str(wappen)), height=Mm(hoehe))
    for i, text in enumerate(t for t in (meta.get("schule"), meta.get("schule_ort")) if t):
        p = mitte.paragraphs[0] if i == 0 else mitte.add_paragraph()
        r = p.add_run(str(text))
        r.font.name, r.font.size = SANS, Pt(10)
    p = rechts.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r = p.add_run(str(meta.get("kopf_rechts") or ""))
    r.font.name, r.font.size, r.font.bold = SANS, Pt(14), True
    p = rechts.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    for teil in ("Seite ", "PAGE", " von ", "NUMPAGES"):
        if teil.isupper():
            _feld(p, teil, 11)
        else:
            r = p.add_run(teil)
            r.font.name, r.font.size = SANS, Pt(11)
    for zelle in (links, mitte, rechts):
        for par in zelle.paragraphs:
            par.paragraph_format.space_before = par.paragraph_format.space_after = Pt(0)
    # Der leere Absatz vor der Tabelle entfällt; Word verlangt einen Absatz nach der Tabelle (leer, ohne Abstand)
    kopf._element.remove(kopf.paragraphs[0]._p)
    kopf._element.append(kopf._element.makeelement(
        "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p", {}))

    fuss = sec.footer
    fuss.is_linked_to_previous = False
    p = fuss.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(str(meta.get("fusszeile") or ""))
    r.font.name, r.font.size = SERIF, Pt(9)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    puffer = io.BytesIO()
    doc.save(puffer)
    ziel.write_bytes(_zip_fest(puffer.getvalue()))


def _zip_fest(daten: bytes) -> bytes:
    """ZIP (docx) mit festen Zeitstempeln (1980-01-01) neu schreiben: Pandoc übernimmt die Zeitstempel des
    Referenzdokuments in die Word-Datei; mit der Uhrzeit des Exports wäre sie bei jedem Lauf anders."""
    import zipfile
    aus = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(daten)) as ein, zipfile.ZipFile(aus, "w", zipfile.ZIP_DEFLATED) as z:
        for e in ein.infolist():
            info = zipfile.ZipInfo(e.filename, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, ein.read(e.filename))
    return aus.getvalue()


def main(argv=None) -> int:
    pa = argparse.ArgumentParser(description="Layouts der Klausuren: Word-Referenzdokument erzeugen")
    pa.add_argument("--referenz-docx", nargs=2, metavar=("BLATT.md", "ZIEL.docx"), required=True)
    args = pa.parse_args(argv)
    try:
        referenz_docx(Path(args.referenz_docx[0]), Path(args.referenz_docx[1]))
    except (LayoutFehler, subprocess.CalledProcessError, OSError) as e:
        print(f"FEHLER layout.py: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
