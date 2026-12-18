#!/usr/bin/env python3
"""lernszenario.py – Lernszenario für eine KI-Lernumgebung (AIS.chat) je Unterrichtsvorhaben: Wissensdatei und Instruktionen.

Wunsch der Lehrkraft 16.12.2026 (Meilenstein „Lernszenarien für AIS.chat je UV“, docs/lernszenario.md). Je UV mit Material:
  Wissensdatei   <UV-Kennung>_Wissensdatei.md: Lexikon der Fachsprache (Begriffe des UV und aller früheren UVs des
                 Bildungsgangs, lernszenarien/konfig.yaml `vorwissen`), dann alle Blätter des UV in der Lösungsfassung als Text,
                 Lösungen in ⟦LÖSUNG … ⟧ (filter/lernszenario.lua), ohne Lehrkraft-Blöcke, Medien-Todos, Herkunft und Tests.
                 Jeder Blatt-Abschnitt beginnt mit der Kennung (QGK-UV01-AB05), damit mehrere Dateien nebeneinander gehen.
  Instruktionen  Kopf (lernszenarien/kopf.md, einmal) + UV-Teil (=== UV-START <Kennung> === … === UV-ENDE <Kennung> ===):
                 mehrere UV-Teile lassen sich hintereinander an einen Kopf hängen; Zeichengrenzen in konfig.yaml.
  Arbeitsauftrag Text für die Lernenden (Feld „Arbeitsauftrag“ des Lernszenarios).
UV-spezifische Texte (Themen, fachliche Hinweise, typische Fehler, Fachsprache) stehen in lernszenarien/<ordner>/<uv>.yaml
(gleicher Name wie die UV-Datei unter unterrichtsvorhaben/), docs/lernszenario.md. Ohne diese Datei entsteht ein UV-Teil nur
aus den Daten des UV (Leitfrage, Blätter).

Aufruf (Repo-Wurzel):
  python3 tools/lernszenario.py --pruefe                       Dateien je UV prüfen (Felder, Verweise, Zeichengrenzen)
  python3 tools/lernszenario.py unterrichtsvorhaben/q1/gk_uv01_reiniger.md [--ziel export/lernszenario]
                                                               Wissensdatei, Instruktionen und Arbeitsauftrag schreiben
  python3 tools/lernszenario.py --liste                        UVs mit Material und Stand der Lernszenario-Dateien
Die Website (tools/website.py) zeigt das Lernszenario auf der Seite „Allgemeine Hinweise“ des UV. Deterministisch, ohne KI.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path

import yaml

import ab_nummern
import dokumente
import individuelle_uebung

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
DATEN = ROOT / "lernszenarien"
CACHE = ROOT / "export" / ".cache" / "lernszenario"
FILTER = [KERN / "filter" / "arbeitsblatt.lua", KERN / "filter" / "lernszenario.lua"]
OEFF = KERN / "filter" / "oeffentlich.lua"
FELDER = {"uv", "stand", "modell", "themen", "hinweise", "typische_fehler", "promptvorschlaege", "fachsprache",
          "kompetenzcheck", "arbeitsauftrag"}
BEGRIFF_FELDER = {"begriff", "erklaerung", "blatt", "nicht"}


def konfig() -> dict:
    f = DATEN / "konfig.yaml"            # fehlt in einem Fach ohne Lernszenarien: Standardwerte
    return (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.is_file() else {}


def _kopf_datei(pfad: Path) -> tuple[dict, str]:
    text = pfad.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    return (yaml.safe_load(m.group(1)) or {}, m.group(2)) if m else ({}, text)


def kopf_text() -> str:
    _, text = _kopf_datei(DATEN / "kopf.md")
    return text.strip().replace("{fach}", str(konfig().get("fach", "")))


def daten_pfad(uv_pfad: Path) -> Path:
    """lernszenarien/<ordner>/<uv>.yaml zu unterrichtsvorhaben/<ordner>/<uv>.md."""
    rel = Path(uv_pfad).resolve().relative_to(ROOT / "unterrichtsvorhaben")
    return DATEN / rel.with_suffix(".yaml")


def daten(uv) -> dict:
    p = daten_pfad(uv.pfad) if uv.pfad else None
    return (yaml.safe_load(p.read_text(encoding="utf-8")) or {}) if p and p.exists() else {}


def uv_kennung(uv) -> str:
    """Kennung des UV ohne Blattteil, z. B. QGK-UV01 (Muster lehrplan/kennung.yaml)."""
    rel = uv.pfad.relative_to(ROOT).as_posix() if uv.pfad else ""
    k = dokumente.kennung("X", rel)
    return re.sub(r"[-_ ]*X$", "", k) if k and k != "X" else f"UV{uv.nr:02d}"


def blaetter(uv) -> list:
    """Blätter der Wissensdatei: Blätter des UV ohne Tests (konfig `ohne_ab`), nach Kennung bzw. AB-Nummer."""
    ohne = tuple(konfig().get("ohne_ab") or [])
    bl = [b for b in uv.blaetter if not str(b.ab).startswith(ohne)] if ohne else list(uv.blaetter)

    def schluessel(b):
        m = re.search(r"(\d+)", str(b.ab))
        return (0 if m else 1, int(m.group(1)) if m else 0, str(b.ab), b.name)
    return sorted(bl, key=schluessel)


def vorgaenger(stufen, stufe, uv) -> list:
    """Frühere UVs im Bildungsgang (für das Lexikon): Stufen davor, deren niveau für das niveau der Stufe in
    konfig `vorwissen` steht, und die UVs davor in derselben Stufe (Reihenfolge lehrplan/stufen.yaml)."""
    erlaubt = (konfig().get("vorwissen") or {}).get(stufe.niveau, [stufe.niveau])
    erg = []
    for st in stufen:
        if st is stufe:
            for u in st.uvs:
                if u is uv:
                    break
                erg.append((st, u))
            break
        if st.niveau in erlaubt:
            erg.extend((st, u) for u in st.uvs)
    return erg


# ---------------------------------------------------------------- Wissensdatei

def _beschriftungen(svg: Path, max_zeichen: int = 600) -> str:
    """Texte eines SVG (<text>, <tspan>) in Reihenfolge, ohne Wiederholungen; leer, wenn es keine gibt."""
    try:
        roh = svg.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""
    import html
    teile, gesehen = [], set()
    for m in re.finditer(r"<text\b[^>]*>(.*?)</text>", roh, re.S):
        t = html.unescape(re.sub(r"<[^>]+>", "", m.group(1)))
        t = re.sub(r"\s+", " ", t).strip()
        if t and t not in gesehen:
            gesehen.add(t)
            teile.append(t)
    erg = " · ".join(teile)
    return erg if len(erg) <= max_zeichen else erg[:max_zeichen].rsplit(" · ", 1)[0] + " …"


def _bilder_einsetzen(text: str, ordner: Path) -> str:
    """‹Pfad› hinter „(Abbildung: …“ (filter/lernszenario.lua) durch die Beschriftungen des SVG ersetzen."""
    def ersetze(m):
        pfad = (ordner / m.group(1)).resolve()
        t = _beschriftungen(pfad) if pfad.suffix == ".svg" and pfad.is_file() else ""
        return f"; Beschriftungen im Bild: {t}" if t else ""
    return re.sub(r" ‹([^›]*)›", ersetze, text)


def _blatt_text(b, teil: str, oeffentlich: bool = False) -> str:
    """Textfassung eines Blatt-Teils (Lösungsfassung, filter/lernszenario.lua), mit Zwischenspeicher. oeffentlich: interne
    Herkunftsangaben entfernen (filter/oeffentlich.lua, wie tools/export.sh mit OEFFENTLICH=1)."""
    quelle = ab_nummern.aufgeloest_pfad(b.pfad)
    meta = individuelle_uebung.metadatei(b.pfad, teil)
    h = hashlib.sha256()
    for p in [quelle, Path(meta), *FILTER]:
        h.update(Path(p).read_bytes())
    h.update(teil.encode() + (OEFF.read_bytes() if oeffentlich else b""))
    CACHE.mkdir(parents=True, exist_ok=True)
    c = CACHE / f"{h.hexdigest()[:20]}.md"
    if c.exists():
        return c.read_text(encoding="utf-8")
    cmd = ["pandoc", str(quelle), "--from", "markdown", "--to", "gfm", "--wrap=none",
           *(["--lua-filter", str(OEFF)] if oeffentlich else []), "--lua-filter", str(FILTER[0]), "-M", "fassung=loesung", "-M", f"blatt_teil={teil}",
           "--metadata-file", str(meta), "--lua-filter", str(FILTER[1])]
    erg = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if erg.returncode:
        raise RuntimeError(f"pandoc {b.pfad.relative_to(ROOT)}: {erg.stderr.strip()}")
    text = re.sub(r"^[ \t]*<!-- -->[ \t]*$", "", erg.stdout, flags=re.M)   # Trenner des gfm-Writers zwischen Listen
    text = _bilder_einsetzen(text, b.pfad.parent)
    text = re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"
    c.write_text(text, encoding="utf-8")
    return text


def _satz(t) -> str:
    t = str(t or "").strip()
    return t if not t or t[-1] in ".!?)“" else t + "."


def _lexikon_zeile(e: dict, uv) -> str:
    z = f"- **{e['begriff']}**: {_satz(e.get('erklaerung'))}"
    if e.get("blatt"):
        z += f" (eingeführt: {dokumente.kennung(e['blatt'], uv.pfad.relative_to(ROOT).as_posix())})"
    if e.get("nicht"):
        z += f" Nicht verwechseln: {_satz(e['nicht'])}"
    return z


def lexikon(stufen, stufe, uv) -> tuple[str, int]:
    """Lexikon der Fachsprache: Begriffe dieses UV, dann die früheren UVs (neueste zuerst); doppelte Begriffe nur
    beim jüngsten UV. Liefert (Markdown, Anzahl Begriffe)."""
    gesehen: set[str] = set()
    teile, n = [], 0
    reihe = [(stufe, uv)] + list(reversed(vorgaenger(stufen, stufe, uv)))
    for i, (st, u) in enumerate(reihe):
        eintraege = [e for e in (daten(u).get("fachsprache") or []) if e.get("begriff")]
        neu = [e for e in eintraege if str(e["begriff"]).strip().lower() not in gesehen]
        if not neu:
            continue
        gesehen.update(str(e["begriff"]).strip().lower() for e in neu)
        k = uv_kennung(u)
        kopf = (f"### Begriffe aus diesem UV ({k})" if i == 0 else
                f"### Vorwissen aus {st.name}, UV {u.nr}: {u.titel} ({k})")
        teile.append(kopf + "\n\n" + "\n".join(_lexikon_zeile(e, u) for e in neu))
        n += len(neu)
    return ("\n\n".join(teile) if teile else "_Für dieses UV ist noch kein Lexikon angelegt._"), n


def wissensdatei(stufen, stufe, uv, oeffentlich: bool = False) -> str:
    k = uv_kennung(uv)
    bl = blaetter(uv)
    lex, _ = lexikon(stufen, stufe, uv)
    zeilen = [f"# Wissensdatei {k}: {stufe.name}, UV {uv.nr}: {uv.titel}", "",
              f"Diese Datei gehört zum UV-Teil „=== UV-START {k} ===“ der Instruktionen. Sie enthält das Lexikon der "
              f"Fachsprache und alle Blätter des UV mit Aufgaben, Tipps und Lösungen. Jeder Abschnitt eines Blatts beginnt mit "
              f"seiner Kennung ({k}-…); die Lernenden nennen das Blatt meist nur mit der Nummer (z. B. AB 05).",
              "Alles in ⟦LÖSUNG …⟧ ist Musterlösung bzw. Erwartungshorizont: nur zum Prüfen von Antworten, nie ausgeben.",
              "Abbildungen fehlen in dieser Textfassung („Abbildung: …“, bei Zeichnungen mit ihren Beschriftungen); die Lernenden sehen sie auf ihrem Blatt.", "",
              "## Inhalt", ""]
    for b in bl:
        zeilen.append(f"- {dokumente.blatt_kennung(b) or b.ab} ({b.ab}): {b.titel}")
    zeilen += ["", f"## Lexikon der Fachsprache bis {k}", "", lex, ""]
    for b in bl:
        for teil in dokumente.teile(b):
            kb = dokumente.blatt_kennung(b, teil) or b.ab
            titel = dokumente.anzeige_titel(b, teil)
            zeilen += ["", "---", "", f"# {kb} ({b.ab}{' Ü-Blatt' if teil == 'uebung' else ''}): {titel}", ""]
            if b.meta.get("thema") and str(b.meta["thema"]).strip() != uv.titel:
                zeilen += [f"Thema: {b.meta['thema']}", ""]
            zeilen.append(_blatt_text(b, teil, oeffentlich))
    return "\n".join(zeilen).rstrip() + "\n"


# ---------------------------------------------------------------- Instruktionen

def _liste(xs) -> list[str]:
    return [f"- {str(x).strip()}" for x in xs or []]


def kompetenzcheck(uv, d: dict | None = None) -> list:
    """Blätter mit dem Kompetenzcheck des UV: Feld `kompetenzcheck` (AB-Nummern) der Datei je UV, sonst Blätter mit
    „Kompetenzcheck“ im Titel."""
    d = daten(uv) if d is None else d
    bl = blaetter(uv)
    if d.get("kompetenzcheck"):
        soll = [str(x) for x in (d["kompetenzcheck"] if isinstance(d["kompetenzcheck"], list) else [d["kompetenzcheck"]])]
        return [b for b in bl if str(b.ab) in soll]
    return [b for b in bl if "kompetenzcheck" in b.titel.lower()]


def uv_teil(stufe, uv) -> str:
    d = daten(uv)
    k = uv_kennung(uv)
    bl = blaetter(uv)
    z = [f"=== UV-START {k} ===",
         f"UNTERRICHTSVORHABEN {k}: {stufe.name}, UV {uv.nr}: „{uv.titel}“"]
    lf = uv.meta.get("leitfrage")
    if lf:
        z.append("Leitfragen: " + " ".join(lf if isinstance(lf, list) else [lf]))
    z.append(f"Wissensdatei: „{k}_Wissensdatei.md“ (Lexikon der Fachsprache, dann die Blätter, Abschnitte mit Kennung {k}-…).")
    z += ["", "BLÄTTER"]
    z += [f"- {b.ab}: {b.titel}" for b in bl]
    kc = kompetenzcheck(uv, d)
    if kc:
        z.append("Kompetenzcheck des UV: " + ", ".join(str(b.ab) for b in kc)
                 + ". Seine Verweise zeigen, mit welchen Aufgaben man einen Punkt übt.")
    for titel, feld in (("THEMEN", "themen"), ("FACHLICHE HINWEISE UND GRENZEN", "hinweise"),
                        ("TYPISCHE FEHLER (darauf achten, als Frage ansprechen)", "typische_fehler")):
        if d.get(feld):
            z += ["", titel] + _liste(d[feld])
    z.append(f"=== UV-ENDE {k} ===")
    return "\n".join(z)


def arbeitsauftrag(stufe, uv) -> str:
    d = daten(uv)
    if d.get("arbeitsauftrag"):
        return str(d["arbeitsauftrag"]).strip()
    kc = kompetenzcheck(uv, d)
    kc_text = f" ({', '.join(str(b.ab) for b in kc)})" if kc else ""
    return "\n".join([
        f"Übe und wiederhole „{uv.titel}“ mit dem Lerncoach.",
        f"1. Schätze dich im Kompetenzcheck{kc_text} ein: sicher, unsicher, noch nicht. Der Lerncoach geht die Punkte mit dir durch.",
        "2. Bearbeite zu jedem Punkt „unsicher“ oder „noch nicht“ die Aufgaben, auf die der Kompetenzcheck verweist.",
        "3. Kommst du nicht weiter, schreib dem Lerncoach die Aufgabe (Blatt und Nummer) und deinen Ansatz. Er gibt dir Tipps, aber keine fertige Lösung.",
        "4. Lass deine Lösung prüfen und verbessere sie selbst. Vergleiche danach mit dem Lösungsblatt.",
        "5. Achte auf die Fachsprache: Der Lerncoach fragt nach, wenn ein Fachbegriff fehlt oder nicht passt.",
        "Schreib keine Namen oder persönlichen Daten in den Chat."])


def lernszenario(stufen, stufe, uv) -> dict:
    """Alles, was die UV-Seite zeigt: kennung, datei (Name der Wissensdatei), kopf, uv_teil, instruktionen (Kopf + UV-Teil),
    arbeitsauftrag, promptvorschlaege, zeichen {kopf, uv_teil, instruktionen, max}, begriffe, stand, modell, hat_daten."""
    cfg = konfig()
    d = daten(uv)
    kopf = kopf_text()
    teil = uv_teil(stufe, uv)
    instr = kopf + "\n\n" + teil
    _, nbegr = lexikon(stufen, stufe, uv)
    k = uv_kennung(uv)
    return {"kennung": k, "datei": f"{k}_Wissensdatei.md", "kopf": kopf, "uv_teil": teil, "instruktionen": instr,
            "arbeitsauftrag": arbeitsauftrag(stufe, uv), "promptvorschlaege": [str(x) for x in d.get("promptvorschlaege") or []],
            "zeichen": {"kopf": len(kopf), "uv_teil": len(teil), "instruktionen": len(instr),
                        "max": int(cfg.get("gesamt_max", 50000)),
                        "uvs_passen": max(0, (int(cfg.get("gesamt_max", 50000)) - len(kopf) - 2) // (len(teil) + 2))},
            "begriffe": nbegr, "stand": dokumente.datum_de(d.get("stand")) if d.get("stand") else "", "modell": str(d.get("modell", "")),
            "hat_daten": bool(d), "plattform": str(cfg.get("plattform", ""))}


def mit_material(stufen):
    for st in stufen:
        for uv in st.uvs:
            if uv.pfad and blaetter(uv):
                yield st, uv


# ---------------------------------------------------------------- Prüfung

def pruefe(stufen) -> list[str]:
    cfg = konfig()
    fehler = []
    if not DATEN.is_dir():          # Fach ohne Lernszenarien (Ordner lernszenarien/ fehlt): nichts zu prüfen
        return fehler
    kopf = kopf_text()
    if len(kopf) > int(cfg.get("kopf_max", 7000)):
        fehler.append(f"lernszenarien/kopf.md: {len(kopf)} Zeichen, höchstens {cfg.get('kopf_max')}")
    uvs = {uv.pfad.resolve(): (st, uv) for st in stufen for uv in st.uvs if uv.pfad}
    for p in sorted(DATEN.rglob("*.yaml")):
        if p.name == "konfig.yaml":
            continue
        rel = p.relative_to(ROOT).as_posix()
        d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        uv_soll = (ROOT / "unterrichtsvorhaben" / p.relative_to(DATEN).with_suffix(".md")).resolve()
        if uv_soll not in uvs:
            fehler.append(f"{rel}: kein UV {uv_soll.relative_to(ROOT).as_posix()} in lehrplan/stufen.yaml")
            continue
        if d.get("uv") and (ROOT / str(d["uv"])).resolve() != uv_soll:
            fehler.append(f"{rel}: uv: {d['uv']} passt nicht zum Dateinamen")
        for f in sorted(set(d) - FELDER):
            fehler.append(f"{rel}: unbekanntes Feld {f}")
        if not d.get("modell"):
            fehler.append(f"{rel}: modell: fehlt (Modell, das die Texte geschrieben hat)")
        st, uv = uvs[uv_soll]
        abs_ = {str(b.ab) for b in blaetter(uv)}
        for i, e in enumerate(d.get("fachsprache") or [], 1):
            if not isinstance(e, dict) or not e.get("begriff") or not e.get("erklaerung"):
                fehler.append(f"{rel}: fachsprache Nr. {i}: begriff und erklaerung nötig")
                continue
            for f in sorted(set(e) - BEGRIFF_FELDER):
                fehler.append(f"{rel}: fachsprache „{e['begriff']}“: unbekanntes Feld {f}")
            if e.get("blatt") and str(e["blatt"]) not in abs_:
                fehler.append(f"{rel}: fachsprache „{e['begriff']}“: blatt {e['blatt']} gibt es im UV nicht")
        begr = [str(e.get("begriff", "")).strip().lower() for e in d.get("fachsprache") or [] if isinstance(e, dict)]
        for b in sorted({x for x in begr if begr.count(x) > 1}):
            fehler.append(f"{rel}: fachsprache: Begriff „{b}“ doppelt")
        kc = d.get("kompetenzcheck")
        for x in (kc if isinstance(kc, list) else [kc] if kc else []):
            if str(x) not in abs_:
                fehler.append(f"{rel}: kompetenzcheck {x} gibt es im UV nicht")
        for t in d.get("themen") or []:
            for ab in re.findall(r"\bAB (\d+)", str(t)):
                if f"AB {ab}" not in abs_:
                    fehler.append(f"{rel}: themen: AB {ab} gibt es im UV nicht")
        n = len(uv_teil(st, uv))
        if n > int(cfg.get("uv_teil_max", 6500)):
            fehler.append(f"{rel}: UV-Teil {n} Zeichen, höchstens {cfg.get('uv_teil_max')}")
    return fehler


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("uv", nargs="?", help="UV-Datei (unterrichtsvorhaben/…/….md)")
    ap.add_argument("--ziel", default="export/lernszenario")
    ap.add_argument("--pruefe", action="store_true")
    ap.add_argument("--liste", action="store_true")
    a = ap.parse_args()
    import website                          # erst hier: website importiert dieses Modul
    stufen, _ = website.lade_daten()
    if a.pruefe:
        fehler = pruefe(stufen)
        for f in fehler:
            print("FEHLER " + f)
        n = sum(1 for p in DATEN.rglob("*.yaml") if p.name != "konfig.yaml")
        print(f"{'OK' if not fehler else str(len(fehler)) + ' Fehler'}: {n} Lernszenario-Dateien geprüft")
        return 1 if fehler else 0
    if a.liste:
        for st, uv in mit_material(stufen):
            ls = lernszenario(stufen, st, uv)
            print(f"{ls['kennung']:10} {st.name}, UV {uv.nr}: {'Daten' if ls['hat_daten'] else 'ohne Daten'}, "
                  f"UV-Teil {ls['zeichen']['uv_teil']} Zeichen, {ls['begriffe']} Begriffe")
        return 0
    if not a.uv:
        ap.print_help()
        return 2
    ziel = (ROOT / a.ziel)
    ziel.mkdir(parents=True, exist_ok=True)
    soll = (ROOT / a.uv).resolve()
    for st in stufen:
        for uv in st.uvs:
            if uv.pfad and uv.pfad.resolve() == soll:
                ls = lernszenario(stufen, st, uv)
                (ziel / ls["datei"]).write_text(wissensdatei(stufen, st, uv), encoding="utf-8")
                (ziel / f"{ls['kennung']}_Instruktionen.txt").write_text(ls["instruktionen"] + "\n", encoding="utf-8")
                (ziel / f"{ls['kennung']}_Arbeitsauftrag.txt").write_text(ls["arbeitsauftrag"] + "\n", encoding="utf-8")
                print(f"OK {ziel / ls['datei']} ({(ziel / ls['datei']).stat().st_size // 1000} KB), "
                      f"Instruktionen {ls['zeichen']['instruktionen']} Zeichen (Kopf {ls['zeichen']['kopf']}, "
                      f"UV-Teil {ls['zeichen']['uv_teil']}; {ls['zeichen']['uvs_passen']} UV-Teile passen)")
                return 0
    print(f"UV nicht gefunden: {a.uv}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
