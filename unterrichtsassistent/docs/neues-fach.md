# Neues Fach anlegen (z. B. Informatik)

Ein Fach-Repo enthält nur das Fachliche. Werkzeuge, Filter, Website und Vorlagen kommen aus dem Paket `unterrichtsassistent`
(dieses Repo). Ausgangspunkt ist das Beispielfach `beispiel/` im Core-Repo: Es ist das kleinste Fach-Repo, mit dem Export und
Website laufen (geprüft von `tests/test_beispiel.py`).

## 1. Repo anlegen und Beispielfach übernehmen
```bash
# leeres Repo, z. B. sborowy/informatik-unterrichtsassistent (privat, bis die Rechte geklärt sind)
git clone https://github.com/sborowy/unterrichtsassistent-core
cp -r unterrichtsassistent-core/beispiel/. informatik-unterrichtsassistent/
cd informatik-unterrichtsassistent
```
Hat das Fach-Repo schon Inhalte (z. B. Kopien aus dem Chemie-Repo), nicht blind kopieren: nur die fehlenden Dateien übernehmen und
Kopien von Kerndateien löschen (`tools/`, `filter/arbeitsblatt.lua`, `styles/arbeitsblatt.*`, Kerndoku unter `docs/`). Hat das Fach
eigene Werkzeuge unter `tools/`, `tools/` aus `.gitignore` nehmen und die Weiterleitungen mit committen.
Danach im neuen Repo:

| Datei | Was eintragen |
|---|---|
| `fach.yaml` | `id` (z. B. `informatik`), `name`, `titel`, `domain` (z. B. `informatik.lehrkraft.nrw`), `repo`, `vm_pfad` (z. B. `informatik-unterrichtsmaterial`), `operatoren`, `fachfilter` (leer oder eigene Filter), optional `fachstil` (eigene Stylesheets, nach dem Kern-Stylesheet), `fachberatung` (Rolle der KI in den Prompts), `beispielblatt`. Felder: `datenformate.md`, Abschnitt 14; `python3 tools/fach.py --pruefe`. |
| `operatoren/<id>.yaml` | Operatorenliste des Fachs, **nur aus dem offiziellen PDF** (QUA-LiS/Standardsicherung NRW) übernehmen, nie aus dem Gedächtnis. Sek I und Sek II getrennt prüfen; neue Lehrpläne (z. B. Informatik Oberstufe ab 1.8.2027) haben eigene Listen. |
| `lehrplan/stufen.yaml` | Stufen und Unterrichtsvorhaben (UV) aus dem Kernlehrplan bzw. schulinternen Lehrplan (`datenformate.md`, Abschnitt „Lehrplan“). |
| `lehrplan/kennung.yaml` | Schema der Blattkennung (`muster:`), meist unverändert. |
| `schule/schule.yaml` | Schulangaben (Name, Hausaufgaben-Regel, individuelle Übung). |
| `docs/sprachregeln.md` | Sprachregeln für Aufgaben des Fachs (Prompt der Kompaktwoche, `tools/aufgabenpool.py`). |
| `requirements.txt` | Pin des Kerns auf einen Commit: `unterrichtsassistent @ git+https://github.com/sborowy/unterrichtsassistent-core@<commit>` |
| `package.json`, `package-lock.json` | unverändert (playwright für PDF und Tests). |
| `blaetter/`, `unterrichtsvorhaben/` | Das Beispielblatt ersetzen; Bausteine: `formatspezifikation.md`. |

Optional, je nach Bedarf: `herkunft/personen.yaml` (Positivliste der Urheber/innen, wenn Material von Kolleginnen und Kollegen
übernommen wird), `pool/` (Aufgabenpool und Klausur-Baupläne), `lernszenarien/`, `veroeffentlichung/` (öffentliche Website,
Kurzpfade), `site/static/` (fach-eigene statische Dateien), `tools/` (fachliche Werkzeuge, dürfen Kernwerkzeuge importieren),
`filter/` (Fachfilter, in `fach.yaml` unter `fachfilter:` eintragen; Chemie hat `mhchem.lua` für `\ce{…}`).

## 2. Einrichten und bauen
```bash
pip install -r requirements.txt            # zum Entwickeln am Kern stattdessen: pip install -e ../unterrichtsassistent-core
npm ci
python3 -m unterrichtsassistent einrichten  # schreibt die Weiterleitungen unter tools/ (committen)
python3 tools/fach.py --pruefe
python3 tools/website.py                    # Website nach export/site/
```
Systempakete: Pandoc 3.1, poppler-utils, librsvg2-bin, Node.js 22, Schriften (fonts-liberation).

## 3. CI und Betrieb
- Workflows gibt es noch nicht als gemeinsame Vorlage: `site.yml` (PR-Prüfung, Website-Bau), `unterrichtsmaterial.yml` (öffentliche
  Website, Upload) und bei Bedarf die Klausurzugang-Workflows aus dem Chemie-Repo übernehmen; fachliche Tests weglassen, die
  Kernprüfung `python3 -m unterrichtsassistent einrichten --pruefe` und `python3 tools/fach.py --pruefe` behalten. Domain und Fachname
  lesen die Workflows aus `fach.yaml` (`yq`).
- Webserver-VM: `deploy/webserver-einrichten.sh` mit `PFAD=<vm_pfad>` (`betrieb-server.md`); jedes Fach bekommt einen eigenen
  Pfad und Deploy-Schlüssel auf derselben VM.
- Material-Agent: `deploy/agent-einrichten.sh` mit dem Fach-Repo (`betrieb-agent.md`).
- Eigener Runner (privates Repo, keine Actions-Minuten): `deploy/runner-einrichten.sh` mit dem Fach-Repo, Repo-Variable `RUNNER`
  (`betrieb-runner.md`); die Workflows mit `runs-on: ${{ vars.RUNNER || 'ubuntu-24.04' }}` und der Bau-Umgebung
  `.github/actions/umgebung` aus dem Chemie-Repo übernehmen.
- `CLAUDE.md` des Fach-Repos: Grundsätze aus dem Chemie-Repo übernehmen und die fachlichen Regeln ersetzen (Operatorenliste,
  Sicherheitsregeln wie Gefährdungsbeurteilungen gibt es so nur in Chemie).

## 4. Kern ändern, wenn das neue Fach etwas braucht
Fehlt dem Kern etwas (neuer Baustein, neues Feld), wird es im Core-Repo gebaut, nicht im Fach-Repo kopiert: Core-Repo daneben
klonen, `pip install -e ../unterrichtsassistent-core`, ändern, im Fach-Repo und mit `python3 tests/test_beispiel.py` testen, Version
erhöhen, mergen, neuen Commit in `requirements.txt` aller Fach-Repos eintragen (`CLAUDE.md` des Core-Repos). Fachliches (Bausteine,
die nur ein Fach braucht) gehört als Fachfilter oder Fachwerkzeug ins Fach-Repo.
