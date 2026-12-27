"""Prüft Stundendateien aller Unterrichtsvorhaben: YAML, Felder, Zeiten, KE-Wortlaut, Operatoren, Filter.

Aufruf:
  python3 tools/pruefe_ustd.py .                       alle UV unter unterrichtsvorhaben/
  python3 tools/pruefe_ustd.py . --uv unterrichtsvorhaben/q1/gk_uv01_reiniger.md   nur ein UV

Zu jeder UV-Datei `<kurs>_uvNN_<thema>.md` gehören die Stundendateien
`<kurs>_uvNN/std*.md` (Ordnerregel wie `lade_daten` in tools/website.py).
Exit-Code 1 bei Fehlern; Warnungen führen nicht zum Abbruch. WARNUNG, wenn `hausaufgabe:` die individuelle Übung
(eigenes Ü-Blatt, tools/individuelle_uebung.py) ohne „freiwillig“ nennt: sie ist in allen Stufen freiwillig (Lehrkraft 06.12.2026).
"""
import argparse, pathlib, re, shutil, subprocess, sys, yaml

import fach
import stundenstatus
import verlaufsplan

FELDER = ["uv", "stunden", "titel", "leitfrage", "kompetenzerwartungen", "lernziele",
          "material", "versuche", "hausaufgabe"]
# Felder, die in Entwürfen (hinweis mit „Entwurf“/„Annahme“) leer sein dürfen
ENTWURF_LEER = {"material", "versuche"}
TEST_LEER = {"material", "versuche"}      # leer erlaubt in Stunden mit `tests:`
STUNDEN_MUSTER = re.compile(r"^(\d+)(?:–(\d+))?$")
FEHLT_MUSTER = re.compile(r"nicht im Repo|^kein Material|^Noch kein Material im Repo", re.I)
# Herkunftsverweis „<sammlung>/<12 Hex> Dateiname“ (Material aus der Sammlung, Rohdatei liegt nicht im Repo)
HERKUNFT_MUSTER = re.compile(r"^([a-z0-9_-]+)/([0-9a-f]{12})(?:\s|$)")
MIN_PRO_STUNDE = 45


_HERKUNFT_IDS = {}
_PERSONEN = {}


def personen_namen(root):
    """Namen der Positivliste herkunft/personen.yaml (für freigegeben_von); leer, wenn die Datei fehlt."""
    if root not in _PERSONEN:
        f = root / "herkunft" / "personen.yaml"
        daten = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.is_file() else {}
        _PERSONEN[root] = {str(p.get("name")) for p in daten.get("personen") or [] if p.get("name")}
    return _PERSONEN[root]


def herkunft_ids(root):
    """Alle Datei-IDs aus herkunft/*.yaml (einmal gelesen, je Wurzel)."""
    if root not in _HERKUNFT_IDS:
        ids = {}
        for f in sorted((root / "herkunft").glob("*.yaml")):
            if f.name in ("ausschluss.yaml", "personen.yaml", "generische_namen.yaml"):
                continue
            daten = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
            for e in daten.get("dateien") or []:
                ids.setdefault(str(e.get("id")), f.stem)
        _HERKUNFT_IDS[root] = ids
    return _HERKUNFT_IDS[root]


def kopf_lesen(pfad):
    """Liefert (YAML-Kopf als dict, Text) oder wirft ValueError."""
    text = pfad.read_text(encoding="utf-8")
    teile = text.split("---", 2)
    if not text.startswith("---") or len(teile) < 3:
        raise ValueError("kein YAML-Kopf")
    kopf = yaml.safe_load(teile[1])
    if not isinstance(kopf, dict):
        raise ValueError("YAML-Kopf ist kein Mapping")
    return kopf, text


def stundenordner(uv_pfad):
    """Stundenordner `<kurs>_uvNN/` neben der UV-Datei (ohne Thema)."""
    m = re.match(r"(.*?uv\d+)", uv_pfad.stem)
    return uv_pfad.parent / (m.group(1) if m else uv_pfad.stem)


def verben_laden(root):
    ops = fach.operatoren(root / fach.operatoren_rel())
    verben = set()
    for o in ops:
        for v in o["name"].split(","):
            verben.add(v.strip().split()[-1])
    return verben


KEINE_HA = re.compile(r"^\s*keine\b", re.I)
INDIV = re.compile(r"individuelle[n]? Übung|Ü-Blatt|indiv\. Übung", re.I)
FREIWILLIG = re.compile(r"freiwillig", re.I)


def ha_verboten_uv(root):
    """UV-Dateien (relativ), deren Bereich laut schule/schule.yaml keine Hausaufgaben hat (Schulregel `hausaufgaben`,
    Fach = Name der Operatorenliste in operatoren/)."""
    try:
        schule = yaml.safe_load((root / "schule/schule.yaml").read_text(encoding="utf-8")) or {}
        stufen = yaml.safe_load((root / "lehrplan/stufen.yaml").read_text(encoding="utf-8")) or {}
    except FileNotFoundError:
        return set()
    faecher = {p.stem for p in (root / "operatoren").glob("*.yaml")}
    bereiche = {r.get("bereich") for r in schule.get("hausaufgaben") or []
                if r.get("erlaubt") is False and str(r.get("fach", "")).lower() in faecher}
    return {uv.get("datei") for st in stufen.get("stufen") or [] if st.get("bereich") in bereiche for uv in st.get("uv") or []}


def ist_entwurf(kopf):
    h = str(kopf.get("hinweis") or "")
    return "Entwurf" in h or "Annahme" in h


def pruefe_stunde(root, uv_pfad, uv_kopf, f, verben, pandoc, fehler, warn, mehrfach=frozenset()):
    """Prüft eine Stundendatei. Gibt (von, bis) zurück oder None."""
    def F(msg): fehler.append(f"{f.relative_to(root)}: {msg}")
    def W(msg): warn.append(f"{f.relative_to(root)}: {msg}")
    try:
        kopf, text = kopf_lesen(f)
    except Exception as e:  # YAML-Fehler, fehlender Kopf
        F(f"YAML-Kopf nicht lesbar ({e})")
        return None
    entwurf = ist_entwurf(kopf)
    # UV ohne Kompetenzerwartungen (laut SiLP, z. B. UV 7.0, UV 10.0): leere Liste in der Stunde erlaubt (Lehrkraft 04.12.2026)
    uv_ohne_ke = not (uv_kopf.get("kompetenzerwartungen") or [])
    for k in FELDER:
        if k == "kompetenzerwartungen" and uv_ohne_ke and kopf.get(k) in (None, []) and k in kopf:
            continue
        if k not in kopf or kopf[k] in (None, "", []):
            if k in TEST_LEER and stundenstatus.tests(kopf):
                continue                        # Teststunde: Test aus dem Pool statt Blatt
            if entwurf and k in ENTWURF_LEER:
                W(f"Feld {k} leer (Entwurf)")
            else:
                F(f"Feld {k} fehlt oder ist leer")
    rel_uv = uv_pfad.relative_to(root).as_posix()
    if kopf.get("uv") != rel_uv:
        F(f"uv: {kopf.get('uv')!r} statt {rel_uv!r}")
    if rel_uv in ha_verboten_uv(root) and not KEINE_HA.match(str(kopf.get("hausaufgabe") or "")):
        F(f"hausaufgabe: {kopf.get('hausaufgabe')!r}; in diesem Bereich keine Hausaufgaben (Schulregel, schule/schule.yaml): "
          "\"keine (Sek I, Schulregel)\"")
    # Individuelle Übung (eigenes Blatt, Lehrkraft 06.12.2026): nie Pflicht- oder Hausaufgabe, in allen Stufen freiwillig
    ha = str(kopf.get("hausaufgabe") or "")
    if INDIV.search(ha) and not FREIWILLIG.search(ha):
        W("hausaufgabe nennt die individuelle Übung als Auftrag; sie ist freiwillig (eigenes Blatt, liegt im Kursverlauf) "
          "und keine Hausaufgabe: weglassen oder ausdrücklich „freiwillig“ schreiben")
    # Kompetenzerwartungen wörtlich in der UV-Liste
    ke_uv = set(uv_kopf.get("kompetenzerwartungen") or [])
    for ke in kopf.get("kompetenzerwartungen") or []:
        if ke not in ke_uv:
            F(f"KE nicht wörtlich im UV: {ke}")
    # Lernziele
    lz = kopf.get("lernziele") or []
    if lz and not 3 <= len(lz) <= 6:
        F(f"Anzahl Lernziele {len(lz)} (erwartet 3 bis 6)")
    for z in lz:
        if z.rstrip(".").split()[-1] not in verben:
            F(f"Operator? {z}")
    # Material: Pfad existiert oder ausdrücklich als fehlend gekennzeichnet
    hat_material = False
    for mat in kopf.get("material") or []:
        mat = str(mat)
        if (root / mat).is_file():
            hat_material = True
            continue
        mh = HERKUNFT_MUSTER.match(mat)
        if mh:
            # aufgelöst wird über die ID in allen herkunft/*.yaml (die Sammlung ist nur ein Hinweis)
            if not herkunft_ids(root).get(mh.group(2)):
                F(f"Herkunftsverweis nicht auflösbar (ID {mh.group(2)} in keinem herkunft/*.yaml): {mat}")
            continue
        if not FEHLT_MUSTER.search(mat):
            F(f"Material weder vorhanden noch als „nicht im Repo“ gekennzeichnet: {mat}")
    # Tests aus dem Aufgabenpool (Teststunde): gelten als Material
    fehler_tests = stundenstatus.pruefe_tests(kopf, root)
    for x in fehler_tests:
        F(x)
    hat_material = hat_material or bool(kopf.get("tests") and not fehler_tests)
    # Kandidaten (nur für den lokalen Agenten): Liste von Texten
    kand = kopf.get("kandidaten")
    if "kandidaten" in kopf and (not isinstance(kand, list) or not all(isinstance(k, str) and k.strip() for k in kand)):
        F("kandidaten: Liste von Texten erwartet")
    # Status der Stunde (tools/stundenstatus.py): Werte, Freigabe, erprobt
    m_v = re.search(r"^## Verlauf\s*\n(.*?)(?=^## |\Z)", text.split("---", 2)[2], re.S | re.M)
    fe, wa = stundenstatus.pruefe(kopf, hat_material, m_v.group(1) if m_v else "", personen_namen(root))
    for x in fe:
        F(x)
    for x in wa:
        W(x)
    # Stunden
    bereich = None
    m = STUNDEN_MUSTER.match(str(kopf.get("stunden", "")).strip())
    if not m:
        F(f"stunden {kopf.get('stunden')!r} entspricht nicht dem Muster „N“ oder „N–M“")
    else:
        von = int(m.group(1))
        bis = int(m.group(2) or von)
        if bis < von:
            F(f"stunden {kopf.get('stunden')!r}: Ende vor Anfang")
        else:
            bereich = (von, bis)
    # Verlaufsplan aus den Blättern (Feld verlaufsplan:, tools/verlaufsplan.py; Lehrkraft 08.12.2026)
    blatt_metas = []
    for mat in kopf.get("material") or []:
        mp = root / str(mat)
        if mp.is_file() and mp.suffix == ".md" and str(mat).startswith("blaetter/"):
            try:
                bk, btext = kopf_lesen(mp)
                blatt_metas.append((str(mat), bk))
                if len(re.findall(r"^verlaufsplan:", btext.split("---", 2)[1], re.M)) > 1:
                    F(f"{mat}: verlaufsplan doppelt im YAML-Kopf (nur der letzte gilt)")
            except Exception:
                pass
    ab_plan = False
    if blatt_metas and bereich:
        ohne = [m for m, k in blatt_metas if verlaufsplan.summe(k) is None]
        if ohne:
            W("Blatt ohne gültigen verlaufsplan: " + ", ".join(ohne))
        else:
            ab_plan = True
            sp = verlaufsplan.stundenplan([k for _, k in blatt_metas], bereich[1] - bereich[0] + 1, root,
                                          mehrfach=len(blatt_metas) == 1 and blatt_metas[0][0] in mehrfach)
            if sp["warnung"]:
                W(sp["warnung"])
            if sp["warnung_selbst"]:
                W(sp["warnung_selbst"])
    # Verlauf und Zeiten (alte Stundenplanung; entfällt, sobald alle Blätter einen Verlaufsplan haben)
    zeiten = re.findall(r"^\|[^|]+\|\s*(\d+) min\s*\|", text, re.M)
    if ab_plan:
        pass
    elif not zeiten:
        (W if entwurf else F)("Verlauf ohne Zeitangaben")
    elif bereich:
        soll = (bereich[1] - bereich[0] + 1) * MIN_PRO_STUNDE
        s = sum(map(int, zeiten))
        if s != soll:
            (W if entwurf else F)(f"Verlaufszeit {s} min statt {soll} min")
    # Pandoc mit den Fachfiltern (fach.yaml, z. B. mhchem)
    if pandoc:
        ff = [a if a == "--lua-filter" else str(root / a) for a in fach.filter_argumente(relativ=True)]
        r = subprocess.run(["pandoc", str(f), *ff, "-t", "html"],
                           capture_output=True, text=True)
        if r.stderr.strip() or r.returncode:
            F(f"PANDOC: {r.stderr.strip()}")
    return bereich


def pruefe(root, nur_uv=None, pandoc=True):
    """Liefert (fehler, warnungen, anzahl_stundendateien)."""
    root = pathlib.Path(root).resolve()
    fehler, warn = [], []
    verben = verben_laden(root)
    if nur_uv:
        if not (root / nur_uv).is_file():
            return [f"UV-Datei nicht gefunden: {nur_uv}"], warn, 0
        kandidaten = [root / nur_uv]
    else:
        kandidaten = sorted((root / "unterrichtsvorhaben").rglob("*.md"))
    anzahl = 0
    bekannte_ordner = set()
    for uv_pfad in kandidaten:
        ordner = stundenordner(uv_pfad)
        bekannte_ordner.add(ordner)
        dateien = sorted(ordner.glob("std*.md")) if ordner.is_dir() and not uv_pfad.name.startswith("std") else []
        if not dateien:
            continue
        try:
            uv_kopf, _ = kopf_lesen(uv_pfad)
        except Exception as e:
            fehler.append(f"{uv_pfad.relative_to(root)}: YAML-Kopf nicht lesbar ({e})")
            continue
        belegt = []  # (von, bis, Datei)
        zaehler = {}
        for f in dateien:
            try:
                for mat in kopf_lesen(f)[0].get("material") or []:
                    zaehler[str(mat)] = zaehler.get(str(mat), 0) + 1
            except Exception:
                pass
        mehrfach = frozenset(m for m, n in zaehler.items() if n > 1)
        for f in dateien:
            anzahl += 1
            b = pruefe_stunde(root, uv_pfad, uv_kopf, f, verben, pandoc, fehler, warn, mehrfach)
            if b:
                belegt.append((b[0], b[1], f))
        # doppelte und überlappende Stundenbereiche
        for i, (v1, b1, f1) in enumerate(belegt):
            for v2, b2, f2 in belegt[i + 1:]:
                if (v1, b1) == (v2, b2):
                    fehler.append(f"{f2.relative_to(root)}: Stundenbereich {v2}–{b2} doppelt (auch {f1.name})")
                elif v1 <= b2 and v2 <= b1:
                    fehler.append(f"{f2.relative_to(root)}: Stundenbereich {v2}–{b2} überlappt {v1}–{b1} ({f1.name})")
        # Material nicht doppelt in Stunden verplanen (Querverweise gehören in den Überblick)
        verwendet = {}
        for f in dateien:
            try:
                k, _ = kopf_lesen(f)
            except Exception:
                continue  # schon oben gemeldet
            for mat in k.get("material") or []:
                if (root / str(mat)).is_file():
                    verwendet.setdefault(str(mat), []).append(f)
        for mat, fs in verwendet.items():
            if len(fs) > 1:
                warn.append(f"{fs[-1].relative_to(root)}: Material {mat} auch in {fs[0].name} verplant; "
                            "in Überblick („Woher komme ich?“) verweisen statt unter material: listen")
        # Gesamtstunden gegen Zeitbedarf des UV (nur Warnung)
        soll = uv_kopf.get("zeitbedarf", uv_kopf.get("stunden"))
        if belegt and isinstance(soll, int):
            summe = sum(b - v + 1 for v, b, _ in belegt)
            if summe != soll:
                warn.append(f"{uv_pfad.relative_to(root)}: Stundendateien decken {summe} von {soll} Stunden")
    # Stundenordner ohne zugehörige UV-Datei (nur ohne Filter)
    if not nur_uv:
        for d in sorted((root / "unterrichtsvorhaben").glob("**/std*.md")):
            if d.parent not in bekannte_ordner:
                fehler.append(f"{d.relative_to(root)}: keine UV-Datei zum Ordner {d.parent.name}/")
    return fehler, warn, anzahl


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", help="Repo-Wurzel")
    ap.add_argument("--uv", help="nur diese UV-Datei prüfen (Pfad relativ zur Wurzel)")
    a = ap.parse_args(argv)
    fehler, warn, n = pruefe(a.root, a.uv, pandoc=shutil.which("pandoc") is not None)
    for w in warn:
        print("WARNUNG", w)
    for e in fehler:
        print("FEHLER", e)
    print(f"{n} Stundendateien, Fehler: {len(fehler)}, Warnungen: {len(warn)}")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
