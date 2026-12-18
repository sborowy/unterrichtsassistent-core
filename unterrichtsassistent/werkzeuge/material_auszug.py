#!/usr/bin/env python3
"""material_auszug.py – Text und Struktur aus Unterrichtsmaterial (docx, doc, pptx, ppt, pdf)
als Markdown in den ARBEITSORDNER ziehen (nie ins Repo, nie in den Materialordner).

Aufruf (Repo-Wurzel, auf dem Material-Rechner):

    python3 tools/material_auszug.py /srv/material/12_Q1_Q2 "Q-07 Fette" \
        --ziel /srv/arbeit/auszug/q1q2 [--herkunft herkunft/q1q2.yaml] [--ohne-bilder] \
        [--personen herkunft/personen.yaml]

Ohne Teilpfad: die ganze Sammlung. Ergebnis je Datei (Ordnerbaum wie im Original):
  <ziel>/<pfad>.md              Auszug mit YAML-Kopf (herkunft-ID, Pfad, sha256, Office-Angaben,
                                urheber/lieferant nur als IDs der Positivliste herkunft/personen.yaml)
  <ziel>/<pfad>.bilder/         eingebettete Bilder (bild-01.png …), im Auszug als Platzhalter
  <ziel>/<pfad>.nachbau/        nur bei Arbeitsblättern im Format V1.0: Ergebnis von tools/docx2md.py
  <ziel>/_uebersicht.md         was verarbeitet, übersprungen oder ausgeschlossen wurde
  <ziel>/_umgewandelt/          .doc/.ppt als .docx/.pptx (LibreOffice headless), nach ID benannt

Auszug: Überschriften, nummerierte Listen und Aufgaben (Zeilen mit <!-- aufgabe -->), Tabellen
(Pipe-Tabellen), Bilder als Platzhalter mit Bildunterschrift, Textfelder, Formeln (als Text),
farbige Textstellen als [Text]{farbe=…} (oft Lösungen), bei Folien Titel, Text, Tabellen,
Bilder, Videos und Sprechernotizen. Ausschlussmuster wie tools/material_inventar.py.
Kopf- und Fußzeilen werden nicht ausgezogen; Personennamen aus Metadaten, Kopf-/Fußzeilen und
erster Seite gehen nur als Abgleich mit herkunft/personen.yaml ein (tools/personen.py).
Deterministisch, ohne KI. Die Originale werden nur gelesen.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from material_inventar import (ROOT, ausgeschlossen, kurz_id, lade_ausschluss,  # noqa: E402
                               nfc, office_angaben, sha256_datei, systemdatei)
from personen import Abgleich, lade_personen, lieferant_aus_ordner, urheber_ooxml  # noqa: E402

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
WP_NS = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
WPS_NS = "http://schemas.microsoft.com/office/word/2010/wordprocessingShape"
V_NS = "urn:schemas-microsoft-com:vml"


def w(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


CAPTION = re.compile(r"^\s*(Abbildung|Abb\.|Bild|Fig\.|Figure|Grafik|Foto)\s*\d*\s*[:.)]?", re.I)
AUFGABE = re.compile(r"^\s*(Aufgabe|Aufg\.|Teilaufgabe)\s*\d+|^\s*A\s?\d+[:.)]\s", re.I)
VERARBEITBAR = {"docx", "docm", "doc", "pptx", "pptm", "ppt", "pdf", "odt", "odp", "rtf"}
UMWANDELN = {"doc": "docx", "odt": "docx", "rtf": "docx", "ppt": "pptx", "odp": "pptx"}


def esc_zelle(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", "<br>").strip()


def pipe_tabelle(zeilen: list[list[str]]) -> str:
    if not zeilen:
        return ""
    n = max(len(z) for z in zeilen)
    zeilen = [z + [""] * (n - len(z)) for z in zeilen]
    out = ["| " + " | ".join(esc_zelle(c) for c in zeilen[0]) + " |",
           "|" + "---|" * n]
    out += ["| " + " | ".join(esc_zelle(c) for c in z) + " |" for z in zeilen[1:]]
    return "\n".join(out)


class Bilder:
    """Speichert eingebettete Bilder (gleiche Bilder nur einmal) und zählt Platzhalter."""

    def __init__(self, ordner: Path | None, rel_name: str):
        self.ordner, self.rel_name, self.n, self.gesehen = ordner, rel_name, 0, {}

    def ablegen(self, daten: bytes | None, endung: str) -> str:
        self.n += 1
        if self.ordner is None or daten is None:
            return f"bild-{self.n:02d}"
        h = hashlib.sha256(daten).hexdigest()
        if h in self.gesehen:
            return self.gesehen[h]
        self.ordner.mkdir(parents=True, exist_ok=True)
        name = f"bild-{self.n:02d}.{endung.lower().lstrip('.') or 'bin'}"
        (self.ordner / name).write_bytes(daten)
        rel = f"{self.rel_name}/{name}"
        self.gesehen[h] = rel
        return rel


# ---------------------------------------------------------------- Word

class WordAuszug:
    def __init__(self, pfad: Path, bilder: Bilder):
        import docx
        self.doc = docx.Document(str(pfad))
        self.part = self.doc.part
        self.bilder = bilder
        self.listen: dict[tuple, int] = {}
        self.aufgaben = 0
        self._formate = self._nummernformate()
        self._stile = {s.style_id: s for s in self.doc.styles}

    def _nummernformate(self) -> dict:
        """numId -> {ilvl: numFmt}"""
        erg = {}
        try:
            num = self.part.numbering_part.element
        except (KeyError, NotImplementedError, AttributeError):
            return erg
        abstrakt = {}
        for a in num.findall(w("abstractNum")):
            lv = {}
            for lvl in a.findall(w("lvl")):
                f = lvl.find(w("numFmt"))
                lv[lvl.get(w("ilvl"))] = f.get(w("val")) if f is not None else "decimal"
            abstrakt[a.get(w("abstractNumId"))] = lv
        for n in num.findall(w("num")):
            aid = n.find(w("abstractNumId"))
            if aid is not None:
                erg[n.get(w("numId"))] = abstrakt.get(aid.get(w("val")), {})
        return erg

    def _stilname(self, p) -> str:
        ps = p.find(f"{w('pPr')}/{w('pStyle')}")
        if ps is None:
            return ""
        s = self._stile.get(ps.get(w("val")))
        return (s.name if s is not None else ps.get(w("val"))) or ""

    def _numpr(self, p):
        """Nummerierung des Absatzes, sonst die seines Stils (z. B. „List Number“)."""
        numpr = p.find(f"{w('pPr')}/{w('numPr')}")
        if numpr is not None:
            return numpr
        ps = p.find(f"{w('pPr')}/{w('pStyle')}")
        stil = self._stile.get(ps.get(w("val"))) if ps is not None else None
        for _ in range(10):              # basedOn-Kette, begrenzt
            if stil is None:
                return None
            n = stil.element.find(f"{w('pPr')}/{w('numPr')}")
            if n is not None and n.find(w("numId")) is not None:
                return n
            stil = stil.base_style
        return None

    def _runs(self, p) -> tuple[str, list[str]]:
        """Inline-Text eines Absatzes mit Hervorhebungen; dazu Bild-Platzhalter und Textfelder."""
        teile, extra = [], []
        for el in p.iter():
            if el.tag == w("r"):
                if any(a.tag in (w("txbxContent"),) for a in el.iterancestors()):
                    continue
                rpr = el.find(w("rPr"))
                b = i = False
                farbe = va = None
                if rpr is not None:
                    b = rpr.find(w("b")) is not None and rpr.find(w("b")).get(w("val")) not in ("0", "false")
                    i = rpr.find(w("i")) is not None and rpr.find(w("i")).get(w("val")) not in ("0", "false")
                    c = rpr.find(w("color"))
                    if c is not None and c.get(w("val")) not in ("auto", "000000", None):
                        farbe = c.get(w("val")).upper()
                    v = rpr.find(w("vertAlign"))
                    if v is not None:
                        va = v.get(w("val"))
                txt = ""
                for ch in el:
                    if ch.tag == w("t"):
                        txt += ch.text or ""
                    elif ch.tag == w("tab"):
                        txt += " "
                    elif ch.tag in (w("br"), w("cr")):
                        txt += "\n"
                    elif ch.tag == w("noBreakHyphen"):
                        txt += "-"
                    elif ch.tag in (w("drawing"), w("pict"), w("object")):
                        tb = [t.text or "" for t in ch.iter(w("t"))]
                        if tb and "".join(tb).strip():
                            extra.append("> [Textfeld] " + " ".join("".join(tb).split()))
                        blip = next(ch.iter(f"{{{A_NS}}}blip"), None)
                        vimg = next(ch.iter(f"{{{V_NS}}}imagedata"), None)
                        rid = (blip.get(f"{{{R_NS}}}embed") if blip is not None else
                               vimg.get(f"{{{R_NS}}}id") if vimg is not None else None)
                        if rid:
                            doc_pr = next(ch.iter(f"{{{WP_NS}}}docPr"), None)
                            beschr = (doc_pr.get("descr") or doc_pr.get("title") or "") if doc_pr is not None else ""
                            daten, endung = None, "png"
                            try:
                                bp = self.part.related_parts[rid]
                                daten, endung = bp.blob, Path(str(bp.partname)).suffix
                            except (KeyError, AttributeError):
                                pass
                            ziel = self.bilder.ablegen(daten, endung)
                            teile.append(("BILD", f"{ziel}|{nfc(beschr.strip())}"))
                if not txt:
                    continue
                if txt.strip():
                    if va == "subscript":
                        txt = f"~{txt}~"
                    elif va == "superscript":
                        txt = f"^{txt}^"
                    if b and i:
                        txt = f"***{txt.strip()}***" + (" " if txt.endswith(" ") else "")
                    elif b:
                        txt = f"**{txt.strip()}**" + (" " if txt.endswith(" ") else "")
                    elif i:
                        txt = f"*{txt.strip()}*" + (" " if txt.endswith(" ") else "")
                    if farbe:
                        txt = f"[{txt}]{{farbe={farbe}}}"
                teile.append(("T", txt))
            elif el.tag == f"{{{M_NS}}}oMath" and not any(a.tag == f"{{{M_NS}}}oMath" for a in el.iterancestors()):
                f = "".join(t.text or "" for t in el.iter(f"{{{M_NS}}}t"))
                teile.append(("T", f" [Formel: {f}] "))
        text, bilder = "", []
        for art, inhalt in teile:
            if art == "T":
                text += inhalt
            else:
                bilder.append(inhalt)
        text = re.sub(r"\*\*\*\*", "", text)
        text = re.sub(r"[ \t]+", " ", nfc(text)).strip()
        return text, bilder + extra

    def absatz(self, p) -> list[tuple[str, str]]:
        """[(art, markdown)] für einen Absatz; art: h, p, li, bild, extra."""
        text, beilagen = self._runs(p)
        stil = self._stilname(p).lower()
        erg = []
        for b in beilagen:
            if b.startswith("> "):
                erg.append(("extra", b))
            else:
                ziel, beschr = b.split("|", 1)
                erg.append(("bild", f"{ziel}|{beschr}"))
        if not text:
            return erg
        m = re.match(r"(heading|überschrift)\s*(\d)", stil)
        if m:
            return [("h", "#" * min(int(m.group(2)) + 1, 6) + " " + text.replace("**", ""))] + erg
        if stil in ("title", "titel"):
            return [("h", "## " + text.replace("**", ""))] + erg
        numpr = self._numpr(p)
        if numpr is not None and numpr.find(w("numId")) is not None:
            num_id = numpr.find(w("numId")).get(w("val"))
            ilvl_el = numpr.find(w("ilvl"))
            ilvl = ilvl_el.get(w("val")) if ilvl_el is not None else "0"
            fmt = self._formate.get(num_id, {}).get(ilvl, "decimal")
            einr = "   " * int(ilvl)
            if fmt in ("bullet", "none"):
                return [("li", f"{einr}- {text}")] + erg
            k = (num_id, ilvl)
            self.listen[k] = self.listen.get(k, 0) + 1
            for (nid, lv) in list(self.listen):     # tiefere Ebenen neu zählen
                if nid == num_id and int(lv) > int(ilvl):
                    del self.listen[(nid, lv)]
            nr = self.listen[k]
            marke = f"{chr(96 + nr)})" if fmt.startswith("lower") and nr <= 26 else f"{nr}."
            self.aufgaben += 1
            return [("li", f"{einr}{marke} {text} <!-- aufgabe -->")] + erg
        if AUFGABE.match(text.replace("*", "")):
            self.aufgaben += 1
            return [("p", f"{text} <!-- aufgabe -->")] + erg
        return [("p", text)] + erg

    def tabelle(self, tbl) -> str:
        zeilen = []
        for tr in tbl.findall(w("tr")):
            z = []
            for tc in tr.findall(w("tc")):
                teile = []
                for p in tc.iter(w("p")):
                    for art, md in self.absatz(p):
                        if art == "bild":
                            ziel, beschr = md.split("|", 1)
                            teile.append(f"![{beschr or 'Bild'}]({ziel})")
                        else:
                            teile.append(md.replace(" <!-- aufgabe -->", ""))
                z.append("\n".join(t for t in teile if t))
            zeilen.append(z)
        return pipe_tabelle(zeilen)

    def markdown(self) -> str:
        bloecke: list[tuple[str, str]] = []

        def gehe(eltern):
            for el in eltern:
                if el.tag == w("p"):
                    bloecke.extend(self.absatz(el))
                elif el.tag == w("tbl"):
                    bloecke.append(("t", self.tabelle(el)))
                elif el.tag == w("sdt"):
                    inhalt = el.find(w("sdtContent"))
                    if inhalt is not None:
                        gehe(inhalt)

        gehe(self.doc.element.body)
        out: list[tuple[str, str]] = []
        i = 0
        while i < len(bloecke):
            art, md = bloecke[i]
            if art == "bild":
                ziel, beschr = md.split("|", 1)
                unterschrift = ""
                if i + 1 < len(bloecke) and bloecke[i + 1][0] == "p" and \
                        CAPTION.match(bloecke[i + 1][1].replace("*", "")):
                    unterschrift = bloecke[i + 1][1].replace("**", "")
                    i += 1
                alt = unterschrift or (f"Bild ohne Unterschrift; Beschreibung: {beschr}" if beschr
                                       else "Bild ohne Unterschrift")
                md = f"![{alt}]({ziel})"
            out.append((art, md))
            i += 1
        # Listenpunkte ohne Leerzeile zusammenhalten, sonst Leerzeile zwischen Blöcken
        text, vorher = [], None
        for art, md in out:
            if not (art == "li" and vorher == "li"):
                text.append("")
            text.append(md)
            vorher = art
        return "\n".join(text).strip() + "\n"


# ---------------------------------------------------------------- PowerPoint

def pptx_markdown(pfad: Path, bilder: Bilder) -> tuple[str, dict]:
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER
    prs = Presentation(str(pfad))
    out, stat = [], {"folien": 0, "notizen": 0, "videos": 0}

    def text_rahmen(tf) -> list[str]:
        zeilen = []
        for para in tf.paragraphs:
            t = nfc("".join(r.text for r in para.runs)).strip() or nfc(para.text or "").strip()
            if not t:
                continue
            einr = "   " * (para.level or 0)
            zeilen.append(f"{einr}- {t}")
        return zeilen

    def form(sh, titel_id) -> list[str]:
        erg = []
        if sh.shape_type == MSO_SHAPE_TYPE.GROUP:
            for u in sorted(sh.shapes, key=lambda s: (s.top or 0, s.left or 0)):
                erg += form(u, titel_id)
            return erg
        if sh.shape_id == titel_id:
            return erg
        beschr = sh._element.xpath("./*[1]/p:cNvPr/@descr") if hasattr(sh._element, "xpath") else []
        beschr = nfc(beschr[0]).strip() if beschr else ""
        if sh.shape_type == MSO_SHAPE_TYPE.MEDIA or sh._element.xpath(".//*[local-name()='videoFile' or local-name()='audioFile' or local-name()='media']"):
            stat["videos"] += 1
            erg.append(f"[Video/Audio: {nfc(sh.name)}{'; ' + beschr if beschr else ''}]")
            return erg
        if sh.shape_type == MSO_SHAPE_TYPE.PICTURE or (getattr(sh, "is_placeholder", False)
                                                        and hasattr(sh, "image")):
            try:
                ziel = bilder.ablegen(sh.image.blob, sh.image.ext)
            except (AttributeError, ValueError, KeyError):
                ziel = bilder.ablegen(None, "")
            erg.append(f"![{beschr or 'Bild ohne Beschreibung'}]({ziel})")
            return erg
        if getattr(sh, "has_table", False) and sh.has_table:
            zeilen = [[nfc(c.text) for c in r.cells] for r in sh.table.rows]
            erg.append(pipe_tabelle(zeilen))
            return erg
        if getattr(sh, "has_chart", False) and sh.has_chart:
            erg.append("[Diagramm]")
            return erg
        if getattr(sh, "has_text_frame", False) and sh.has_text_frame:
            erg += text_rahmen(sh.text_frame)
        return erg

    for n, folie in enumerate(prs.slides, 1):
        stat["folien"] += 1
        titel_form = folie.shapes.title
        titel = nfc(titel_form.text_frame.text).strip().replace("\n", " ") if titel_form is not None else ""
        versteckt = folie._element.get("show") == "0"
        out.append(f"## Folie {n}{': ' + titel if titel else ''}{' (ausgeblendet)' if versteckt else ''}")
        tid = titel_form.shape_id if titel_form is not None else None
        inhalt = []
        for sh in sorted(folie.shapes, key=lambda s: (s.top or 0, s.left or 0)):
            if getattr(sh, "is_placeholder", False) and sh.placeholder_format.type in (
                    PP_PLACEHOLDER.SLIDE_NUMBER, PP_PLACEHOLDER.FOOTER, PP_PLACEHOLDER.DATE):
                continue
            inhalt += form(sh, tid)
        if inhalt:
            # Listenzeilen zusammenhalten, sonst Leerzeile (Tabellen und Bilder brauchen sie)
            teile = [inhalt[0]]
            for vorher, z in zip(inhalt, inhalt[1:]):
                liste = vorher.lstrip().startswith("- ") and z.lstrip().startswith("- ")
                teile.append(("\n" if liste else "\n\n") + z)
            out.append("".join(teile))
        if folie.has_notes_slide:
            notiz = nfc(folie.notes_slide.notes_text_frame.text if folie.notes_slide.notes_text_frame else "").strip()
            if notiz:
                stat["notizen"] += 1
                out.append("> **Notizen:** " + notiz.replace("\n", "\n> "))
    return "\n\n".join(out) + "\n", stat


# ---------------------------------------------------------------- Umwandeln, PDF

def umwandeln(quelle: Path, ziel_typ: str, ordner: Path, ident: str) -> Path | None:
    """.doc/.ppt (und odt/odp/rtf) per LibreOffice headless in ordner/<id>.<ziel_typ>."""
    ordner.mkdir(parents=True, exist_ok=True)
    ziel = ordner / f"{ident}.{ziel_typ}"
    if ziel.exists():
        return ziel
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return None
    with tempfile.TemporaryDirectory(dir=ordner) as tmp:
        tmp = Path(tmp)
        # Kopie unter neutralem Namen: Umlaute/Leerzeichen und Schreibschutz stören LibreOffice nicht
        kopie = tmp / f"quelle{quelle.suffix.lower()}"
        shutil.copyfile(quelle, kopie)
        r = subprocess.run([soffice, f"-env:UserInstallation=file://{ordner.resolve()}/.lo-profil",
                            "--headless", "--convert-to", ziel_typ, "--outdir", str(tmp), str(kopie)],
                           capture_output=True, text=True, timeout=300)
        erg = tmp / f"quelle.{ziel_typ}"
        if r.returncode != 0 or not erg.exists():
            return None
        shutil.move(erg, ziel)
    return ziel


def pdf_markdown(pfad: Path) -> str:
    r = subprocess.run(["pdftotext", "-layout", str(pfad), "-"], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("pdftotext fehlgeschlagen")
    seiten = r.stdout.split("\f")
    out = []
    for n, s in enumerate(seiten, 1):
        if s.strip():
            out.append(f"## Seite {n}\n\n```text\n{s.rstrip()}\n```")
    return "\n\n".join(out) + "\n"


def ist_v1(pfad: Path) -> bool:
    """Arbeitsblatt im Format V1.0 (Kopftabelle + AB-Nummer)? Dann zusätzlich docx2md."""
    try:
        import docx2md
        _, meta = docx2md.classify(docx2md.read_blocks(str(pfad)))
        return bool(meta.get("ab") and meta.get("thema"))
    except Exception:  # noqa: BLE001 – fremde Dateien: jede Störung heißt „nicht V1.0“
        return False


# ---------------------------------------------------------------- Ablauf

def yaml_kopf(d: dict) -> str:
    return "---\n" + yaml.safe_dump(d, sort_keys=False, allow_unicode=True, width=10_000) + "---\n"


def auszug_datei(quelle: Path, rel: str, ziel: Path, index: dict, sammlung: str | None,
                 mit_bildern: bool, abgleich: Abgleich | None = None, lieferant: dict | None = None) -> dict:
    typ = quelle.suffix.lower().lstrip(".")
    sha = sha256_datei(quelle)
    ident = kurz_id(sha)
    eintrag = index.get(ident)
    md_pfad = ziel / f"{rel}.md"
    md_pfad.parent.mkdir(parents=True, exist_ok=True)
    bild_ordner = ziel / f"{rel}.bilder"
    if bild_ordner.exists():
        shutil.rmtree(bild_ordner)
    bilder = Bilder(bild_ordner if mit_bildern else None, Path(rel).name + ".bilder")
    kopf = {"herkunft": f"{sammlung}/{ident}" if sammlung else ident, "pfad": rel, "typ": typ, "sha256": sha}
    if index and not eintrag:
        kopf["warnung"] = "nicht im Herkunftsverzeichnis – Inventar neu erstellen"
    arbeit = quelle
    if typ in UMWANDELN:
        arbeit = umwandeln(quelle, UMWANDELN[typ], ziel / "_umgewandelt", ident)
        if arbeit is None:
            return {"rel": rel, "status": "nicht umgewandelt (LibreOffice fehlt oder Fehler)"}
        kopf["umgewandelt"] = f"LibreOffice → {UMWANDELN[typ]}"
    ziel_typ = arbeit.suffix.lower().lstrip(".")
    if ziel_typ in ("docx", "docm", "pptx", "pptm"):
        o = office_angaben(arbeit)
        if o:
            kopf["office"] = o
    # nur IDs der Positivliste; bei .doc/.ppt aus der umgewandelten Kopie
    urheber, quelle = list((eintrag or {}).get("urheber") or []), (eintrag or {}).get("urheber_quelle")
    if abgleich is not None:
        gefunden, q = urheber_ooxml(arbeit, abgleich)
        if gefunden:                     # echter Treffer hat Vorrang vor der Annahme
            if quelle == "annahme-duplikat":
                urheber, quelle = [], None
            urheber = sorted({*urheber, *gefunden})
            quelle = "kopfzeile" if "kopfzeile" in (q, quelle) else "metadaten"
    if urheber:
        kopf["urheber"] = sorted(urheber)
        if quelle:
            kopf["urheber_quelle"] = quelle
    if lieferant:
        kopf.update(lieferant)
    stat = {}
    if ziel_typ in ("docx", "docm"):
        wa = WordAuszug(arbeit, bilder)
        text = wa.markdown()
        stat["aufgaben_erkannt"] = wa.aufgaben
        nb = ziel / f"{rel}.nachbau"
        if ist_v1(arbeit):
            nb.mkdir(parents=True, exist_ok=True)
            r = subprocess.run([sys.executable, str(ROOT / "tools" / "docx2md.py"), str(arbeit),
                                "-o", str(nb / (Path(rel).stem + ".md"))], capture_output=True, text=True)
            stat["nachbau_v1"] = "ok" if r.returncode == 0 else "Fehler"
    elif ziel_typ in ("pptx", "pptm"):
        text, s = pptx_markdown(arbeit, bilder)
        stat.update(s)
    elif ziel_typ == "pdf":
        text = pdf_markdown(arbeit)
    else:
        return {"rel": rel, "status": f"Typ {typ} wird nicht ausgezogen"}
    stat["bilder"] = bilder.n
    kopf.update(stat)
    md_pfad.write_text(yaml_kopf(kopf) + f"\n# {Path(rel).name}\n\n" + text, encoding="utf-8")
    return {"rel": rel, "status": "ok", "ausgabe": md_pfad.relative_to(ziel).as_posix(), "id": ident}


def aufloesen(wurzel: Path, teilpfad: str) -> Path | None:
    """Teilpfad unterhalb der Wurzel finden, auch wenn die Namen auf dem Datenträger in NFD stehen
    (macOS) und der Pfad in NFC angegeben ist (das Inventar schreibt NFC). Verglichen wird je
    Pfadteil nach NFC; geöffnet wird der echte Name auf dem Datenträger (auch bei Mojibake)."""
    aktuell = wurzel
    for teil in Path(teilpfad).parts:
        if teil in ("", ".", ".."):
            return None
        direkt = aktuell / teil
        if direkt.exists():
            aktuell = direkt
            continue
        try:
            treffer = [n for n in os.listdir(aktuell) if nfc(n) == nfc(teil)]
        except OSError:
            return None
        if not treffer:
            return None
        aktuell = aktuell / sorted(treffer)[0]
    return aktuell


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Auszug aus Material in den Arbeitsordner (nur lesen)")
    ap.add_argument("wurzel", help="Wurzel der Sammlung, z. B. /srv/material/12_Q1_Q2")
    ap.add_argument("teilpfade", nargs="*", help="Ordner/Dateien relativ zur Wurzel (Standard: alles)")
    ap.add_argument("--ziel", required=True, help="Arbeitsordner, z. B. /srv/arbeit/auszug/q1q2")
    ap.add_argument("--herkunft", help="Herkunftsverzeichnis herkunft/<sammlung>.yaml (für IDs)")
    ap.add_argument("--ausschluss", help="Musterdatei (Standard: herkunft/ausschluss.yaml)")
    ap.add_argument("--ohne-bilder", action="store_true", help="Bilder nicht speichern (nur Platzhalter)")
    ap.add_argument("--personen", help="Positivliste (Standard: herkunft/personen.yaml)")
    a = ap.parse_args(argv)
    wurzel = Path(a.wurzel).resolve()
    ziel = Path(a.ziel).resolve()
    if ziel.is_relative_to(wurzel):
        ap.error("--ziel darf nicht im Materialordner liegen (nur lesen).")
    if ziel.is_relative_to(ROOT):
        ap.error("--ziel darf nicht im Repo liegen: Auszüge enthalten Rohtexte (z. B. /srv/arbeit/…).")
    muster = lade_ausschluss(Path(a.ausschluss) if a.ausschluss else None)
    personen = lade_personen(Path(a.personen) if a.personen else None)
    abgleich = Abgleich(personen)
    _, lieferant = lieferant_aus_ordner(wurzel.name, personen)
    index, sammlung = {}, None
    if a.herkunft:
        daten = yaml.safe_load(Path(a.herkunft).read_text(encoding="utf-8")) or {}
        sammlung = daten.get("sammlung")
        index = {e["id"]: e for e in daten.get("dateien") or []}
    starts = [aufloesen(wurzel, t) if t else wurzel for t in a.teilpfade] or [wurzel]
    dateien = []
    for s, t in zip(starts, a.teilpfade or [""]):
        if s is None or not s.resolve().is_relative_to(wurzel) or not s.exists():
            ap.error(f"nicht gefunden oder außerhalb der Wurzel: {wurzel / t}")
        kandidaten = [s] if s.is_file() else sorted(p for p in s.rglob("*") if p.is_file())
        dateien += kandidaten
    erg, aus, uebersprungen = [], 0, []
    for p in sorted(set(dateien)):
        teile = list(p.relative_to(wurzel).parts)
        if p.is_symlink() or systemdatei(p.name):
            continue
        if ausgeschlossen(teile, muster):
            aus += 1
            continue
        rel = nfc(Path(*teile).as_posix())
        if p.suffix.lower().lstrip(".") not in VERARBEITBAR:
            uebersprungen.append(rel)
            continue
        try:
            erg.append(auszug_datei(p, rel, ziel, index, sammlung, not a.ohne_bilder, abgleich, lieferant))
        except Exception as e:  # noqa: BLE001 – eine kaputte Datei hält den Lauf nicht auf
            # nur die Art des Fehlers: der Meldungstext könnte Inhalte/Metadaten der Datei enthalten
            erg.append({"rel": rel, "status": f"Fehler: {type(e).__name__}"})
    zeilen = ["# Übersicht Auszug", "", f"- Wurzel: {nfc(wurzel.name)}",
              f"- Teilpfade: {', '.join(a.teilpfade) or '(alle)'}",
              f"- ausgezogen: {sum(1 for e in erg if e['status'] == 'ok')}",
              f"- Fehler/nicht umgewandelt: {sum(1 for e in erg if e['status'] != 'ok')}",
              f"- ausgeschlossen (Muster): {aus}",
              f"- andere Typen (nur im Herkunftsverzeichnis): {len(uebersprungen)}", "",
              "| Datei | Status | Auszug |", "|---|---|---|"]
    for e in erg:
        zeilen.append(f"| {esc_zelle(e['rel'])} | {e['status']} | {esc_zelle(e.get('ausgabe', ''))} |")
    if uebersprungen:
        zeilen += ["", "## Andere Typen (nicht ausgezogen)", ""] + [f"- {u}" for u in uebersprungen]
    ziel.mkdir(parents=True, exist_ok=True)
    (ziel / "_uebersicht.md").write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    ok = sum(1 for e in erg if e["status"] == "ok")
    print(f"OK {ziel}: {ok} ausgezogen, {len(erg) - ok} mit Fehler, {aus} ausgeschlossen, "
          f"{len(uebersprungen)} andere Typen")
    return 0 if ok == len(erg) else 1


if __name__ == "__main__":
    sys.exit(main())
