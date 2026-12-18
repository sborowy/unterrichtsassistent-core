# Unterrichtsassistent – Kern

Fachneutraler Unterbau für die Fach-Repos des Unterrichtsassistenten (Chemie, Informatik …) als Python-Paket `unterrichtsassistent`.
Überblick: `README.md`. Öffentlich, Lizenz EUPL-1.2 (`LICENSE`): nichts Privates ins Repo (keine Namen von Personen, keine Adressen
oder IPs, keine Schul- oder Kursdaten); Beispiele mit Platzhaltern.

## Grundsätze
- Nichts Fachspezifisches im Code: Fachname, Titel, Domain, Repo, Operatorenliste, Fachfilter und KI-Rolle kommen aus `fach.yaml`
  des Fach-Repos (`werkzeuge/fach.py`; `unterrichtsassistent/docs/datenformate.md`, Abschnitt 14). Schulspezifisches aus `schule/schule.yaml`.
- Pfade: Fachdaten unter `ROOT` (Fach-Repo), Filter/Vorlagen/Website unter `KERN` (`werkzeuge/pfade.py`; Abschnitt 15).
- Der Export läuft ohne KI und deterministisch. KI baut und testet die Werkzeuge.
- Neue Kerndatei: unter `unterrichtsassistent/` ablegen; ist sie kein `.py`/`.lua`/Vorlage in den bekannten Ordnern, `package-data` in
  `pyproject.toml` prüfen. Neues Werkzeug in `werkzeuge/` bekommt im Fach-Repo automatisch eine Weiterleitung (`einrichten`).

## Versionen und Fach-Repos
- Fach-Repos installieren das Paket mit fester Version: `unterrichtsassistent @ git+https://github.com/sborowy/unterrichtsassistent-core@<commit>`
  in `requirements.txt`, und haben unter `tools/` nur Weiterleitungen (`python3 -m unterrichtsassistent einrichten`).
- Ablauf einer Änderung: dieses Repo neben dem Fach-Repo klonen, `pip install -e .`, hier ändern, im Fach-Repo testen (die Tests laufen
  dort gegen echtes Material) und hier `python3 tests/test_beispiel.py`, dann `version` in `pyproject.toml` und
  `unterrichtsassistent/__init__.py` erhöhen, `CHANGELOG.md` ergänzen, mergen, im Fach-Repo den neuen Commit in `requirements.txt` eintragen.
- Versionsnummern: Patch für Fehlerbehebungen, Minor für neue Funktionen, Major, wenn Fach-Repos etwas anpassen müssen
  (Datenformat, `fach.yaml`-Felder).
- Dieses Repo hat bewusst keine eigene CI (GitHub-Minuten, Lehrkraft 10.12.2026); geprüft wird im Fach-Repo vor dem Merge und mit dem Beispielfach.

## Arbeitsweise
- PRs und Merges selbstständig (Merge-Commit, nie Squash/Rebase, nie `--force`), wenn die Prüfungen im Fach-Repo und der Kern-Test laufen.
- Sprache in Code, Kommentaren und Doku: Deutsch.
