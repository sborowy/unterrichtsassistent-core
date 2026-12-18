# Unterrichtsassistent – Kern

Fachneutraler Unterbau des Unterrichtsassistenten (Gymnasium NRW) als Python-Paket `unterrichtsassistent`: Export Markdown → HTML,
PDF (A4) und Word, Pandoc-Filter, Dokument-Viewer, Website-Generator (Stufe → UV → Stunde → Material), Aufgabenpool und
Klausur-Baukasten, Prüfskripte, Kurzpfade und QR-Codes, Medien- und Abbildungs-Todos, Lernszenarien für KI-Lernumgebungen,
Klausurzugang, Deploy-Skripte.

Genutzt von den Fach-Repos (zuerst Chemie, danach Informatik). Alles Fachliche steht dort: Material, Lehrpläne, Operatorenliste,
`fach.yaml` (Fachname, Domain, Fachfilter …) und fachliche Filter oder Werkzeuge.

## Nutzung im Fach-Repo
```bash
pip install -r requirements.txt        # enthält: unterrichtsassistent @ git+https://github.com/sborowy/unterrichtsassistent-core@<commit>
npm ci                                 # playwright (Chromium) für PDF und Tests
python3 -m unterrichtsassistent einrichten   # Weiterleitungen tools/<name>.py, einmal und nach jedem Update des Kerns
python3 tools/website.py               # wie gewohnt
```
Daneben nötig: Pandoc 3.1, poppler-utils, librsvg2-bin, Node.js 22.

- Neues Fach anlegen: [`unterrichtsassistent/docs/neues-fach.md`](unterrichtsassistent/docs/neues-fach.md)
- Datenformate und Ordner: [`unterrichtsassistent/docs/datenformate.md`](unterrichtsassistent/docs/datenformate.md) (Abschnitt 15: Paket und Pfade)
- Bausteine der Arbeitsblätter: [`unterrichtsassistent/docs/formatspezifikation.md`](unterrichtsassistent/docs/formatspezifikation.md)
- Beispielfach und Kern-Test: `beispiel/`, `python3 tests/test_beispiel.py`

## Lizenz
EUPL-1.2 (`LICENSE`). Mitgelieferte Fremdbibliotheken unter `unterrichtsassistent/site/static/vendor/` behalten ihre eigenen
Lizenzen (pdf.js Apache-2.0, mammoth BSD-2-Clause, fflate MIT; Liste dort in `README.md`).
