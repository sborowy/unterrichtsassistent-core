#!/usr/bin/env python3
"""Individuelle Übung als eigenes Blatt (Entscheidung der Lehrkraft 06.12.2026; docs/datenformate.md, Abschnitt 5,
„Individuelle Übung als eigenes Blatt“; docs/material-agent.md).

Ein Arbeitsblatt bleibt **eine** Quelldatei. Die Teile der individuellen Übung (oberste Ebene: Überschrift „Individuelle Übung …“
oder mit Klasse `.individuell` samt Abschnitt, `::: {.individuell}`, `::: {.aufgaben kopf="Individuelle Übung …"}`; Regel in
tools/pruefe_verweise.py, ist_ue_kopf/ist_ue_div, und filter/arbeitsblatt.lua) werden beim Export abgetrennt:

- **Hauptblatt** (`blatt_teil=haupt`): an der Stelle ein Kasten „Individuelle Übung (freiwillig)“ mit den Aufgabennummern und
  dem Verweis aus schule/schule.yaml (`individuelle_uebung.text`, z. B. „… liegen im Kursverlauf“); in der Fassung Lehrkraft dazu
  das ToDo (`individuelle_uebung.todo`). Mit `verweis: link` und `link_muster` stehen Link und QR-Code im Kasten; „{kurz}“ im
  Muster ist der Kurzpfad des Blatts aus veroeffentlichung/kurzlinks.yaml (tools/kurzlinks.py, Lehrkraft 10.12.2026).
- **Ü-Blatt** (`blatt_teil=uebung`): nur die Teile der individuellen Übung, Kopf „freiwillig“ mit Bezug zum Hauptblatt; Kennung
  und Exportname mit „-Ü“ bzw. „-UE“ (`QGK-UV01-AB03-UE_Protolysen_Uebung.pdf`). Fassungen Schüler und Lösung, Lehrkraft nur
  mit `::: lehrkraft` in den Teilen. Das Ü-Blatt ist kein eigenes Blatt in der Nummerierung (tools/ab_nummern.py), steht in
  keiner Stundendatei und ist nie Pflicht- oder Hausaufgabe (tools/pruefe_ustd.py warnt).
- Aufgabennummern zählen auf beiden Blättern wie im Quelltext; Verweise „→ AB 03, Aufgabe 5“ auf Aufgaben eines Ü-Blatts
  bekommen in Checklisten den Zusatz „(Ü-Blatt)“ (Metadatum ue_verweise).

Aufruf (Repo-Wurzel):
  python3 tools/individuelle_uebung.py --plan <blatt.md>   je Teil eine Zeile „<teil> <exportname> <metadatei|-> <fassungen …>“
                                                           (für tools/export.sh; Ü-Teil ohne individuelle Übung: ohne Fassungen)
  python3 tools/individuelle_uebung.py --liste             alle Blätter mit individueller Übung und deren Aufgaben
Deterministisch, ohne KI.
"""
from __future__ import annotations

import functools
import hashlib
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_nummern  # noqa: E402

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
CACHE = ROOT / "export" / ".cache" / "uebung"
UE_TITEL = "Individuelle Übung"   # wie pruefe_verweise.UE_TITEL und filter/arbeitsblatt.lua
ZUSATZ = "-Ü"              # an der Kennung des Ü-Blatts (Randfeld „QGK-UV01-AB03-Ü“; Dateien „-UE“)
TEILE = ("haupt", "uebung")
STANDARD = {
    "verweis": "kursverlauf",
    "text": "Die Blätter für die individuelle Übung liegen im Kursverlauf.",
    "link_muster": "",
    "todo": "",
    "zusatz": "Ü-Blatt",
    "selbsteinschaetzung": "gedruckt",     # gedruckt: Ampel-Tabelle auf dem Blatt | online: nur QR-Code (tools/selbstcheck.py)
    "loesung_nach": "10",                 # Kurztest-Seite: Lösung erst so viele Minuten nach den Aufgaben zeigen, 0 = sofort
}


def sperre_minuten(root: Path = ROOT) -> int:
    """Minuten, bis die Kurztest-Seite die Lösung zeigt."""
    return int(konfig(root)["loesung_nach"])


def konfig(root: Path = ROOT) -> dict:
    """Abschnitt `individuelle_uebung` aus schule/schule.yaml, ergänzt um die Standardwerte; „{domain}“ in `link_muster`
    wird durch die Domain des Fachs ersetzt (fach.yaml)."""
    f = root / "schule" / "schule.yaml"
    daten = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.is_file() else {}
    k = daten.get("individuelle_uebung") or {}
    erg = {**STANDARD, **{x: ("" if v is None else str(v)) for x, v in k.items()}}
    if erg["verweis"] not in ("kursverlauf", "link"):
        raise ValueError(f"schule/schule.yaml: individuelle_uebung.verweis „{erg['verweis']}“ (kursverlauf | link)")
    if erg["selbsteinschaetzung"] not in ("gedruckt", "online"):
        raise ValueError(f"schule/schule.yaml: individuelle_uebung.selbsteinschaetzung „{erg['selbsteinschaetzung']}“ (gedruckt | online)")
    if not erg["loesung_nach"].isdigit():
        raise ValueError(f"schule/schule.yaml: individuelle_uebung.loesung_nach „{erg['loesung_nach']}“ (ganze Minuten, 0 = sofort)")
    if "{domain}" in erg["link_muster"]:
        import fach
        erg["link_muster"] = erg["link_muster"].replace("{domain}", fach.domain())
    return erg


def _kann_uebung(text: str) -> bool:
    return "individuell" in text.lower()


@functools.lru_cache(maxsize=None)
def _analyse(pfad_s: str, root_s: str, schluessel: str):
    import pruefe_verweise
    return pruefe_verweise.Blatt(Path(pfad_s), Path(root_s))


def analyse(pfad: Path, root: Path = ROOT):
    """pruefe_verweise.Blatt des Blatts (Aufgaben, Teile der individuellen Übung) oder None, wenn das Blatt sicher keine hat."""
    pfad = Path(pfad).resolve()
    text = ab_nummern.quelltext(pfad, root)
    if not _kann_uebung(text):
        return None
    return _analyse(str(pfad), str(Path(root).resolve()), hashlib.sha256(text.encode()).hexdigest())


def hat_uebung(pfad: Path, root: Path = ROOT) -> bool:
    b = analyse(pfad, root)
    return bool(b and b.hat_ue)


def hat_ampel(pfad: Path, root: Path = ROOT) -> bool:
    """Selbsteinschätzung zum Ankreuzen (Kompetenzcheck mit ampel=) auf dem Blatt."""
    return re.search(r"^:{3,}\s*\{[^}\n]*\.kompetenzcheck[^}\n]*\bampel=", ab_nummern.quelltext(Path(pfad), root), re.M) is not None


def fassungen(pfad: Path, teil: str = "haupt", root: Path = ROOT) -> list[str]:
    """Fassungen eines Teils. Hauptblatt: Schüler, Lösung und Lehrkraft (mit ::: lehrkraft außerhalb der individuellen Übung
    oder mit dem ToDo der Konfiguration), außer der YAML-Kopf nennt `fassungen:`; Ü-Blatt: Schüler, Lösung, Lehrkraft nur mit ::: lehrkraft darin, ohne Teile keine."""
    import dokumente
    if teil == "haupt":
        # YAML-Kopf `fassungen: [schueler]` (z. B. Rückgabefassung des Erwartungshorizonts, tools/klausur_bauen.py): nur diese
        _, kopf, _ = _kopf_ab(Path(pfad), root)
        nur = kopf.get("fassungen")
        if isinstance(nur, list) and nur and all(f in ("schueler", "loesung", "lehrkraft") for f in nur):
            return [f for f in ("schueler", "loesung", "lehrkraft") if f in nur]
    b = analyse(pfad, root)
    if teil == "uebung":
        if not (b and b.hat_ue):
            return []
        return ["schueler", "loesung"] + (["lehrkraft"] if b.lehrkraft_ue else [])
    if not (b and b.hat_ue):
        lk = dokumente.hat_lehrkraft(Path(pfad))
    else:
        lk = b.lehrkraft_haupt or bool(konfig(root)["todo"].strip())
    return ["schueler", "loesung"] + (["lehrkraft"] if lk else [])


def _liste(nummern) -> str:
    return ",".join(str(n) for n in sorted(nummern))


def _kopf_ab(pfad: Path, root: Path) -> tuple[str, dict, str]:
    text = ab_nummern.quelltext(pfad, root)
    kopf = ab_nummern.kopf_aus(text)
    return re.sub(r"\s+", " ", str(kopf.get("ab") or "")).strip(), kopf, text


def _eintraege(pfade: tuple, root_s: str) -> tuple:
    """(pfad, ab, kennung, Aufgaben, G-Aufgaben) der Blätter mit individueller Übung unter den Pfaden."""
    import dokumente
    root = Path(root_s)
    zeilen = []
    for p in pfade:
        p = Path(p)
        ab, kopf, text = _kopf_ab(p, root)
        if not _kann_uebung(text):
            continue
        b = analyse(p, root)
        if b and (b.ue_aufgaben or b.ue_gemeinsam):
            zeilen.append((str(p), ab, dokumente.kennung(ab, kopf.get("uv")) if ab else "",
                           _liste(b.ue_aufgaben), _liste(b.ue_gemeinsam)))
    return tuple(zeilen)


def _stand(pfade) -> tuple:
    return tuple((str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in pfade)


@functools.lru_cache(maxsize=8)
def _tabelle(root_s: str, stand: tuple) -> tuple:
    """Alle Blätter mit individueller Übung unter blaetter/ (für Verweise in der Langform mit Kennung)."""
    return _eintraege(tuple(p for p, _, _ in stand), root_s)


def tabelle(root: Path = ROOT) -> tuple:
    root = Path(root).resolve()
    return _tabelle(str(root), _stand(sorted((root / "blaetter").rglob("*.md"))))


def ue_verweise(pfad: Path, root: Path = ROOT) -> list[str]:
    """Einträge „<Blatt>|<Aufgaben>|<G-Aufgaben>“ für den Filter: Kurzform („AB 03“) für Blätter desselben Ordners (wenn dort
    eindeutig), Langform (Kennung) für Blätter unter blaetter/, deren Kennung im Text vorkommt."""
    pfad = Path(pfad).resolve()
    root = Path(root).resolve()
    text = ab_nummern.quelltext(pfad, root)
    geschwister = sorted(pfad.parent.glob("*.md"))
    abs_ordner = [_kopf_ab(p, root)[0] for p in geschwister]
    erg = []
    for _, ab, _, a, g in _eintraege(tuple(str(p) for p in geschwister), str(root)):
        if ab and abs_ordner.count(ab) == 1:
            erg.append(f"{ab}|{a}|{g}")
    for _, ab, kennung, a, g in tabelle(root):
        if kennung and kennung != ab and re.search(rf"(?<![\w-]){re.escape(kennung)}(?![\w-])", text):
            erg.append(f"{kennung}|{a}|{g}")
    return sorted(set(erg))


def qr_datei(url: str) -> Path:
    """QR-Code (SVG, wie tools/qr.py) für den Link im Kasten; liegt im Zwischenspeicher export/.cache/uebung/."""
    import segno
    CACHE.mkdir(parents=True, exist_ok=True)
    ziel = CACHE / f"qr_{hashlib.sha256(url.encode()).hexdigest()[:16]}.svg"
    if not ziel.exists():
        qr = segno.make(url, error="m", boost_error=False, micro=False)
        qr.save(str(ziel), kind="svg", scale=1, border=4, xmldecl=False, svgns=True, title=url, dark="#000", light="#fff")
    return ziel


def metadaten(pfad: Path, teil: str, root: Path = ROOT) -> dict:
    """Metadaten für filter/arbeitsblatt.lua (ohne blatt_teil, das setzt der Aufruf mit -M)."""
    import dokumente
    k = konfig(root)
    m = {"ue_verweise": ue_verweise(pfad, root), "uebung_text": k["text"], "uebung_zusatz": k["zusatz"]}
    if teil == "haupt" and (hat_uebung(pfad, root) or (k["selbsteinschaetzung"] == "online" and hat_ampel(pfad, root))):
        if k["todo"].strip() and hat_uebung(pfad, root):
            m["uebung_todo"] = k["todo"].strip()
        if k["verweis"] == "link" and k["link_muster"].strip():
            url = k["link_muster"].strip().replace("{name}", dokumente.exportname_datei(pfad, "uebung"))
            if "{kurz}" in url:            # Kurzpfad aus veroeffentlichung/kurzlinks.yaml (tools/kurzlinks.py)
                import kurzlinks
                code = kurzlinks.code_von(pfad, root)
                url = url.replace("{kurz}", code) if code else ""
            if url:
                m["uebung_link"] = url
                m["uebung_qr"] = str(qr_datei(url))
                if k["selbsteinschaetzung"] == "online":
                    m["uebung_selbstcheck"] = "online"
    try:                           # QR-Codes der AR-Modelle (::: {.ar-modell modell=…}), Fachwerkzeug tools/ar_modelle.py
        import ar_modelle          # im Fach-Repo (z. B. Chemie); ohne: keine AR-Modelle
    except ImportError:
        return m
    m.update(ar_modelle.metadaten(pfad.read_text(encoding="utf-8"), root))
    return m


def metadaten_text(pfad: Path, teil: str, root: Path = ROOT) -> str:
    return yaml.safe_dump(metadaten(pfad, teil, root), allow_unicode=True, sort_keys=True)


def metadatei(pfad: Path, teil: str, root: Path = ROOT) -> Path:
    """YAML-Datei mit den Metadaten (für pandoc --metadata-file), im Zwischenspeicher."""
    text = metadaten_text(pfad, teil, root)
    CACHE.mkdir(parents=True, exist_ok=True)
    ziel = CACHE / f"meta_{hashlib.sha256(text.encode()).hexdigest()[:16]}.yaml"
    if not ziel.exists():
        ziel.write_text(text, encoding="utf-8")
    return ziel


def plan(pfad: Path, root: Path = ROOT) -> list[str]:
    import dokumente
    zeilen = []
    for teil in TEILE:
        fs = fassungen(pfad, teil, root)
        meta = str(metadatei(pfad, teil, root)) if fs else "-"
        zeilen.append(" ".join([teil, dokumente.exportname_datei(pfad, teil), meta, *fs]))
    return zeilen


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "--plan":
        for z in plan(Path(argv[1])):
            print(z)
        return 0
    if argv == ["--liste"]:
        zeilen = tabelle(ROOT)
        for p, ab, kennung, a, g in zeilen:
            print(f"{Path(p).relative_to(ROOT).as_posix()}  {kennung or ab}  Aufgaben {a or '-'}" + (f", G {g}" if g else ""))
        print(f"{len(zeilen)} Blätter mit individueller Übung")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
