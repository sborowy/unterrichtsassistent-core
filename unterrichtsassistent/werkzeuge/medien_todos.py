#!/usr/bin/env python3
"""Medien-Todos: vorgemerkte Medien (Videos, Animationen, Simulationen, eingebettete und interaktive Inhalte, Fotos,
Grafiken, Audio, Quellen) genau an der Einsatzstelle im Blatt.

Format und Ablauf: docs/medien/medien-todo.md (Regel der Lehrkraft 06.12. und 14.12.2026).
Ein Medien-Todo steht dort, wo das Medium eingesetzt werden soll, erscheint nur in der Lehrkraftfassung und enthält die
Vorschläge (höchstens drei). Die Lehrkraft gibt auf der Seite „Medien freigeben“ der internen Website frei
(tools/website.py, Seite medien.html): Der Knopf kopiert einen Prompt, den sie dem Assistenten schickt; der führt dann
`freigeben` aus.

Aufruf (Repo-Wurzel):
    python3 tools/medien_todos.py                    # Liste aller Medien-Todos (Markdown)
    python3 tools/medien_todos.py --json             # dieselbe Liste als JSON
    python3 tools/medien_todos.py --pruefe           # Format prüfen (CI): Pflichtangaben, Vorschläge, eindeutige id,
                                                      # Abgleich mit docs/medienwuensche.md
    python3 tools/medien_todos.py freigeben ID NR [NR …] [--datum JJJJ-MM-TT] [--haltepunkte "…"] [--notiz "…"]
        Vorschlag NR (bei Fotos auch mehrere) des Todos ID freigeben: Todo im Blatt durch einen Lehrkraft-Kasten mit dem Medium ersetzen,
        Eintrag in `referenzen:`, Zeile in docs/medienwuensche.md (falls `medienwunsch=`) und Link-Eintrag in
        docs/rechte/inventur.md (R23). Deterministisch, ohne KI und ohne Netz.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

from pfade import KERN, ROOT as WURZEL  # noqa: E402,F401  KERN = Paket, ROOT = Fach-Repo
ORDNER = ["blaetter"]
WUENSCHE = WURZEL / "docs" / "medienwuensche.md"
INVENTUR = WURZEL / "docs" / "rechte" / "inventur.md"

ARTEN = {          # art= im Todo -> (Anzeige, art in referenzen:); Medien im Allgemeinen (Lehrkraft 15.12.2026)
    "video": ("Video", "video"),
    "animation": ("Animation", "video"),
    "audio": ("Audio", "sonstiges"),                      # Podcast, Hörbeitrag
    "simulation": ("Simulation", "sonstiges"),            # z. B. PhET, virtuelles Labor
    "interaktiv": ("Interaktiver Inhalt", "sonstiges"),   # eingebettete Inhalte: H5P, LearningApps, Quiz, Lernspiel
    "modell": ("3D-Modell", "sonstiges"),                 # drehbares Molekül- oder Apparatemodell
    "foto": ("Foto", "kontext"),
    "grafik": ("Grafik", "kontext"),                      # Infografik, Karte, Schaubild aus fremder Quelle
    "quelle": ("Quelle", "quelle"),                       # Text, Datensatz, Webseite
}
BILDARTEN = ("foto", "grafik", "quelle")                  # bis zu sechs Vorschläge je Stelle
ZEITARTEN = ("video", "animation", "audio")               # Dauer Pflicht (auf YouTube)
LINKARTEN = ("video", "animation", "audio", "simulation", "interaktiv", "modell")   # Link-Eintrag in der Inventur (R23)
MAX_VORSCHLAEGE = 3              # je Stelle höchstens drei (docs/material-agent.md); Fotos, Grafiken, Quellen bis 6
MAX_VORSCHLAEGE_BILDER = 6
KOPF_RE = re.compile(r"^(:{3,})\s*\{([^}\n]*\.medien-todo(?:\s[^}\n]*)?)\}\s*$")
ENDE_RE = re.compile(r"^:{3,}\s*$")
ATTR_RE = re.compile(r'([A-Za-z_][\w-]*)=(?:"([^"]*)"|(\S+))')
VORSCHLAG_RE = re.compile(r"^(\d+)\.\s+<?(https?://[^\s>]+)>?\s*$")
FELD_RE = re.compile(r"^\s+(Titel|Kanal|Dauer|Hinweis):\s*(.*)$")
DAUER_RE = re.compile(r"^(\d{1,2}:)?\d{1,2}:\d{2}$")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
YT_RE = re.compile(r"^https://youtu\.be/[A-Za-z0-9_-]{11}(\?t=\d+)?$")


@dataclass
class Vorschlag:
    nr: int
    url: str
    titel: str
    kanal: str
    dauer: str
    hinweis: str


@dataclass
class Todo:
    datei: str                     # relativ zur Repo-Wurzel
    zeile: int                     # Zeile der Kopfzeile (ab 1)
    ende: int                      # Zeile der schließenden :::
    attr: dict
    vorschlaege: list = field(default_factory=list)
    notizen: list = field(default_factory=list)   # übrige Zeilen (z. B. „Suchbegriff …“)

    @property
    def id(self) -> str:
        return self.attr.get("id", "")

    @property
    def art(self) -> str:
        return self.attr.get("art", "video")

    def als_dict(self) -> dict:
        d = asdict(self)
        d["id"], d["art"] = self.id, self.art
        d["art_name"] = ARTEN.get(self.art, (self.art,))[0]
        return d


def attribute(kopf: str) -> dict:
    return {m.group(1): (m.group(2) if m.group(2) is not None else m.group(3)) for m in ATTR_RE.finditer(kopf)}


def lies_todos(datei: Path) -> list[Todo]:
    zeilen = datei.read_text(encoding="utf-8").split("\n")
    erg, i = [], 0
    rel = datei.relative_to(WURZEL).as_posix() if datei.is_relative_to(WURZEL) else str(datei)
    while i < len(zeilen):
        m = KOPF_RE.match(zeilen[i])
        if not m:
            i += 1
            continue
        t = Todo(rel, i + 1, i + 1, attribute(m.group(2)))
        j = i + 1
        while j < len(zeilen) and not ENDE_RE.match(zeilen[j]):
            z = zeilen[j]
            v = VORSCHLAG_RE.match(z)
            f = FELD_RE.match(z)
            if v:
                t.vorschlaege.append(Vorschlag(int(v.group(1)), v.group(2), "", "", "", ""))
            elif f and t.vorschlaege:
                setattr(t.vorschlaege[-1], f.group(1).lower(), f.group(2).strip())
            elif z.strip():
                t.notizen.append(z.strip())
            j += 1
        t.ende = j + 1
        erg.append(t)
        i = j + 1
    return erg


def alle_todos(ordner: list[str] | None = None) -> list[Todo]:
    erg = []
    for o in ordner or ORDNER:
        for p in sorted((WURZEL / o).rglob("*.md")):
            erg.extend(lies_todos(p))
    return erg


# ---------------------------------------------------------------- Prüfung

def medienwuensche() -> dict[str, str]:
    """{Mn: Zeile} aus docs/medienwuensche.md."""
    if not WUENSCHE.exists():
        return {}
    erg = {}
    for z in WUENSCHE.read_text(encoding="utf-8").split("\n"):
        m = re.match(r"^\|\s*(M\d+)\s*\|", z)
        if m:
            erg[m.group(1)] = z
    return erg


def pruefe(todos: list[Todo], wuensche: dict[str, str] | None = None) -> list[str]:
    fehler = []
    gesehen: dict[str, str] = {}
    wuensche = medienwuensche() if wuensche is None else wuensche
    for t in todos:
        ort = f"{t.datei}:{t.zeile}"
        for pflicht in ("id", "zweck", "einsatz"):
            if not t.attr.get(pflicht):
                fehler.append(f"{ort}: Medien-Todo ohne {pflicht}=")
        if t.id and not ID_RE.match(t.id):
            fehler.append(f"{ort}: id „{t.id}“ nur aus Kleinbuchstaben, Ziffern und Bindestrich")
        if t.id in gesehen:
            fehler.append(f"{ort}: id „{t.id}“ doppelt (auch {gesehen[t.id]})")
        gesehen[t.id] = ort
        if t.art not in ARTEN:
            fehler.append(f"{ort}: art „{t.art}“ unbekannt ({', '.join(ARTEN)})")
        if not t.vorschlaege and not t.notizen:
            fehler.append(f"{ort}: weder Vorschlag noch Suchbegriff (leeres Todo)")
        hoechstens = MAX_VORSCHLAEGE_BILDER if t.art in BILDARTEN else MAX_VORSCHLAEGE
        if len(t.vorschlaege) > hoechstens:
            fehler.append(f"{ort}: {len(t.vorschlaege)} Vorschläge, höchstens {hoechstens}")
        nrn = [v.nr for v in t.vorschlaege]
        if nrn != list(range(1, len(nrn) + 1)):
            fehler.append(f"{ort}: Vorschläge nicht fortlaufend ab 1 nummeriert ({nrn})")
        for v in t.vorschlaege:
            vo = f"{ort}, Vorschlag {v.nr}"
            if not v.titel:
                fehler.append(f"{vo}: Titel fehlt")
            if not v.kanal:
                fehler.append(f"{vo}: Kanal bzw. Anbieter fehlt")
            if v.dauer and not DAUER_RE.match(v.dauer):
                fehler.append(f"{vo}: Dauer „{v.dauer}“ als m:ss")
            if "youtu" in v.url and not YT_RE.match(v.url):
                fehler.append(f"{vo}: YouTube-Link als https://youtu.be/<ID> ohne Tracking-Zusatz ({v.url})")
            if t.art in ZEITARTEN and "youtu" in v.url and not v.dauer:
                fehler.append(f"{vo}: Dauer fehlt")
        mw = t.attr.get("medienwunsch")
        if mw and wuensche and mw not in wuensche:
            fehler.append(f"{ort}: medienwunsch={mw} steht nicht in docs/medienwuensche.md")
    # Rückrichtung: jeder offene Medienvorschlag der Liste hat ein Todo an der Einsatzstelle
    belegt = {t.attr.get("medienwunsch") for t in todos}
    for nr, z in wuensche.items():
        if "Vorschlag, nicht freigegeben" in z and nr not in belegt:
            fehler.append(f"docs/medienwuensche.md: {nr} hat Vorschläge, aber kein Medien-Todo im Blatt "
                          f"(medienwunsch={nr} an der Einsatzstelle setzen)")
    return fehler


# ---------------------------------------------------------------- Freigabe

def _yaml_text(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def _dauer_text(d: str) -> str:
    return f"{d} min" if d else ""


def referenz_eintrag(t: Todo, v: Vorschlag, datum: str, haltepunkte: str) -> list[str]:
    teile = [x for x in (f"Kanal {v.kanal}" if v.kanal else "", _dauer_text(v.dauer)) if x]
    hinweis = ", ".join(teile)
    for x in (haltepunkte or v.hinweis,):
        if x:
            hinweis += f"; {x}"
    hinweis += f"; von der Lehrkraft freigegeben am {datum} (Medienübersicht, Todo {t.id}); Lizenz nicht geprüft, nur verlinkt"
    return ["  - art: " + ARTEN.get(t.art, ("", "sonstiges"))[1],
            "    titel: " + _yaml_text(v.titel),
            "    url: " + _yaml_text(v.url),
            "    hinweis: " + _yaml_text(hinweis)]


def setze_referenz(text: str, eintrag: list[str]) -> str:
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        raise SystemExit("Blatt ohne YAML-Kopf")
    kopf = m.group(1).split("\n")
    i = next((k for k, z in enumerate(kopf) if re.match(r"^referenzen:\s*(\[\])?\s*$", z)), None)
    if i is None:
        kopf += ["referenzen:"] + eintrag
    else:
        if kopf[i].rstrip().endswith("[]"):
            kopf[i] = "referenzen:"
        j = i + 1
        while j < len(kopf) and (kopf[j].startswith((" ", "-")) or not kopf[j].strip()):
            j += 1
        while j > i + 1 and not kopf[j - 1].strip():
            j -= 1
        kopf[j:j] = eintrag
    return "---\n" + "\n".join(kopf) + "\n---\n" + text[m.end():]


def lehrkraft_kasten(t: Todo, gewaehlt: list[Vorschlag], datum: str, haltepunkte: str, notiz: str, zaun: str) -> list[str]:
    art = ARTEN.get(t.art, (t.art.capitalize(),))[0]
    zeilen = [f"{zaun} lehrkraft",
              f"**{art} (freigegeben {datum_de(datum)}):** Einsatz: {t.attr.get('einsatz', '')}. Zweck: {t.attr.get('zweck', '')}."]
    for v in gewaehlt:
        angaben = ", ".join(x for x in (v.kanal, _dauer_text(v.dauer)) if x)
        hinweis = haltepunkte if len(gewaehlt) == 1 and haltepunkte else v.hinweis
        zeilen.append(f"„{v.titel}“" + (f" ({angaben})" if angaben else "") + f", <{v.url}>"
                      + (f"; {hinweis}" if hinweis else "") + ".")
        if len(gewaehlt) > 1:
            zeilen[-1] = "- " + zeilen[-1]
    if len(gewaehlt) > 1:
        zeilen.insert(2, "")
        if haltepunkte:
            zeilen.append("")
            zeilen.append(f"Haltepunkte und Hinweise: {haltepunkte}.")
    if notiz:
        zeilen += ["", notiz]
    zeilen.append(zaun)
    return zeilen


def datum_de(iso: str) -> str:
    d = dt.date.fromisoformat(iso)
    return f"{d.day:02d}.{d.month:02d}.{d.year}"


def _zelle(s: str) -> str:
    """Text für eine Zelle einer Markdown-Tabelle (senkrechter Strich maskiert)."""
    return s.replace("|", "\\|")


def setze_medienwunsch(text: str, mw: str, gewaehlt: list[Vorschlag], datum: str) -> str:
    zeilen = text.split("\n")
    for k, z in enumerate(zeilen):
        if re.match(rf"^\|\s*{re.escape(mw)}\s*\|", z):
            zellen = re.split(r"(?<!\\)\|", z)       # ['', ' M3 ', …, ' Link ', '']
            teile = []
            for v in gewaehlt:
                angaben = ", ".join(x for x in (f"„{v.titel}“", v.kanal, v.dauer) if x)
                teile.append(f"`{v.url}` ({_zelle(angaben)})")
            zellen[-2] = (f" **freigegeben {datum_de(datum)}** (Lehrkraft, Medienübersicht): {'; '.join(teile)}; "
                          "Lizenz nicht geprüft, nur verlinkt ")
            zeilen[k] = "|".join(zellen)
            return "\n".join(zeilen)
    raise SystemExit(f"{mw} nicht in docs/medienwuensche.md gefunden")


def setze_inventur(text: str, t: Todo, v: Vorschlag, datum: str, blatt: str) -> str:
    if f"`{v.url}`" in text:
        return text                                   # Link schon verzeichnet
    zeilen = text.split("\n")
    start = next((k for k, z in enumerate(zeilen) if z.startswith("### R23")), None)
    if start is None:
        raise SystemExit("Abschnitt R23 nicht in docs/rechte/inventur.md gefunden")
    k = start + 1
    while k < len(zeilen) and not zeilen[k].startswith("| Link"):
        k += 1
    while k < len(zeilen) and zeilen[k].startswith("|"):
        k += 1
    angabe = _zelle(f"„{v.titel}“, {v.kanal}" + (f" ({v.dauer})" if v.dauer else ""))
    zeilen.insert(k, f"| `{v.url}` | {angabe} | `{blatt}` ({_zelle(t.attr.get('einsatz', ''))}) | "
                     f"Vorschlag der Hauptsitzung bzw. des Material-Agenten, freigegeben von der Lehrkraft {datum_de(datum)} "
                     f"(Medienübersicht{', ' + t.attr['medienwunsch'] if t.attr.get('medienwunsch') else ''}) |")
    return "\n".join(zeilen)


def freigeben(todo_id: str, nrn: list[int], datum: str, haltepunkte: str = "", notiz: str = "") -> str:
    """Vorschläge nrn des Todos freigeben (mehrere z. B. bei Fotos)."""
    todos = [t for t in alle_todos() if t.id == todo_id]
    if not todos:
        raise SystemExit(f"Medien-Todo „{todo_id}“ nicht gefunden")
    t = todos[0]
    gewaehlt = []
    for nr in nrn:
        v = next((x for x in t.vorschlaege if x.nr == nr), None)
        if v is None:
            raise SystemExit(f"Todo „{todo_id}“ hat keinen Vorschlag {nr}")
        gewaehlt.append(v)
    pfad = WURZEL / t.datei
    zeilen = pfad.read_text(encoding="utf-8").split("\n")
    zaun = KOPF_RE.match(zeilen[t.zeile - 1]).group(1)
    zeilen[t.zeile - 1:t.ende] = lehrkraft_kasten(t, gewaehlt, datum, haltepunkte, notiz, zaun)
    text = "\n".join(zeilen)
    for v in gewaehlt:
        text = setze_referenz(text, referenz_eintrag(t, v, datum, haltepunkte if len(gewaehlt) == 1 else ""))
    pfad.write_text(text, encoding="utf-8")
    geaendert = [t.datei]
    mw = t.attr.get("medienwunsch")
    if mw:
        w = WUENSCHE.read_text(encoding="utf-8")
        WUENSCHE.write_text(setze_medienwunsch(w, mw, gewaehlt, datum), encoding="utf-8")
        geaendert.append(WUENSCHE.relative_to(WURZEL).as_posix())
    inv = INVENTUR.read_text(encoding="utf-8")
    neu = inv
    for v in gewaehlt:
        if "youtu" in v.url or t.art in LINKARTEN:
            neu = setze_inventur(neu, t, v, datum, Path(t.datei).name)
    if neu != inv:
        INVENTUR.write_text(neu, encoding="utf-8")
        geaendert.append(INVENTUR.relative_to(WURZEL).as_posix())
    urls = ", ".join(v.url for v in gewaehlt)
    return f"OK: {todo_id} Vorschlag {', '.join(map(str, nrn))} freigegeben ({urls}); geändert: {', '.join(geaendert)}"


# ---------------------------------------------------------------- Ausgabe

def als_markdown(todos: list[Todo]) -> str:
    z = [f"# Medien-Todos ({len(todos)})", "", "| id | Blatt | Art | Einsatz | Vorschläge | Medienwunsch |", "|---|---|---|---|---|---|"]
    for t in todos:
        z.append(f"| `{t.id}` | `{t.datei}`:{t.zeile} | {t.art} | {t.attr.get('einsatz', '')} | {len(t.vorschlaege)} | "
                 f"{t.attr.get('medienwunsch', '')} |")
    return "\n".join(z)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pruefe", action="store_true")
    ap.add_argument("--json", action="store_true")
    sub = ap.add_subparsers(dest="befehl")
    fg = sub.add_parser("freigeben", help="Vorschlag eines Todos freigeben")
    fg.add_argument("id")
    fg.add_argument("nr", type=int, nargs="+", help="Nummer(n) der Vorschläge (mehrere z. B. bei Fotos)")
    fg.add_argument("--datum", default=dt.date.today().isoformat())
    fg.add_argument("--haltepunkte", default="")
    fg.add_argument("--notiz", default="")
    a = ap.parse_args(argv)
    if a.befehl == "freigeben":
        print(freigeben(a.id, a.nr, a.datum, a.haltepunkte, a.notiz))
        return 0
    todos = alle_todos()
    if a.pruefe:
        fehler = pruefe(todos)
        for f in fehler:
            print("FEHLER", f)
        print(f"{'OK' if not fehler else 'FEHLER'}: {len(todos)} Medien-Todos, {len(fehler)} Befund(e)")
        return 1 if fehler else 0
    if a.json:
        print(json.dumps([t.als_dict() for t in todos], ensure_ascii=False, indent=1))
    else:
        print(als_markdown(todos))
    return 0


if __name__ == "__main__":
    sys.exit(main())
