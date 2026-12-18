# Fremdbibliotheken (unverändert übernommen)

Die Kompaktwoche liest hochgeladene Dateien im Browser; der Dokument-Viewer zeichnet die Seiten der PDFs mit pdf.js; die UV-Seiten setzen das ZIP aller Arbeitsblätter beim Klick im Browser zusammen (fflate). Damit die
Website keine externen Adressen braucht, liegen die Bibliotheken hier im Paket. Fachliche Bibliotheken (z. B. 3Dmol.js für Moleküle in Chemie)
liegen im Fach-Repo unter `site/static/vendor/` (fach-eigene statische Dateien, `tools/website.py`).

| Ordner | Paket (npm) | Version | Lizenz | Dateien |
|---|---|---|---|---|
| `mammoth-1.6.0/` | `mammoth` | 1.6.0 | BSD-2-Clause (`LICENSE`) | `mammoth.browser.min.js` (Word-Text lesen) |
| `pdfjs-3.11.174/` | `pdfjs-dist` | 3.11.174 | Apache-2.0 (`LICENSE`) | `build/pdf.min.js`, `build/pdf.worker.min.js` (PDF-Text lesen, Seiten im Viewer zeichnen) |
| `fflate-0.8.3/` | `fflate` | 0.8.3 | MIT (`LICENSE`) | `umd/index.js` als `fflate.min.js` (ZIP im Browser) |

Herkunft: npm-Pakete (`npm pack mammoth@1.6.0 pdfjs-dist@3.11.174 fflate@0.8.3`), dieselben Dateien wie
früher auf cdnjs. Prüfsummen der Pakete (npm `dist.integrity`):
- mammoth 1.6.0: `sha512-jOwbj6BwJzxCf6jr2l1zmSemniIkLnchvELXnDJCANlJawhzyIKObIq48B8kWEPLgUUh57k7FtEO3DHFQMnjMg==`
- pdfjs-dist 3.11.174: `sha512-TdTZPf1trZ8/UFu5Cx/GXB7GZM30LT+wWUNfsi6Bq8ePLnb+woNKtDymI2mxZYBpMbonNFqKmiz684DIfnd8dA==`
- fflate 0.8.3: `sha512-tbZNuJrLwGUp3zshBtdy4W+ORxZuIh8a5ilyIEQDC5rY1f3U20JMry0Ll3WBzU58EZKsEuJFXhb5gwv8CsPvgA==`

SHA-256 der Dateien hier:
- `596ef52239e52d8ee3cee10b2ee4a72596abf900d0e4f468593f956e9f1809b0  mammoth-1.6.0/mammoth.browser.min.js`
- `5b5799e6f8c680663207ac5b42ee14eed2a406fa7af48f50c154f0c0b1566946  pdfjs-3.11.174/pdf.min.js`
- `feabdf309770ed24bba31a5467836cdc8cf639c705af27d52b585b041bb8527b  pdfjs-3.11.174/pdf.worker.min.js`
- `462ef8041fc970e3615a20a9dd2b2e3047a073b2da729ef4f02b634bba8b7b83  fflate-0.8.3/fflate.min.js`

Aktualisieren: neue Version mit `npm pack` holen, Dateien und Ordnernamen ersetzen, Pfade in
`site/static/kompaktwoche.js`, `site/static/viewer.js` und `site/static/app.js` anpassen, Prüfsummen hier eintragen, `node tests/site/e2e.cjs`.
