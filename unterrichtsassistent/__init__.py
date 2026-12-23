"""Unterrichtsassistent – fachneutraler Kern (Werkzeuge, Filter, Website, Vorlagen).

Die Werkzeuge liegen flach in werkzeuge/ und importieren sich gegenseitig mit ihrem Namen (import fach).
Im Fach-Repo ruft man sie wie bisher auf (python3 tools/website.py), dort stehen nur Weiterleitungen:

    import unterrichtsassistent; unterrichtsassistent.weiterleiten(__name__, "website")

Oder direkt: python3 -m unterrichtsassistent website [Argumente] (im Fach-Repo bzw. mit UA_FACH=<Fach-Repo>).
"""
import importlib.util
import runpy
import sys
from pathlib import Path

__version__ = "0.13.0"
KERN = Path(__file__).resolve().parent
WERKZEUGE = KERN / "werkzeuge"


def pfad(name: str) -> Path:
    """Datei im Kern: ein Werkzeug ("website", "export.sh", "diagramme/zeichnen") oder eine Datei unter dem
    Paketordner ("filter/arbeitsblatt.lua", "deploy/klausurzugang")."""
    for p in (WERKZEUGE / (name if "." in Path(name).name else name + ".py"), KERN / name):
        if p.exists():
            return p
    raise SystemExit(f"Nicht im Kern: {name} (Paket unterrichtsassistent {__version__}, {KERN})")


def weiterleiten(modulname: str, name: str) -> None:
    """Weiterleitung tools/<name>.py → Kernwerkzeug. Als Skript gestartet: führt das Werkzeug als __main__ aus.
    Importiert (import <name> aus einem Fachwerkzeug): ersetzt sich in sys.modules durch das echte Modul."""
    p = pfad(name)
    ordner = str(p.parent)
    if ordner in sys.path:
        sys.path.remove(ordner)
    sys.path.insert(0, ordner)
    if str(WERKZEUGE) not in sys.path:
        sys.path.insert(1, str(WERKZEUGE))
    if modulname == "__main__":
        sys.argv[0] = str(p)
        runpy.run_path(str(p), run_name="__main__")
        return
    spec = importlib.util.spec_from_file_location(modulname, p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[modulname] = mod
    spec.loader.exec_module(mod)
