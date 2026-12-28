"""Aufgabenpool: Dateien lesen und zerlegen (docs/datenformate.md, Abschnitt 9).

Gemeinsame Grundlage von tools/pruefe_pool.py (Prüfung), tools/klausur_bauen.py (Klausur
zusammenstellen) und tools/website.py (Übersichtsseite). Deterministisch, ohne KI.

Aufbau des Pools:
  <pool>/<uv-id>/<aufgaben-id>.md     eine Aufgabe (YAML-Kopf + Aufgabentext + Erwartungshorizont)
  <pool>/material/<material-id>.md    Material, von mehreren Aufgaben nutzbar (Abbildungen daneben)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

import yaml

import fach

from pfade import KERN, ROOT  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo

ID_MUSTER = re.compile(r"^[a-z0-9][a-z0-9-]*$")
MAT_PLATZHALTER = re.compile(r"\{\{M:([^}\s]+)\}\}")
PUNKTE_SPAN = re.compile(r"\[(\d+(?:[.,]5)?)\]\{\.punkte\}")
TEIL_ZEILE = re.compile(r"^ {0,3}([a-z])\)\s")
EH_START = re.compile(r"^:{3,}\s*(?:erwartungshorizont|\{\s*\.erwartungshorizont[^}]*\})\s*$")
DIV_ENDE = re.compile(r"^:{3,}\s*$")
DIV_START = re.compile(r"^:{3,}\s*[^:\s]")

# Kennzeichen „nicht (mehr) Teil des KLP“ (Kopfschlüssel `klp`, Begründung in `klp_hinweis`):
# `ausserhalb` = Stoff gehört nicht (oder nicht mehr) zum Kernlehrplan der Stufe (z. B. Vertiefung,
# in den Leistungskurs gewandert, durch eine Novelle entfallen). Fehlt `klp`, gehört die Aufgabe zum KLP.
KLP_WERTE = ("ausserhalb",)
KLP_AUSSERHALB = "ausserhalb"


# ---------------------------------------------------------------- Hilfsfunktionen

def lies_markdown(pfad: Path) -> tuple[dict, str]:
    """YAML-Kopf und Text. Wirft ValueError, wenn der Kopf fehlt oder nicht lesbar ist."""
    text = pfad.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not m:
        raise ValueError("YAML-Kopf fehlt (Datei muss mit --- beginnen)")
    try:
        kopf = yaml.safe_load(m.group(1)) or {}
    except (yaml.YAMLError, ValueError) as e:
        raise ValueError(f"YAML-Kopf nicht lesbar: {e}") from None
    if not isinstance(kopf, dict):
        raise ValueError("YAML-Kopf ist keine Zuordnung (Schlüssel: Wert)")
    return kopf, m.group(2)


def als_liste(v) -> list:
    if v is None:
        return []
    return list(v) if isinstance(v, (list, tuple)) else [v]


def zahl(text) -> Fraction | None:
    """„2“, „2,5“, 2.5 -> Fraction; nur ganze und halbe Werte, sonst None."""
    if isinstance(text, bool):
        return None
    if isinstance(text, (int, float)):
        f = Fraction(text).limit_denominator(4)
    else:
        s = str(text).strip().replace(",", ".")
        if not re.fullmatch(r"\d+(\.\d+)?", s):
            return None
        f = Fraction(s)
    return f if (f * 2).denominator == 1 else None


def fmt(f: Fraction | int | float) -> str:
    """Punkte deutsch: 2 · 2,5."""
    f = Fraction(f)
    if f.denominator == 1:
        return str(f.numerator)
    return f"{float(f):g}".replace(".", ",")


def norm(s: str) -> str:
    """Textvergleich mit dem KLP (wie tools/website.py): Leerraum, Anführungszeichen, Bindestriche."""
    s = str(s).replace("­", "").replace("–", "-").replace("„", '"').replace("“", '"')
    return re.sub(r"\s+", " ", s).strip().lower()


# ---------------------------------------------------------------- Erwartungshorizont und Teilaufgaben

@dataclass
class EhZeile:
    teil: str          # „a“, „b“ … oder „“ (Aufgabe ohne Teilaufgaben)
    text: str
    afb: str
    be: Fraction | None
    roh_be: str


def block_ende(zeilen: list[str], start: int) -> int:
    """Zeile, die den in Zeile `start` geöffneten :::-Block schließt (len(zeilen), wenn er offen bleibt). Geschachtelte Blöcke
    zählen mit: Ein `::: {.abbildung-todo}` im Erwartungshorizont beendet ihn nicht."""
    tiefe = 1
    for j in range(start + 1, len(zeilen)):
        z = zeilen[j].strip()
        if DIV_ENDE.match(z):
            tiefe -= 1
            if tiefe == 0:
                return j
        elif DIV_START.match(z):
            tiefe += 1
    return len(zeilen)


def erwartungshorizont(body: str) -> tuple[list[str], int, int]:
    """Zeilen des ersten ::: erwartungshorizont-Blocks, Anzahl der Blöcke, Startzeile (0-basiert, -1)."""
    zeilen = body.split("\n")
    bloecke, inhalt, start = 0, [], -1
    i = 0
    while i < len(zeilen):
        if EH_START.match(zeilen[i].strip()):
            bloecke += 1
            j = block_ende(zeilen, i)
            if bloecke == 1:
                inhalt, start = zeilen[i + 1:j], i
            i = j
        i += 1
    return inhalt, bloecke, start


def eh_tabelle(zeilen: list[str]) -> tuple[list[EhZeile], list[str]]:
    """Pipe-Tabelle im Erwartungshorizont: Spalten „Teil“ (optional), „AFB“ (optional), „BE“ (Pflicht),
    dazu eine Textspalte. Leere Teil-Zelle = gleiche Teilaufgabe wie die Zeile davor."""
    fehler: list[str] = []
    tab = [z.strip() for z in zeilen if z.strip().startswith("|")]
    if len(tab) < 3:
        return [], ["Erwartungshorizont ohne Tabelle (Spalten: Teil | Erwartete Leistung | AFB | BE)"]

    def zellen(z: str) -> list[str]:
        z = z.strip()
        if z.startswith("|"):
            z = z[1:]
        if z.endswith("|"):
            z = z[:-1]
        return [c.strip() for c in z.split("|")]

    kopf = [c.lower() for c in zellen(tab[0])]
    if "be" not in kopf:
        return [], ["Erwartungshorizont: Spalte „BE“ fehlt im Tabellenkopf"]
    i_be = kopf.index("be")
    i_teil = kopf.index("teil") if "teil" in kopf else None
    i_afb = kopf.index("afb") if "afb" in kopf else None
    i_text = next((i for i in range(len(kopf)) if i not in (i_be, i_teil, i_afb)), None)
    erg, teil = [], ""
    for z in tab[2:]:
        c = zellen(z)
        if len(c) != len(kopf):
            fehler.append(f"Erwartungshorizont: Zeile mit {len(c)} statt {len(kopf)} Spalten: {z[:60]}")
            continue
        if i_teil is not None and c[i_teil]:
            teil = c[i_teil].rstrip(")").strip().lower()
        roh = c[i_be]
        be = zahl(roh)
        if be is None:
            fehler.append(f"Erwartungshorizont: BE „{roh}“ ist keine ganze oder halbe Zahl")
        erg.append(EhZeile(teil, c[i_text] if i_text is not None else "",
                           c[i_afb].strip() if i_afb is not None else "", be, roh))
    return erg, fehler


def teilaufgaben(body: str) -> tuple[dict[str, Fraction], list[str]]:
    """BE je Teilaufgabe aus dem Aufgabentext ([2]{.punkte}); ohne a), b): Schlüssel „“.
    Der Erwartungshorizont zählt nicht mit."""
    _, _, start = erwartungshorizont(body)
    zeilen = body.split("\n")
    if start >= 0:
        # alles ab dem Erwartungshorizont abschneiden, außer Text nach dessen Ende
        zeilen = zeilen[:start] + zeilen[block_ende(zeilen, start) + 1:]
    fehler, punkte, teil = [], {}, ""
    for z in zeilen:
        m = TEIL_ZEILE.match(z)
        if m:
            teil = m.group(1)
            if teil in punkte:
                fehler.append(f"Teilaufgabe {teil}) kommt doppelt vor")
            punkte.setdefault(teil, Fraction(0))
        for p in PUNKTE_SPAN.findall(z):
            punkte[teil] = punkte.get(teil, Fraction(0)) + zahl(p)
    return punkte, fehler


def halbe_punkte(a) -> list[str]:
    """Stellen einer Aufgabe mit halben Punkten (0,5): Teile „a)“ aus Text und Erwartungshorizont,
    „Aufgabe“ bei ungeteilten Aufgaben, „be“, wenn nur die Gesamt-BE halb ist. Leer = nur ganze Punkte."""
    def halb(f) -> bool:
        return f is not None and Fraction(f).denominator != 1

    stellen: set[str] = set()
    teile, _ = teilaufgaben(a.body)
    stellen |= {(t + ")") if t else "Aufgabe" for t, v in teile.items() if halb(v)}
    zeilen, bloecke, _ = erwartungshorizont(a.body)
    if bloecke:
        eh, _ = eh_tabelle(zeilen)
        stellen |= {(z.teil + ")") if z.teil else "Aufgabe" for z in eh if halb(z.be)}
    if not stellen and halb(a.be):
        stellen.add("be")
    return sorted(stellen)


# ---------------------------------------------------------------- Pool laden

@dataclass
class Material:
    id: str
    pfad: Path
    meta: dict
    body: str

    @property
    def klp_ausserhalb(self) -> bool:
        return str(self.meta.get("klp", "")) == KLP_AUSSERHALB

    @property
    def klp_hinweis(self) -> str:
        return str(self.meta.get("klp_hinweis") or "").strip()


@dataclass
class Aufgabe:
    id: str
    pfad: Path
    meta: dict
    body: str
    be: Fraction | None = None
    uv: list = field(default_factory=list)
    material: list = field(default_factory=list)
    setzt_voraus: list = field(default_factory=list)
    familie: str = ""

    @property
    def afb(self) -> str:
        return str(self.meta.get("afb", ""))

    @property
    def ke(self) -> list[str]:
        return [str(k) for k in als_liste(self.meta.get("kompetenzerwartungen"))]

    @property
    def operatoren(self) -> list[str]:
        return [str(o) for o in als_liste(self.meta.get("operatoren"))]

    @property
    def verwendet(self) -> list[str]:
        return [str(v) for v in als_liste(self.meta.get("verwendet"))]

    @property
    def status(self) -> str:
        return str(self.meta.get("status", ""))

    @property
    def klp_ausserhalb(self) -> bool:
        """`klp: ausserhalb`: nicht (mehr) Teil des KLP der Stufe (Begründung: `klp_hinweis`)."""
        return str(self.meta.get("klp", "")) == KLP_AUSSERHALB

    @property
    def klp_hinweis(self) -> str:
        return str(self.meta.get("klp_hinweis") or "").strip()

    @property
    def kontext(self) -> str:
        """Schlagwort des Aufgabenkontexts (`kontext:`); ein Bauplan-Abschnitt kann darauf einschränken."""
        return str(self.meta.get("kontext") or "")


@dataclass
class Pool:
    wurzel: Path
    aufgaben: dict = field(default_factory=dict)     # id -> Aufgabe
    material: dict = field(default_factory=dict)     # id -> Material
    ladefehler: list = field(default_factory=list)   # (pfad, text)
    doppelt: list = field(default_factory=list)      # (id, pfad, erster pfad)


def aufgaben_dateien(wurzel: Path) -> list[Path]:
    """Aufgabendateien: <pool>/<uv-id>/*.md (ohne material/ und Unterordner wie baupläne/)."""
    if not wurzel.is_dir():
        return []
    erg = []
    for d in sorted(p for p in wurzel.iterdir() if p.is_dir()):
        if d.name in ("material", "bauplaene", "notenschluessel") or not ID_MUSTER.match(d.name):
            continue
        erg += sorted(d.glob("*.md"))
    return erg


def lade_pool(wurzel: Path) -> Pool:
    pool = Pool(wurzel)
    for p in sorted((wurzel / "material").glob("*.md")) if (wurzel / "material").is_dir() else []:
        try:
            meta, body = lies_markdown(p)
        except ValueError as e:
            pool.ladefehler.append((p, str(e)))
            continue
        mid = str(meta.get("id", p.stem))
        pool.material[mid] = Material(mid, p, meta, body)
    for p in aufgaben_dateien(wurzel):
        try:
            meta, body = lies_markdown(p)
        except ValueError as e:
            pool.ladefehler.append((p, str(e)))
            continue
        aid = str(meta.get("id", p.stem))
        if aid in pool.aufgaben:
            pool.doppelt.append((aid, p, pool.aufgaben[aid].pfad))
            continue
        a = Aufgabe(aid, p, meta, body)
        a.be = zahl(meta.get("be")) if meta.get("be") is not None else None
        a.uv = [str(u) for u in als_liste(meta.get("uv"))]
        a.material = [str(m) for m in als_liste(meta.get("material"))]
        a.setzt_voraus = [str(s) for s in als_liste(meta.get("setzt_voraus"))]
        a.familie = str(meta.get("familie") or "")
        pool.aufgaben[aid] = a
    return pool


# ---------------------------------------------------------------- Pool-Zusatzdateien

def suche_pooldatei(pool_wurzel: Path, rel: str) -> Path | None:
    """`<pool>/<rel>`, sonst `pool/<rel>` des Repos (Beispielpools erben so die Standarddateien)."""
    for basis in (pool_wurzel, ROOT / "pool"):
        if (basis / rel).is_file():
            return basis / rel
    return None


# ---------------------------------------------------------------- Lehrplan

def lade_stufen() -> dict:
    """UV-IDs aus lehrplan/stufen.yaml: „q2-gk-08“ -> {stufe, nr, datei, titel, klp, bereich}."""
    cfg = yaml.safe_load((ROOT / "lehrplan" / "stufen.yaml").read_text(encoding="utf-8"))
    erg = {}
    for s in cfg.get("stufen", []):
        for u in s.get("uv", []) or []:
            uid = f"{s['id']}-{int(u['nr']):02d}"
            titel = u.get("titel", "")
            ke = []
            if u.get("datei") and (ROOT / u["datei"]).exists():
                meta, _ = lies_markdown(ROOT / u["datei"])
                titel = str(meta.get("titel", titel))
                ke = [str(k) for k in als_liste(meta.get("kompetenzerwartungen"))]
            erg[uid] = {"stufe": s["id"], "stufe_name": s.get("name", s["id"]), "nr": int(u["nr"]),
                        "datei": u.get("datei"), "titel": titel or "noch nicht erfasst",
                        "klp": s.get("klp"), "bereich": s.get("bereich", ""), "ke": ke}
    return erg


def klp_texte(klp_pfad: str) -> dict[str, str]:
    """Normierter Wortlaut -> Originaltext aller Kompetenzerwartungen eines KLP (konkretisierte
    Erwartungen der Inhaltsfelder und übergeordnete Erwartungen `kompetenzen`)."""
    daten = yaml.safe_load((ROOT / klp_pfad).read_text(encoding="utf-8"))
    erg = {}
    for ab in daten.get("abschnitte", []) or []:
        for k in ab.get("kompetenzen", []) or []:
            if k.get("text"):
                erg[norm(k["text"])] = k["text"]
        for f in ab.get("inhaltsfelder", []) or []:
            for k in f.get("kompetenzerwartungen", []) or []:
                if k.get("text"):
                    erg[norm(k["text"])] = k["text"]
    return erg


def operatoren_liste() -> list[str]:
    """Einzelne Operatoren aus der Operatorenliste des Fachs (fach.yaml, z. B. operatoren/chemie.yaml;
    „angeben, nennen“ -> angeben, nennen)."""
    erg = []
    for o in fach.operatoren():
        name = str(o["name"])
        erg.append(name)
        erg += [t.strip() for t in name.split(",") if t.strip() != name]
    return erg


def zu_vermeiden() -> list[str]:
    """Verben, die docs/sprachregeln.md vermeiden lässt („Vermeiden, wo ein Operator passt: …“).
    Die Operatorenliste selbst kennt keine solche Angabe."""
    text = (ROOT / "docs" / "sprachregeln.md").read_text(encoding="utf-8")
    m = re.search(r"Vermeiden, wo ein Operator passt:\s*(.*?)(?:\n\S|\n\n|$)", text, re.S)
    if not m:
        return []
    teil = re.sub(r"\([^)]*\)", "", m.group(1).replace("\n", " "))
    return [w.strip(" .") for w in teil.split(",") if w.strip(" .")]
