"""Pfade für die Kernwerkzeuge (Paket unterrichtsassistent).

KERN  = Paketordner (werkzeuge/, filter/, site/, styles/, deploy/), wo auch immer das Paket installiert ist.
ROOT  = Wurzel des Fach-Repos (fach.yaml, blaetter/, lehrplan/ …): Umgebungsvariable UA_FACH, sonst der erste
        Ordner ab dem Arbeitsverzeichnis aufwärts mit einer fach.yaml, sonst das Arbeitsverzeichnis.
Die Weiterleitungen tools/<name>.py im Fach-Repo setzen UA_FACH auf ihr Repo; Unterprozesse erben es.
Fachliche Werkzeuge des Fach-Repos (tools/*.py, z. B. gbu.py) lassen sich importieren: ROOT/tools steht hinten in sys.path.
"""
import os
import sys
from pathlib import Path

WERKZEUGE = Path(__file__).resolve().parent
KERN = WERKZEUGE.parent


def _fach_wurzel() -> Path:
    if os.environ.get("UA_FACH"):
        return Path(os.environ["UA_FACH"]).resolve()
    hier = Path.cwd().resolve()
    for p in (hier, *hier.parents):
        if (p / "fach.yaml").is_file():
            return p
    return hier


ROOT = _fach_wurzel()
os.environ.setdefault("UA_FACH", str(ROOT))
if str(WERKZEUGE) not in sys.path:
    sys.path.insert(0, str(WERKZEUGE))
if str(ROOT / "tools") not in sys.path:
    sys.path.append(str(ROOT / "tools"))
