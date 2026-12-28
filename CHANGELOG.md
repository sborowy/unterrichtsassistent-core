# Änderungen am Kern

## 0.28.0 (28.12.2026)
- Stundenseite: Der Statusregler (ungeplant, Planung, geplant, geprüft) und die Symbole ❌ 🟡 ✅ in Titel, Seitenleiste und Stundenliste
  entfallen (Lehrkraft 28.12.2026). Oben rechts stehen nur noch zwei Badges: Lesebrille für `durchgesehen: JJJJ-MM-TT` (neu, von der Lehrkraft
  angesehen, keine grundsätzlichen Bedenken) und Eule für `erprobt: JJJJ-MM-TT`; beide sind unabhängig voneinander.
- `status:`, `freigegeben_von:` und `freigegeben_am:` in Stundendateien wirken nicht mehr; `pruefe_ustd.py` warnt nur, Fach-Repos müssen nichts
  anpassen. `erprobt` macht eine Stunde nicht mehr „geprüft“.
- `material-index.json` (Schema 1.1): je Stunde neu `durchgesehen` und `erprobt` (wahr/falsch); `status` bleibt als Feld, ist aber immer `null`.

## 0.27.2 (28.12.2026)
- Klausurbau: Ein Block im Erwartungshorizont (z. B. `::: {.abbildung-todo}` oder `::: {.abbildung-beschreibung}`) beendete ihn zu früh. Dadurch
  konnten Lösungen in der Schülerfassung stehen oder Aufgaben fehlen. Geschachtelte Blöcke zählen jetzt mit (`aufgabenpool.block_ende`);
  `pruefe_pool.py` meldet einen nicht geschlossenen Erwartungshorizont als Fehler. Arbeitsblätter werden dadurch nicht neu exportiert.

## 0.27.1 (28.12.2026)
- Schlussprüfung der öffentlichen Website: Verbotene Wörter der Freigabeliste zählen nur noch am Wortanfang. Bisher stoppte ein Ortsname wie „Herne“ den
  Upload auch bei „Fischernetz“. „Herner“, „GBU_Herne“ und „(Herne)“ werden weiter gefunden. Blätter werden dadurch nicht neu exportiert.

## 0.27.0 (27.12.2026)
- `pruefe_auftraege.py`: findet zusätzlich Beobachtungstabellen außerhalb von Aufgaben ohne Auftrag davor, „Ordne die Stoffe“ ohne „zu“ oder
  „nach“ und die Kopfzeile „Bearbeite die Aufgaben wie im Beispiel“ über mehreren Aufgaben (Ursachen aus der Leseprobe aller Blätter der Klasse 7).
- Beobachtungstabellen unter „Beobachtung…“ gelten als eingeführt, wenn die Durchführung davor den Auftrag nennt.
- Leseprobe: leere Felder in Ankreuztabellen erscheinen in jeder Spalte, Beschriftungen der Gerüste als Text, Lösungsbilder bleiben verborgen.
- Einschalten: nichts nötig. Blätter werden dadurch nicht neu exportiert.

## 0.26.0 (27.12.2026)
- Freigabeliste: Muster mit „!“ am Anfang schließen Dateien wieder aus, z. B. `blaetter: ["blaetter/**", "!blaetter/*/Test_*.md"]`. Damit bleiben fertige Tests
  intern, wenn ihre Aufgaben im Testpool öffentlich sind.
- Stundenseite: In einer Stunde mit `tests:` und weiteren Blättern steht die Restzeit als „Test“ im Verlaufsplan statt als „Noch ohne Plan“.
- `ab_nummern.py`: Ein Blatt mit eigener Bezeichnung (z. B. `ab: Test A`), das in keiner Stunde steht, ist kein Fehler mehr. Es braucht keine Nummer.
  Blätter werden dadurch nicht neu exportiert.

## 0.25.0 (27.12.2026)
- Testgenerator in der öffentlichen Fassung (Lehrkraft 27.12.2026), Schalter `testgenerator: true` in der Freigabeliste, Standard aus.
  Öffentlich sind nur der Komplettumfang (Materialdatei mit allen Aufgaben und allen Lösungen), die Instruktion und Seiten, die eine eingefügte
  Auswahl (`TESTCODE …`) mit Lösung setzen. Vorschläge per Knopf, Aufgabenlisten der fertigen Tests und die Tests selbst bleiben intern; die
  Schlussprüfung bricht sonst ab.
- Neue Einstiegsseite `testgenerator/index.html` (auch intern): Assistenten einrichten, Themen, Feld für den TESTCODE. Links in der Navigation, auf der
  Startseite und bei den Teststunden der öffentlichen Fassung. Blätter werden dadurch nicht neu exportiert.

## 0.24.0 (27.12.2026)
- Testgenerator (`tools/testgenerator.py`, `docs/datenformate.md`, Abschnitt 19): je Teststelle aus `testgenerator/teststellen.yaml` eine Seite der internen
  Website, die per Knopf einen neuen Test mit Gruppe A, Gruppe B und Lösung aus dem Aufgabenpool zusammenstellt, ohne KI und ohne Server. Dazu
  Materialdatei und Instruktion für einen KI-Assistenten; dessen Auswahl (`TESTCODE …`) setzt die Seite. Nie öffentlich.
- Stundenseite: Test und Lösung aus dem Pool auch als PDF, Link auf den Testgenerator. Seite „Prüfungen“: Liste der Generatorseiten.
- Einschalten: einmal `python3 -m unterrichtsassistent einrichten`, `testgenerator/teststellen.yaml` anlegen. Blätter werden dadurch nicht neu exportiert.

## 0.23.0 (27.12.2026)
- Teststunden: Feld `tests:` in der Stundendatei nennt je Gruppe den Bauplan des Tests aus dem Aufgabenpool. Die interne Website verlinkt unter
  „Material“ Test und Lösung im Klausur-Viewer, die öffentliche Fassung nie. Die Stunde gilt damit als „Planung in Arbeit“.
- Stunden ganz ohne Material (Teststunde, Reserve) zeigen als Verlaufsplan die Tabelle „## Verlauf“ der Stundendatei.
- Einstiegsfolien auf der Stundenseite: unter „Material“ ein Link „Einstiegsfolien (PDF)“ je Blatt mit gezeichneten Folien, ohne
  Vorschaubilder; er öffnet den Dokument-Viewer (`dok/<exportname>_Folien.html`). Die Folien ergeben sich aus den Pfaden
  `img/projektion/…einstieg…` im Blatt (`tools/folien.py`, `docs/datenformate.md`, Abschnitt 18). Neue Prüfung `tools/folien.py --pruefe`.
  Einschalten: einmal `python3 -m unterrichtsassistent einrichten`. Arbeitsblätter werden dadurch nicht neu exportiert.
- Stunden- und UV-Seite: Ohne Kompetenzerwartungen steht dort „Es wurden keine Kompetenzerwartungen aus dem Kernlehrplan zugeordnet.“
  statt einer leeren Zeile bzw. Tabelle.

## 0.22.0 (27.12.2026)
- Arbeitsaufträge auf Verständlichkeit prüfen (Lehrkraft 27.12.2026: Notenbereich 3 bis 4, allein, ohne Fachkenntnis): Regel mit sieben
  Kriterien und Prüfauftrag in `docs/auftraege-pruefen.md`. Neues Werkzeug `pruefe_auftraege.py`: Hinweisliste ohne KI (Worauf, Tabelle,
  Spaltenköpfe, Fundort); `--leseprobe ORDNER` schreibt Blätter aus Sicht der Lernenden als Text für die Prüfung durch ein Sprachmodell.
  Fach-Repo: einmal `python3 -m unterrichtsassistent einrichten`.

## 0.21.0 (27.12.2026)
- `bildauftrag.py schreibplatz`: misst in jedem Gerüst (`…_geruest.svg`, `…_schueler.svg`), ob Schreiblinien und leere Kästen für die Antwort aus
  dem Lösungsbild reichen (3 mm je Zeichen, 8 mm je Zeile, gedruckt). `pruefe` meldet es als Fehler, der Auftrag nennt die Regel. Ältere Gerüste
  stehen im Fach-Repo in `docs/abbildungen/schreibplatz_altbestand.txt`; die Liste darf nur kürzer werden (`--pruefe`). Der Export ändert sich nicht.

## 0.20.0 (27.12.2026)
- Kurzlink für jede PDF (`tools/pdf_kurzlinks.py`): je Fassung jedes Arbeitsblatts, Ü-Blatts und jeder Klausur ein fester Code in
  `veroeffentlichung/kurzlinks_pdf.yaml`; `<code>/` leitet zur PDF derselben Website weiter. Im Kopf des Dokument-Viewers kopiert „Kurzlink
  kopieren“ Kennung und Titel als formatierten Link, auch über http (VM). Ohne die Datei ändert sich nichts; einschalten: einmal
  `python3 -m unterrichtsassistent einrichten` und `python3 tools/pdf_kurzlinks.py --vergeben`, Prüfung `--pruefen` in die Prüfliste.
  Blätter werden dadurch nicht neu exportiert.
- Viewer: In schmalen Desktop-Fenstern (bis 1250 px) behält der Titel seinen Platz (Seitenzahl ausgeblendet, „Teilen“ nur als Symbol).

## 0.19.0 (27.12.2026)
Ursachen aus dem Schülertest (2766 Befunde) statt Nachbesserung einzelner Blätter:
- Schreibfelder: `::: karo` ohne `zeilen=` bekommt seine Höhe aus der Lösung derselben Aufgabe (3 Karozeilen je getippter Zeile, mindestens 3
  Zeilen; Brüche, Listen und Tabellen zählen mit, ein „**Erwartungshorizont**“ hinter der Musterantwort nicht). `zeilen=` bleibt für Zeichnungen und Felder ohne Lösung. `tools/pruefe_schreibraum.py`
  meldet von Hand geschätzte Höhen als Fehler (Ausnahme: `grund="…"` am Feld). **Fach-Repos müssen `zeilen=` dort streichen.**
- Selbsteinschätzung (Ampel) und individuelle Übung stehen in einem Kasten nebeneinander; Verweise auf das eigene Blatt ohne dessen Bezeichnung.
- Umbruch: Absätze eines Aufgabenauftrags werden nie geteilt (auch nicht, wenn die Aufgabe umbrechen darf); eine Quellenzeile bleibt bei ihrer Tabelle.
- Karofelder zu Teilaufgaben a), b) stehen bündig mit den übrigen Feldern (ragten rechts über den Satzspiegel). Kompetenzcheck eines UV: Verweise
  immer in eigener Zeile.
- Lücken (`breite=`) sind mindestens so breit, wie das Lösungswort in Handschrift braucht (2,5 mm je Zeichen und 4 mm).
- Tabellen in Aufgaben und Teilaufgaben nutzen immer den ganzen Satzspiegel. Titel mit Anführungszeichen stehen im Ü-Blatt in ‚…‘.
- Tabellen im Beispielkasten bleiben im Rahmen (ragten rund 2 mm heraus).
- Tabellenunterschrift und Quelle bleiben bei ihrer Tabelle. `selbstcheck.py` erkennt auch „::: kompetenzcheck“ ohne Klammern.
- `tools/selbstcheck.py --pruefen`: Aufforderungen „Ampel ankreuzen“ auf Blättern ohne gedruckte Ampel sind ein Fehler.
- Kompetenzcheck in mehreren Listen (Teil A, B, C): Für die Grenze von 8 Punkten zählt die Summe des Blatts; kurze Teile fehlten sonst im Druck.
- Weniger halbleere Seiten: berechnete Tabellen (ab 4 Zeilen) und Aufgaben mit mehreren Schreibfeldern dürfen über die Seite laufen.
- `tools/pruefe_schreibraum.py`: `.neueseite` ohne `grund="…"` ist ein Fehler (von Hand gesetzte Umbrüche ließen halbleere Seiten). **Fach-Repos müssen sie
  streichen oder begründen.**
- Tabellen zum Ausfüllen: Zeilen mit `[Antwort]{.loesung}` bekommen ihre Höhe aus der Antwort und der Spaltenbreite (kurze Antworten 8 mm).
  Nicht gewählte Breiten („|---|---|“ über 72 Zeichen) und solche, in denen die Antworten viel höher würden, rechnet der Filter neu.
- PDF: Karofelder werden am Seitenende höchstens um die Hälfte (mindestens 4 Zeilen) verlängert. Ist die letzte Seite weniger als
  halb gefüllt, werden berechnete Felder und Tabellenzeilen um höchstens 20 % gekürzt (aufgerundet), wenn dadurch eine Seite wegfällt.
- PDF: Auf einer Seite bleibt höchstens ein Viertel frei, sonst rückt der Inhalt der folgenden auf (Felder teilen, Kästen umbrechen, Abstände bis ein Viertel enger). Neu
  `tools/pruefe_leerraum.py`: nennt die Seiten, auf denen etwas Unteilbares (Abbildung, Freifläche) doch eine Lücke lässt.
- Umbruch: kein einzelnes Wort auf der letzten Zeile, Titel, Tabellenköpfe, Tipps und Merksätze gleichmäßig umbrochen, keine Silbentrennung in
  Merksätzen, Beispielen, Tabellenköpfen und fetten Wörtern unter 15 Zeichen; mindestens drei Zeilen eines Absatzes je Seite; Text bleibt bei Liste,
  Tabelle, Lückentext, Beispiel, Freifläche und Bild (auch mit Bildbeschreibung dazwischen).
- Neu: Kurztest und Übung nach Maß (`tools/selbstcheck.py`, Datenformate Abschnitt 17). Mit `selbsteinschaetzung: online` steht auf dem Blatt statt der
  Ampel nur ein QR-Code; dahinter schätzt ein Kurztest im Stil der Lernlandkarte jede Kompetenz ein und stellt die passenden Aufgaben als PDF
  zusammen. Die Lösung ist eine eigene PDF und öffnet sich erst nach einer Wartezeit (`loesung_nach`, Standard 10 Minuten); beides zeigt der
  Dokument-Viewer der Website, auch auf den Kurzpfaden (`vorschau/`). Fragen und Zusatzaufgaben liegen im Fach-Repo unter `selbstcheck/`. Standard bleibt `gedruckt`.
- Schneller: YAML-Köpfe werden je Lauf nur einmal gelesen (Metadaten der Ü-Blätter).
- Ketten aus drei oder mehr Arbeitsanweisungen („Stelle … . Miss … . Notiere …“) und Fälle „A: … B: …“ stehen untereinander.
- Titel und Aufträge: `~tief~`, `*kursiv*` und Unicode-Ziffern (CO₂, Zn²⁺) wie im Text gesetzt; Aufträge der Freifläche 9,5 pt, nicht kursiv.
- Neu `tools/pruefe_blattsatz.py`: Hinweise auf Messwertketten im Fließtext, doppelte Zählung „Schritt n“ und Sätze, die eine Lösung
  vorwegnehmen.
- Neu `tools/pruefe_rechnungen.py` (rechnet Zahlenketten mit Einheiten nach), `tools/pruefe_schuelertext.py` (Lehrkraft- und Werkzeugsprache
  im gebauten Schülertext) und `tools/pruefe_begriffe.py` (Hinweisliste: Fachbegriff vor seiner Einführung; Endungen aus
  `fachdaten/<fach>/begriffe.yaml`). Im Fach-Repo einmal `python3 -m unterrichtsassistent einrichten`.

## 0.18.0 (26.12.2026)
- Wanderer auf dem Faden: dasselbe Motiv darf in `reise:` in mehreren Abschnitten stehen.
- Lernlandkarten passen sich auf der Seite für Lernende dem Gerät an: `lernlandkarte.gliedere()` zerlegt das Plakat in Stationen, Schilder,
  Kästen und Etappen, `site/templates/_landkarte.js` ordnet sie im Browser nach der Breite in 2, 3, 4 … Spalten am Faden entlang an
  (Kästen, Nebenroute, Wanderer und bewegte Bilder eingeschlossen). Ist genug Platz, dass die Schrift lesbar bleibt, steht dort das Plakat;
  ebenso im Druck und ohne JavaScript. Kein seitliches Scrollen mehr. Druckversion und UV-Seite bleiben, wie sie sind. Karten ohne
  Etappen (`data-etappe`) oder Faden (`data-faden`) zeigen das Plakat.

## 0.17.0 (26.12.2026)
- Lernlandkarten: neues Feld `nur_intern: true`. Die Seite für Lernende entsteht dann nur auf der internen Website („Für Lernende“), nicht mit
  den Klausurseiten auf der Domain, und zeigt keinen Link zum Teilen (z. B. bis alle Zustimmungen vorliegen). Ohne das Feld ändert sich nichts.

## 0.16.0 (26.12.2026)
- Lernlandkarten bewegen sich auf der Seite für Lernende (`lernlandkarte.animiere()`): Zu jedem Bild mit `data-motiv` kann im Fach-Repo eine
  animierte Fassung `site/lernlandkarte/<motiv>.svg` liegen. Neue Felder der UV-Datei `unterwegs:` (bewegte Bilder an der Strecke) und
  `reise:` (was auf dem Faden wandert). Knopf „Animationen aus“, Standbild bei „Bewegung reduzieren“, ohne JavaScript und im Druck;
  Pause, solange die Karte nicht zu sehen ist. Druckversion und UV-Seite zeigen weiter das gezeichnete Bild. Ohne solche Dateien ändert sich nichts.

## 0.15.0 (24.12.2026)
- Freifläche: Aufträge im `hinweis=` stehen untereinander, je Satz eine Zeile mit Punkt davor; „① … ② …“ am Satz- oder Gliedende ebenso.
  Nummern im Satz („Berechne ① und ②“) bleiben.
- Nummerierte Schritte werden auch nach einem harten Zeilenumbruch erkannt (gleicher Einzug für alle Schritte).

## 0.14.0 (24.12.2026)
- Nummerierte Schritte stehen untereinander, nie nebeneinander im Fließtext: „(1) … (2) …“, „① … ② …“ und „Schritt 1: … Schritt 2: …“ in
  einem Absatz bekommen je Schritt eine eigene Zeile (alle Fassungen, auch Word). Verweise im Satz („verschiebt (1) nach rechts“) bleiben.
- Listen in Wissenssicherung und Merkkasten linksbündig.
- Formelsatz: Index sitzt auch hinter „(OH)“ und „[…]“ auf der Zeile; Bindungsstriche (H₂C=CH₂) und Ladungszahlen in Klammern („2 · (3+)“)
  ohne die Abstände von Rechenzeichen.

## 0.13.2 (24.12.2026)
- `bildauftrag.py fertig`: keine zweite Hülle `::: lehrkraft` bzw. `::: loesung`, wenn das Todo schon in einem solchen Kasten steht.
- `bildauftrag.py auftrag`: „Avoid this.“ steht in der Prüfliste beim Satz, auf den es sich bezieht, nicht als eigener Punkt.

## 0.13.1 (24.12.2026)
- `deploy/webserver-einrichten.sh`: Das Abholen löscht frühere Stände von `site` sofort (Reflog, `git gc --prune=now`), statt sie wochenlang
  aufzuheben, und bricht bei weniger als 1 GB freiem Platz mit einer Meldung ab (`MIN_MB`). Auf einer bestehenden VM das Skript einmal erneut starten.
- `docs/betrieb-runner.md`: was auf der Platte des Runners Platz braucht und wie man nachsieht.

## 0.13.0 (23.12.2026)
- Feste Leerzeichen, wo ein Umbruch das Lesen stört (alle Ausgaben): Zahl und Einheit („100 °C“), Verweis und Nummer („AB 05“), „z. B.“,
  Vorzahl und Formel („3 H₂“), kleine Anzahl und kurzes Nomen („2 Atome“), Pfeil und „+“ mit dem Wort danach. Prüfungen, die Text aus dem
  Export vergleichen, müssen feste Leerzeichen (U+00A0) wie Leerzeichen behandeln.
- Silbentrennung nur noch im Fließtext und nur bei langen Wörtern; in Listen, Beispielen, Merksätzen und Kästen aus.
- Index hinter einer Klammer (Mg(NO₃)₂) sitzt an der Klammer; Dezimalkomma in Formeln ohne Lücke.
- Kasten „Individuelle Übung“ flach (Link in der Zeile, QR-Code 15 mm), Kopfleiste der Wissenssicherung flach: weniger fast leere letzte Seiten.
- Kompetenzcheck: Verweise auf Aufgaben auch bei Listen in eigener Zeile, wenn er nicht mehr hinter den Satz passt; Stufen („noch nicht“) in einer Zeile, Tabelle darf zwischen
  Zeilen umbrechen. Verweis „→ Heft, <Thema>“ für Stoff ohne Blatt erlaubt.
- Freifläche mit Gerüst wächst mit dem Bild (`min-height`), statt es abzuschneiden.

## 0.12.0 (22.12.2026)
- Interne Website mit den Seiten für Lernende (`werkzeuge/lernende.py`): klickbare Lernlandkarten und Klausurseiten unter `lernende/`,
  Kurzpfade der Ü-Blätter unter `<code>/`, AR-Modelle unter `ar/` (Fachwerkzeug `ar_modelle.py` und gebaute `ar/ausgabe/`), Übersicht
  „Für Lernende“ in der Navigation, Knopf „Klickbare Karte“ auf der UV-Seite. Alle Verweise relativ; PDFs aus demselben Bau.
  QR-Codes und „Link teilen“ zeigen weiter auf die öffentliche Domain. Der Klausurzugang bleibt nur öffentlich.
- `deploy/webserver-einrichten.sh`: `/<code>` und `/ar/…` leiten in den Ort `START` weiter, Dateityp für USDZ. Auf einer bestehenden VM
  das Skript einmal erneut starten.

## 0.11.0 (22.12.2026)
- Formeln brechen im Text nie um: Der Filter fasst eine Formel mit dem direkt angrenzenden Text (Punkt, Bindestrich, Klammer) in
  `span.formel` zusammen (`white-space: nowrap`). Lange Gleichungen mit `formel_umbruch` teilen weiter an Pfeil und „+“.
- Reaktionspfeil im Text neben einer Formel lang (⟶) wie in abgesetzten Gleichungen; Verweispfeile („→ AB 08“) bleiben kurz.
- Absatz „Tabelle n: …“ unter einer Tabelle im Stil der Bildunterschrift; 3 pt Luft um abgesetzte Gleichungen.

## 0.10.0 (22.12.2026)
- Kasten der Problemfrage (`::: leitfrage`) mit `leitfrage_schueler: leer` in `fach.yaml` in der Schülerfassung leer zum Eintragen; Lösung und
  Lehrkraftfassung zeigen die Frage als Vorschlag. Ohne das Feld ändert sich nichts. Ausnahme je Kasten: `gedruckt=ja`, Höhe mit `hoehe=`.
- Pool-Aufgaben dürfen `quelle:` tragen (z. B. Abitur als Vorbild), wie Pool-Materialien.

## 0.9.1 (22.12.2026)
- `bildauftrag.py pruefe` lässt Texte mit `aria-hidden="true"` aus (gezeichneter Farbrand hinter einem Wort).

## 0.9.0 (22.12.2026)
- Bildauftrag (`tools/bildauftrag.py`, `docs/bildauftrag.md`): Rahmen, mit dem jedes Modell Abbildungen nach den Beschreibungen im Material
  zeichnen kann. `auftrag` stellt Beschreibung, Zeichenstil des Fachs, Muster und Abnahmeliste zusammen, `pruefe` misst das Bild im Browser
  (Text abgeschnitten, überlappend, verdeckt, zu klein, zu blass, fehlende Beschriftung), `fertig` trägt es ein, `luecken` und `entwurf`
  helfen, vorhandene Bilder nachträglich zu beschreiben.
- Abbildungsbeschreibungen auch ohne Blatt (`docs/abbildungen/ohne-blatt/`, Attribut `datei=`), z. B. für Folien und Lernlandkarten.
  `abbildungen_inventar.py --pruefe` lehnt unausgefüllte Entwürfe ab und ordnet Bilder dem Skript zu, dessen Code sie nennt.

## 0.8.0 (20.12.2026)
- Selbst gehosteter Runner (keine GitHub-Actions-Minuten für private Fach-Repos): `deploy/runner-einrichten.sh` installiert
  Pakete, Benutzer `runner` und das Runner-Programm (Prüfsumme) und registriert es mit Label `vm` als Dienst; Anleitung
  `docs/betrieb-runner.md` (Ablauf, Netz, Sicherheit, Repo-Variablen `RUNNER` und `RUNNER_UPLOAD`). `betrieb-server.md`,
  `betrieb-github.md` und `neues-fach.md` beschreiben den Bau aus dem Sammel-Branch auf dem Runner und den wöchentlichen Sammel-PR.

## 0.7.0 (19.12.2026)
- Keine Kursdaten im Fach-Repo (Lehrkraft 19.12.2026): Klausuren heißen nach Stufe, Thema und Nummer (`q1-saeuren-basen-12`,
  „Q1 Säuren und Basen 12“). `klausur_bauen.py` gleicht vor jedem Bau mit allen Klausuren ab (Baupläne in `pool/bauplaene/` und
  kurze Einträge früherer Klausuren in `pool/bauplaene/frueher/`): gleiche Auswahl oder mehr als die Hälfte gemeinsamer Aufgaben
  ist ein Fehler (`ueberlappung_erlaubt:` als Ausnahme). `ohne:` nennt auch Klausuren (Dateiname oder Kennung). Neu `--kurs` und
  `--datum` für Kopf und Titelblatt, ohne dass sie im Bauplan stehen. `pruefe_pool.py` prüft `frueher/`. `verwendet:` wirkt im
  Altbestand weiter, `--verbuchen` ist veraltet. `klausurzugang.py`: Bauplan ohne `datum` ist erlaubt (Sperrfrist = `freigabe_ab`).

## 0.6.1 (19.12.2026)
- Klausurseiten und Lernlandkarten verweisen aufeinander, wenn sie ein Blatt gemeinsam haben („Klausur vorbereiten“ auf der Karte,
  „Der rote Faden“ auf der Klausurseite); die Startseite listet nur noch Klausurseiten ohne Lernlandkarte.

## 0.6.0 (19.12.2026)
- Modul Lernlandkarten (`tools/lernlandkarte.py`, `datenformate.md` Abschnitt 16): Die Seite für Lernende entsteht je UV aus der
  UV-Datei (`lernlandkarte.seite`), nicht mehr als Eintrag in `klausurseiten.yaml`; alle Stationen sind klickbar, nichts wird
  verdeckt (die Seite bildet keinen Kursstand ab). Neben dem Titel „Druckversion“ und „Link teilen“, auf der UV-Seite der Website
  „Druckversion“ und „Link zum Teilen kopieren“. `verweise:` für Stationen ohne Blatt, Übersicht und `--pruefe`, Lernlandkarten
  auf der Startseite der Domain.

## 0.5.0 (19.12.2026)
- Lernlandkarte je UV (`tools/lernlandkarte.py`, `datenformate.md` Abschnitt 16): Feld `lernlandkarte:` der UV-Datei zeigt das Plakat
  oben auf der UV-Seite, mit Druckseite (A3 hochkant je Blatt); `tools/lernlandkarte_pdf.cjs` schreibt Druckvorlage und Vorschau.
- Klausurseiten: Seite mit `lernlandkarte:` zeigt die Karte klickbar statt des Linienplans (Station öffnet das Arbeitsblatt,
  Knopf „Lösung“ in der Vorschau); Stationen ohne Blatt auf der Seite sind mit einer Haftnotiz verdeckt. Ordner ohne Klausurdatum erlaubt.

## 0.4.0 (19.12.2026)
- `tools/klausur_bauen.py`: Rückgabefassung des Erwartungshorizonts `<name>_Rueckgabe.md` (nur mit `layout`; Bauplan
  `rueckgabe: false` schaltet ab): erwartete Leistungen je Teilaufgabe ohne Korrekturhinweise (`*Hinweis:*` u. ä.) und ohne AFB,
  Spalte „erreicht“, Lösungsbilder, Ergebnis und Notentabelle mit Wortnote, Notenpunkten und BE. `--export` exportiert sie mit.
- YAML-Kopf `fassungen: [schueler]` beschränkt den Export auf diese Fassungen (`individuelle_uebung.fassungen`).

## 0.3.0 (18.12.2026)
- `fach.yaml`: optionales Feld `fachstil` (Stylesheets des Fachs, nach `styles/arbeitsblatt.css`); `tools/fach.py --stil`,
  `tools/export.sh` bindet sie ein, der Stempel der Website zählt sie (und die Fachfilter) mit. Erster Nutzer: Informatik.
- Operatorenliste auch im Format `listen: [{…, operatoren: […]}]` (eine Liste je offiziellem Dokument, Informatik):
  `fach.operatoren()`, genutzt von `pruefe_ustd.py`, `aufgabenpool.py` und `website.py`.
- `tools/export.sh`: `MAX_SEITEN=n` meldet Fassungen mit mehr Seiten (Exit 1), wie im Informatik-Repo bisher.
- `neues-fach.md`: Hinweise für ein Fach-Repo, das schon Inhalte hat.

## 0.2.0 (18.12.2026)
- Kern ist jetzt ein installierbares Python-Paket `unterrichtsassistent` (`pyproject.toml`), statt als Kopie unter denselben Pfaden
  im Fach-Repo zu liegen. Werkzeuge unter `unterrichtsassistent/werkzeuge/`, dazu `filter/`, `site/`, `styles/`, `deploy/`, `docs/`.
- Pfade getrennt: `ROOT` = Fach-Repo (`UA_FACH` bzw. Suche nach `fach.yaml`), `KERN` = Paket (`werkzeuge/pfade.py`).
- `python3 -m unterrichtsassistent einrichten [--pruefe]`: Weiterleitungen `tools/<name>.py` im Fach-Repo, Umstieg von der Kopie
  (ersetzt `tools/kern.py` und `kern.yaml`). `python3 -m unterrichtsassistent pfad <name>` findet Kerndateien.
- Fach-eigene statische Dateien: `site/static/` im Fach-Repo ergänzt die Website (3D-Moleküle und 3Dmol.js gehören jetzt zu Chemie).
- Beispielfach `beispiel/` und Kern-Test `tests/test_beispiel.py`; dabei behoben: `tools/dokumente.py` ohne `gbu.py`,
  `tools/lernszenario.py` ohne `lernszenarien/`.
- `tools/oeffentlich.py`: Namen, die zugleich allgemeine Wörter sind, stehen jetzt in `herkunft/personen.yaml`
  (`allgemeine_woerter:`) statt im Code.
- Öffentlich unter EUPL-1.2; Beispiele in der Doku ohne echte Namen.

## 0.1.0 (17.12.2026)
- Erste Fassung, übernommen aus dem Chemie-Repo (Stand nach dem Meilenstein „Unterbau fachneutral“): Werkzeuge, Filter
  `arbeitsblatt.lua`, `lernszenario.lua`, `oeffentlich.lua`, Website, Vorlagen, Deploy-Skripte, Format- und Betriebsdoku.
  Einbindung als Kopie mit `tools/kern.py` und `kern.yaml`.
