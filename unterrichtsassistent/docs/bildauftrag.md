# Abbildungen zeichnen lassen: Beschreibung, Auftrag, Messung

Jede Abbildung hat eine Beschreibung im Material, die das Bild vollständig festlegt. Welches Modell zeichnet, ist austauschbar: heute ein
günstiges, später ein besseres, das dieselbe Beschreibung noch einmal zeichnet. `tools/bildauftrag.py` verbindet die Teile. Es ruft selbst
keine KI auf und zeichnet nicht.

| Teil | Ort | Aufgabe |
|---|---|---|
| Beschreibung | im Blatt, `::: {.abbildung-todo …}` bzw. `::: {.abbildung-beschreibung …}`; ohne Blatt in `docs/abbildungen/ohne-blatt/` | was das Bild zeigt |
| Zeichenstil | `docs/abbildungen/zeichenstil.md` im Fach-Repo | wie alle Bilder aussehen |
| Auftrag | `bildauftrag.py auftrag <id>` | Beschreibung, Stil, Muster, Zieldateien, Ablauf und Abnahmeliste in einem Text |
| Messung | `bildauftrag.py pruefe <id>` | findet Fehler, die Modelle im eigenen Bild leicht übersehen |
| Eintrag | `bildauftrag.py fertig <id> --modell "…"` | macht aus dem Todo die bleibende Beschreibung mit Modellangabe |

## Ablauf für ein Bild
1. `python3 tools/bildauftrag.py liste --in blaetter/<ordner>` zeigt offene Aufträge.
2. `python3 tools/bildauftrag.py auftrag <id>` ausgeben und dem Zeichenmodell geben (Modell der Sitzung oder ein Subagent mit gewähltem Modell).
   Mehr braucht es nicht; der Auftrag nennt auch die folgenden Schritte.
3. Das Modell zeichnet, misst mit `pruefe`, sieht sich die Vorschau an und geht die Abnahmeliste durch, höchstens drei Runden.
4. `fertig` trägt das Bild ein, aber nur ohne Fehler in der Messung. Sonst bleibt das Todo mit einer `NOTE` stehen und ein stärkeres Modell übernimmt.

## Was die Messung prüft
Fehler: fehlende Datei, abgeschnittener, überlappender oder verdeckter Text, fehlende Beschriftung aus `LABELS`, Schrift unter 7 pt im Druck
(Folie: unter 36 px), Kontrast unter 3 : 1, eingebettete Fremdbilder, Folie nicht 16 : 9. Hinweise: Linie durch Text, Schrift unter 9 pt,
Kontrast unter 4,5 : 1, Beschriftungen im Gerüst. Ob das Bild fachlich stimmt und verständlich ist, misst sie nicht: Das klären die
Abnahmeliste, ein Test für Bilanzen und Werte und die Lehrkraft.

## Vorhandene Bilder nachträglich beschreiben
`luecken` listet Bilder ohne Beschreibung. `entwurf <bild.svg>` schreibt einen Block mit allem, was in der SVG steht (Beschriftungen, Maße,
Farben, Modell, was im Gerüst fehlt). Ein Modell sieht sich das Bild an, ersetzt jedes `AUSFÜLLEN` und setzt den Block direkt vor das Bild
im Blatt; Bilder ohne Blatt kommen mit `datei="…"` nach `docs/abbildungen/ohne-blatt/<uv>.md`. `tools/abbildungen_inventar.py --pruefe`
lehnt nicht ausgefüllte Entwürfe ab. Beschreiben kostet einen Bruchteil des Zeichnens.

Soll ein beschriebenes Bild später neu gezeichnet werden, wird aus `.abbildung-beschreibung` wieder `.abbildung-todo` mit `ersetzt="<bild> <gerüst>"`,
ohne `modell=`; danach gilt der Ablauf oben.

## Schreibplatz im Gerüst

Lernende schreiben größer als gedruckt. `bildauftrag.py schreibplatz` vergleicht jedes Gerüst mit seinem Lösungsbild: Jeder Text der Lösung, der im
Gerüst fehlt, ist eine Antwort und gehört zur Schreiblinie direkt darunter oder zum Kasten um ihn herum. Verlangt werden bei der Druckbreite 3 mm je
Zeichen, 8 mm Abstand der Linien und 8 mm Kastenhöhe je Zeile; Linien untereinander zählen als ein Feld. Ein vorgedrucktes Stichwort („Stoff:“) zählt
nicht zur Antwort. Einzelne Symbole und Ladungen gelten als Zeichnung. Gerüste mit anderem Seitenverhältnis als die Lösung sind nicht vergleichbar:
Gerüst und Lösung deshalb aus derselben Funktion zeichnen. Der Altbestand steht in `docs/abbildungen/schreibplatz_altbestand.txt` des Fach-Repos.
