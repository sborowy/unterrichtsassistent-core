#!/usr/bin/env python3
"""Inventar aller Abbildungen in Blättern und Aufgabenpool, mit dem Modell, das sie erstellt hat.

Liest die Markdown-Dateien unter `blaetter/` und `pool/` und schreibt eine Tabelle:
je eingebundene Abbildung (`![…](pfad){…}`) das Blatt, die Bildunterschrift, die Fassung
(Schüler, Gerüst, Lösung, Folie), das erzeugende Skript in `tools/diagramme/` und das Modell.

Herkunft des Modells, in dieser Reihenfolge:
1. Angabe im Blatt: Attribut `modell="…"` an der Abbildung (`![…](img/x.svg){width=… modell="Claude Fable 5.2"}`).
2. Angabe im erzeugenden Skript: Kopfzeile `MODELL = "…"` (gilt für alle Bilder des Skripts),
   einzelne Bilder abweichend über `MODELL_BILD = {"datei.svg": "…"}`.
3. Git: Trailer `Co-Authored-By: Claude …` des Commits, der die Bilddatei angelegt hat
   (und der letzten Änderung). Ohne Trailer: „unbekannt“.

Dazu: Platzhalter statt Abbildung (`[Platzhalter …]`, `hinweis: … Platzhalter …`, Abschnitte
„Bilder zu zeichnen“) und Blätter ohne jede Abbildung.

Aufruf:
    python3 tools/abbildungen_inventar.py                 # Markdown nach stdout
    python3 tools/abbildungen_inventar.py --csv out.csv   # zusätzlich CSV
    python3 tools/abbildungen_inventar.py --pruefe        # Regel prüfen (ohne Git, schnell, in der CI)

Regel (Lehrkraft 11.12.2026): Jede Abbildung nennt das Modell, das sie erstellt hat. `--pruefe` meldet
- jedes Zeichenskript in `tools/diagramme/` ohne `MODELL = "…"`, das nicht im Altbestand
  (`tools/diagramme/modell_altbestand.txt`, Skripte vor dem 12.12.2026) steht;
- jede eingebundene Bilddatei ohne Skript und ohne `modell="…"` am Bild (QR-Codes ausgenommen),
  die nicht im Altbestand steht.
Wer ein Skript aus dem Altbestand überarbeitet, setzt `MODELL` und streicht es aus der Liste.
- jedes Abbildungs-Todo `::: {.abbildung-todo …}` ohne Pflichtangaben (docs/abbildungen/abbildung-todo.md).
"""
from __future__ import annotations

import argparse
import csv
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

from pfade import KERN, ROOT as WURZEL  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
ORDNER = ["blaetter", "pool"]
OHNE_BLATT = WURZEL / "docs" / "abbildungen" / "ohne-blatt"   # Beschreibungen von Bildern, die in keinem Blatt stehen (datei=…)
DIAGRAMME = WURZEL / "tools" / "diagramme"

BILD_RE = re.compile(r"!\[(?P<alt>[^\]]*)\]\((?P<pfad>[^)\s]+)\)(?:\{(?P<attr>[^}]*)\})?")
MODELL_ATTR_RE = re.compile(r'modell="([^"]+)"')
PLATZHALTER_RE = re.compile(
    r"(\[Abbildung fehlt:[^\]]*\]|\b\w+ in Worten:|\[[^\]]*Platzhalter[^\]]*\]|\[(?:Abbildung|Bild|Skizze|Diagramm)[^\]]*(?:fehlt|folgt)[^\]]*\]"
    r"|^hinweis:.*Platzhalter.*$|Abbildung \d+ fehlt)",
    re.IGNORECASE | re.MULTILINE,
)
ZEICHNEN_RE = re.compile(r"^#+\s*Bilder zu zeichnen", re.MULTILINE)
SKRIPT_MODELL_RE = re.compile(r'^MODELL\s*=\s*["\']([^"\']+)["\']', re.MULTILINE)
SKRIPT_BILD_RE = re.compile(r"^MODELL_BILD\s*=\s*(\{.*?\})", re.MULTILINE | re.DOTALL)
MODELL_TRAILER_RE = re.compile(r"Claude ([A-Za-z]+ [\d.]+)")


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(WURZEL), *args], capture_output=True, text=True).stdout


def modell_aus_commit(text: str) -> str:
    m = MODELL_TRAILER_RE.findall(text)
    return ("Claude " + m[-1]) if m else "unbekannt"


def git_modelle(pfad: Path) -> tuple[str, str, str, str]:
    """(Modell Anlage, Datum Anlage, Modell letzte Änderung, Skripte aus dem Anlage-Commit)."""
    rel = str(pfad.relative_to(WURZEL))
    log = git("log", "--follow", "--format=%x1e%h%x1f%as%x1f%(trailers:key=Co-Authored-By,valueonly)", "--", rel)
    eintraege = [e.split("\x1f") for e in log.split("\x1e") if e.strip()]
    if not eintraege:
        return "nicht im Git", "", "nicht im Git", ""
    erst, letzt = eintraege[-1], eintraege[0]
    skripte = git("show", "--name-only", "--format=", erst[0]).split()
    skripte = [Path(s).name for s in skripte if s.startswith("tools/diagramme/") and s.endswith((".py", ".yaml"))]
    return modell_aus_commit(erst[2]), erst[1], modell_aus_commit(letzt[2]), ", ".join(sorted(set(skripte)))


def skript_index() -> tuple[dict[str, str], dict[str, str], dict[str, dict]]:
    """Dateiname → Skript (wenn der Name wörtlich im Skript steht), Skript → MODELL, Skript → MODELL_BILD."""
    name_zu_skript: dict[str, str] = {}
    modell: dict[str, str] = {}
    modell_bild: dict[str, dict] = {}
    skripte = sorted(DIAGRAMME.glob("*.py"))
    for s in skripte:
        text = s.read_text(encoding="utf-8")
        if m := SKRIPT_MODELL_RE.search(text):
            modell[s.name] = m.group(1)
        if m := SKRIPT_BILD_RE.search(text):
            try:
                modell_bild[s.name] = eval(m.group(1), {})  # nur Literal-Dict im eigenen Repo
            except Exception:
                pass
    # Erst der Code, dann Docstrings und Kommentare: Dort nennen Skripte auch Bilder anderer Skripte („Layout wie …“).
    for nur_code in (True, False):
        for s in skripte:
            text = s.read_text(encoding="utf-8")
            if nur_code:
                text = re.sub(r'""".*?"""|#(?![0-9A-Fa-f]{6})[^\n]*', "", text, flags=re.DOTALL)
            for wort in set(re.findall(r"[\w\-]+", text)):
                stamm = wort.removesuffix(".svg").removesuffix(".png")
                if len(stamm) >= 6:
                    name_zu_skript.setdefault(stamm if nur_code else "doku:" + stamm, s.name)
    yaml = DIAGRAMME / "molekuele.yaml"
    if yaml.exists():
        for stamm in re.findall(r"^\s*-?\s*(?:name|datei|id):\s*([\w\-]+)", yaml.read_text(encoding="utf-8"), re.M):
            name_zu_skript.setdefault(stamm, "molekuele.py")
    return name_zu_skript, modell, modell_bild


def fassung(datei: str) -> str:
    d = datei.lower()
    if "/projektion/" in d:
        return "Folie"
    if "geruest" in d:
        return "Gerüst"
    if "loesung" in d or "_l." in d:
        return "Lösung"
    return "Blatt"


def skript_fuer(stamm: str, index: dict[str, str]) -> str:
    """Skript, in dem der Dateiname oder sein längster Anfang (ab 8 Zeichen) wörtlich steht.

    Skripte setzen Namen oft zusammen (f"{basis}_geruest", f"q1_uv02_energiediagramm_{salz}")."""
    for vorsatz in ("", "doku:"):
        for n in range(len(stamm), 7, -1):
            if vorsatz + stamm[:n] in index:
                return index[vorsatz + stamm[:n]]
    return ""


def inventar():
    index, skript_modell, skript_bild = skript_index()
    bilder = []
    platzhalter = []
    ohne_bild = []
    gitcache: dict[Path, tuple] = {}
    for ordner in ORDNER:
        for md in sorted((WURZEL / ordner).rglob("*.md")):
            text = md.read_text(encoding="utf-8")
            rel_md = str(md.relative_to(WURZEL))
            treffer = list(BILD_RE.finditer(text))
            for m in treffer:
                pfad = m.group("pfad")
                if pfad.startswith(("http:", "https:")):
                    continue
                datei = (md.parent / pfad).resolve()
                stamm = datei.stem
                skript = skript_fuer(stamm, index)
                if datei not in gitcache:
                    gitcache[datei] = git_modelle(datei) if datei.exists() else ("fehlt", "", "fehlt", "")
                anlage, datum, letzte, commit_skripte = gitcache[datei]
                if not skript and commit_skripte:
                    skript = commit_skripte
                angabe = ""
                if ma := MODELL_ATTR_RE.search(m.group("attr") or ""):
                    angabe = ma.group(1)
                elif skript in skript_bild and datei.name in skript_bild[skript]:
                    angabe = skript_bild[skript][datei.name]
                elif skript in skript_modell:
                    angabe = skript_modell[skript]
                zeile = text.count("\n", 0, m.start()) + 1
                bilder.append({
                    "blatt": rel_md, "zeile": zeile, "bild": str(datei.relative_to(WURZEL)) if datei.is_relative_to(WURZEL) else pfad,
                    "unterschrift": m.group("alt").strip(), "fassung": fassung(str(datei)),
                    "skript": skript or "–", "modell_angabe": angabe,
                    "modell_anlage": anlage, "datum_anlage": datum, "modell_letzte": letzte,
                })
            for p in PLATZHALTER_RE.finditer(text):
                s = p.group(0).strip()
                if "Video" in s or "QR" in s or "Link" in s:
                    continue
                platzhalter.append({"blatt": rel_md, "zeile": text.count("\n", 0, p.start()) + 1, "text": s[:160]})
            for zeile, attr, _ in todos(text):
                art = f"Abbildungs-Todo (überarbeiten: {attr['ersetzt']})" if attr.get("ersetzt") else "Abbildungs-Todo (neu)"
                platzhalter.append({"blatt": rel_md, "zeile": zeile, "text": f"{art}: {attr.get('titel', '')}"})
            if ZEICHNEN_RE.search(text):
                platzhalter.append({"blatt": rel_md, "zeile": text.count("\n", 0, ZEICHNEN_RE.search(text).start()) + 1,
                                    "text": "Abschnitt „Bilder zu zeichnen“"})
            if ordner == "blaetter" and not treffer:
                ohne_bild.append(rel_md)
    return bilder, platzhalter, ohne_bild


def ist_fable(m: str) -> bool:
    return "fable" in m.lower()


def markdown(bilder, platzhalter, ohne_bild) -> str:
    aus = ["# Abbildungen: Inventar", ""]
    dateien = {b["bild"]: b for b in bilder}
    zaehl = defaultdict(int)
    for b in dateien.values():
        zaehl[b["modell_angabe"] or b["modell_anlage"]] += 1
    aus.append(f"{len(dateien)} verschiedene Bilddateien in {len(bilder)} Einbindungen. Modell (Angabe, sonst Git-Anlage):")
    aus += [f"- {k}: {v}" for k, v in sorted(zaehl.items(), key=lambda kv: -kv[1])]
    aus += ["", "## Abbildungen je Blatt", "",
            "| Blatt | Bild | Fassung | Unterschrift | Skript | Modell (Angabe) | Modell (Git, Anlage) | angelegt | Modell (Git, letzte Änderung) |",
            "|---|---|---|---|---|---|---|---|---|"]
    for b in bilder:
        aus.append("| {blatt} | {bild} | {fassung} | {u} | {skript} | {modell_angabe} | {modell_anlage} | {datum_anlage} | {modell_letzte} |".format(
            u=b["unterschrift"].replace("|", "/")[:70], **{k: v for k, v in b.items() if k != "unterschrift"}))
    aus += ["", "## Platzhalter statt Abbildung", "", "| Blatt | Zeile | Text |", "|---|---|---|"]
    aus += [f"| {p['blatt']} | {p['zeile']} | {p['text'].replace('|', '/')} |" for p in platzhalter]
    aus += ["", "## Blätter ohne Abbildung", ""] + [f"- {o}" for o in ohne_bild]
    return "\n".join(aus) + "\n"


def markdown_dateien() -> list[Path]:
    """Alle Dateien, in denen Abbildungsbeschreibungen stehen können."""
    return [md for o in (*(WURZEL / x for x in ORDNER), OHNE_BLATT) for md in sorted(o.rglob("*.md"))]


def beschriebene_dateien(md: Path, attr: dict) -> list[Path]:
    """Dateien aus datei=: relativ zum Blatt, in docs/abbildungen/ohne-blatt/ relativ zur Repo-Wurzel."""
    basis = WURZEL if md.is_relative_to(OHNE_BLATT) else md.parent
    return [(basis / x).resolve() for x in attr.get("datei", "").split()]


TODO_RE = re.compile(r"^(?P<ind>[ \t]*)(?P<zaun>:{3,})\s*\{\.abbildung-(?P<art>todo|beschreibung)(?P<attr>[^}]*)\}[ \t]*\n"
                     r"(?P<text>.*?)^(?P=ind)(?P=zaun)[ \t]*$", re.MULTILINE | re.DOTALL)
ATTR_RE = re.compile(r'([\w-]+)=(?:"([^"]*)"|(\S+))')
FELDER = ["TYPE", "PURPOSE", "CONTENT", "LABELS", "SCAFFOLD", "DO NOT SHOW", "CHECK"]
FELD_RE = re.compile(r"^\s*(TYPE|PURPOSE|CONTENT|LABELS|SCAFFOLD|DO NOT SHOW|CHECK)\b[^:\n]*:", re.MULTILINE)


def todos(text: str, alle: bool = False):
    """Vorgemerkte Abbildungen (docs/abbildungen/abbildung-todo.md): (Zeile, Attribute, Beschreibung).

    Mit alle=True auch die bleibenden Beschreibungen gezeichneter Bilder (`abbildung-beschreibung`); dann steht
    im Attribut "_art" todo oder beschreibung und in "_danach" der Text nach dem Block (für die Bildprüfung)."""
    for m in TODO_RE.finditer(text):
        if m.group("art") != "todo" and not alle:
            continue
        attr = {k: (a if a or b == "" else b) for k, a, b in ATTR_RE.findall(m.group("attr"))}
        attr = {k: (v if v is not None else "") for k, v in attr.items()}
        if alle:
            attr["_art"] = m.group("art")
            attr["_danach"] = text[m.end():m.end() + 600]
        yield text.count("\n", 0, m.start()) + 1, attr, m.group("text")


def todo_fehler(attr: dict, text: str) -> list[str]:
    """Pflichtangaben eines Abbildungs-Todos; leere Liste, wenn alles da ist."""
    f = []
    for k in ("id", "titel"):
        if not attr.get(k):
            f.append(f"Attribut {k} fehlt")
    gefunden = [m.group(1) for m in FELD_RE.finditer(text)]
    pflicht = [x for x in FELDER if x != "SCAFFOLD" or attr.get("geruest") == "ja"]
    for x in pflicht:
        if x not in gefunden:
            f.append(f"Feld {x} fehlt")
    if [x for x in gefunden if x in FELDER] != sorted(gefunden, key=FELDER.index):
        f.append("Reihenfolge der Felder: " + ", ".join(FELDER))
    if "AUSFÜLLEN" in text or "AUSFÜLLEN" in attr.get("titel", ""):
        f.append("Entwurf nicht ausgefüllt (AUSFÜLLEN steht noch im Text)")
    if "LABELS" in gefunden:
        teil = text[FELD_RE.search(text[text.index("LABELS"):]) and text.index("LABELS"):]
        teil = teil.split("\n", 1)[1] if "\n" in teil else ""
        zeilen = []
        for z in teil.splitlines():
            if FELD_RE.match(z):
                break
            if z.strip():
                zeilen.append(z)
        kopf = text[text.index("LABELS"):].split("\n", 1)[0]
        if not zeilen and "none" not in kopf.lower():
            f.append('LABELS ohne Einträge (keine Beschriftung: „LABELS: none“)')
        for z in zeilen:
            if not re.search(r'"[^"]+"', z):
                f.append(f'LABELS: Beschriftung nicht wörtlich in Anführungszeichen: {z.strip()[:60]}')
    return f


def beschreibung_fehler(attr: dict) -> list[str]:
    """Bleibende Beschreibung eines gezeichneten Bilds: modell= Pflicht, kein ersetzt=, Bild direkt danach."""
    f = []
    if not attr.get("modell"):
        f.append('Attribut modell="…" fehlt (Modell, das das Bild gezeichnet hat)')
    if attr.get("ersetzt"):
        f.append("ersetzt= gehört nur ins Todo (nach dem Zeichnen streichen)")
    if attr.get("datei"):   # Bild steht in keinem Blatt (Folie, Lernlandkarte)
        return f
    danach = attr.get("_danach", "").lstrip("\n")
    erste = danach.split("\n\n", 1)[0]
    if not re.match(r"\s*!\[", erste):
        f.append("kein Bild direkt nach dem Block (erst der Block, dann das Bild)")
    return f


ALTBESTAND = DIAGRAMME / "modell_altbestand.txt"
SCHREIBT_BILD_RE = re.compile(r"\.svg\b|\.png\b")


def altbestand() -> set[str]:
    if not ALTBESTAND.exists():
        return set()
    return {z.split("#")[0].strip() for z in ALTBESTAND.read_text(encoding="utf-8").splitlines() if z.split("#")[0].strip()}


def pruefe() -> int:
    """Regel „Modell bei jeder Abbildung“ ohne Git prüfen."""
    alt = altbestand()
    fehler = []
    index, skript_modell, _ = skript_index()
    for s in sorted(DIAGRAMME.glob("*.py")):
        text = s.read_text(encoding="utf-8")
        if not SCHREIBT_BILD_RE.search(text) or s.name in alt or s.name in skript_modell:
            continue
        fehler.append(f"{s.relative_to(WURZEL)}: MODELL = \"…\" fehlt (Modell, das die Abbildungen erstellt hat)")
    for ordner in ORDNER:
        for md in sorted((WURZEL / ordner).rglob("*.md")):
            for m in BILD_RE.finditer(md.read_text(encoding="utf-8")):
                pfad = m.group("pfad")
                if pfad.startswith(("http:", "https:")) or MODELL_ATTR_RE.search(m.group("attr") or ""):
                    continue
                datei = (md.parent / pfad).resolve()
                rel = str(datei.relative_to(WURZEL)) if datei.is_relative_to(WURZEL) else pfad
                if re.search(r"(^|_)qr_", datei.name) or rel in alt or skript_fuer(datei.stem, index):
                    continue
                fehler.append(f"{md.relative_to(WURZEL)}: {pfad} ohne Skript und ohne modell=\"…\"")
    ids: dict[str, str] = {}
    for md in markdown_dateien():
        for zeile, attr, text in todos(md.read_text(encoding="utf-8"), alle=True):
            ort = f"{md.relative_to(WURZEL)}:{zeile}"
            fehler += [f"{ort}: Abbildungs-Todo: {x}" for x in todo_fehler(attr, text)]
            if attr["_art"] == "beschreibung":
                fehler += [f"{ort}: Abbildungs-Beschreibung: {x}" for x in beschreibung_fehler(attr)]
            if attr.get("id") in ids:
                fehler.append(f"{ort}: Abbildungs-Todo: id {attr['id']} schon in {ids[attr['id']]}")
            ids.setdefault(attr.get("id", ""), ort)
            for e in attr.get("ersetzt", "").split():
                if not (md.parent / e).exists():
                    fehler.append(f"{ort}: Abbildungs-Todo: ersetzt: {e} gibt es nicht")
            if attr["_art"] == "beschreibung" or md.is_relative_to(OHNE_BLATT):
                if md.is_relative_to(OHNE_BLATT) and not attr.get("datei"):
                    fehler.append(f"{ort}: Abbildungs-Beschreibung ohne Blatt braucht datei=")
                for e in beschriebene_dateien(md, attr):
                    if attr["_art"] == "beschreibung" and not e.exists():
                        fehler.append(f"{ort}: Abbildungs-Beschreibung: datei: {e.name} gibt es nicht")
    for f in sorted(set(fehler)):
        print("FEHLER:", f)
    if not fehler:
        print("Abbildungen: Modellangabe vollständig (Altbestand ausgenommen).")
    return 1 if fehler else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", type=Path)
    ap.add_argument("--pruefe", action="store_true", help="Fehler bei Abbildungen ohne Modellangabe (Blatt oder Skript)")
    a = ap.parse_args()
    if a.pruefe:
        return pruefe()
    bilder, platzhalter, ohne_bild = inventar()
    if a.csv:
        with a.csv.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(bilder[0].keys()))
            w.writeheader()
            w.writerows(bilder)
    sys.stdout.write(markdown(bilder, platzhalter, ohne_bild))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
