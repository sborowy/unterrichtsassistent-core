#!/usr/bin/env python3
"""Kern-Test mit dem Beispielfach (beispiel/): Einrichten, Prüfwerkzeuge, Export und Website-Bau ohne Fachinhalte.

Aufruf aus der Wurzel des Core-Repos (Paket installiert, z. B. pip install -e .; node_modules mit playwright im
Core-Repo: npm ci):
    python3 tests/test_beispiel.py            # Prüfungen, Export eines Blatts, Website-Bau
    python3 tests/test_beispiel.py --schnell  # ohne Export und Website-Bau

Kopiert beispiel/ in einen leeren Ordner, richtet die Weiterleitungen ein (python3 -m unterrichtsassistent einrichten)
und ruft die Werkzeuge wie ein Fach-Repo auf (python3 tools/<name>.py). Findet zugleich Fachreste im Kern:
Ein Werkzeug, das ohne Chemie-Daten nicht läuft, fällt hier auf. Deterministisch, ohne KI.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CORE = Path(__file__).resolve().parents[1]
BEISPIEL = CORE / "beispiel"

PRUEFUNGEN = [
    ["tools/fach.py", "--pruefe"],
    ["tools/pruefe_ustd.py", "."],
    ["tools/pruefe_dokumente.py"],
    ["tools/pruefe_verweise.py"],
    ["tools/pruefe_schreibraum.py"],
    ["tools/pruefe_auftraege.py"],
    ["tools/kurzlinks.py", "--pruefen"],
    ["tools/pdf_kurzlinks.py", "--pruefen"],
    ["tools/pruefe_pool.py"],
    ["tools/medien_todos.py", "--pruefe"],
    ["tools/abbildungen_inventar.py", "--pruefe"],
    ["tools/lernszenario.py", "--pruefe"],
    ["tools/ab_nummern.py", "--pruefe"],
    ["tools/folien.py", "--pruefe"],
    ["tools/testgenerator.py", "--pruefe"],
]

fehler = []


def lauf(cmd, cwd, **kw):
    env = {k: v for k, v in os.environ.items() if k != "UA_FACH"}   # nicht das Fach-Repo des Aufrufers erben
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env, **kw)
    name = " ".join(str(c) for c in cmd)
    if r.returncode != 0:
        fehler.append(f"{name}: Exit {r.returncode}\n{(r.stdout + r.stderr).strip()[-1500:]}")
        print("FEHLER", name)
    else:
        print("ok    ", name)
    return r


def main() -> int:
    schnell = "--schnell" in sys.argv
    with tempfile.TemporaryDirectory() as tmp:
        fach = Path(tmp) / "beispiel"
        shutil.copytree(BEISPIEL, fach, ignore=shutil.ignore_patterns("export", "node_modules", "tools"))
        if (CORE / "node_modules").is_dir():
            (fach / "node_modules").symlink_to(CORE / "node_modules")
        lauf([sys.executable, "-m", "unterrichtsassistent", "einrichten"], fach)
        lauf([sys.executable, "-m", "unterrichtsassistent", "einrichten", "--pruefe"], fach)
        for cmd in PRUEFUNGEN:
            lauf([sys.executable, *cmd], fach)
        # Aufruf von außerhalb des Fach-Repos: die Weiterleitung setzt UA_FACH selbst
        r = lauf([sys.executable, str(fach / "tools" / "fach.py"), "--pruefe"], tmp)
        if "Beispielfach" not in r.stdout:
            fehler.append(f"fach.py von außerhalb: falsches Fach-Repo ({r.stdout.strip()})")
        # Fachwerkzeug im Fach-Repo, das ein Kernwerkzeug importiert (wie tools/gbu.py in Chemie)
        (fach / "tools" / "mein_werkzeug.py").write_text(
            "import fach\nimport dokumente\nprint(fach.name(), dokumente.__file__)\n", encoding="utf-8")
        r = lauf([sys.executable, "tools/mein_werkzeug.py"], fach)
        if "Beispielfach" not in r.stdout or "werkzeuge" not in r.stdout:
            fehler.append(f"Import eines Kernwerkzeugs aus einem Fachwerkzeug: {r.stdout.strip()}")
        if not schnell:
            r = lauf(["tools/export.sh", "blaetter/ef/uv01/AB01_Beispiel.md", "--docx"], fach,
                     timeout=600)
            for f in ("AB01_Beispiel.pdf", "AB01_Beispiel_Loesung.pdf", "AB01_Beispiel_Loesung.docx"):
                if not (fach / "export" / f).is_file():
                    fehler.append(f"export.sh: {f} fehlt")
            (fach / "veroeffentlichung").mkdir(exist_ok=True)
            lauf([sys.executable, "tools/pdf_kurzlinks.py", "--vergeben"], fach)       # Kurzlink je PDF, Schaltfläche im Viewer
            lauf([sys.executable, "tools/pdf_kurzlinks.py", "--pruefen"], fach)
            lauf([sys.executable, "tools/website.py"], fach, timeout=1800)
            viewer = (fach / "export" / "site" / "dok" / "AB01_Beispiel.html").read_text(encoding="utf-8")
            code = viewer.partition('data-url="../')[2][:4]
            if not code or not (fach / "export" / "site" / code / "index.html").is_file():
                fehler.append(f"pdf_kurzlinks: Schaltfläche oder Weiterleitung fehlt (Code „{code}“)")
            for f in ("index.html", "material/AB01_Beispiel.pdf", "material-index.json"):
                if not (fach / "export" / "site" / f).is_file():
                    fehler.append(f"website.py: export/site/{f} fehlt")
            html = (fach / "export" / "site" / "index.html").read_text(encoding="utf-8")
            if "Beispielfach" not in html:
                fehler.append("website.py: Fachname aus fach.yaml fehlt in index.html")
            if "Chemie" in html:
                fehler.append("website.py: „Chemie“ in index.html des Beispielfachs (Fachrest im Kern)")
    for f in fehler:
        print("\n" + f)
    print(f"\n{'OK' if not fehler else 'FEHLER'}: Beispielfach, {len(fehler)} Fehler")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
