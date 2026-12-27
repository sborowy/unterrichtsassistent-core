# Formatspezifikation Arbeitsblatt (Chemie, A4) – V1.0

Stand: 15.11.2026. Abgeleitet in Claude Chat aus `Vorlage_Allgemein.docx`, vier
Beispieldateien und den daraus erzeugten AB 04 bis AB 09 (Originale:
`vorlagen/q2_gk_uv08/`). Umsetzung: `styles/arbeitsblatt.css` (HTML/PDF),
`filter/arbeitsblatt.lua` (Bausteine; Fassungen Schüler, Lösung, Lehrkraft, siehe Kapitel 5).

Stichproben gegen das docx-XML von AB 04 geprüft (15.11.2026): Ränder (851/1134 Twips),
Farben (002060, 0070C0, 404040, F2F2F2, FBFBFB), Schriften (Arial, Blokletters Balpen).

## Bausteine im Markdown

| Baustein (Spez.) | Markdown |
|---|---|
| 4.1 Kopf, 4.2 Randfelder, 4.3 Titel | YAML-Kopf: `fach`, `kurs`, `thema`, `aspekt`, `ab`, `titel` |
| 4.4 Zwischenüberschrift, Material-Abschnitt | `## Text`, `## M1: …`, `## Für Schnelle: …` |
| Versuchsüberschrift | `### Materialien:` usw. |
| 4.5 Leitfrage | `::: leitfrage` |
| 4.6 Merkkasten | `::: merkkasten` (Schlüsselbegriffe `**fett**`) |
| 4.7 Material | `::::: material` mit `::: geraete` und `::: chemikalien` |
| 4.8 Aufbau, 4.15 Abbildung | `![Abbildung n: Text](img/…png){width=95mm}` (ohne Text: ohne Unterschrift); der Filter setzt „Abbildung n:“ fett. In einer Aufgabe (eingerückt) volle Satzspiegelbreite |
| 4.9 Durchführung | nummerierte Liste `1.` |
| 4.10 Hinweiszeile | `::: hinweis` |
| 4.11 Entsorgung | `::: entsorgung`, Behälter als `[…]{.behaelter}` |
| 4.12 Tabelle | Pipe-Tabelle; Spaltenbreiten über die Zahl der Striche in der Trennzeile |
| 4.12 Tabelle mit Lösungseinträgen | Zelle `[Eintrag]{.loesung}` (leer in der Schülerfassung) |
| 4.13 Aufgaben | `:::: aufgaben` mit nummerierter Liste, Operator `**fett**` |
| 4.13 Aufgaben nach Zwischenabschnitt | `:::: {.aufgaben kopf=nein}`: ohne erneuten Aufgabenkopf, Nummerierung läuft weiter |
| 4.13 Aufgaben mit eigenem Kopf (Übungsblatt) | `:::: {.aufgaben kopf="A1 Lückentext (3 min)" nummer=neu}`: Aufgabenkopf mit eigenem Text; `nummer=neu` beginnt wieder bei 1 |
| Wortspeicher | `::: wortspeicher` (Kasten F2F2F2; der Filter setzt „Wortspeicher:“ fett davor) |
| Info-/Versuchskasten | `::: infokasten` (Kasten F2F2F2, Text links); Quellenzeile `[Quelle: …]{.quellenangabe}` |
| QR-Code mit Link | `::: qr` mit Text, `<https://…>` und `![](img/qr_….svg){width=30mm}` (QR rechts neben dem Text); QR-Code erzeugen: `python3 tools/qr.py <url> <ziel.svg>` |
| Checkliste | `- [ ] Ich kann …` (Kästchen zum Ankreuzen) |
| Neue Seite | `## Überschrift {.neueseite}`: die Überschrift beginnt eine neue Seite (nur HTML/PDF); ohne Überschrift `::: neueseite` … `:::`. Nur mit inhaltlichem Grund: `{.neueseite grund="verrät sonst die Antwort"}` (auch: neue Karte, neue Stunde, eigener Testteil), sonst Fehler in `tools/pruefe_schreibraum.py`; für den Satz bricht die Vorlage selbst um |
| Zeilenumbruch verhindern | automatisch (ab 0.13.0): Zahl und Einheit, „AB 05“, „Aufgabe 2“, „z. B.“, „3 H₂“, „2 Atome“, Pfeil und „+“ mit dem Wort danach. Sonst `\ ` (Backslash, Leerzeichen) |
| Kompetenzcheck | `::: kompetenzcheck` um eine Checkliste, jeder Punkt endet mit `→ AB 05, Aufgabe 3` (Syntax und Prüfung: `docs/datenformate.md` Abschnitt 6, `tools/pruefe_verweise.py`); Filter setzt Überschrift „Kompetenzcheck“ und Merksatz. Selbsteinschätzung (Lernleiter): `::: {.kompetenzcheck titel="Selbsteinschätzung" satz="…" ampel="sicher, unsicher, noch nicht"}`: eigene Überschrift und eigener Satz, die Checkliste wird eine Tabelle mit einem Kästchen je Stufe (Kopf grün, gelb, rot getönt); `|` im `satz` beginnt eine neue Zeile; der Verweis `→ AB …` steht in der Tabelle in einer eigenen Zeile unter dem „Ich kann …“; Verweise wie beim Kompetenzcheck |
| 4.13 Zusatzaufgabe | Listenpunkt beginnt mit „Zusatz:“ (Text, kein eigener Baustein) oder `## Für Schnelle: …` |
| 4.14 Karoraster | `::: karo` (nur Schülerfassung) vor der Lösung: Der Filter berechnet die Höhe aus der Lösung (3 Karozeilen je getippter Zeile, mindestens 3). `{.karo zeilen=4}` nur für Zeichnungen und Felder ohne Lösung, sonst Fehler in `tools/pruefe_schreibraum.py` (Ausnahme `grund="…"`); auch außerhalb von Aufgaben, z. B. unter „Beobachtung:“; `breite=140` (mm, Vielfaches von 5, Standard 175) für ein schmaleres Feld, z. B. im `::: qr`-Block links neben dem QR-Code |
| 5 Lösung | `::: loesung` bzw. `[…]{.loesung}` (nur Lösungsfassung) |
| Formeln, Größen | `$\ce{CH3-(CH2)7-COOH}$`, `$M(\ce{I2}) = \pu{254 g/mol}$`, Massenanteil `$\omega = \pu{10 %}$` |
| Teilaufgaben | Liste `a)`, `b)` in einer Aufgabe (eingerückt) |
| Lange Aufgabe mit Teilaufgaben | `:::: {.aufgaben .teilbar}`: Die Aufgabe darf über eine Seite laufen (sonst `break-inside: avoid` je Aufgabe); jede Teilaufgabe `a)` bleibt bei ihrem Karofeld. Für Übungsblätter mit Material und mehreren Teilaufgaben, je mit eigenem Schreibfeld (Beispiel: `blaetter/q2/gk_uv08/AB13_Uebungsaufgaben_Klausur.md`) |
| Test: Kopfzeile | `::: {.testkopf gruppe=A punkte=15}` → Zeile Name / Gruppe / Punkte ___ von Summe / Note; Summe zählt der Filter aus allen `[n]{.punkte}`, Warnung bei Abweichung von `punkte=` |
| Test: Punkte je Aufgabe | `[2]{.punkte}` am Ende der Anweisung → „(2 P.)“; nicht in Lösungen verwenden (dort „(1 P.)“ als Text) |
| Klausur: BE statt Punkte | YAML-Kopf `punkte_einheit: BE` → „(2 BE)“ und „BE: ___ von …“ im Testkopf |
| Erwartungshorizont (Aufgabenpool) | `::: erwartungshorizont` mit Tabelle Teil / Erwartete Leistung / AFB / BE: nur Lösungsfassung, Kasten wie Lösung mit Stichwort „Erwartungshorizont“; Spalten Teil, AFB, BE schmal (Filter). Format: `docs/datenformate.md`, Abschnitt 9 |
| Klausur: Material M1 … | `::::: klausurmaterial` um `## M1: …` und Inhalt (wird nicht über Seiten getrennt); erzeugt von `tools/klausur_bauen.py` |
| Erarbeitung: Freifläche | `::: {.freiflaeche titel="…" hoehe=70 hinweis="Zeichne: …"}` um das fertige Diagramm bzw. den Text: Schülerfassung leerer gestrichelter Rahmen (Höhe in mm, Kopf „Gemeinsam an der Tafel: <titel>“, mit `kopf="Allein oder zu zweit"` ein anderer Kopf für selbstständige Arbeit, Hinweis klein im Rahmen, je Satz eine Zeile, kein Karoraster), Lösungsfassung derselbe Rahmen mit Inhalt (Kapitel „Erarbeitung“). Optional `::: geruest` im Block (dann Rahmen `::::: {.freiflaeche …}`): Gerüst nur für die Schülerfassung, z. B. Bild mit leeren Rahmen und Überschriften der Teilbilder zum gemeinsamen Zeichnen; entfällt in Lösung und Lehrkraft |
| Farbige Hervorhebung | `[Text]{.farbe-a}` (grün) und `[Text]{.farbe-b}` (orange), fett: zwei Beispiele in der Erarbeitung unterscheidbar machen (z. B. zwei Säuren mit ihrem Stoffmengenverhältnis); Schüler-, Lösungs- und Lehrkraftfassung; die Word-Fassung zeigt den Text ohne Farbe |
| Erarbeitung: Lückentext | `[Wort]{.luecke}` (optional `breite=30mm`): Schülerfassung Schreiblinie passender Breite, Lösungsfassung Wort unterstrichen in 0070C0; Absätze in `::: lueckentext` bekommen mehr Zeilenabstand. (`[…]{.loesung}` entfernt den Text in der Schülerfassung ohne Linie, ist also kein Lückentext.) |
| Erarbeitung: Beispiel | `::: {.beispiel titel="…"}` mit Absätzen `**Schritt 1: …** …`: Kasten mit dunkelblauer Kopfleiste „Beispiel: <titel>“, Schritte mit Marke links; in beiden Fassungen; wird nicht über Seiten getrennt (außer länger als eine Seite) |
| Aufträge im Absatz | Drei oder mehr Arbeitsanweisungen hintereinander („Stelle … . Miss … . Notiere …“) und Fälle „A: … B: …“ setzt der Filter je in eine eigene Zeile (nicht in Lösung, Lehrkraft-Kasten, Beispiel) |
| Schritte im Absatz | „(1) … (2) …“, „① … ② …“, „Schritt 1: … Schritt 2: …“: Der Filter setzt jeden Schritt in eine eigene Zeile (alle Fassungen); in `::: beispiel` je Schritt ein Absatz. „1. … 2. …“ immer als Liste schreiben |
| Wissenssicherung (Lernleiter) | `::: wissenssicherung` um die Merksätze einer Karte (ersetzt `## Wissenssicherung` mit `::: merkkasten`): Kasten wie das Beispiel mit eingeschlossenem Titel „Wissenssicherung“ in der Kopfleiste, Rahmen und Kopfleiste gedecktes Violett (6F5F8F), Grund blass violett (F4F1F9), Schrift wie im Merkkasten (zentriert, Hervorhebung 002060); wird nicht über Seiten getrennt; in beiden Fassungen. Ein eingeschlossener `::: merkkasten` wird aufgelöst. Optional `titel="…"` ersetzt die Kopfzeile (z. B. „Wissenssicherung 2: …“). docx: einzellige Tabelle mit violettem Rahmen und Titelzeile |
| Erarbeitung: gemeinsame Aufgaben | `:::: gemeinsam` mit nummerierter Liste: Kopf „Gemeinsam bearbeiten:“ (`kopf="…"`), Nummern G1, G2 … mit eigenem Zähler über das Blatt (`nummer=neu` beginnt bei G1); die Aufgabennummern 1, 2 … laufen ungestört weiter; Verweis `→ AB 05, Aufgabe G1` |
| Erarbeitung: Auftrag an die Lehrkraft | `::: lehrkraft`: nur in der Fassung Lehrkraft (`<Name>_Lehrkraft.…`), nicht in der Lösung für die Lernenden, gelblicher Kasten mit Kopf „Für dich als Lehrkraft“; Handlungsschritte mit Minuten, Impulsfragen mit erwarteten Antworten, typische Fehler |
| Tipp auf dem Kopf (Individuelle Übung) | `::: tipp` mit dem Tipptext (ohne „Tipp:“) unter der Aufgabe: HTML/PDF kompakter Block im Textfluss, Text 9,5 pt kursiv in mittlerem Grau (6B6B6B) um 180° gedreht (`transform: rotate(180deg)`, die Blockgröße bleibt), ohne Präfix, damit die Lernenden ihn nicht sofort lesen; in beiden Fassungen. docx: normaler Absatz ohne Präfix, nicht gedreht. Wunsch der Lehrkraft 19.11., Präfix entfällt seit 20.11. |

Beispiel Test: `blaetter/sek1/jg10_uv01/Test_Saure_Loesungen_A.md` (Erwartungshorizont als
`::: loesung`, Microsoft-Forms-Fassung: `docs/forms-import.md`).

Beispiele: `blaetter/q2/gk_uv08/AB04_Iodprobe.md` bis `AB08_Seifenherstellung.md`.

Umwandlung vorhandener docx-Blätter (Format V1.0, Schüler- und Lösungsfassung):
`python3 tools/docx2md.py ABnn.docx ABnn_Loesung.docx -o blaetter/<…>/ABnn_Name.md`
(Erkennung und Grenzen im Kopf des Skripts; Ergebnis von Hand prüfen). Prüfung nach dem
Export: `python3 tools/pruefe_vollstaendigkeit.py ABnn.docx export/ABnn_Name.pdf --loesung
ABnn_Loesung.docx export/ABnn_Name_Loesung.pdf` (jedes docx-Wort im PDF, keine
Lösungsabsätze im Schüler-PDF).

Export: `tools/export.sh <blatt.md> [--png]`.

## Erarbeitung

Grundsatz „Erarbeitung vor Übung“ (CLAUDE.md, Entscheidung der Lehrkraft 18.11.); Checkliste für
neues Material: `docs/erarbeitung-checkliste.md`. Reihenfolge je neuem Aspekt: gemeinsam an der
Tafel (Freiflächen) → Sicherung (Lückentext) → vorgemachtes Beispiel → ein bis zwei gemeinsame
Aufgaben (G1, G2) → selbstständige Aufgaben. Länge und Sprachregeln für Aufgabensätze gelten für
die Erarbeitungstexte nicht; sie sind einfach, in kurze Absätze und nummerierte Schritte
gegliedert, Fachbegriffe fett. Pilot: `blaetter/q2/gk_uv08/AB05_Elektrophile_Addition_Iodzahl.md`.

```markdown
### Schritt 3: Das Bromonium-Ion entsteht

::: lehrkraft
**Schritt 3 (7 min):**

1. Vorhersage einholen: „Welches Elektronenpaar greift an?“ Erwartet: das π-Elektronenpaar.
2. Pfeil 1 und Pfeil 2 nacheinander an die Tafel zeichnen.

Typischer Fehler: Pfeil vom Brom zur Doppelbindung.
Animation/Video: zu suchen, z. B. Suchbegriff »…« (Quelle noch nicht geprüft).
:::

1. **Pfeil 1:** Das π-Elektronenpaar greift das δ+-Brom-Atom an. …

::: {.freiflaeche titel="Schritt 3: Bildung des Bromonium-Ions" hoehe=66 hinweis="Zeichne …"}
![](img/ab05_e3_bromonium.svg){width=128mm}
:::

::: lueckentext
Die Doppelbindung hat eine hohe [Elektronendichte]{.luecke}.
:::

::: {.beispiel titel="Mechanismus der Addition von Brom an Ethen"}
**Schritt 1: Edukte zeichnen.** …

**Schritt 2: Teilladungen eintragen.** …
:::

:::: gemeinsam
1. **Formuliere** den Mechanismus der Reaktion von Brom mit Propen wie im Beispiel.

   ::: loesung
   …
   :::
::::

:::: aufgaben
1. **Formuliere** …
::::
```

- **Freifläche:** Der Blockinhalt ist die Lösung (fertiges Diagramm, Tabelle, Text). Die Höhe
  (`hoehe`, mm, Standard 60) gilt für den leeren Rahmen der Schülerfassung; in der Lösungsfassung
  ist der Rahmen so hoch wie sein Inhalt. Rahmen 1 pt gestrichelt A6A6A6, Kopf F2F2F2 mit Titel
  10 pt fett 002060, Hinweis 8,5 pt kursiv 404040.
- **Bild fertig statt Gerüst (Entscheidung der Lehrkraft 23.11., Zeit knapp):** Zusammenhänge und Teilchenbilder stehen
  fertig gezeichnet auf dem Blatt, die Lernenden ergänzen nur kurze Lücken (Zahlen in einer Tabelle, Lückentext, im Diagramm
  Linien statt Wörtern). Dafür gibt es `::: schueler` (Gegenstück zu `::: loesung`): Inhalt nur in der Schülerfassung, z. B.
  die Fassung des Diagramms mit Lücken, während `::: loesung` die vollständige Fassung enthält. Gezeichnet wird nur, was die
  Lernenden selbst eintragen sollen (Gerüst, siehe unten). Für den Unterricht gibt es zusätzlich Projektionsfolien (16:9,
  Aufbau in Schritten) in `img/projektion/`; Erzeugung und Test: `tools/diagramme/README.md`.
- **Gerüst (`::: geruest`):** Bei Wirkungszusammenhängen (Beispiel: Nachlieferung bei der Titration, AB 18) zeigt die
  Lösung das fertige Diagramm, die Schülerfassung ein Gerüst aus Rahmen und Überschriften der Teilbilder
  (gestrichelt, großzügiger Platz); Freifläche `hoehe` = Gerüsthöhe + Kopf + Hinweis + Reserve. Beide Bilder
  entstehen im selben Skript (`tools/diagramme/q1_uv01_nachlieferung.py`, Gerüst `…_geruest.svg`). In der docx-Fassung
  steht das Gerüst (SVG mit PNG-Ersatzbild) im Rahmen. Die Freifläche wird dafür mit `:::::` geöffnet, das Gerüst mit `:::`.
- **Lehrkraft-Auftrag:** an jeder Freifläche und vor jedem Beispiel. Die Zeiten passen zum Verlauf
  der Stundendatei (Phase „Gemeinsam an der Tafel“). Rahmen und Randleiste C9A227, Füllung FFF8E5,
  Kopf 7A5C00, Text 9,5 pt schwarz (bewusst anders als Lösung und Merkkasten).
- **Keine erfundenen Quellen:** Animationen und Videos nur mit belegter URL und belegtem Titel
  (`referenzen:` im YAML-Kopf, `docs/datenformate.md` Abschnitt 7). Ohne Beleg steht im
  `lehrkraft`-Block „Animation/Video: zu suchen, z. B. Suchbegriff »…« (Quelle noch nicht geprüft)“.
- **Diagramme:** als SVG aus einem Generator-Skript in `tools/diagramme/` (README dort); im
  Markdown die SVG einbinden; die docx-Fassung enthält das SVG mit PNG-Ersatzbild (Pandoc mit `rsvg-convert`,
  `docs/datenformate.md` Abschnitt 7).
- **docx:** Freifläche, Beispiel und Lehrkraft-Auftrag als gerahmte einzellige Tabelle (leere
  Freifläche mit Mindesthöhe), G-Nummern als Text „G1.“, Lücke als Unterstriche; Inhalte der
  Freifläche und Lehrkraft-Aufträge nur im Lösungs-docx.
- Test: `python3 tests/erarbeitung/test_erarbeitung.py [--docx-bilder]` (Fixture, HTML, docx,
  Verweise, Export zum Ansehen).

## Korrekturen nach Abgleich mit `Vorlage_Allgemein.docx`

- **4.1/4.2 Kopf und Randfelder:** In der Vorlage gibt es keine zwei Randfelder, sondern
  **einen** grauen Balken (D9D9D9) über die volle Papierbreite, 210 mm × 6,6 mm, hinter dem
  Text, vertikal mittig zum Kopf (gemessen im Export: 12,8–19,4 mm von oben). Die Kopffelder
  sind weiß und liegen davor; sichtbar bleiben links und rechts nur die Enden. Die
  AB-Nummer steht im rechten Ende.
- **4.14 Karoraster:** im HTML/PDF als Vektorgrafik (Linien 0,5 pt, Kästchen exakt 5 mm),
  nicht als Hintergrundbild, weil Chromium Hintergründe beim Drucken grob rastert.
  **Auffüllen bis zum Seitenende (nur PDF, `tools/html2pdf.cjs`):** Endet eine Aufgabe mit einem Karo-Schreibfeld
  (`.karo` als letztes Element) und beginnt die nächste Einheit wegen `break-inside: avoid` oder eines Umbruchs
  davor erst auf der folgenden Seite, wird das Feld um ganze 5-mm-Zeilen bis zum Seitenende (1,5 mm Reserve)
  verlängert, höchstens um die Hälfte des Feldes (mindestens 4 Zeilen). Gilt nur für Karofelder, nie für Freiflächen (Diagramm, Mechanismus, Tabelle), auch wenn eine
  Aufgabe davor mit einer Freifläche endet. Die Seitenumbrüche werden mit Chromiums Mehrspalten-Layout
  (Spalte = Seite) vorab ermittelt; die Verlängerung gilt nur, wenn das PDF danach dieselbe Seitenzahl hat.
  **Leerraum begrenzen (Lehrkraft 26.12.2026, Versuch; nur Felder mit berechneter Höhe):**
  1. Ist die letzte Seite (oder die Seite vor einem begründeten Umbruch) weniger als halb gefüllt, werden Karofelder und Tabellenzeilen um 5,
     10, 15 oder höchstens 20 % kürzer, auf ganze Karozeilen aufgerundet und nie unter 3 Zeilen, wenn dadurch eine Seite wegfällt.
  2. Höchstens ein Viertel einer Seite bleibt frei, sonst rückt der Inhalt der folgenden auf: Das erste Karofeld dort wird geteilt
     (mindestens 3 Zeilen je Teil), ein zusammengehaltener Kasten oder eine Aufgabe darf umbrechen, die Felder davor werden bis zu
     20 % kürzer, oder die Abstände zwischen den Blöcken der Seite werden bis zu einem Viertel enger. Das gilt nicht für die letzte Seite und nicht vor `.neueseite grund="…"`. Abbildungen, Freiflächen und Tabellenzeilen
     werden nie geteilt; bleibt dort eine Lücke, nennt sie `python3 tools/pruefe_leerraum.py ORDNER` (fertige PDF).
  Test: `tests/karo/test_karo.py`.

## Abweichungen der HTML-Umsetzung

- Blokletters Balpen ist nicht installiert; Ersatz Arial/Liberation Sans. Webfont und
  Lizenz sind zu klären.
- Kopf: Zeile 2 (leer) ist nicht als eigene Zeile umgesetzt; Mindesthöhe der Kopfzeile
  entspricht den Zeilen 1 und 2 zusammen.
- Nummerierung im docx ist von Hand getippt („1.“ + Tab). In HTML ist sie automatisch und
  über das Blatt fortlaufend.
- Seitenumbrüche: Aufgabe und Schreibfeld werden nicht getrennt; dadurch kann eine
  Aufgabe früher auf die nächste Seite rutschen als im docx.

---

Die folgende Spezifikation ist unverändert aus dem Chat übernommen.

## 1. Seite

| Eigenschaft | Wert |
|---|---|
| Format | A4 hoch, 210 mm × 297 mm |
| Rand oben, rechts, unten | 15 mm |
| Rand links | 20 mm |
| Satzspiegelbreite | 175 mm |
| Abstand Kopf-/Fußzeile zum Seitenrand | 12,5 mm (in der Vorlage definiert, aber leer) |
| Kopfzeile (Seitenkopf) | keine; der Kopf ist ein Baustein auf Seite 1 (siehe 4.1) |
| Fußzeile | keine |
| Seitenzahlen | keine in der Vorlage und in AB 04 bis AB 09 |
| Folgeseiten | ohne Kopf, Inhalt beginnt am oberen Rand |

## 2. Typografie

Schriften: **Arial** (gesamter Inhalt), **Blokletters Balpen** (Kleintext im Kopf,
Aspektzeile, Randfelder).

| Element | Schrift | Größe | Stil | Farbe | Ausrichtung | Abstand vor / nach | Zeilenabstand |
|---|---|---|---|---|---|---|---|
| Thema im Kopf | Arial | 14 pt | fett | 000000 | zentriert | 0 / 0 | 1,0 |
| Kurs, „Datum:“ im Kopf | Blokletters Balpen | 7 pt | normal | 000000 | zentriert bzw. links | 0 / 0 | 1,0 |
| Aspektzeile im Kopf | Blokletters Balpen | 12 pt | fett | 002060 | zentriert | 2 pt / 2 pt | 1,0 |
| Randfeld (AB-Nummer, Kennung) | Blokletters Balpen | 6,5 pt | normal | 404040 | rechtsbündig bei 200 mm | 0 / 0 | 1,0 |
| Titel | Arial | 16 pt | normal | 000000 | Blocksatz | 6 pt / 0 | 1,5 |
| Zwischenüberschrift | Arial | 10 pt | fett | 002060 | links | 10 pt / 0 | 1,15 |
| Versuchsüberschrift („Materialien:“ usw.) | Arial | 11 pt | fett | 000000 | links | 12 pt / 0 | 1,15 |
| Fließtext | Arial | 11 pt | normal, Fachbegriffe fett | 000000 | Blocksatz | 6 pt / 0 | 1,15 |
| Aufgabenkopf | Arial | 11 pt | fett kursiv | 002060 | links | 12 pt / 0 | 1,15 |
| Aufgabe, Durchführungsschritt | Arial | 11 pt | normal, Operator fett | 000000 | links | 4 pt / 0 | 1,15 |
| Hinweiszeile | Arial | 11 pt | kursiv | 0070C0 | links | 6 pt / 0 | 1,15 |
| Tabellenkopf | Arial | 10 pt (schmale Spalten 9 pt) | fett | 000000 | links | 0 / 0 | 1,15 |
| Tabellenzelle | Arial | 10 pt (schmale Spalten 9 pt) | normal | 000000 | links | 0 / 0 | 1,15 |
| Materialtabelle, Kopf | Arial | 11 pt | fett | 000000 | zentriert | 2 pt / 2 pt | 1,15 |
| Materialtabelle, Inhalt | Arial | 10 pt | normal | 000000 | links | 2 pt / 2 pt | 1,15 |
| Entsorgungsbox | Arial | 9 pt | Stichwort fett | 000000, Behälter 0070C0 | links | 3 pt / 3 pt | 1,15 |
| Bildunterschrift | Arial | 9 pt | „Abbildung n:“ fett | 000000 | zentriert | 2 pt / 4 pt | 1,15 |
| Tabellenunterschrift (Absatz „Tabelle n: …“ unter der Tabelle) | Arial | 9 pt | „Tabelle n:“ fett | 000000 | zentriert | 2 pt / 4 pt | 1,15 |
| Lösungstext | Arial | 10 pt | normal | 0070C0 | links | 2 pt / 2 pt | 1,15 |
| Fußnote | Arial | 10 pt (Formatvorlage der Vorlage) | normal | 000000 | links | 0 / 0 | 1,0 |

Tiefgestellte und hochgestellte Zeichen in Formeln: echte Tief-/Hochstellung, kein
Sonderzeichen.

## 3. Farben

| Hex | Verwendung |
|---|---|
| 000000 | Text |
| 002060 | Akzentfarbe: Aspektzeile, Zwischenüberschriften, Aufgabenkopf, Leitfrage, hervorgehobene Begriffe im Merkkasten |
| 0070C0 | Hinweiszeile, Behältername in der Entsorgungsbox, Lösungstext, Doppelbindung und Elektronenpfeile in Abbildungen |
| 404040 | Text im Randfeld |
| 7F7F7F | Rahmen der Kopftabelle |
| A6A6A6 | Rahmen von Material- und Ausfülltabellen |
| D9D9D9 | Karoraster, Rahmen von Leitfrage, Merkkasten, Entsorgungsbox und Lösungsfeld, Füllung der Randfelder |
| F2F2F2 | Füllung Tabellenkopf, Füllung Entsorgungsbox |
| FBFBFB | Füllung Kopfzellen (Zeilen 1 und 2), Füllung Leitfrage |
| FFFFFF | Seitenhintergrund, Aspektzeile, Merkkasten, Lösungsfeld |

## 4. Bausteine

Alle Kästen und Tabellen sind 175 mm breit (volle Satzspiegelbreite), Ecken eckig.
Zellenabstand innen, wenn nicht anders angegeben: oben/unten 3 pt, links/rechts 1,9 mm.

### 4.1 Kopf (nur Seite 1)
- **Zweck:** Fach und Kurs, Thema, Datum, Aspekt der Stunde.
- **Aufbau:** Tabelle 175 mm, drei Spalten 20 mm / 120 mm / 35 mm, drei Zeilen.
  - Zeile 1 links: „Chemie <Kurs>“. Mitte (über Zeilen 1 und 2 verbunden, vertikal
    zentriert): Thema. Rechts: „Datum:“.
  - Zeile 2 links und rechts: leer.
  - Zeile 3 (über alle Spalten): Aspekt.
- **Rahmen:** außen und zwischen Zeile 2 und 3: 0,5 pt, 7F7F7F. Keine senkrechten
  Linien zwischen den Spalten, keine Linie zwischen Zeile 1 und 2.
- **Hintergrund:** Zeilen 1 und 2 FBFBFB, Zeile 3 FFFFFF.
- **Position:** frei positioniert, Oberkante 9,8 mm unter dem oberen Seitenrand,
  links am Satzspiegel.
- **Höhe:** Zeilen 1 und 2 je mindestens 2,8 mm, Zeile 3 mindestens 6,5 mm.

### 4.2 Randfelder
- **Zweck:** rechtes Feld trägt die Kennung des Blatts („QGK-UV08-AB04“, Lösung „QGK-UV08-AB04 L“;
  ohne ableitbares UV die AB-Nummer „AB 04“); linkes Feld leer.
- **Aufbau:** zwei graue Rechtecke ohne Rahmen, Füllung D9D9D9, Höhe 6,6 mm.
  - Rechts: 16,3 mm breit, vom Satzspiegelrand bis zur Papierkante.
  - Links: 22,1 mm breit, von der Papierkante bis 2 mm in den Satzspiegel, hinter dem Text.
- **Position vertikal:** an der Titelzeile verankert.

#### Kennung der Blätter (Entscheidung 20.11.)
- **Schema:** `<Stufe><Kurs>-UV<nn>-<Blatt>`, z. B. `QGK-UV06-AB01`, `QLK-UV03-AB02`, `EF-UV01-AB03`,
  `J10-UV01-Ü01`. Qualifikationsphase ohne Halbjahr (`QGK`, `QLK`), weil die UV-Nummern über Q1 und Q2
  durchlaufen. Abgeleitet aus `uv:` und `ab:` des Blatts, nicht eingetragen; Dateinamen bleiben.
  Ableitungstabelle, Umsetzung und Verweise: `docs/datenformate.md`, Abschnitt 5 „Kennung der Blätter“.
- **Druck (Wunsch der Lehrkraft 23.11.: nichts außerhalb des bedruckbaren Bereichs):** Randfeld rechts,
  Schrift 6,5 pt, **rechtsbündig verankert: rechte Kante der Kennung bei 200 mm** (10 mm vor der Papierkante),
  bei breiterer Schrift wächst sie nach links, nie nach rechts. Nach **jedem Bindestrich** ist ein Umbruch
  möglich (`<wbr>`, Filter-Metadatum `kennung_html`): „QGK-“ / „UV06-“ / „AB01 L“ (drei Zeilen, in Arial
  6,5 pt), „AB01 L“ bleibt zusammen; die längste Kennung „J10-UV01-TEST-20-P-A L“ braucht fünf Zeilen. Dafür
  endet der graue Kopf (Felder und Aspektzeile) bei 191 mm statt 195 mm (`--kopf-breite` in
  `styles/arbeitsblatt.css`, Spalte „Datum:“ 31 mm); zwischen 191 und 200 mm (`--kennung-platz`, 9 mm) steht die
  Kennung im Balken. Messung im Chromium-Seitenlayout mit breiteren Ersatzschriften (DejaVu Sans, +6 %
  Buchstabenabstand, fett) für alle Blätter: `python3 tests/kennung_rand/test_kennung_rand.py`.
- **Ändern:** nur die Zeile `muster:` in `lehrplan/kennung.yaml`.

### 4.3 Titel
- **Zweck:** Titel des Blatts, meist als Frage.
- **Aufbau:** eine Zeile direkt unter dem Kopf. Kein Rahmen.

### 4.4 Zwischenüberschrift
- **Zweck:** gliedert Infotext und Materialien („M1: …“).
- **Aufbau:** eine Zeile, bleibt mit dem folgenden Absatz zusammen. Folgeabsatz ohne Abstand davor.
- **Größe:** 13 pt fett in der Akzentfarbe, damit sie größer ist als die Überschrift der niedrigeren Ordnung (`###`, 11 pt fett). Regel: Überschriften höherer Ordnung sind nie kleiner als die der niedrigeren (Rückmeldung der Lehrkraft 24.11.2026).

### 4.5 Leitfrage
- **Zweck:** Fragestellung der Stunde.
- **Aufbau:** einzelliger Kasten, Text zentriert, 11 pt fett, 002060.
- **Leer in der Schülerfassung** (`leitfrage_schueler: leer` in `fach.yaml`): 16 mm hoch, Kopf „Unsere Problemfrage“ 9 pt links; der Kurs entwickelt
  die Frage und trägt sie ein. Lösung und Lehrkraft zeigen sie als Vorschlag. Ausnahme je Kasten: `gedruckt=ja`;
  `hoehe=12` (mm) für einen niedrigeren Kasten, wenn das Blatt sonst eine Seite länger wird.
- **Rahmen:** 1 pt, D9D9D9. **Hintergrund:** FBFBFB.
- **Abstände:** innen 8 pt oben und unten; außen 4 pt davor und danach.

### 4.6 Merkkasten
- **Zweck:** Merksatz oder Kerninformation.
- **Aufbau:** einzelliger Kasten, Text zentriert, 11 pt; Schlüsselbegriffe fett in 002060.
- **Rahmen:** 1 pt, D9D9D9. **Hintergrund:** FFFFFF.
- **Abstände:** je Absatz 6 pt davor und danach; außen 6 pt davor, 4 pt danach.
- **Symbol:** keines.

### 4.7 Material („Materialien:“)
- **Zweck:** Geräte und Chemikalien eines Versuchs.
- **Aufbau:** Versuchsüberschrift, darunter Tabelle mit zwei Spalten 65 mm / 110 mm.
  - Kopfzeile: „Geräte“ | „Chemikalien“.
  - Geräte: Fließtext, durch Kommas getrennt.
  - Chemikalien: Aufzählung mit Punkt (•), Einzug 6,3 mm hängend.
- **Rahmen:** 0,5 pt, A6A6A6, innen und außen. **Hintergrund:** Kopfzeile F2F2F2.
- **Piktogramme:** GHS-Symbol 6 mm hoch, in der Zeile direkt hinter dem Stoffnamen.

### 4.8 Aufbau („Aufbau:“)
- **Zweck:** Skizze des Versuchsaufbaus.
- **Aufbau:** Versuchsüberschrift, darunter Abbildung zentriert, ohne Rahmen und ohne Bildunterschrift.

### 4.9 Versuchsanleitung („Durchführung:“)
- **Zweck:** Arbeitsschritte.
- **Aufbau:** Versuchsüberschrift, darunter nummerierte Schritte.
- **Nummerierung:** „1.“, „2.“ …, je Versuch neu ab 1. Einzug 7,5 mm hängend.
- **Rahmen, Hintergrund:** keine.

### 4.10 Sicherheitshinweis (Hinweiszeile)
- **Zweck:** Schutzmaßnahmen und Zeitvorgaben zum Versuch.
- **Aufbau:** eine Zeile direkt unter der Durchführung, kursiv, 0070C0. Kein Rahmen, kein Symbol.

### 4.11 Entsorgung
- **Zweck:** Entsorgungsweg.
- **Aufbau:** einzelliger Kasten. Symbol, dann „Entsorgung:“ fett, dann Text; der
  Behältername in 0070C0.
- **Rahmen:** 1 pt, D9D9D9. **Hintergrund:** F2F2F2.
- **Symbol:** Mülleimer-Piktogramm, 5,5 mm breit, am Zeilenanfang.
- **Abstände:** innen 3 pt; außen 6 pt davor, 2 pt danach.

### 4.12 Beobachtung und Tabelle zum Ausfüllen
- **Zweck:** Messwerte und Beobachtungen eintragen.
- **Aufbau:** Versuchsüberschrift „Beobachtung:“, darunter Tabelle mit Kopfzeile oder Karoraster.
- **Rahmen:** 0,5 pt, A6A6A6. **Hintergrund:** Kopfzeile F2F2F2, Zellen weiß.
- **Zeilenhöhe:** mindestens 6 mm, bei längeren Einträgen bis 16 mm.
- **Abstände:** 4 pt danach.

### 4.13 Aufgabe
- **Zweck:** Arbeitsaufträge.
- **Aufbau:** Aufgabenkopf („Bearbeite folgende Aufgaben:“), darunter nummerierte
  Aufgaben. Der Operator steht am Satzanfang und ist fett.
- **Nummerierung:** „1.“, „2.“ …, durchlaufend über das ganze Blatt, auch über
  Seitenwechsel und Zwischenabschnitte. Einzug 7,5 mm hängend.
- **Schreibfeld:** unter jeder Aufgabe ein Karoraster (4.14).
- **Zusatzaufgabe:** Kennzeichnung durch vorangestelltes „Zusatz:“ oder eigene
  Zwischenüberschrift „Für Schnelle: …“.

### 4.14 Karoraster (Schreibfeld)
- **Zweck:** Platz zum Schreiben und Zeichnen.
- **Aufbau:** Tabelle aus 35 Spalten, Zelle 5 mm × 5 mm, Zeilenhöhe fest. Breite 174,7 mm.
- **Rahmen:** 0,5 pt, D9D9D9, alle Linien. **Hintergrund:** weiß. Zelleninnenabstand 0.
- **Höhe:** nach Aufgabe 3 bis 15 Zeilen (1,5 cm bis 7,5 cm).
- **Abstände:** 4 pt davor und danach.

### 4.15 Abbildung
- **Zweck:** fachliche Darstellung im Infotext oder in einer Aufgabe.
- **Aufbau:** Bild zentriert, Breite 9,5 cm bis 17 cm. Darunter Bildunterschrift
  „Abbildung n: Text“.
- **Nummerierung:** je Blatt ab 1.
- **Bildgitter (Erweiterung, Lehrkraft 26.11.):** `::: bildgitter` um mehrere Bilder legt sie in zwei Spalten:
  je 92,5 mm, 5 mm Abstand, 10 mm zum linken und rechten Seitenrand (breiter als der Satzspiegel); gedacht für
  Teilchenbilder, die nebeneinander gelesen werden. Die Schrift im Bild darf dabei auf rund 7 pt schrumpfen, weil die
  Dateien als PDF verteilt und am Bildschirm gezoomt werden. Am schmalen Bildschirm ohne Überstand, im docx untereinander.
  Jedes Bild steht in einem eigenen Absatz (Leerzeile zwischen den Bildern), sonst landen beide in einer Spalte. Eingerückt
  (in einer Aufgabe, Lösung oder einem Kasten) gibt es keinen Überstand: zwei Spalten in der verfügbaren Breite
  (`styles/arbeitsblatt.css`, Prüfung 03.12.2026); dort wird die Schrift kleiner, für Bilder mit Text daher besser einzeln
  einbinden.
- **Rahmen:** keiner.
- **Bildstil:** Linien schwarz, Hervorhebungen 0070C0, Beschriftungen 002060,
  serifenlose Schrift, weißer Hintergrund.

### 4.16 Fußnote
- In AB 04 bis AB 09 nicht verwendet. Die Vorlage bringt die Word-Standardformate mit.

## 5. Lösungsfassung

Die Lösungsfassung ist das Schülerblatt mit denselben Texten, Abbildungen, Aufgaben
und derselben Reihenfolge. Unterschiede:

| Stelle | Schülerfassung | Lösungsfassung |
|---|---|---|
| Titel | Titel | Titel + „ – Lösung“ |
| Randfeld rechts | „QGK-UV08-AB04“ | „QGK-UV08-AB04 L“ |
| Schreibfeld | Karoraster | Lösungsfeld: einzelliger Kasten, 174,7 mm, Rahmen 0,5 pt D9D9D9, weiß, Text 10 pt in 0070C0 |
| Tabelle zum Ausfüllen | leere Zellen | Einträge in 0070C0 |
| Zeichenaufgabe | Karoraster | Lösungsabbildung zentriert im Lösungsfeld |
| Nicht vorhersagbare Beobachtung | leere Zellen | Hinweis in 0070C0 statt Wert |
| Dateiname | `QGK-UV08-AB04_<Name>.docx` | `QGK-UV08-AB04_<Name>_Loesung.docx` |

Das Lösungsfeld ist so hoch wie sein Inhalt. Die Seitenumbrüche können deshalb von
der Schülerfassung abweichen.

### 5.1 Drei Fassungen: Schüler, Lösung, Lehrkraft

Die Lösungsfassung gibt es zweimal (Entscheidung nach Rückfrage der Lehrkraft 19.11.: „Welche
Lösung gebe ich den Schülerinnen und Schülern?“). Formate und Schalter: `docs/datenformate.md`,
Abschnitt 5, „Fassungen“. Dateinamen beginnen mit der Kennung des Blatts (Abschnitt 5, „Dateinamen der Exporte“;
hier am Beispiel UV 8, Q2 GK).

| Fassung | Datei | Inhalt | für wen |
|---|---|---|---|
| Schüler | `QGK-UV08-AB04_<Name>.…` | ohne Lösungen, ohne `::: lehrkraft` | Lernende |
| Lösung | `QGK-UV08-AB04_<Name>_Loesung.…` | Lösungen, Erwartungshorizonte, gefüllte Freiflächen; **ohne** `::: lehrkraft` | Lernende (Selbstkontrolle) |
| Lehrkraft | `QGK-UV08-AB04_<Name>_Lehrkraft.…` | wie Lösung, dazu die Kästen „Für dich als Lehrkraft“; Titel + „ – Lösung für Lehrkräfte“ | nur Lehrkraft |

Die Fassung Lehrkraft entsteht nur für Blätter mit mindestens einem `::: lehrkraft`-Block; ohne
solchen Block wäre sie gleich der Lösung. Randfeld in Lösung und Lehrkraft: „QGK-UV08-AB04 L“.

## 6. Herkunft

**Aus `Vorlage_Allgemein.docx` übernommen (unverändert):**
- Seitenformat und Ränder.
- Kopf mit drei Spalten, Aspektzeile, Farben 7F7F7F, FBFBFB, 002060.
- Beide Randfelder mit Größe, Lage und Füllung.
- Titelzeile 16 pt.
- Schriften Arial und Blokletters Balpen.
- Fließtext 11 pt, Blocksatz, 6 pt davor, Zeilenabstand 1,15.

**Aus den Beispieldateien abgeleitet:**
- Versuchsprotokoll: Materialtabelle mit Kopfzeile F2F2F2 und Rahmen A6A6A6,
  Versuchsüberschriften fett mit Doppelpunkt, Hinweiszeile kursiv 0070C0,
  Entsorgungsbox (Füllung F2F2F2, Rahmen D9D9D9 1 pt, 9 pt, Behälter 0070C0,
  Mülleimer-Symbol), GHS-Piktogramme bei den Chemikalien, „Datum:“ im Kopf,
  AB-Nummer im rechten Randfeld.
- Erarbeitungen: Zwischenüberschrift 10 pt in Akzentfarbe, Leitfrage und Merksatz
  im hellen Kasten, Fachbegriffe fett, Aufgabenkopf fett kursiv in Akzentfarbe,
  nummerierte Aufgaben mit fettem Operator, Bildunterschrift „Abbildung n:“ fett.
- Übungsaufgaben: Karoraster mit 5-mm-Zellen.

**Von Fable ergänzt oder vereinheitlicht:**
- Einheitliche Akzentfarbe 002060 für alle Blätter.
- Leitfrage und Merkkasten als eckige Tabellenkästen ohne Symbol.
- Durchführung als nummerierte Schritte.
- Karoraster unter jeder Aufgabe, auf 35 Spalten an den Satzspiegel angepasst.
- Rasterfarbe D9D9D9 (auf Wunsch aufgehellt).
- Aufbauskizze ohne Rahmen; Piktogramme in der Zeile statt frei positioniert.
- Lösungsfassung mit Lösungsfeld in 0070C0 und Randfeld „… L“.
- Alle Abstände zwischen den Bausteinen (4 pt, 6 pt, 10 pt, 12 pt).
- Tabellen zum Ausfüllen: Schriftgröße 10 pt bzw. 9 pt, Zeilenhöhen.
- Bildstil der selbst gezeichneten Abbildungen.
- Dateinamenschema.

## 7. Unsicherheiten

Entscheidungen zwischen Varianten der alten Dateien:
- **Akzentfarbe:** Die Beispiele nutzen je Blatt eine andere Farbe (Rot, Grün,
  Türkis, im älteren AB 01 Orange). Gewählt: das Dunkelblau der Vorlage. Die genauen
  Hex-Werte für Rot und Türkis wurden nicht ausgelesen; Grün ist 00B050.
- **Aufgabenform:** Übungsblatt mit „Aufgabe 1“ als eigene fette Zeile und
  Teilaufgaben a), b); Erarbeitungen mit Aufgabenkopf und Liste „1.“. Gewählt: Liste.
- **Anrede im Aufgabenkopf:** Beispiel „Bearbeitet …“ (Plural), gewählt „Bearbeite …“.
- **Durchführung:** Versuchsprotokoll als Fließtext im Passiv, AB 01 als
  nummerierte Schritte. Gewählt: Schritte.
- **Karoraster-Farbe:** Beispiel A6A6A6, jetzt D9D9D9.
- **Kopfspalten:** Vorlage 20 / 120 / 35 mm, Beispiele 20 / 117,5 / 37,5 mm. Gewählt: Vorlage.
- **Zweite Kopfzeile links:** In zwei Beispielen steht dort ein Name. Gewählt: leer.
- **Seitenzahlen und Fußzeile:** Zwei Beispiele haben eine zentrierte Seitenzahl,
  das Übungsblatt eine Fußzeile mit Namen, Jahr und CC-Lizenzgrafik. Gewählt: nichts,
  wie in der Vorlage.
- **Übungsblatt insgesamt:** anderes Seitenlayout (Ränder 25 mm, Kopf als echte
  Kopfzeile, andere Schrift, 32 Rasterspalten). Nur das Raster übernommen.
- **Aufbau-Rahmen:** Beispiel mit Rahmen BFBFBF und Gebotszeichen Schutzbrille.
  Gewählt: ohne Rahmen, ohne Gebotszeichen.
- **Piktogrammgröße:** Beispiel etwa 10 bis 11 mm, frei am rechten Zellenrand.
  Gewählt: 6 mm in der Zeile.
- **Entsorgungsbox:** Beispiel am Seitenende frei positioniert, Innenabstand 6 pt,
  Symbol 8 mm. Gewählt: im Textfluss nach der Durchführung, 3 pt, 5,5 mm.
- **Leitfrage und Merkkasten:** Beispiele mit abgerundeten Ecken, Merkkasten mit
  Glühbirnen-Symbol am linken Rand. Gewählt: eckig, ohne Symbol.
- **Symbole am linken Rand:** Die Beispiele setzen dort Deko-Symbole (Stoppuhr,
  Warnzeichen, Molekül). Gewählt: keine.
- **Hinweis:** Versuchsprotokoll kursiv blau ohne Stichwort; Erarbeitung mit
  „Hinweis:“ fett in Akzentfarbe. Gewählt für Versuche: kursiv blau.

Nicht gesichert:
- **Zwischenüberschrift in den Beispielen:** Größe 10 pt und Farbe ausgelesen,
  Schriftart und Fettung uneinheitlich.
- **Randfelder, vertikale Lage:** In LibreOffice auf Höhe des Kopfs; Lage in Word nicht gesehen.
- **Blokletters Balpen:** Schrift fehlte; Angaben stammen aus den Dateien. Für HTML/CSS
  ist eine Webfont-Datei und deren Lizenz zu klären.
- **Fußnoten:** Nur ein Beispiel nutzt eine Fußnote; nicht ausgelesen.
- **Word-Darstellung:** Zeilen- und Seitenumbrüche nur in LibreOffice geprüft.
