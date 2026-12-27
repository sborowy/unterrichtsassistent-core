#!/usr/bin/env python3
"""Blattnummern („AB 05“) aus der Reihenfolge der Stunden ableiten; im Quelltext stehen nur sprechende IDs.

Entscheidung der Lehrkraft (25.11.2026): Innerhalb eines Unterrichtsvorhabens (UV) ist die Nummerierung aufsteigend und lückenlos, mit jedem
UV beginnt sie neu. Die Nummer wird nur an **einer** Stelle bestimmt: durch die **Reihenfolge der Blätter in `material:` der Stundendateien**
(Stunden nach ihrem Beginn sortiert, in der Stunde in der Reihenfolge der Liste, jedes Blatt einmal). Im Quelltext gibt es keine Nummern:

- Ein Blatt heißt nach seiner **ID**, dem Dateinamen ohne Endung (`blaetter/q1/gk_uv01/Antazida_Magensaeure.md`, ID `Antazida_Magensaeure`),
  und hat kein `ab:` im Kopf.
- Blätter mit **eigener Bezeichnung** im Kopf, die keine Blattnummer ist (`ab: Test A`, `ab: Ü 01`), behalten sie, stehen wie alle Blätter
  in `material:` ihrer Stunde und werden beim Zählen übersprungen (Lehrkraft 04.12.2026).
- Verweise stehen als `{{ab:Antazida_Magensaeure}}` (wird „AB 04“) und `{{kennung:Antazida_Magensaeure}}` (wird `QGK-UV01-AB04`).
- Beim Bauen der Website, beim Export (`tools/export.sh`) und in den Prüfungen entsteht aus dem Quelltext der **aufgelöste Text**: `ab:` im
  Kopf der Blätter wird gesetzt, die Platzhalter werden durch die Nummern ersetzt. Die Quelldateien bleiben unverändert; ändert man die
  Reihenfolge, fügt ein Blatt ein oder löscht eines, folgen alle Nummern und Verweise beim nächsten Bau.

- **Vorhandene Nummern festhalten** (Lehrkraft 27.12.2026): Kommen in ein schon benutztes UV Blätter dazu, stehen die vorhandenen IDs als Liste
  `ab_nummern_fest:` im Kopf der UV-Datei. Sie bekommen in dieser Reihenfolge AB 01, AB 02 …; alle übrigen Blätter zählen danach weiter, in der
  Reihenfolge der Stunden. Gedruckte Blätter behalten so ihre Nummer, auch wenn ein neues Blatt im Unterricht früher dran ist.

Das gilt für ein UV, wenn dessen UV-Datei im Kopf `ab_nummern: automatisch` hat (derzeit Q1 GK UV 1); alle anderen UV behalten ihre Nummern.

Aufruf (Repo-Wurzel):
  python3 tools/ab_nummern.py [root] --pruefen    Fehler: `ab:` oder Nummer im Dateinamen, feste Verweise „AB 05“ im Text (außerhalb von „…“), unbekannte
                                                  IDs in Platzhaltern, Blätter ohne Stunde, doppelte IDs (Teil der Prüfungen im Workflow)
  python3 tools/ab_nummern.py [root] --liste      Gesamtliste des UV mit den abgeleiteten Nummern
  python3 tools/ab_nummern.py [root] --umstellen  einmalig: Blätter mit `ab:` und Nummer im Dateinamen auf IDs umstellen (benennt um, setzt Platzhalter)
  python3 tools/ab_nummern.py --quelle <datei>    Pfad des aufgelösten Quelltexts (für Pandoc); die Datei selbst, wenn nichts aufzulösen ist
"""
from __future__ import annotations

import argparse
import copy
import functools
import hashlib
import re
import subprocess
import sys
from pathlib import Path

import yaml

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
UV_ZEILE = re.compile(r"^ab_nummern:[ \t]*automatisch[ \t]*(#.*)?$", re.M)
PLATZHALTER = re.compile(r"\{\{(ab|kennung):([^}\s]+)\}\}")
FESTER_VERWEIS = re.compile(r"(„[^“\n]*“)|(?<![A-Za-z0-9-])AB[ _-]?\d{1,2}(?!\d)")
NUMMERNNAME = re.compile(r"^AB(\d{1,2})_(.*)\.md$")
CACHE = ROOT / "export" / ".cache" / "quelle"


@functools.lru_cache(maxsize=4096)
def _kopf_gelesen(quelle: str) -> dict:
    try:
        kopf = yaml.safe_load(quelle)
    except yaml.YAMLError:
        kopf = {}
    return kopf if isinstance(kopf, dict) else {}


def kopf_aus(text: str) -> dict:
    """YAML-Kopf eines Quelltexts als dict (leer, wenn er fehlt oder fehlerhaft ist). Gleiche Köpfe werden nur einmal gelesen."""
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    return copy.deepcopy(_kopf_gelesen(m.group(1))) if m else {}


def _kopf_text(pfad: Path) -> tuple[dict, str]:
    text = pfad.read_text(encoding="utf-8")
    return kopf_aus(text), text


def _rel(root: Path, pfad: Path) -> str:
    return pfad.resolve().relative_to(root.resolve()).as_posix()


def stundenordner(uv_pfad: Path) -> Path:
    """Stundenordner `<kurs>_uvNN/` neben der UV-Datei (wie pruefe_ustd.stundenordner)."""
    m = re.match(r"(.*?uv\d+)", uv_pfad.stem)
    return uv_pfad.parent / (m.group(1) if m else uv_pfad.stem)


def ist_automatisch(root: Path, uv_pfad: Path) -> bool:
    if not uv_pfad.is_file():
        return False
    return bool(UV_ZEILE.search(uv_pfad.read_text(encoding="utf-8").split("\n---\n", 1)[0]))


def automatische_uv(root: Path) -> list[Path]:
    return [p for p in sorted((root / "unterrichtsvorhaben").rglob("*.md")) if not p.name.startswith("std") and ist_automatisch(root, p)]


def stundenbeginn(kopf: dict) -> int:
    m = re.match(r"\s*(\d+)", str(kopf.get("stunden", "")))
    return int(m.group(1)) if m else 10 ** 6


def eigene_bezeichnung(pfad: Path) -> str | None:
    """`ab:` im Kopf, die keine Blattnummer „AB nn“ ist (z. B. „Test A“, „Ü 01“): solche Blätter zählen nicht mit."""
    ab = re.sub(r"\s+", " ", str(_kopf_text(pfad)[0].get("ab") or "")).strip()
    return ab if ab and not re.fullmatch(r"AB \d+", ab) else None


@functools.lru_cache(maxsize=None)
def _plan_roh(root_s: str, uv_rel: str) -> tuple:
    root = Path(root_s)
    uv = root / uv_rel
    stunden = sorted(stundenordner(uv).glob("std*.md"), key=lambda p: (stundenbeginn(_kopf_text(p)[0]), p.name))
    reihe, fehler, gesehen = [], [], set()
    for s in stunden:
        k, _ = _kopf_text(s)
        for mat in k.get("material") or []:
            mat = str(mat)
            if mat.startswith("blaetter/") and mat.endswith(".md"):
                p = root / mat
                if not p.is_file():
                    fehler.append(f"{_rel(root, s)}: Blatt {mat} nicht gefunden")
                elif p not in gesehen:
                    gesehen.add(p)
                    if not eigene_bezeichnung(p):
                        reihe.append(p)
    fest = _kopf_text(uv)[0].get("ab_nummern_fest") or []
    if not isinstance(fest, list):
        fehler.append(f"{uv_rel}: `ab_nummern_fest:` muss eine Liste von Blatt-IDs sein")
        fest = []
    fest = [str(i) for i in fest]
    vorhanden = {p.stem for p in reihe}
    for i in dict.fromkeys(fest):
        if fest.count(i) > 1:
            fehler.append(f"{uv_rel}: `ab_nummern_fest:` nennt {i} mehrfach")
        if i not in vorhanden:
            fehler.append(f"{uv_rel}: `ab_nummern_fest:` nennt {i}, das Blatt steht aber in keiner Stunde")
    # stabil sortiert: erst die festgehaltenen Blätter, dann alle übrigen in der Reihenfolge der Stunden
    reihe.sort(key=lambda p: fest.index(p.stem) if p.stem in fest else len(fest))
    ids: dict[str, list[Path]] = {}
    for p in reihe:
        ids.setdefault(p.stem, []).append(p)
    for i, ps in ids.items():
        if len(ps) > 1:
            fehler.append(f"ID {i} doppelt: {', '.join(_rel(root, p) for p in ps)}")
    for o in {p.parent for p in reihe}:
        for p in sorted(o.glob("*.md")):
            if p not in gesehen:
                fehler.append(f"{_rel(root, p)}: Blatt steht in keiner Stundendatei (`material:`), bekommt keine Nummer")
    return (tuple(stunden), tuple(reihe), tuple(fehler))


def plan_uv(root: Path, uv_pfad: Path) -> dict:
    """Reihenfolge der Blätter eines UV: stunden, reihe (Blattpfade), nummer (ID -> Nummer), fehler."""
    stunden, reihe, fehler = _plan_roh(str(root.resolve()), _rel(root, uv_pfad))
    return {"uv": uv_pfad, "stunden": list(stunden), "reihe": list(reihe), "fehler": list(fehler),
            "nummer": {p.stem: i for i, p in enumerate(reihe, start=1)}}


def uv_von(root: Path, pfad: Path, kopf: dict) -> Path | None:
    """UV-Datei, zu der eine Quelldatei gehört (UV-Datei selbst, Stundendatei oder Blatt über `uv:`), sonst None."""
    pfad = pfad.resolve()
    if "unterrichtsvorhaben" in pfad.parts and not pfad.name.startswith("std"):
        return pfad
    uv = kopf.get("uv")
    if uv and isinstance(uv, str):
        p = root / uv
        return p if p.is_file() else None
    return None


def label(nr: int) -> str:
    return f"AB {nr:02d}"


def nummer_von(pfad: Path, root: Path = ROOT) -> int | None:
    """Abgeleitete Nummer eines Blatts (None, wenn sein UV nicht `ab_nummern: automatisch` hat oder das Blatt in keiner Stunde steht)."""
    k, _ = _kopf_text(pfad)
    uv = uv_von(root, pfad, k)
    if not uv or not ist_automatisch(root, uv):
        return None
    return plan_uv(root, uv)["nummer"].get(pfad.stem)


def ist_abgeleitet(pfad: Path, root: Path = ROOT) -> bool:
    return nummer_von(pfad, root) is not None


def kennung_von(root: Path, uv: Path, blatt_id: str, nr: int) -> str:
    import dokumente
    k, _ = _kopf_text(uv)
    teile = dokumente.kennung_teile(_rel(root, uv))
    if not teile:
        return label(nr)
    return dokumente.kennung(label(nr), _rel(root, uv))


def quelltext(pfad: Path, root: Path = ROOT) -> str:
    """Quelltext einer Markdown-Datei, aufgelöst: Blätter eines automatisch nummerierten UV bekommen `ab:` im Kopf, die Platzhalter
    `{{ab:ID}}` und `{{kennung:ID}}` werden ersetzt. Alle anderen Dateien unverändert. Unbekannte IDs: ValueError."""
    pfad = Path(pfad)
    kopf, text = _kopf_text(pfad)
    uv = uv_von(root, pfad, kopf)
    if not uv or not ist_automatisch(root, uv):
        return text
    plan = plan_uv(root, uv)

    def ersetze(m):
        art, bid = m.groups()
        if bid not in plan["nummer"]:
            raise ValueError(f"{_rel(root, pfad)}: {m.group(0)}: kein Blatt mit dieser ID in {_rel(root, uv)}")
        return label(plan["nummer"][bid]) if art == "ab" else kennung_von(root, uv, bid, plan["nummer"][bid])
    text = PLATZHALTER.sub(ersetze, text)
    nr = plan["nummer"].get(pfad.stem) if "blaetter" in pfad.resolve().parts and not kopf.get("ab") else None
    if nr is not None and text.startswith("---\n"):
        text = f"---\nab: {label(nr)}\n" + text[4:]
    return text


def aufgeloest_pfad(pfad: Path, root: Path = ROOT) -> Path:
    """Pfad des aufgelösten Quelltexts für Pandoc: die Datei selbst, wenn nichts aufzulösen ist, sonst eine Kopie in export/.cache/quelle/."""
    pfad = Path(pfad).resolve()
    text = quelltext(pfad, root)
    if text == pfad.read_text(encoding="utf-8"):
        return pfad
    CACHE.mkdir(parents=True, exist_ok=True)
    ziel = CACHE / (hashlib.sha256(str(pfad).encode()).hexdigest()[:12] + "_" + pfad.name)
    if not ziel.exists() or ziel.read_text(encoding="utf-8") != text:
        ziel.write_text(text, encoding="utf-8")
    return ziel


# ---------------------------------------------------------------------------------------------- Prüfung
def pruefen(root: Path) -> list[str]:
    erg = []
    for uv in automatische_uv(root):
        plan = plan_uv(root, uv)
        erg += plan["fehler"]
        for p in plan["reihe"]:
            if NUMMERNNAME.match(p.name):
                erg.append(f"{_rel(root, p)}: Dateiname ohne Nummer erwartet (ID statt AB nn_…)")
            k, _ = _kopf_text(p)
            if "ab" in k:
                erg.append(f"{_rel(root, p)}: `ab:` gehört nicht in den Kopf (wird aus der Reihenfolge abgeleitet)")
        for p in [uv, *plan["stunden"], *plan["reihe"]]:
            text = p.read_text(encoding="utf-8")
            for i, z in enumerate(text.split("\n"), start=1):
                for m in FESTER_VERWEIS.finditer(z):
                    if not m.group(1):
                        erg.append(f"{_rel(root, p)}:{i}: fester Verweis „{m.group(0)}“ (stattdessen {{{{ab:ID}}}} schreiben)")
            try:
                quelltext(p, root)
            except ValueError as e:
                erg.append(str(e))
    return erg


def liste(root: Path) -> None:
    for uv in automatische_uv(root):
        print(_rel(root, uv))
        for p in plan_uv(root, uv)["reihe"]:
            print(f"  {label(nummer_von(p, root) or 0)}  {p.stem}")


# ---------------------------------------------------------------------------------------------- einmalige Umstellung
def umstellen(root: Path) -> list[str]:
    """Blätter mit `ab:` und Nummer im Dateinamen auf IDs umstellen: Verweise „AB nn“ -> {{ab:ID}}, Kennungen -> {{kennung:ID}}, `ab:` entfernen,
    Dateien ohne Nummernteil benennen. Gibt die geänderten Dateien zurück."""
    geaendert = []
    for uv in automatische_uv(root):
        plan = plan_uv(root, uv)
        # alte Nummer -> ID aus `ab:` im Kopf der Blätter
        nr_id = {}
        for p in plan["reihe"]:
            k, _ = _kopf_text(p)
            m = re.fullmatch(r"AB (\d+)", re.sub(r"\s+", " ", str(k.get("ab", ""))).strip())
            n = NUMMERNNAME.match(p.name)
            if not (m and n):
                continue
            nr_id[int(m.group(1))] = n.group(2)
        if not nr_id:
            continue
        import dokumente
        teile = dokumente.kennung_teile(_rel(root, uv))
        praefix = dokumente.kennung("AB 01", _rel(root, uv))[:-4] if teile else None
        ids = set(nr_id.values())
        pfad_rx = re.compile(r"(blaetter/[A-Za-z0-9_/.-]*?/)AB\d{1,2}_([A-Za-z0-9_ÄÖÜäöüß-]+)")
        name_rx = re.compile(r"(?<![A-Za-z0-9/])AB\d{1,2}_(" + "|".join(sorted(map(re.escape, ids), key=len, reverse=True)) + r")\b")
        kennung_rx = re.compile(re.escape(praefix) + r"AB(\d{2})(?!\d)") if praefix else None
        verweis_rx = re.compile(r"(„[^“\n]*“)|(?<![A-Za-z0-9-])AB[ _-]?(\d{1,2})(?!\d)")  # Kennungen anderer UV (J10-UV00-AB01) bleiben

        def verweis(m):
            if m.group(1) or int(m.group(2)) not in nr_id:
                return m.group(0)
            return "{{ab:" + nr_id[int(m.group(2))] + "}}"
        for p in [uv, *plan["stunden"], *plan["reihe"]]:
            t = p.read_text(encoding="utf-8")
            n = pfad_rx.sub(lambda m: m.group(1) + m.group(2), t)
            n = name_rx.sub(lambda m: m.group(1), n)
            if kennung_rx:
                n = kennung_rx.sub(lambda m: "{{kennung:" + nr_id[int(m.group(1))] + "}}" if int(m.group(1)) in nr_id else m.group(0), n)
            n = verweis_rx.sub(verweis, n)
            if p in plan["reihe"]:
                n = re.sub(r"^ab:.*\n", "", n, count=1, flags=re.M)
            if n != t:
                p.write_text(n, encoding="utf-8")
                geaendert.append(_rel(root, p))
        # docs/*.md: Kennungen -> „ID (QGK-UV01)“
        if kennung_rx:
            for d in sorted((root / "docs").glob("*.md")):
                t = d.read_text(encoding="utf-8")
                n = kennung_rx.sub(lambda m: f"{nr_id.get(int(m.group(1)), 'AB' + m.group(1))} ({praefix[:-1]})", t)
                if n != t:
                    d.write_text(n, encoding="utf-8")
                    geaendert.append(_rel(root, d))
        # Dateien umbenennen
        for p in plan["reihe"]:
            n = NUMMERNNAME.match(p.name)
            if n:
                ziel = p.with_name(n.group(2) + ".md")
                r = subprocess.run(["git", "mv", str(p), str(ziel)], cwd=root, capture_output=True, text=True)
                if r.returncode != 0:
                    p.rename(ziel)
                geaendert.append(f"{_rel(root, p)} -> {ziel.name}")
    _plan_roh.cache_clear()
    return geaendert


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("root", nargs="?", default=str(ROOT))
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--pruefen", action="store_true")
    g.add_argument("--liste", action="store_true")
    g.add_argument("--umstellen", action="store_true")
    g.add_argument("--quelle", metavar="DATEI")
    a = ap.parse_args(argv)
    if a.quelle:
        print(aufgeloest_pfad(Path(a.quelle)))
        return 0
    root = Path(a.root).resolve()
    if a.liste:
        liste(root)
        return 0
    if a.umstellen:
        for z in umstellen(root):
            print("geändert:", z)
        return 0
    fehler = pruefen(root)
    for f in fehler:
        print("FEHLER", f)
    if not fehler:
        print(f"OK: {len(automatische_uv(root))} UV mit abgeleiteten Blattnummern, keine festen Verweise")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
