# Datenformate des Unterrichtsassistenten

Alle Inhalte liegen als Textdateien im Repo (Markdown mit YAML-Kopf oder YAML). Die
Website (`tools/website.py`) und der Export lesen nur diese Dateien; sie sind deterministisch.
Inhalte werden einmal (auch mit KI-Hilfe) erstellt und geprüft, dann nur noch gelesen.

## 1. Stufen und Unterrichtsvorhaben: `lehrplan/stufen.yaml`

```yaml
stufen:
  - id: q2-gk                 # eindeutig, Kleinbuchstaben
    name: "Q2 Grundkurs"
    jahrgang: 13
    stufe: Q2                 # 7 | 9 | 10 | EF | Q1 | Q2
    kurs: GK                  # GK | LK | leer (Sek I, EF)
    klp: klp/chemie_sek2_2022.yaml
    uv:                       # Reihenfolge = Verlaufsplan
      - nr: 8
        datei: unterrichtsvorhaben/q2/gk_uv08_fette.md   # fehlt -> „noch nicht erfasst“
      - nr: 6
        titel: "…"            # Platzhalter, solange keine Datei existiert
```

### Optional: `kompaktwoche`

```yaml
  - id: q2-gk
    kompaktwoche: true        # optional, Standard: false
```

Ist der Schlüssel gesetzt, zeigt die Navigation der Website nach dem letzten UV der Stufe den
Eintrag „Kompaktwoche“ (wie ein letztes UV). Er öffnet `#kompaktwoche?stufe=<id>`, die Stufe
ist dort vorausgewählt (bleibt beim Neuladen erhalten, ebenso ein gewähltes UV: `&uv=<nr>`). Gesetzt für `q2-gk` und `q2-lk`.

## 2. Kernlehrplan: `klp/<name>.yaml`

Wortlaut ausschließlich aus dem offiziellen PDF; Prüfskript `tools/pruefe_klp.py` vergleicht
jeden Text mit dem PDF.

```yaml
quelle:
  titel: "Kernlehrplan für die Sekundarstufe II Gymnasium/Gesamtschule in NRW – Chemie"
  url: "https://lehrplannavigator.nrw.de/system/files/media/document/file/gost_klp_ch_2022_06_07.pdf"
  stand: "2022"
  sha256: "…"
abschnitte:                   # EF, Q-GK, Q-LK (Sek I: Jahrgangsstufen-Bereiche)
  - id: q-gk
    name: "Qualifikationsphase – Grundkurs"
    inhaltsfelder:
      - id: q-gk-organik      # stabile ID, Kleinbuchstaben
        name: "Reaktionswege in der organischen Chemie"
        schwerpunkte:
          - "Naturstoffe: Fette"
        kompetenzerwartungen:
          - id: q-gk-organik-s2          # <inhaltsfeld>-<bereich-kürzel><laufende nr>
            bereich: Sachkompetenz       # Sachkompetenz | Erkenntnisgewinnungskompetenz | Bewertungskompetenz
            text: "erläutern den Aufbau und die Eigenschaften von gesättigten und ungesättigten Fetten (S1, S11, S13)"
            kompetenzen: [S1, S11, S13]
```

## 3. Unterrichtsvorhaben: `unterrichtsvorhaben/<stufe>/<kurs>_uvNN_<thema>.md`

Format wie `unterrichtsvorhaben/q2/gk_uv08_fette.md` (YAML-Kopf: stufe, jahrgang, kurs, uv,
titel, leitfrage, stunden, inhaltsfeld, schwerpunkte, kompetenzerwartungen; Text: Sequenz,
Diagnose, Offene Punkte). Kompetenzerwartungen im Wortlaut des KLP; die Website ordnet sie
per Textvergleich den IDs aus `klp/` zu.

## 4. Unterrichtsstunden: `unterrichtsvorhaben/<stufe>/<kurs>_uvNN/stdAA-BB_<thema>.md`

```markdown
---
uv: unterrichtsvorhaben/q2/gk_uv08_fette.md
stunden: "1–2"                 # Doppelstunde = eine Datei
titel: "Eigenschaften der Fette"
leitfrage: "Welche Eigenschaften haben Fette und Öle?"
kompetenzerwartungen:          # Wortlaut KLP (Teilmenge der UV-Kompetenzerwartungen)
  - "erläutern den Aufbau und die Eigenschaften von gesättigten und ungesättigten Fetten (S1, S11, S13)"
lernziele:                     # „Am Ende der Stunde können die Schülerinnen und Schüler …“
  - "die Löslichkeit von Fetten in Wasser, Ethanol und Heptan beschreiben."
material:                      # Pfade im Repo; Blätter als Markdown-Quelle
  - blaetter/q2/gk_uv08/AB01_Aufbau_Eigenschaften_Fette.md
                               # ohne Material: - "Noch kein Material im Repo"
tests:                         # optional, Teststunde: Tests aus dem Aufgabenpool statt eines Blatts
  - {titel: "Gruppe A", bauplan: pool/bauplaene/jg7-metalle-1.yaml}
kandidaten:                    # optional, nur für den lokalen Agenten (wird nicht angezeigt)
  - "Nomenklaturregeln"
status: geplant                # optional: ungeplant | planung | geplant | geprueft (siehe unten)
freigegeben_von: Lehrkraft     # Pflicht bei status geplant/geprueft
freigegeben_am: 2026-11-19     # Pflicht bei status geplant/geprueft (JJJJ-MM-TT)
erprobt: 2026-11-18            # optional: durchgeführt und danach überarbeitet; gilt als geprueft
versuche:
  - "SV arbeitsteilig: Extraktion, Löslichkeit, Schmelzverhalten"
hausaufgabe: "…"                # Schulregel (schule/schule.yaml, `hausaufgaben`): Sek I Chemie „keine (Sek I, Schulregel)“
hinweis: "…"                   # optional, z. B. „rekonstruiert (Annahme)“; erscheint oben auf der Seite
---

## Verlauf
| Phase | Zeit | Inhalt und Aktivität | Sozialform | Material |
|---|---|---|---|---|
| Einstieg | 10 min | … | Plenum | … |

## Tafelbild
…

## Hinweise
- Sicherheit, Erwartungshorizont, Differenzierung, Stolpersteine
```

**Material und Kandidaten.** `material:` nennt nur, was im Repo liegt (oder eine Herkunftsverweis-Zeile). Gibt es
noch nichts, steht dort neutral `"Noch kein Material im Repo"`; die Website zeigt genau das. Die gesuchten
Materialtypen stehen in `kandidaten:` (Liste von Texten, nur für den lokalen Agenten, `docs/material-agent.md`);
das Feld wird nicht angezeigt. „Noch kein Material“ sagt nichts über die Rechtslage oder die Qualität
vorhandenen Materials aus.

**Teststunden (`tests:`).** Entsteht der Test aus dem Aufgabenpool, nennt `tests:` je Gruppe `titel` und `bauplan`; `material:` und
`versuche:` dürfen dann leer sein, und die Stunde gilt als „Planung in Arbeit“. Die interne Website verlinkt unter „Material“ Test und
Lösung im Klausur-Viewer, beide als PDF und, wenn es eine Teststelle dazu gibt, den Testgenerator (Abschnitt 19); die öffentliche Fassung nennt nur, dass es einen Test gibt (keine Links, keine Dateien). Ein Bauplan, den es nicht
gibt, ist ein Fehler in `tools/pruefe_ustd.py`.

**Verlauf ohne Blatt.** Der Verlaufsplan kommt sonst aus den Blättern (`verlaufsplan:`). Hat eine Stunde gar kein Material im Repo (Teststunde,
Reserve), zeigt die Website die Tabelle aus „## Verlauf“ der Stundendatei (Phase, Zeit, Inhalt, Sozialform), ohne die Spalte Material.

**Material gehört zu genau einer Stunde.** Ein Blatt steht in `material:` nur bei der Stunde, in der es eingesetzt
wird. Wiederholungs- und Nachschlagematerial früherer Stunden wird im Überblick unter „Woher komme ich?“ als
Querverweis genannt („… durchgeführt (AB 18) und ausgewertet (AB 19)“), nicht erneut unter `material:` aufgeführt
(Lehrkraft 25.11.). `tools/pruefe_ustd.py` warnt, wenn dasselbe Blatt in zwei Stunden desselben UV steht.

**Status der Stunde (`tools/stundenstatus.py`).** Vier Stufen, Reihenfolge wie im Regler (links nach rechts):

| Stufe | Anzeige | Bedeutung | Symbol |
|---|---|---|---|
| `ungeplant` | Ungeplant | angelegt, noch nicht dran | ❌ |
| `planung` | Planung in Arbeit | mindestens ein Blatt/eine Datei als Material im Repo oder ein Test (`tests:`) | 🟡 |
| `geplant` | Geplant | so weit, dass es zur Durchführung taugt (nicht perfekt, mit Abstrichen einsatzbereit); Freigabe einer Lehrkraft | 🟡 |
| `geprueft` | Durch Fachlehrer geprüft | intensiv geprüft und freigegeben, Material gilt als final; der Verlaufsplan kann noch angepasst werden | ✅ |

- **Ableitung:** Fehlt `status:`, gilt `ungeplant` ohne Material im Repo (`material:` ohne vorhandene Datei) und
  `planung` mit mindestens einem Blatt bzw. einer vorhandenen Datei. `geplant` und `geprueft` gibt es nur ausdrücklich.
- **Freigabe (Pflicht bei `geplant`/`geprueft`):** `freigegeben_von` (Rolle `Lehrkraft`, `Fachlehrkraft`,
  `Fachkonferenz` oder Name aus der Positivliste `herkunft/personen.yaml`; im Zweifel nur die Rolle) und
  `freigegeben_am` (`JJJJ-MM-TT`). Sonst Fehler in `tools/pruefe_ustd.py`.
- **`erprobt: JJJJ-MM-TT`:** Die Stunde wurde durchgeführt und danach überarbeitet. Gesetzt, gilt sie automatisch
  als `geprueft` (ohne weitere Freigabe, ein abweichendes `status:` ist nur eine Warnung) und zeigt die Eule.
  Setzen nur auf ausdrückliche Angabe der Lehrkraft.
- **Prüfung** (`tools/pruefe_ustd.py`): unbekannter `status` und ungültige Daten sind Fehler. Warnung, wenn
  `geplant`/`geprueft` ohne Material im Repo steht, und wenn eine als geprüft geltende Stunde im Verlaufsplan noch
  „zu prüfen“, „Material nicht im Repo“ oder „kein Material“ enthält.
- **Anzeige** (`site/templates/_status.html`): Symbol als Postfix des Stundentitels in der Titelzeile der
  Stundenseite, in der Seitenleiste und in der Stundenliste der UV-Seite (abgeleitet, nicht im Titel der Datei, Tooltip
  mit dem Namen der Stufe, Emoji); auf der Stundenseite über dem Abschnitt Material ein Regler (dreiteiliger
  Balken, vier Rastpositionen, Punkt und Füllung in der Stufenfarbe, `role="img"` mit `aria-label`, Tooltip mit der
  Erklärung der Stufe); neben „Drucken“ die Eule (`site/static/eule.svg`), nur mit `erprobt`, Tooltip „Im Unterricht
  erprobt und auf Grundlage der Durchführung überarbeitet (Stand: <Datum>)“. Tests: `tests/ustd/test_ustd.py`,
  `tests/ustd/test_status_seite.py`, `tests/site/e2e.cjs`.

Lernziele: konkret, überprüfbar, mit Operator aus `operatoren/chemie.yaml`, je Ziel ein Satz,
Endung des Satzes „…“ nach „Am Ende der Stunde können die Schülerinnen und Schüler“.

Prüfung: `python3 tools/pruefe_ustd.py .` prüft alle Stundendateien `unterrichtsvorhaben/**/<kurs>_uvNN/std*.md`
gegen die UV-Datei `<kurs>_uvNN_<thema>.md` (Ordnerregel wie in `lade_daten`); `--uv <UV-Datei>` beschränkt
auf ein UV. Fehler (Exit 1): fehlende Kopffelder, `uv:` ungleich UV-Pfad, Kompetenzerwartung nicht wörtlich in
der UV-Liste, Material weder vorhanden noch mit „nicht im Repo“, „Noch kein Material im Repo“ oder „kein Material …“ gekennzeichnet
und kein Herkunftsverweis (`<sammlung>/<12 Hex-Zeichen> Dateiname`, aufgelöst über die ID in `herkunft/*.yaml`,
die Sammlung ist nur ein Hinweis), `stunden` nicht im Muster
`N` oder `N–M`, doppelte oder überlappende Stundenbereiche, Lernziele ohne Operator, Verlaufszeit ungleich
45 min je Stunde, Pandoc-Fehler, ungültige Statusfelder (siehe oben), `kandidaten` keine Liste von Texten. Entwürfe (`hinweis` mit „Entwurf“ oder „Annahme“) dürfen `material`/`versuche`
und Verlauf leer lassen (nur Warnung). Weicht die Summe der Stunden vom `stunden` des UV ab, gibt es nur eine
Warnung. Test: `tests/ustd/test_ustd.py`.

## 5. Arbeitsblätter: `blaetter/<stufe>/<kurs>_uvNN/ABnn_<Name>.md`

Siehe `docs/formatspezifikation.md` (Bausteine) und `blaetter/q2/gk_uv08/AB04_Iodprobe.md`.
YAML-Kopf zusätzlich: `stunden: "7–8"` (Zuordnung zur UStd.).

**Verlaufsplan des Blatts (`verlaufsplan:`, Wunsch der Lehrkraft 08.12.2026):** Das Blatt ist der Verlaufsplan der
Stunde. Im Kopf stehen drei Phasen; jede Phase ist eine Liste von Schritten, je Tätigkeit ein Schritt mit eigener Zeit
in Minuten und Sozialform im Text (Lehrkraft 14.12.2026: „deutlich stärker strukturiert“, kein Fließtext). Ein Eintrag kann
ein Abschnitt mit Überschrift und Unterschritten sein (eine Ebene), etwa „Gemeinsam an der Tafel“ mit den Schritten des Blatts:

```yaml
verlaufsplan:
  parallel: "Expertengruppen"   # optional: Blätter derselben Gruppe laufen gleichzeitig, zählen nur einmal (das längste)
  einstieg:
    - {zeit: 4, inhalt: "Salz und Zucker im Plenum vergleichen, Leitfrage"}
    - {zeit: 8, selbststaendig: 6, inhalt: "Eingangsdiagnose (Aufgabe 1) allein, dann Vergleich mit der Lösung"}
  erarbeitung:
    - abschnitt: "Gemeinsam an der Tafel"
      schritte:
        - {zeit: 10, inhalt: "Schritt 1: Ionengitter und Sprödigkeit (Freifläche), Vergleich"}
        - {zeit: 5, selbststaendig: 5, inhalt: "Schritt 2 allein lesen"}
    - {zeit: 8, selbststaendig: 8, inhalt: "Aufgaben 2 und 3 allein mit Selbstkontrolle"}
  sicherung:
    - {zeit: 5, inhalt: "Häufige Fehler kurz im Plenum"}
```

Ein Schritt hat höchstens 160 Zeichen (sonst teilen); die Zeit einer Phase ist die Summe ihrer Schritte. Eine Phase aus
einem einzigen Schritt darf direkt `{zeit, inhalt, selbststaendig}` sein. Je Schritt optional `selbststaendig: N` (Minuten eigener Arbeit der Lernenden allein, zu zweit oder in Gruppen mit Material,
Versuch oder Aufgaben; nicht Plenum). Ziel 15 bis 20 Minuten je 45 Minuten (`verlaufsplan.selbststaendig`; Prüfung warnt nur bei zu
wenig). Die Stundenseite der Website setzt die Pläne der Blätter in der Reihenfolge von `material:` zusammen und zeigt den Rest
der Stundenzeit als Puffer. Geplant wird mit genau 5 Minuten Puffer je 45 Minuten (10 je 90) (`schule/schule.yaml`,
`verlaufsplan.puffer`). Nicht hinein: persönliche Notizen, Kursstand, Daten, Entscheidungen, Herkunft; didaktische Hinweise
stehen im Kasten `::: lehrkraft` des Blatts. Prüfung: Format in `tools/dokumente.py` (`pruefe_angaben`, Fehler), Summe je
Stundendatei in `tools/pruefe_ustd.py` (Warnung; haben alle Blätter einer Stunde einen Plan, entfällt die Prüfung des alten
`## Verlauf`). Knappe Stunden: `docs/ueberarbeitung-verlaufsplaene.md`. Beide Fassungen der Website (VM und öffentlich) zeigen auf der
Stundenseite nur Kopf, Ziele, Material, Versuche und diesen Verlaufsplan; Text und `hinweis` der Stundendatei (Herkunft,
Genese, Querbezüge, Notizen) stehen nur in der Datei, die UV-Seite zeigt nur „Sequenz“ und „Hinweise aus dem SiLP“
(`tools/website.py`, `bereinige_seiten`). `versuche:` je Versuch ein ganzer Satz „Art: was wird womit bestimmt/untersucht“,
ohne Herkunft; Herkunft und Notizen zu Versuchen im Text der Stundendatei („## Versuche: Herkunft und Notizen“).

**Status des Blatts (optional):** `status: entwurf | release-candidate | geprueft`. Fehlt das Feld, gilt
`entwurf`; ein anderer Wert ist ein Fehler (`tools/dokumente.py`, `pruefe_angaben()`, damit
`tools/pruefe_dokumente.py`). `release-candidate` heißt: fachlich und formal fertig, die Lehrkraft ist in der
Durchsicht; `geprueft`: von der Lehrkraft freigegeben. Anzeige: dezentes Kennzeichen „RC“ bzw. „geprüft“ (mit
Tooltip) im Dokument-Viewer neben dem Titel und in den Materiallisten der UV- und Stundenseiten; `entwurf` zeigt
nichts. Das Randfeld der PDF, die Dateien und die ZIP-Inhalte bleiben unverändert. Test:
`tests/dokumente/test_viewer.py` (`status_test`).

### Kennung der Blätter

Jedes Blatt hat eine **Kennung**, die über alle UV eindeutig ist (Wunsch der Lehrkraft 20.11.): `ab: "AB 01"`
gibt es in jedem UV-Ordner, „AB 05“ allein ist mehrdeutig. Die Kennung wird **abgeleitet**, nicht im
YAML-Kopf eingetragen; Dateinamen bleiben unverändert.

- **Schema** (`lehrplan/kennung.yaml`, Zeile `muster:`, einzige Stelle): `{stufe}{kurs}-UV{uv}-{blatt}`.
- **Ableitung** aus `uv:` (Pfad der UV-Datei) und `ab:`:

| UV-Datei (`uv:`) | `{stufe}{kurs}` | Beispiel |
|---|---|---|
| `unterrichtsvorhaben/sek1/jg7_uv00_….md` … `jg7_uv04_…` | `J7` | `J7-UV00-AB01` |
| `unterrichtsvorhaben/sek1/jg9_uv01_….md` … `jg9_uv06_…` | `J9` | `J9-UV02-AB01` |
| `unterrichtsvorhaben/sek1/jg10_uv01_….md` … `jg10_uv05_…` | `J10` | `J10-UV01-Ü01`, `J10-UV01-TEST-A` |
| `unterrichtsvorhaben/ef/uv01_….md` … `uv04_…` | `EF` | `EF-UV01-AB03` |
| `unterrichtsvorhaben/q1/gk_uv01_….md` … `gk_uv05_…` | `QGK` | `QGK-UV03-AB01` |
| `unterrichtsvorhaben/q2/gk_uv06_….md` … `gk_uv08_…` | `QGK` | `QGK-UV06-AB01`, `QGK-UV08-AB05` |
| `unterrichtsvorhaben/q1/lk_uv01_….md` … `lk_uv06_…` | `QLK` | `QLK-UV03-AB02` |
| `unterrichtsvorhaben/q2/lk_uv07_….md` … `lk_uv10_…` | `QLK` | `QLK-UV07-AB01` |

  In der Qualifikationsphase laufen die UV-Nummern über Q1 und Q2 durch (GK 1–8, LK 1–10), daher `Q`
  ohne Halbjahr (Ziffern am Ordnernamen `q1`/`q2` entfallen); `QGK`/`QLK` + UV-Nummer ist eindeutig
  (Test). `{uv}` ist zweistellig. `{blatt}` aus `ab:`: Buchstaben + Zahl werden zusammengezogen
  (`AB 01` → `AB01`, `Ü 01` → `Ü01`), sonst Wörter mit `-` verbunden und groß (`Test A` → `TEST-A`,
  `Test 20 P A` → `TEST-20-P-A`). Ohne ableitbares `uv:` gilt `ab:` unverändert (z. B. „AB 01“).
- **Nummer aus der Reihenfolge der Stunden** (Lehrkraft 25.11.2026; gilt für UV mit `ab_nummern: automatisch` im Kopf der UV-Datei,
  derzeit Q1 GK UV 1): Innerhalb eines UV ist die Nummerierung aufsteigend und lückenlos, mit jedem UV beginnt sie neu. Die Nummer wird nur
  an **einer** Stelle gesetzt: durch die **Reihenfolge der Blätter in `material:`** der Stundendateien (Stunden nach ihrem Beginn, in der
  Stunde in der Reihenfolge der Liste). Alles andere ist abgeleitet und wird von `tools/ab_nummern.py` gesetzt, nie von Hand: `ab:` im Kopf
  des Blatts (daraus die Kennung), der Nummernteil des Dateinamens und alle Verweise „AB nn“ in den Blättern, Stundendateien und der UV-Datei
  sowie Kennungen in `docs/*.md` (Verweise in „…“, etwa Titel fremder Dokumente, bleiben). Kommt ein Blatt dazu, fällt eines weg oder ändert sich
  die Reihenfolge: nur `material:` anpassen; Blätter tragen ihre ID als Dateinamen, Verweise stehen als `{{ab:ID}}`/`{{kennung:ID}}` und werden
  beim Bau aufgelöst (`tools/ab_nummern.py`); `--pruefen` (Workflow „Website“) meldet jede Abweichung. Blätter mit eigener Bezeichnung
  (`ab: Test A`, `ab: Ü 01`) zählen nicht mit und behalten sie (Lehrkraft 04.12.2026).
  Dateien, die nur durch ihren Namen auf ein Blatt zeigen (Tests, Skripte), suchen es nach dem Namen ohne Nummer (`AB*_Name.md`); Namen
  von Abbildungen und Folien tragen keine Blattnummer.
- **Umsetzung:** `kennung()` in `tools/dokumente.py` (Website, Viewer, `tools/pruefe_verweise.py`) und
  dieselbe Ableitung in `filter/arbeitsblatt.lua` (Metadatum `kennung`, weil `tools/export.sh` Pandoc
  direkt aufruft). `tests/dokumente/test_kennung.py` prüft, dass beide für jedes Blatt dasselbe liefern,
  alle UV-Dateien aus `lehrplan/stufen.yaml` ableitbar und die Kennungen eindeutig sind.
- **Wo sie erscheint:** Randfeld im Kopf (HTML/PDF, rechtsbündig bei 200 mm, Umbruch nach jedem Bindestrich: „QGK-“ / „UV06-“ / „AB01 L“, Lösung und
  Lehrkraft mit „ L“), `<title>`, Word-Titel, Viewer (Kennung über dem Titel, Zeile „Nummer“ mit der
  Kurzform „im UV: AB 01“, Links auf die anderen Fassungen), Materiallisten der UV- und Stundenseiten
  („QGK-UV06-AB01 · Eingangsdiagnose …“, Kurzform im Tooltip). Die Navigation links zeigt die Kurzform
  (Kennung im Tooltip). Verweise: Abschnitt 6.
- **Dateinamen der Exporte (Exportname, Wunsch der Lehrkraft 23.11.):** Alle exportierten Dateien (HTML, PDF,
  docx, PNG, Viewer-Seiten `dok/…`, Dateien in `material/` und im ZIP) beginnen mit der Kennung, danach folgt
  der Rest des Quelldateinamens ohne dessen Nummernteil: `AB01_Eingangsdiagnose_Stoffklassen.md` im UV 6
  (Q2 GK) -> `QGK-UV06-AB01_Eingangsdiagnose_Stoffklassen.pdf`, `…_Loesung.pdf`, `…_Lehrkraft.pdf`;
  `Test_Saure_Loesungen_A.md` -> `J10-UV01-TEST-A_Saure_Loesungen_A.pdf`;
  `UE01_Saure_Loesungen_Ueben.md` -> `J10-UV01-UE01_Saure_Loesungen_Ueben.pdf` (Umlaute der Kennung
  für Dateinamen ersetzt: Ü -> UE). Blätter ohne ableitbare Kennung behalten den Quelldateinamen.
  Die Quelldateien in `blaetter/` heißen unverändert, `material:`-Einträge der Stundendateien und Pfade
  in `docs/` verweisen auf sie. Umsetzung: `exportname()`/`exportname_datei()` in `tools/dokumente.py`
  (`python3 tools/dokumente.py --exportname <Blatt.md>` für `tools/export.sh`); `tests/dokumente/test_kennung.py`
  prüft Beispiele und Eindeutigkeit (zwei Blätter dürfen nicht denselben Exportnamen bekommen;
  `tools/website.py` bricht sonst ab).
- **Schema ändern:** nur `muster:` in `lehrplan/kennung.yaml` (Platzhalter `{stufe}`, `{kurs}`, `{uv}`,
  `{blatt}`); neue Ableitungsfälle (andere Ordner) in beiden Umsetzungen, dann
  `python3 tests/dokumente/test_kennung.py`. Langform-Verweise und Texte, die Kennungen nennen, mit
  ändern (`python3 tools/pruefe_verweise.py`).

### Fassungen

Aus einer Markdown-Quelle entstehen bis zu drei Fassungen (Filter-Metadatum `fassung`,
`filter/arbeitsblatt.lua`; Export `tools/export.sh`, Website `tools/website.py`/`tools/dokumente.py`):

| Fassung | `fassung=` | Dateien (`export/`, `material/`, `dok/dateien/`; `<Name>` = Exportname, s. o.) | Viewer | Inhalt | für wen |
|---|---|---|---|---|---|
| Schüler | `schueler` (Standard) | `<Name>.html/.pdf/.docx` | `dok/<Name>.html` | ohne Lösungen, ohne `::: lehrkraft` | Lernende |
| Lösung | `loesung` | `<Name>_Loesung.…` | `dok/<Name>_Loesung.html` | Lösungen, Erwartungshorizonte, gefüllte Freiflächen und Lücken; **ohne** `::: lehrkraft` | Lernende zur Selbstkontrolle |
| Lehrkraft | `lehrkraft` | `<Name>_Lehrkraft.…` | `dok/<Name>_Lehrkraft.html` („Für Lehrkräfte“) | wie Lösung, dazu die Kästen „Für dich als Lehrkraft“ | nur Lehrkraft |

- **Lehrkraft nur bei Bedarf:** Die Fassung Lehrkraft entsteht nur für Blätter mit mindestens einem
  `::: lehrkraft`-Block (Zeile aus ≥ 3 Doppelpunkten mit `lehrkraft` bzw. `{… .lehrkraft …}`; `dokumente.hat_lehrkraft()`)
  oder mit individueller Übung (ToDo, Abschnitt „Individuelle Übung als eigenes Blatt“); `tools/export.sh` und `tools/dokumente.py`
  nehmen die Fassungen aus `tools/individuelle_uebung.py`. Ohne Block wäre sie gleich der Lösung;
  dann gibt es weder Datei noch Viewer noch Link (kein Alias), alte `<Name>_Lehrkraft.*` im
  Ausgabeordner löscht `tools/export.sh`.
- **Alter Schalter:** `-M loesung=true` wirkt weiter, jetzt wie `fassung=loesung` (ohne
  `::: lehrkraft`). Unbekannte Werte von `fassung` ergeben eine Warnung und die Schülerfassung.
- Lösung und Lehrkraft: Titel + „ – Lösung“ bzw. „ – Lösung für Lehrkräfte“, Randfeld „QGK-UV08-AB04 L“;
  `<body>` hat die Klasse `loesungsfassung`, die Fassung Lehrkraft zusätzlich `lehrkraftfassung`.
- **Website:** Der Viewer jeder Fassung bietet im Menü „Exportieren“ PDF und Word aller Fassungen des
  Blatts (Gruppen „Schülerfassung“, „Lösung“, „Für Lehrkräfte“; die Fassung der Seite ist markiert).
  Referenzen: Die Schülerfassung nennt in der Gruppe „Lösung“ die Lösung und, falls vorhanden,
  zusätzlich „Für Lehrkräfte“; Lösung und Lehrkraft nennen die übrigen Fassungen unter
  „Weitere Fassungen“. ZIP je UV: Ordner `Schueler/`, `Loesung/`, `Lehrkraft/` (Abschnitt 7).
- Links auf `dok/<Name>_Loesung.html` und `material/<Name>_Loesung.pdf` gelten mit dem Exportnamen
  (Kennung statt Quelldateiname, s. o.); nur enthält die Lösung keine Lehrkraft-Kästen mehr.
- **Wissenssicherung:** Die Merksätze am Ende einer Karte stehen in `::: wissenssicherung` (Kasten mit
  Titel „Wissenssicherung“, gedecktes Violett; Spezifikation: `docs/formatspezifikation.md`), nicht mehr unter
  einer Überschrift `## Wissenssicherung`. Der Block hat keine Attribute und gilt in allen Fassungen.
- Tests: `tests/erarbeitung/test_erarbeitung.py` (Filter, Export, docx), `tests/dokumente/test_viewer.py`
  (alle Blätter: Lösung als HTML/PDF/docx ohne, Lehrkraft mit „Für dich als Lehrkraft“; Viewer, Menü,
  ZIP-Ordner), `tests/site/e2e.cjs`.

### Individuelle Übung als eigenes Blatt

Entscheidung der Lehrkraft (06.12.2026): Die individuelle Übung steht als **eigenes, separat aufrufbares Blatt** (Ü-Blatt) neben dem
Arbeitsblatt; das Hauptblatt enthält Erarbeitung, Basisübung und Selbsteinschätzung. Das Ü-Blatt ist in allen Stufen **freiwillig**.
Regeln für Autoren und den Umbau: `docs/material-agent.md`, „Individuelle Übung als eigenes Blatt“.

- **Quelle:** eine Datei. Teile der individuellen Übung (nur oberste Ebene des Blatts):
  Überschrift, die mit „Individuelle Übung“ beginnt (Abschnitt bis zur nächsten Überschrift gleicher oder höherer Ebene);
  Überschrift mit Klasse `.individuell` (`## Vertiefung {.individuell}`, ebenso samt Abschnitt); Block `::: {.individuell}` bzw.
  `::: {.aufgaben .individuell}`; Aufgabenblock `::: {.aufgaben kopf="Individuelle Übung …"}`. Gleiche Regel in
  `tools/pruefe_verweise.py` (`ist_ue_kopf`, `ist_ue_div`) und `filter/arbeitsblatt.lua`.
- **Filter** (`blatt_teil=haupt`, Standard): Die Teile entfallen; an der Stelle des ersten steht der Kasten „Individuelle Übung
  (freiwillig)“ mit den Aufgabennummern („Aufgaben 5 bis 7 stehen auf einem eigenen Blatt …“) und dem Verweis aus der Konfiguration.
  Steht die Selbsteinschätzung (`::: {.kompetenzcheck ampel=…}`, höchstens 8 Punkte) direkt davor und gibt es Link und QR-Code, setzt
  der Filter beides in einen Kasten (`.selbstcheck`, nur HTML/PDF): links die Tabelle, rechts schmal Aufgaben, QR-Code und Kurzlink.
  Mit `selbsteinschaetzung: online` (Konfiguration) steht dort statt der Tabelle nur der Kasten „Kurztest und individuelle Übung“ mit
  QR-Code (Abschnitt 17), auch auf Blättern ohne individuelle Übung; Listen mit mehr als 8 Punkten bleiben zusätzlich gedruckt.
  Zeigen alle Verweise eines Punkts auf das eigene Blatt, entfällt dort „AB 03“ („→ Aufgabe G1, Aufgabe 2“).
  Fassung Lehrkraft: dazu ein Kasten „Für dich als Lehrkraft“ mit dem ToDo. `blatt_teil=uebung`: nur die Teile, davor ein Kasten mit
  Bezug („Freiwillige Übung zum Arbeitsblatt QGK-UV01-AB03 „…“ …“); Titel „Individuelle Übung: <Titel>“, Kennung und `ab` mit „-Ü“
  (Randfeld „QGK-/UV01-/AB03-Ü L“); die automatisch erkannte Überschrift „Individuelle Übung“ entfällt (steht im Titel).
- **Nummern:** Aufgaben (und G-Aufgaben) zählen auf beiden Blättern wie im Quelltext, also über das ganze Blatt. Verweise bleiben
  `→ AB 03, Aufgabe 6`; in Checklisten setzt der Filter dahinter „(Ü-Blatt)“ bzw. „(teils Ü-Blatt)“, wenn die Aufgaben auf einem
  Ü-Blatt stehen (Metadatum `ue_verweise`, Kurzform für Blätter desselben Ordners, Langform mit Kennung für alle).
- **Dateien:** Exportname mit „-UE“ an der Kennung: `QGK-UV01-AB03-UE_Protolysen_Uebung.html/.pdf/.docx`, `…_Loesung.…`,
  `…_Lehrkraft.…` (Lehrkraft nur mit `::: lehrkraft` in den Teilen). Die Fassung Lehrkraft des Hauptblatts gibt es mit
  `::: lehrkraft` außerhalb der Teile oder mit dem ToDo. Ohne individuelle Übung löscht `tools/export.sh` alte Ü-Dateien.
  Plan je Blatt: `python3 tools/individuelle_uebung.py --plan <blatt>`; Übersicht: `--liste`.
- **Konfiguration** (`schule/schule.yaml`, `individuelle_uebung`): `verweis: kursverlauf | link`, `text` (Verweis im Kasten),
  `link_muster` (Adresse des Ü-Blatts mit `{name}` = Exportname oder `{kurz}` = Kurzpfad aus `veroeffentlichung/kurzlinks.yaml`,
  nur mit `verweis: link`: Link und QR-Code im Kasten, QR wie `tools/qr.py`), `todo` (leer = kein ToDo). Seit 10.12.2026:
  `https://chemie.lehrkraft.nrw/{kurz}` (`tools/kurzlinks.py`: Codes vergeben und prüfen, Seiten mit Ü-Blatt und Lösung als PDF).
  `selbsteinschaetzung: gedruckt | online` (Standard `gedruckt`): `online` ersetzt die gedruckte Ampel durch den QR-Code zur Kurztest-Seite.
- **Kurzlink je PDF** (Lehrkraft 26.12.2026, `tools/pdf_kurzlinks.py`, `veroeffentlichung/kurzlinks_pdf.yaml`): unabhängig davon hat jede
  Fassung jedes Arbeitsblatts, Ü-Blatts und jeder Klausur einen eigenen Code. „Kurzlink kopieren“ im Kopf des Viewers legt „Kennung: Titel“ als
  formatierten Link in die Zwischenablage (dazu reinen Text mit Adresse). `<code>/` leitet zur PDF derselben Website weiter: intern
  `http://<VM>/<vm_pfad>/<code>`, öffentlich `https://<domain>/<code>` nur für freigegebene Blätter und mit deren Login, Klausuren nie. Neue
  Blätter und Klausuren: `--vergeben` (die Prüfung `--pruefen` meldet fehlende Codes). Codes nie ändern; entfallene unter `gesperrt:`.
  Test: `tests/kurzlinks/test_pdf_kurzlinks.py` im Fach-Repo.
- **Kein eigenes Blatt in der Nummerierung:** Das Ü-Blatt hat keine Quelldatei, steht in keiner Stundendatei (`material:`), zählt in
  `tools/ab_nummern.py` nicht mit und gilt nie als Hausaufgabe (`tools/pruefe_ustd.py`: WARNUNG, wenn `hausaufgabe:` die individuelle
  Übung ohne „freiwillig“ nennt).
- **Website:** Viewer `dok/<Name-UE>.html` (+ Lösung, Lehrkraft) mit Gruppe „Zum Arbeitsblatt“; der Viewer des Hauptblatts nennt das
  Ü-Blatt unter „Individuelle Übung (freiwillig)“. In den Materiallisten der UV- und Stundenseiten und in der Navigation steht neben dem
  Blatt ein eigener Link „Individuelle Übung (freiwillig)“; das ZIP des UV enthält die Ü-Dateien in denselben Ordnern.
- Tests: `tests/uebung/test_individuelle_uebung.py`, `tests/dokumente/test_viewer.py` (`uebung_test`), `tests/site/e2e.cjs`.

## 6. Kompetenzcheck: Baustein in einem Arbeitsblatt

Jedes Kapitel, spätestens jedes UV, endet mit einem Kompetenzcheck: eine Checkliste, in der jeder
Punkt auf Aufgaben verweist, mit denen man wiederholt oder vertieft. Prüfskript:
`tools/pruefe_verweise.py` (Aufgabenpool-Klausuren und Tests brauchen keinen).

**Kompetenzcheck-Syntax.** Ein Punkt ist `- [ ] Ich kann …` und endet mit `→` und den Verweisen:

- `→ AB 05, Aufgabe 3` (Kurzform): Blatt (YAML `ab:`) im selben UV-Ordner und Aufgabennummer;
  andere Blattarten heißen wie dort, z. B. `Ü 01`.
- `→ QGK-UV08-AB05, Aufgabe 3` (Langform, Kennung nach Abschnitt 5 „Kennung der Blätter“): sucht in
  **allen** Ordnern unter `blaetter/`, für Verweise in ein anderes UV. Unbekannte oder mehrdeutige
  Kennung ist ein Fehler. Kurz- und Langform lassen sich mischen:
  `→ AB 04, Aufgabe 2; QGK-UV08-AB05, Aufgabe 1–2`.
- Bereich: `→ AB 05, Aufgabe 4–6` (Gedankenstrich oder Bindestrich); mehrere Verweise mit `; `
  trennen: `→ AB 04, Aufgabe 2; AB 05, Aufgabe 3`.
- Abschnitt statt Aufgabe: `→ AB 08, Schritt 6` (Erarbeitung) bzw. `→ AB 04, Teil 1` (z. B. die Checkliste einer praktischen
  Prüfung): Das Zielblatt braucht eine Überschrift, die mit „Schritt 6“ bzw. „Teil 1“ beginnt; kein Bereich.
- Material, das nicht im Repo liegt: `→ Std. 3–4 (Material nicht im Repo)` oder, für Lernende verständlicher, `→ Heft, Stunden zu …` (wird nicht geprüft).
- Aufgabennummern zählt das Skript wie `filter/arbeitsblatt.lua`: fortlaufend über alle
  `::: aufgaben`-Blöcke des Blatts, `nummer=neu` beginnt wieder bei 1.
- Gemeinsam bearbeitete Aufgaben (`::: gemeinsam`, Nummern G1, G2 …, eigener Zähler):
  `→ AB 05, Aufgabe G1`, Bereich `→ AB 05, Aufgabe G1–G2` (beide Enden mit G).
- Kompetenzcheck ist eine Checkliste in `::: kompetenzcheck` oder unter einer Überschrift
  „Kompetenzcheck …“; dort braucht jeder Punkt einen Verweis. In anderen Checklisten sind Verweise
  erlaubt und werden dann ebenso geprüft. **Basisübung deckt die Kompetenzen** (Lehrkraft 06.12.2026): Jeder Punkt eines
  Kompetenzchecks bzw. einer Selbsteinschätzung verweist auf mindestens eine Aufgabe des Hauptblatts, nicht nur auf Aufgaben der
  individuellen Übung (Ü-Blatt, Abschnitt 5); sonst WARNUNG (`NUR_UE_ALS_FEHLER` in `tools/pruefe_verweise.py` macht daraus einen
  Fehler, sobald der Bestand bereinigt ist). Aufgaben ohne Schreibraum und „ins Heft“ prüft `tools/pruefe_schreibraum.py` (Fehler;
  Lehrkraft 10.12.2026). Fehler (Exit 1): unbekanntes Blatt bzw. unbekannte oder
  mehrdeutige Kennung, fehlende Aufgabe,
  Verweis nicht in dieser Form, leerer Verweis. `--uv [UV-Datei]` warnt für Ordner ohne Kompetenzcheck.

```markdown
::: kompetenzcheck
- [ ] Ich kann die Iodprobe als Nachweis für C=C-Doppelbindungen erklären. → AB 04, Aufgabe 4; AB 05, Aufgabe 1–2
- [ ] Ich kann Fette im Alltag bewerten. → Std. 11–12 (Material nicht im Repo)
:::
```

**Punkt-ID (optional, stabil).** `- [ ] []{#iodzahl}Ich kann …` gibt dem Punkt eine ID (leerer Span, im Druck
unsichtbar, im HTML ein Anker). Pool-Aufgaben verweisen damit unabhängig von der Reihenfolge auf den Punkt
(`QGK-UV08-AB11, Punkt iodzahl`, Abschnitt 9). IDs sind je Blatt eindeutig (`pruefe_verweise.py`: Fehler bei doppelter ID).
Ohne ID zählt die Nummer: Punkte werden über alle Kompetenzcheck-Listen des Blatts von 1 an gezählt (wie im
Lehrkraft-Kasten, z. B. „Punkt 16“).

**Obermenge der Klausur (Entscheidungen der Lehrkraft 02.12.2026).** Der Kompetenzcheck enthält eine Obermenge der für
die Klausur relevanten Kompetenzen im AFB I und II: Was eine Klausur dort verlangt (jeder Arbeitsauftrag, auch implizite
Anforderungen wie Reaktionsgleichung mit Halbstrukturformeln oder eine Rechnung), steht als Punkt im Kompetenzcheck der
betroffenen UV. Klausur-Anforderungen im AFB III (Transfer) brauchen keinen Punkt (Marker `transfer:`). AFB-III-Übungen sind erlaubt; beim Klausurbau gilt aber: Eine Transfer-Teilaufgabe darf nicht genau so (gleicher Kontext, gleiche Fragestellung) schon als Übung oder in einem Arbeitsblatt vorgekommen sein, sonst wäre sie nur noch AFB II. Der Bauplan bestätigt das je Transfer (`transfer_geprueft:`). Prüfung: Abschnitt 9, „Kompetenzcheck je Teilaufgabe“. Beispiel: QGK-UV08-AB11 (alle Punkte mit ID).

Der Filter setzt die Überschrift „Kompetenzcheck“ und den Satz „Wiederhole, was du nicht
ankreuzen kannst, mit den genannten Aufgaben.“ davor; die Verweise bleiben im Druck sichtbar.
„Ich kann …“-Sätze stammen aus den Lernzielen der Stunden (Abschnitt 4), Operator aus der Liste.

**Selbsteinschätzung mit Ampel** (Lernleiter-Stufe, z. B. nach einer Eingangsdiagnose):
`::: {.kompetenzcheck titel="Selbsteinschätzung" satz="…" ampel="sicher, unsicher, noch nicht"}`
setzt eine eigene Überschrift und einen eigenen Satz; die Checkliste wird eine Tabelle mit je einem
Kästchen pro Stufe. In `satz` beginnt `|` eine neue Zeile; in der Tabelle steht der Verweis `→ AB 02, …`
(HTML, PDF, docx) in einer eigenen Zeile unter dem „Ich kann …“. Syntax und Prüfung der Verweise bleiben gleich. Beispiel:
`blaetter/q2/gk_uv06/AB01_Eingangsdiagnose_Stoffklassen.md`.

## 7. Dokumente: Informationen und Referenzen (Dokument-Viewer)

Jedes Dokument wird überall mit **einem** Link angesprochen. Der Link öffnet den Viewer in
einem neuen Tab: links Seitenminiaturen, in der Mitte die Seiten, oben das Menüband mit Titel
und „Exportieren“ (PDF, Word), rechts „Referenzen“ und „Informationen“.
Die Mitte ist der Rollbereich (volle Breite zwischen den Leisten, Bildlaufleiste am rechten
Rand) mit den Seiten als Raster in Leserichtung: bei genug Breite stehen mehrere Seiten
nebeneinander (Anfang 85 % = 675 px, 100 % = 794 px = A4 bei 96 dpi), schmal (≤ 900 px) eine
Spalte. Zoom im Menüband: − / Prozentanzeige / + (10-%-Schritte, 40–300 %; Tasten `+`, `-`, `0`);
Klick auf die Prozentanzeige oder `0` = an Breite anpassen (eine Spalte). „Schließen“ beendet den
Tab (`window.close()`, sonst zurück zu `../index.html`).

### Link-Konvention (fest)

| Dokument | Viewer-Seite |
|---|---|
| Arbeitsblatt, Schülerfassung | `dok/<exportname>.html` (z. B. `dok/QGK-UV08-AB04_Iodprobe.html`) |
| Arbeitsblatt, Lösung (für die Lernenden) | `dok/<exportname>_Loesung.html` |
| Arbeitsblatt, Für Lehrkräfte (nur mit `::: lehrkraft`) | `dok/<exportname>_Lehrkraft.html` |

`<exportname>` = Kennung + Rest des Dateinamens des Blatts ohne `.md` (Abschnitt 5, „Kennung der Blätter“). Pfade relativ zur Website-Wurzel
(`export/site/`). Übersichtsseiten (Stufe/UV/UStd.) haben keinen Viewer; sie werden mit
Strg+P gedruckt. Sprung auf eine Seite:
`dok/AB04_Iodprobe.html#seite-2`.

### Angaben im YAML-Kopf (`blaetter/**/*.md`)

```yaml
info:
  erstellt: 2026-11-14          # Datum dieser Markdown-Fassung
  ursprung:                     # nur, wenn das Blatt aus vorhandenem Material nachgebaut/kopiert wurde
    datei: vorlagen/q2_gk_uv08/XYZ.docx   # Original im Repo – ODER (nicht beides):
    # herkunft: q1q2/3f2a9c1b7e44         # Original auf dem NAS, Eintrag im Herkunftsverzeichnis (Abschnitt 8)
    autor: "…"                  # freiwillig (freier Text); bei herkunft stehen Urheber/innen im Herkunftsverzeichnis
    erstellt: 2024-03-01
    geaendert: 2025-02-10
    aenderung: "Nachbau in Markdown; …"
    freigabe: offen             # offen | erteilt; freiwillig, bei herkunft ohne Angabe „erteilt“ (Entscheidung der Lehrkraft 17.11.)
  klp: ausserhalb               # optional: Blatt ist nicht (mehr) Teil des KLP der Stufe (z. B. Vertiefung nach KLP-Novelle); zeigt im Viewer das Abzeichen „außerhalb KLP“
  klp_hinweis: "Vertiefung: …"  # Pflicht bei klp: ausserhalb; Begründung in einem Satz (Tooltip); gleiche Schlüssel wie bei Pool-Aufgaben (Abschnitt 9)
referenzen:
  - art: video                  # video | versuchsvorschrift | gefaehrdungsbeurteilung | kontext | quelle | sonstiges
    titel: "…"
    url: "https://…"            # oder  datei: Pfad im Repo (höchstens eines; ohne beides nur bei art: quelle, z. B. Schulbuch mit Seitenzahl)
    hinweis: "…"                # optional
```

- Alle Angaben sind freiwillig. Fehlt etwas, zeigt der Viewer je Gruppe „Noch keine Angaben
  hinterlegt.“ – er ergänzt nie selbst Daten.
- Datumsangaben im Format `JJJJ-MM-TT`.
- Gruppen (in dieser Reihenfolge): Lösung, Videos zum Versuch, Versuchsvorschriften,
  Gefährdungsbeurteilungen, Kontexte aus dem Alltag (Einstieg), Quellen der Informationen,
  Sonstiges (nur wenn belegt).
- Die **Lösung** nicht eintragen: Der Generator setzt sie als erste Referenz (`art: loesung`,
  Link auf `dok/<exportname>_Loesung.html`, bei Blättern mit `::: lehrkraft` zusätzlich „Für
  Lehrkräfte“ auf `dok/<exportname>_Lehrkraft.html`); Lösung und Lehrkraft verweisen unter „Weitere
  Fassungen“ auf die übrigen Fassungen (Abschnitt 5, „Fassungen“). `art: loesung` und
  `art: lehrkraft` meldet die Prüfung als Fehler.
- `datei:` mit Endung pdf, png, jpg, webp, svg, txt, md oder csv wird mit ausgeliefert
  (`dok/dateien/<exportname>-<dateiname>`) und verlinkt; andere Dateien (z. B. docx-Vorlagen)
  erscheinen nur als Pfad („Datei im Repo: …“).
- „Informationen“ zeigt zusätzlich, was sich aus dem Repo ergibt: Fassung, Nummer, UV,
  Stunden, Seitenzahl, Quelle im Repo und „Letzte Änderung“ = Datum des letzten Commits der
  Quelldatei (nicht „heute“, damit der Export deterministisch bleibt).

- `ursprung.herkunft`: Der Viewer sucht dieselbe ID in **allen** `herkunft/*.yaml` (gleiche
  Datei in mehreren Sammlungen, Abschnitt 8) und zeigt unter „Ursprüngliches Material“:
  Sammlung(en) (genannte zuerst, Ordnername ohne Ordnerkürzel), Originaldatei (nur der Name, kein
  Pfad), **Urheber/in** (aus `urheber` aller Einträge, Anzeigenamen aus `herkunft/personen.yaml`;
  „(vermutlich)“, wenn sie nur aus der Duplikat-Annahme stammt), Autor/in (nur aus
  `ursprung.autor`, entfällt, wenn gleich einer Urheberin), **Lieferant/in** (aus `lieferant`
  aller Sammlungen, ohne Doppelte), Stand des Originals, Prüfsumme (sha256, Anfang) und
  **Freigabe**: angegebener Wert, sonst „erteilt (Entscheidung der Lehrkraft 17.11.)“. Namen
  erscheinen nur, wenn die Person in `herkunft/personen.yaml` steht; Office-Metadaten werden nie
  angezeigt. `datei:` (Original im Repo) funktioniert wie bisher.

Prüfung: `python3 tools/pruefe_dokumente.py` (erlaubte `art`, titel, höchstens eines von url/datei (ohne beides nur bei `quelle`),
Datei vorhanden, gültige Daten, keine unbekannten Schlüssel; die `herkunft`-ID steht in
irgendeinem `herkunft/*.yaml` (Sammlung nur Hinweis, Abschnitt 8); `autor` und `freigabe` freiwillig; alle Personen-IDs (`urheber`,
`lieferant`) in `herkunft/*.yaml` stehen in `herkunft/personen.yaml`, `urheber_quelle` gültig,
`personen.yaml` im richtigen Format; Exit-Code 1 bei Fehlern).
Freigabe: Für jede Datei auf dem NAS liegt nach Aussage der Lehrkraft (17.11.) die Zustimmung der
Kolleg:innen vor; ohne Angabe gilt daher der `freigabe_standard` der Sammlung (`erteilt`). Nur
ausdrücklich `offen` (im Blatt oder als `freigabe_standard: offen`) meldet die Prüfung als
Hinweis, mit `--veroeffentlichen` (Workflow auf `main`) als Fehler. Das betrifft nur die
Urheberschaft der Kolleg:innen – der Ausschluss von Schülerdaten (`herkunft/ausschluss.yaml`)
bleibt unverändert streng.
Ordnerfreigabe: Das Herkunftsverzeichnis kann für Ordner der Sammlung eine eigene Freigabe tragen
(`freigabe_ordner`, Abschnitt 8); sie geht dem `freigabe_standard` vor. Wert `nur-vorbild` (Abiturklausuren des
Landes, Entscheidung der Lehrkraft 01.12.): Die Datei ist nur Stilquelle. Ein Blatt (`info.ursprung.herkunft`)
oder eine Pool-Aufgabe bzw. ein Pool-Material (`herkunft:`) darf sich nicht darauf berufen; `pruefe_dokumente.py`
und `pruefe_pool.py` melden das als Fehler, und ein `freigabe: erteilt` im Blatt schaltet sie nicht frei.
Abgeleitete Aufgaben nennen das Vorbild stattdessen in `quelle` („Abitur Chemie GK 2023, Aufgabe 1, abgewandelt“;
Pool-Material: `quelle`, Blatt: `info.ursprung.aenderung`).

### Erzeugung (`tools/dokumente.py`, aufgerufen von `tools/website.py`)

- Seitenvorschau (seit 03.12.2026, Meilenstein M13): **keine Bilddateien**. Der Viewer (`site/static/viewer.js`) zeichnet
  Miniaturen und Seiten im Browser mit pdf.js (`vendor/pdfjs-3.11.174/`) aus `material/<name>.pdf`, jeweils beim
  Sichtbarwerden und in der angezeigten Breite × Pixeldichte (höchstens 2400 px; nach dem Vergrößern neu, also scharf
  bei jedem Zoom). Die PDF wird am Stück geladen (`disableRange`, `disableStream`), damit es auch aus einem
  Zwischenspeicher (Offline-Fassung) geht. Der Generator liest nur Seitenzahl und Seitengröße mit `pdfinfo`
  (`dokumente.seiten()`), damit die Platzhalter das richtige Format haben. Per `file://` lädt pdf.js die PDF nicht:
  Der Viewer zeigt dann einen Hinweis mit Link „PDF öffnen“. Früher: SVG-Seitenbilder (`dok/seiten/`), rund zwei
  Drittel der Website.
- Word: Pandoc mit `filter/mhchem.lua` und `filter/arbeitsblatt.lua` (wie `tools/export.sh`,
  `-M fassung=…`), `SOURCE_DATE_EPOCH` = Commit-Zeit der Quelle → `dok/dateien/<name>.docx`. Im Menü
  „Exportieren“ ein normaler Download-Link je Fassung.
  Abbildungen im SVG-Format kommen als SVG mit PNG-Ersatzbild in die docx (seit 03.12.2026): Pandoc schreibt das SVG
  als Erweiterung (`asvg:svgBlip`) und erzeugt das Ersatzbild mit `rsvg-convert` (Paket `librsvg2-bin`) in der Größe des
  SVG. Word ab 2019 bzw. Microsoft 365 zeigt das SVG, ältere Programme das PNG. Früher ersetzte der Filter das SVG
  durch die eingecheckte PNG daneben (bis 2500 px breit, bis 2,5 MB je Word-Datei).
- PDF: öffnet `material/<name>.pdf` in einem neuen Tab.
- ZIP je UV: Knopf auf der UV-Seite; das ZIP (`<uv-seite>.zip`, z. B. `uv-q2-gk-08.zip`) setzt erst der Browser beim
  Klick aus den vorhandenen Dateien zusammen (`site/static/app.js`, `vendor/fflate-0.8.3/`), auf dem Server liegen keine
  Kopien. Inhalt: PDF und Word aller Blätter des UV, je Fassung ein Ordner: `<uv-seite>/Schueler/`,
  `<uv-seite>/Loesung/` (`*_Loesung.*`), `<uv-seite>/Lehrkraft/` (`*_Lehrkraft.*`, nur Blätter mit `::: lehrkraft`).
  Die Dateiliste erzeugt `tools/website.py` (`zip_listen`) als `data-dateien` am Knopf; feste Zeitstempel (1980-01-01)
  und Reihenfolge. Per `file://` nur ein Hinweis.
- Umfang (Stand 16.11.2026, 6 Blätter = 12 Dokumente, 26 Seiten): `dok/` 50 Dateien / 10,8 MB;
  `export/site/` gesamt 142 Dateien / 18 MB.
  Stand 19.11.2026 mit Fassung Lehrkraft: 15 Blätter = 36 Dokumente (6 mit Lehrkraft), 116 Seitenbilder;
  `dok/` 190 Dateien / 51 MB; `export/site/` gesamt 485 Dateien / 70 MB.
  Stand 03.12.2026 vor M13 (Branch `site`): 145 PDF, 668 Seitenbilder, 5 ZIPs, gesamt 410 MB; nach M13 gesamt 79 MB
  (`material/` 28 MB, davon 13 MB HTML-Zwischenstufen; `dok/` 39 MB, fast nur Word-Dateien). Die HTML-Zwischenstufen
  `material/*.html` (nur für Chromium und die Tests, nirgends verlinkt) legt der Workflow nicht auf den Branch `site`.
- Test: `python3 tests/dokumente/test_viewer.py` (Playwright; nach `python3 tools/website.py`).

## 8. Herkunftsverzeichnis: `herkunft/<sammlung>.yaml`

Rohmaterial (Word, PowerPoint, Videos …) bleibt auf dem NAS; im Repo steht nur dieses Verzeichnis
(Entscheidung 16.11., `docs/plan.md`). Erzeugt von `tools/material_inventar.py`, nie von Hand
geändert. YAML, sortiert nach Pfad, ohne Zeitpunkt des Laufs: Gleiche Dateien ergeben die gleiche
Datei, Änderungen zeigen sich zeilenweise im Diff.

```yaml
sammlung: q1q2-must                # Name (Kleinbuchstaben), zugleich Dateiname (unten)
wurzel: 12_Q1_Q2_Must              # Ordnername der Sammlung (kein absoluter Pfad), mit Ordnerkürzel
lieferant: muster                   # aus dem Ordnerkürzel (_Must); fehlt ohne bekanntes Kürzel
freigabe_standard: erteilt  # Entscheidung der Lehrkraft 17.11.: …  (erteilt | offen)
freigabe_ordner:                   # optional: Freigabe je Ordner, geht dem Standard vor (erteilt | offen | nur-vorbild)
  Abiturklausuren/: nur-vorbild
erzeugt_mit: tools/material_inventar.py
ausschluss:                        # angewendete Muster (herkunft/ausschluss.yaml) und was sie trafen
  muster: [SuS, Facharbeit, …]
  dateien: 37                      # nur gezählt, nicht aufgeführt
  ordner: 4
  bytes: 81234567
  treffer: {SuS: 2, Facharbeit: 1}
zusammenfassung:
  dateien: 1160                    # aufgeführte Dateien (mit Duplikaten)
  inhalte: 1102                    # verschiedene Inhalte = Einträge
  duplikate: 58
  bytes: 11234567890
  systemdateien: 12                # .DS_Store, Thumbs.db, ~$…, ._… (übergangen)
  mit_urheber: 140                 # Einträge mit urheber
  mit_textabdruck: 520             # Einträge mit Textabdruck (docx, pptx)
  mit_dubletten: 12                # Einträge mit dubletten (zweiter Durchgang)
  mit_aehnlichen: 31               # Einträge mit aehnlich (zweiter Durchgang)
  typen: {docx: 497, doc: 77, pptx: 82, …}
dateien:
- id: 3f2a9c1b7e44                 # erste 12 Hex-Zeichen von sha256: stabil bei Umbenennen/Verschieben
  pfad: Q-07 Fette/Fette Einstieg.docx       # relativ zur Wurzel, Unicode NFC
  weitere_pfade:                   # nur bei Duplikaten (gleicher Inhalt)
  - Q-07 Fette/Fette Einstieg - Kopie.docx
  typ: docx                        # Endung in Kleinbuchstaben
  art: video                       # nur bei Videos
  bytes: 48211
  geaendert: '2024-02-10T09:30:00' # Änderungszeit der Datei (UTC), vom ersten Pfad
  sha256: 3f2a9c1b7e44…            # vollständig
  woerter: 412                     # nur docx/pptx mit mindestens 30 Wörtern (sonst kein Textabdruck)
  textabdruck: 9a3f…               # 256 Hex-Zeichen (MinHash, unten); kein Text, nichts Lesbares
  kennzeichen: [kopie]             # kopie | alt (aus Datei- oder Ordnernamen: „Kopie“, „(alt)“, „copy“, „(2)“)
  namensgleich: [0e11e4482983]     # gleicher Name ohne Kennzeichen, anderer Inhalt (früher `aehnlich`)
  dubletten:                       # zweiter Durchgang: Ähnlichkeit >= 0,90, anderer Inhalt, höchstens 5
  - id: q1q2-must/5b7e0c2d9a11     # <sammlung>/<id>, Sammlung = erste (alphabetisch) mit dieser ID
    wert: 0.96
  aehnlich:                        # zweiter Durchgang: 0,70 bis unter 0,90, höchstens 5, beste zuerst
  - id: q1q2-herk/77aa01c93d2e
    wert: 0.82
  urheber: [muster]                 # nur IDs aus herkunft/personen.yaml (unten)
  urheber_quelle: kopfzeile        # kopfzeile | metadaten | annahme-duplikat
  aehnlich_zu: q1q2-must/5b7e0c2d9a11   # nur bei annahme-duplikat über Inhalt oder Namen: Grundlage
  aehnlichkeit: 0.96               # nur bei annahme-duplikat über den Inhalt (2 Stellen)
  office:                          # nur docx/pptx/xlsx: docProps, ohne Rendern
    titel: …                       # unverändert aus der Datei kopiert
    erstellt: '2023-03-01T08:00:00'
    geaendert: '2024-02-10T09:30:00'
    seiten: 2                      # wie von Word zuletzt gespeichert
    folien: 14
```

- **Personen nur über die Positivliste** `herkunft/personen.yaml` (von Hand gepflegt, Entscheidung
  der Lehrkraft 17.11.). Nur Personen dieser Liste erscheinen je in Ausgaben; Office-Metadaten
  können Namen von Schüler:innen enthalten und werden deshalb nur verglichen, nie gespeichert:
  ```yaml
  personen:
    - id: muster                   # a–z, Ziffern, - _; fest, steht in urheber/lieferant
      name: "Erika Muster"         # Anzeigename
      kuerzel: [Beispiel, Muster]  # Erkennung in Kopf-/Fußzeile, erster Seite, Metadaten (Name zählt mit)
      ordnerkuerzel: Must          # vier Buchstaben am Sammlungsordner (Lieferant/in)
      urheber_bei_duplikat: true   # Duplikat-Annahme (unten); nur auf Entscheidung der Lehrkraft
      hinweis: "geborene Beispiel" # optional
      allgemeine_woerter: [Muster] # optional: Name ist zugleich ein allgemeines Wort; die Schlussprüfung der öffentlichen
                                   # Fassung (tools/oeffentlich.py) sucht dann nur den vollen Namen
  ```
  Die Liste selbst (echte Personen) steht nur im Fach-Repo.
- **Urheber/in** (`tools/personen.py`): Kopf- und Fußzeilen, erste Seite (bis zum ersten
  Seitenumbruch, höchstens 4000 Zeichen) von docx; Folienmaster, Layouts, Notizen und erste Folie
  von pptx; bei allen OOXML-Dateien `dc:creator` und `cp:lastModifiedBy`. Treffer: ein `kuerzel`
  oder der `name` als ganzes Wort, Groß-/Kleinschreibung egal, Unicode-normalisiert (NFKC; NFD-
  Namen vom Mac werden erkannt). `urheber_quelle: kopfzeile`, wenn ein Treffer im Dokumenttext
  liegt, sonst `metadaten`. Namen, die niemanden der Liste treffen, werden spurlos verworfen –
  kein Platzhalter, kein Text in Verzeichnis, Auszug, Ausgaben oder Fehlermeldungen. Mehrere
  Urheber/innen möglich. Alte Formate (.doc, .ppt) erkennt erst der Auszug (aus der umgewandelten
  Kopie), nicht das Verzeichnis.
- **Lieferant/in**: Die Lehrkraft hängt an den Ordnernamen der Sammlung (oberste Ebene unter
  `/srv/material`) `_` und das `ordnerkuerzel` der Person, die das Material übergeben hat:
  `12_Q1_Q2_Must` → `lieferant: muster`. Ausgewertet wird das letzte `_<4 Buchstaben>` (NFC,
  Groß-/Kleinschreibung egal, `ü` = `ue`: `_Müll` = `_Muell`). Ohne bekanntes Kürzel: keine
  Lieferant/in (kein Fehler, nicht raten). Lieferant/in ist nicht dasselbe wie Urheber/in.
- **Textabdruck** (`tools/aehnlichkeit.py`, gelesen in `tools/material_inventar.py`): für docx
  (Absätze, Tabellen, Textfelder; ohne Kopf-/Fußzeilen) und pptx (Folien, Tabellen, Gruppen,
  Notizen), direkt aus dem OOXML gelesen (ohne Bilder zu laden, etwa 1 s je 1000 Dateien); xlsx, alte Formate (.doc, .ppt), Videos: keiner. Der Text wird normalisiert (Unicode
  NFC, casefold, nur Wörter, reine Zahlen und „Seite 3“ fallen weg) und zu einem
  One-Permutation-MinHash über Wort-3-Gramme verdichtet: 64 Fächer à 16 Bit = 256 Hex-Zeichen;
  Ähnlichkeit = Anteil gleicher Fächer unter den belegten (Schätzer des Anteils gemeinsamer
  3-Gramme, Standardfehler etwa ±0,05). MinHash statt SimHash, weil der Wert direkt der Anteil
  gemeinsamer Wortfolgen ist und verschiedene Texte zum selben Thema nahe 0 (nicht um 0,5) liegen.
  Gespeichert wird nur der Abdruck und die Wortzahl, nie Text; unter 30 Wörtern oder bei einem
  Lesefehler gibt es keinen Abdruck (Fehlermeldungen nennen nie Inhalte). Mit `--cache` steht der
  Abdruck unter `<Schlüssel>|ta1` im Zwischenspeicher (bestehende Einträge bleiben gültig).
- **Schwellen** (Konstanten in `tools/aehnlichkeit.py`, verglichen wird der auf 2 Stellen
  gerundete Wert): `SCHWELLE_DUBLETTE = 0.90` = Dublette (gleiches Dokument, kleine Änderungen:
  bei 300 Wörtern etwa bis 3 ersetzte Wörter und ein kurzer Zusatz); `SCHWELLE_AEHNLICH = 0.70`
  bis unter 0,90 = ähnlich (vermutlich Fassungen/Varianten, 5 bis 10 % geändert). Kurze Texte
  reagieren stärker auf einzelne Änderungen (bei 60 Wörtern senkt ein ersetztes Wort um etwa 0,1).
- **Dubletten und Ähnlich-Gruppen** (`tools/herkunft_urheber.py`, zweiter Durchgang über alle
  `herkunft/*.yaml`, läuft automatisch am Ende von `tools/material_inventar.py`): je Eintrag
  `dubletten` (>= 0,90) und `aehnlich` (0,70 bis unter 0,90), je höchstens 5 Treffer als
  `{id: <sammlung>/<id>, wert}`, beste zuerst, über alle Sammlungen. Gleiche ID in mehreren
  Sammlungen (gleicher sha256) ist kein Treffer, das ist `weitere_pfade` bzw. mehrere Sammlungen.
  Das frühere namensbasierte `aehnlich` (Liste von IDs) heißt jetzt `namensgleich`;
  `kennzeichen` (kopie, alt) bleiben. Alle Paare der Grauzone listet `tools/herkunft_paare.py`.
- **Duplikat-Annahme** (ebenfalls `tools/herkunft_urheber.py`): Für jede Person mit
  `urheber_bei_duplikat: true`  bekommt ein Eintrag einer **anderen** Sammlung
  ohne erkannte Urheber/in `urheber: [muster]`, `urheber_quelle: annahme-duplikat`, wenn er
  (1) dieselbe ID wie ein Eintrag einer ihrer Sammlungen (`lieferant: muster`) hat, oder
  (2) einen Textabdruck hat, der zu einem Eintrag dort >= 0,90 ähnlich ist (dazu
  `aehnlich_zu: <sammlung>/<id>` und `aehnlichkeit: 0.93`), oder
  (3) **nur ohne Textabdruck** (Videos, xlsx, alte Formate, kurze Texte) einen Dateinamen ohne
  Kennzeichen („Kopie“, „(alt)“, „(2)“ …) hat, der gleich einem Dateinamen dort ist, mindestens
  12 Zeichen lang ist (ohne Endung), mindestens ein Wort von 4+ Buchstaben enthält, das nicht
  in `herkunft/generische_namen.yaml` steht (Arbeitsblatt, Klausur, Test, Folien, Übung, Lösung …;
  von Hand gepflegt), dazu `aehnlich_zu` ohne `aehnlichkeit`.
  Echte Treffer haben Vorrang; frühere Annahmen und Gruppen werden vor jedem Durchgang
  entfernt (gleiches Ergebnis bei jedem Lauf, Ausgabe sortiert). Der Viewer zeigt sie als
  „(vermutlich)“ und führt „Dubletten“ bzw. „Ähnliche Fassungen in der Sammlung“ mit Dateiname,
  Wert und Lieferant/in auf (nie Pfade).
- `freigabe_standard: erteilt` (mit Kommentar „Entscheidung der Lehrkraft 17.11.“): Zustimmung der
  Kolleg:innen für alle Dateien auf dem NAS (Abschnitt 7). Mit
  `tools/material_inventar.py --freigabe-standard offen` für eine Sammlung ohne diese Zusage.
  Betrifft nicht den Ausschluss von Schülerdaten.
- `freigabe_ordner:` (Zuordnung Ordnerpräfix → `erteilt` | `offen` | `nur-vorbild`, optional): Freigabe für einen Ordner der
  Sammlung, geht dem `freigabe_standard` vor; liegt ein Pfad einer Datei (auch von Duplikaten) unter dem Präfix, gilt der
  Wert (bei mehreren Treffern der strengste). `nur-vorbild`: Stilquelle, kein `herkunft:`-Verweis darauf (Prüfskripte,
  Abschnitt 7). Erzeugen: `tools/material_inventar.py --freigabe-ordner 'Abiturklausuren/=nur-vorbild'`; bei einer
  Neuerzeugung bleiben `freigabe_ordner` und `hinweis` der vorhandenen Ausgabedatei erhalten. Zurzeit nur in
  `herkunft/pruefungen-boro.yaml` (Abiturprüfungen des Landes unter `Abiturklausuren/`, Entscheidung der Lehrkraft 01.12.).
- `hinweis:` (Text, im Kopf, optional; einzige Ausnahme von „nie von Hand“): erläuternder Text zur Ordnerfreigabe, wird von den
  Prüfskripten nicht ausgewertet; `tools/herkunft_urheber.py` und eine Neuerzeugung behalten ihn.
- Die Autorin/der Autor eines abgeleiteten Blatts kann zusätzlich von Hand in
  `info.ursprung.autor` stehen (freiwillig). Titel werden unverändert aus der Datei übernommen.
- Bestehende Verzeichnisse (z. B. `herkunft/q1q2.yaml`, vor dem 17.11. erzeugt) enthalten noch
  keine `urheber`/`lieferant`/`freigabe_standard`: Der lokale Material-Agent erzeugt sie je
  Sammlung neu, nachdem die Lehrkraft die Ordner mit Ordnerkürzel versehen hat; nie von Hand
  ergänzen.
- **Name der Sammlung**: Standard aus dem Ordnernamen ohne Ordnerkürzel und ohne führende
  Nummer, Kleinbuchstaben, Umlaute umschrieben, nur a–z/0–9, dazu `-<ordnerkürzel>`:
  `12_Q1_Q2_Must` → `q1q2-must` (Datei `herkunft/q1q2-must.yaml`), `12_Q1_Q2_Must` →
  `q1q2-must`, ohne Kürzel `12_Q1_Q2` → `q1q2`. Die Lieferant/in steht getrennt in `lieferant`.
  Anderer Name: `tools/material_inventar.py <ordner> --name <name>` (`--sammlung` geht weiter).
- **Verweise** `<sammlung>/<id>` (Blätter: `info.ursprung.herkunft`, Abschnitt 7; Berichte und
  Stilleitfaden: `[<sammlung>/<id>]`) werden über die **ID in allen `herkunft/*.yaml`** aufgelöst;
  die ID ist ein Inhalts-Hash und bleibt beim Umbenennen der Sammlungsordner gleich. Die Sammlung
  ist nur ein Hinweis: steht die ID nur in einer anderen Sammlung (z. B. `q1q2/…` nach dem
  Umbenennen in `q1q2-must`), meldet `tools/pruefe_dokumente.py` einen Hinweis („Verweis
  anpassen“), der Viewer zeigt die gefundenen Sammlungen. Fehler nur, wenn die ID in keinem
  Verzeichnis steht (geprüft für `blaetter/`, `docs/analysen/*.md`, `docs/stilleitfaden.md`).
  Nach dem Neuerzeugen unter neuem Namen löscht der Material-Agent das alte Verzeichnis
  (z. B. `herkunft/q1q2.yaml`) im selben Commit, sonst erscheint die Sammlung doppelt.
- Ausschluss: `herkunft/ausschluss.yaml`, Liste `muster`. Ohne `*?[` trifft ein Muster jeden
  Datei- oder Ordnernamen, der es enthält (Groß-/Kleinschreibung egal), mit `*?[` als Glob auf
  einen ganzen Namen. Ausgeschlossene Ordner werden nicht betreten, Dateien nicht geöffnet.
- Alte Formate (.doc, .ppt) haben keine `office`-Angaben; der Auszug (`tools/material_auszug.py`)
  wandelt sie um und liest die Angaben dann aus der Kopie.
- Auszüge tragen im YAML-Kopf `urheber`, `urheber_quelle` (aus dem Verzeichnis bzw. erkannt) und
  `lieferant` (aus dem Ordnerkürzel), ebenfalls nur als IDs. Kopf- und Fußzeilen werden nicht
  ausgezogen; Fehlermeldungen nennen nur die Art des Fehlers.
- Test: `python3 tests/material/test_material.py` (erzeugte Beispielsammlung).

## 9. Aufgabenpool: `pool/<uv-id>/<aufgaben-id>.md`

Entscheidung der Lehrkraft (17.11.): Klausuren und Tests entstehen nicht als ein Block je UV,
sondern aus einem wachsenden Pool einzelner Aufgaben mit eigenem Erwartungshorizont. Eine Klausur
wird per Bauplan zusammengestellt (z. B. 20 BE aus UV 8, 25 BE aus UV 6); Aufgaben rotieren
zwischen den Jahrgängen. Prüfung: `python3 tools/pruefe_pool.py`, Bau: `tools/klausur_bauen.py`,
Anleitung: `pool/README.md`, Beispielpool (erfunden): `tests/pool/fixture/`.

```
pool/
  <uv-id>/<aufgaben-id>.md      Aufgabe; <uv-id> = <stufe>-<nr>, z. B. q2-gk-08 (lehrplan/stufen.yaml)
  material/<material-id>.md     Material (Text, Tabelle, Abbildung, Quelle), von mehreren Aufgaben nutzbar
  material/<datei>.svg|png      Abbildungen, im Material relativ eingebunden
  bauplaene/<name>.yaml         Baupläne für Klausuren
  notenschluessel/<name>.yaml   Notenschlüssel (Standard Sek II: zentralabitur.yaml), mit Prüfstatus
  klausurzeiten.yaml            Standarddauer je Stufe und Kurs (SiLP Sek II 2.3)
```

Punkte: **ganze Punkte sind der Standard.** Halbe Punkte (0,5) bleiben möglich, aber als Ausnahme:
`tools/pruefe_pool.py` meldet jeden halben Wert als WARNUNG (kein Fehler) mit Datei und Teil, und
`tools/klausur_bauen.py` gibt eine Sammelwarnung aus, wenn die gebaute Klausur halbe Punkte enthält.
Der Bauplan-Schlüssel `halbe_punkte: erlaubt` schaltet diese Sammelwarnung ab (die Notenschlüssel-Grenzen
bleiben ganze Punkte).

### Aufgabe (Beispiel: `tests/pool/fixture/q2-gk-08/fette-schmelztemperatur-a.md`)

```markdown
---
id: fette-schmelztemperatur-a      # Pflicht; stabil, a–z 0–9 -, = Dateiname; eindeutig in Aufgaben UND Material
uv: [q2-gk-08]                     # Pflicht; Liste von UV-IDs, das erste bestimmt den Ordner
stufe: q2-gk                       # Pflicht; Stufen-ID (oder Liste), passend zu allen uv
thema: "Schmelztemperatur und Bau von Fettsäuren"   # Pflicht; erscheint in der Klausur über der Aufgabe
typ: Klausur                       # Pflicht; Klausur | Test | Übung
kompetenzerwartungen:              # Pflicht; Wortlaut aus klp/ (KLP der Stufe); Warnung, wenn nicht im UV
  - "erläutern den Aufbau und die Eigenschaften von gesättigten und ungesättigten Fetten (S1, S11, S13)"
operatoren: [beschreiben, erklären]  # Pflicht; aus operatoren/chemie.yaml (auch Teil von „angeben, nennen“)
afb: II                            # Pflicht; I | II | III – Schwerpunkt der Aufgabe (Familien-Vergleich)
be: 6                              # Pflicht; ganze oder halbe Zahl (6, 6.5)
zeit_min: 12                       # Pflicht; geschätzte Bearbeitungszeit
material: [fettsaeuren-tabelle]    # Material-IDs; jede muss im Text als {{M:id}} vorkommen
familie: fette-schmelztemperatur   # gleichwertige Varianten (gleiche be und afb); je Klausur höchstens eine
setzt_voraus: []                   # IDs anderer Aufgaben oder Materialien; Aufgaben kommen mit in die Klausur
herkunft: q1q2/cfa33d9a11c9        # optional, freie Verweise ins Herkunftsverzeichnis (Abschnitt 8);
urheber: "…"                       #   Aufbau wird noch erweitert
lieferant: "…"
freigabe: offen                    # optional; bei Material von Kolleg:innen; erteilt setzt nur die Lehrkraft
status: geprüft                    # Pflicht; Entwurf | geprüft
geprueft_von: "…"                  # Pflicht bei geprüft
geprueft_am: 2026-11-17            # Pflicht bei geprüft
verwendet: []                      # veraltet (Altbestand); welche Klausur eine Aufgabe nutzt, steht im Bauplan (Abgleich s. u.)
hinweis: "…"                       # optional
klp: ausserhalb                    # optional; nicht (mehr) Teil des KLP der Stufe (s. u.); fehlt der Schlüssel, gehört die Aufgabe zum KLP
klp_hinweis: "Vertiefung: …"       # Pflicht bei klp: ausserhalb; Begründung in einem Satz
kontext: kaeltekompresse           # optional; Schlagwort (a–z 0–9 -) des Aufgabenkontexts; ein Bauplan-Abschnitt kann darauf einschränken
kompetenzcheck:                    # optional (Bestand ohne: Warnung im Bauplan); je Teilaufgabe die Punkte im Kompetenzcheck (s. u.)
  a: ["QGK-UV08-AB11, Punkt 4 (Fettsäuremuster)"]
  b: ["QGK-UV08-AB11, Punkt iodzahl", "transfer: Werbeaussage mit der Iodzahl beurteilen"]
---

Die Tabelle in {{M:fettsaeuren-tabelle}} zeigt vier Fettsäuren.

a) **Beschreibe** den Zusammenhang zwischen der Zahl der Doppelbindungen und der Schmelztemperatur. [2]{.punkte}

b) **Erkläre** die niedrigere Schmelztemperatur der Ölsäure im Vergleich zur Stearinsäure. [4]{.punkte}

::: erwartungshorizont
| Teil | Erwartete Leistung | AFB | BE |
|------|--------------------|-----|----|
| a) | Je mehr C=C-Doppelbindungen …, desto niedriger ist ihre Schmelztemperatur. | I | 1 |
| | Beleg mit Werten aus {{M:fettsaeuren-tabelle}} … | I | 1 |
| b) | Die cis-Doppelbindung erzeugt einen Knick … | II | 1 |
| | … | II | 1,5 |
| | … | II | 0,5 |
| | … | II | 1 |
:::
```

- Aufgabentext: Teilaufgaben `a)`, `b)` … am Zeilenanfang, je mit `[n]{.punkte}` (in der Klausur
  „(n BE)“); ohne Teilaufgaben genügt ein `[n]{.punkte}`. Sprachregeln wie für Arbeitsblätter.
  Bausteine aus `docs/formatspezifikation.md` sind erlaubt (z. B. `::: {.karo zeilen=4}`).
- Erwartungshorizont: genau ein `::: erwartungshorizont` mit Pipe-Tabelle; Spalten `Teil`
  (leer = wie Zeile davor), Text, `AFB` (optional, I–III), `BE` (Pflicht, letzte Spalte, `0,5`
  erlaubt). Geprüft: Summe = `be` und je Teilaufgabe = BE im Text. Erscheint nur in der
  Lösungsfassung (Filter).
- Material: `pool/material/<id>.md` mit YAML-Kopf `id`, `titel` (Pflicht), `art`
  (text | tabelle | abbildung | quelle), `quelle` (erscheint als Quellenzeile), optional `herkunft`,
  `urheber`, `lieferant`, `freigabe`, `hinweis`, `klp`/`klp_hinweis` (wie bei Aufgaben; im Bau nur Hinweis). Abbildungen ohne „Abbildung n:“ beschriften – die
  Klausur nummeriert selbst. **Gemeinsames Material steht einmal** in der Klausur, beim ersten
  Auftreten (vor der ersten Aufgabe, die es nutzt), als M1, M2 …; alle Aufgaben, die es nutzen,
  verweisen im Text mit derselben Nummer darauf (`{{M:id}}` wird zu „M1“). Es wird nicht je Aufgabe
  wiederholt (Entscheidung der Lehrkraft, 17.11.; getestet in `tests/pool/test_pool.py`).

**Kennzeichen „nicht (mehr) Teil des KLP“** (Entscheidung der Lehrkraft 01.12.). Kernlehrpläne ändern sich
(Stoff fällt weg oder wandert in den Leistungskurs), und manches wird als Vertiefung weiter unterrichtet. Solche
Aufgaben bleiben im Pool und tragen im Kopf `klp: ausserhalb` (einziger Wert; fehlt der Schlüssel, gehört die
Aufgabe zum KLP) und `klp_hinweis:` mit der Begründung in einem Satz (Pflicht bei `ausserhalb`), z. B. „Vertiefung:
GK nur Titration starker Säuren/Basen, Titrationskurve nur LK (KLP 2022, q-gk-saeuren)“. Gleiches gilt für Material
(`klp`, `klp_hinweis`). `tools/pruefe_pool.py` prüft Wert und Pflicht-Hinweis (Fehler) und kennt die Schlüssel (keine
Unbekannte-Schlüssel-Warnung). Beim Bau (Bauplan-Schlüssel `ausserhalb_klp`) und auf der Website (Abzeichen „außerhalb
KLP“ mit der Begründung als Tooltip) wird das Kennzeichen sichtbar; die Aufgabentexte bleiben unverändert.

**Kompetenzcheck je Teilaufgabe** (Entscheidungen der Lehrkraft 02.12.2026: „Der Kompetenzcheck enthält eine Obermenge der
für die Klausur relevanten Kompetenzen.“ – gilt für AFB I und II; Transfers im AFB III brauchen keinen Punkt, Abschnitt 6). Optionaler Schlüssel `kompetenzcheck:`: je Teilaufgabe (`a:`, `b:` …; ohne
Teilaufgaben eine Liste) die Punkte im Kompetenzcheck (Abschnitt 6), mit denen sich die Lernenden auf diesen Teil vorbereiten.
Einträge: `<Kennung>, Punkt <n>` (n-ter Punkt des Blatts, gezählt über alle Kompetenzcheck-Listen) oder
`<Kennung>, Punkt <id>` (Punkt-ID); optional in Klammern Stichwörter, die im Wortlaut des Punkts stehen müssen
(`QGK-UV08-AB11, Punkt 16 (Cracken)`; schützt gegen Umnummerieren). Verweise auf eine Punkt-ID sind vorzuziehen.
`transfer: <kurz>` markiert einen Arbeitsauftrag im AFB III: er braucht keinen Punkt und löst keine Meldung aus.
`fehlt: <Kompetenz>` hält eine bekannte Lücke im AFB I/II fest (Vorschlag an die Lehrkraft; nie selbst ins Schülermaterial
schreiben). Prüfung (`tools/kompetenzcheck_abdeckung.py`, deterministisch):
- `tools/pruefe_pool.py`: Fehler bei falscher Form, unbekannter Teilaufgabe, Teilaufgabe ohne Eintrag, unbekannter Kennung,
  fehlendem Punkt oder Stichwort nicht im Punkt; Warnung je `fehlt:` und für `transfer:` bei einer Teilaufgabe ohne Zeile
  im AFB III im Erwartungshorizont (Plausibilität; der Marker ist Pflicht, die AFB-Spalte allein befreit nicht).
- Baupläne mit festen `aufgaben:` (in `pruefe_pool.py`) und jede gebaute Klausur (`klausur_bauen.py`, nur Konsole, die
  Ausgabe bleibt unverändert): Fehler bzw. Warnung beim Bau, wenn eine Teilaufgabe auf keinen Punkt im Kompetenzcheck der
  Klausur verweist. Ausnahme: Die Teilaufgabe ist mit `transfer:` markiert und hat im Erwartungshorizont nur Zeilen im
  AFB III (sonst Fehler: AFB-I/II-Anteile brauchen einen Punkt). Warnung für Aufgaben ohne `kompetenzcheck:` (Bestand). Kompetenzcheck der Klausur: die Blätter aus
  dem Bauplan-Schlüssel `kompetenzcheck: [<Kennung>, …]`, ohne ihn jeder Kompetenzcheck in einem Blatt der UV aus
  `abschnitte` (`uv:` des Blatts = `datei` in `lehrplan/stufen.yaml`).
- Übersicht je Teilaufgabe mit dem Wortlaut der Punkte (Grundlage für die KI-Gegenprüfung):
  `python3 tools/kompetenzcheck_abdeckung.py --plan pool/bauplaene/<name>.yaml`.
Ob der Punkt die Anforderung inhaltlich trägt, prüft das Skript nicht; das gehört in den KI-Prüfbericht (CLAUDE.md).

**Transfer nicht vorweggenommen** (Entscheidung der Lehrkraft 02.12.2026). AFB-III-Übungen sind erlaubt. Eine
`transfer:`-Teilaufgabe einer Klausur darf aber nicht genau so (gleicher Kontext, gleiche Fragestellung) schon als Übung oder in
einem Arbeitsblatt vorgekommen sein. Der Bauplan bestätigt das je Transfer:

```yaml
transfer_geprueft:
  cracken-pyrolyse-kunststoff:
    d: {am: 2026-12-02, beleg: "nicht als Übung vorgekommen (Prüfbericht …)"}
```

- `pruefe_pool.py` (Baupläne mit festen `aufgaben:`) und `klausur_bauen.py` (Konsole): Warnung je Transfer ohne Bestätigung;
  Fehler bei falscher Form (`am` kein Datum, `beleg` leer); Warnung für eine Bestätigung ohne `transfer:`-Teilaufgabe.
- **Vorfilter** (deterministisch, nur Hinweisliste, nie Fehler; `klausur_bauen.py` für nicht bestätigte Transfers,
  `tools/kompetenzcheck_abdeckung.py --plan …` für alle): Schlüsselwörter der Transfer-Teilaufgabe (Wörter ab 5 Buchstaben aus
  Teilaufgabe, Marker und Titeln des verwendeten Materials; ohne fett gesetzte Operatoren, Operatoren der Operatorenliste und
  Funktionswörter; gekürzt auf einen Stamm) werden in den Abschnitten (unter einer Überschrift) aller Blätter der UV des
  Bauplans und in Pool-Aufgaben vom Typ „Übung“ gesucht; Abschnitte mit mindestens drei Stämmen werden genannt. Stämme, die in
  mehr als der Hälfte der Quellen stehen, zählen nicht. Ob „genau so“ vorliegt, entscheidet die Prüfung durch KI bzw. Lehrkraft.

**Kontext.** Optionaler Aufgabenschlüssel `kontext:` (Schlagwort, z. B. `dampfreformierung`) fasst Aufgaben zusammen,
die denselben Sachkontext (und meist dasselbe Material) teilen. Ein Bauplan-Abschnitt mit `kontext:` zieht nur Aufgaben
dieses Kontexts (siehe unten); so entstehen Klausuren aus zwei getrennten Kontexten wie im Abitur.

### Bauplan: `pool/bauplaene/<name>.yaml`

```yaml
titel: "Klausur Q2 GK – Fette und Kunststoffe"   # Pflicht
kurs: "GK"                         # optional; Kursart (GK/LK) für Dauer und Kopf, kein Name einer Lerngruppe
typ: Klausur                       # optional; erscheint im Kopf und filtert Aufgaben nach typ
datum: 2026-12-03                  # optional, im Fach-Repo besser weglassen: beim Bauen mit --datum (Kurs: --kurs)
zeit_min: 90                       # Pflicht, außer `stufe` + `kurs` legen die Dauer fest (s. u.); Hinweis, wenn die Aufgaben mehr Zeit brauchen
stufe: q1                          # optional: ef | q1 | q2.1 | q2.2; mit `kurs` (GK/LK im Text) die Dauer aus pool/klausurzeiten.yaml
punkte_gesamt: 45                  # Pflicht; = Summe der Abschnitte
abschnitte:                        # Pflicht; in dieser Reihenfolge in der Klausur
  - {uv: q2-gk-08, punkte: 20}
  - {uv: q2-gk-06, punkte: 25}     # optional je Abschnitt: kontext: <schlagwort> – nur Aufgaben mit diesem `kontext:`
afb_anteile: {I: 30, II: 50, III: 20}   # optional, Prozent; Zielwert der Auswahl
ohne: [q2-fette-2, fette-iodprobe]   # andere Klausuren (Name des Bauplans bzw. Eintrags in frueher/, oder kennung) und/oder IDs
ueberlappung_erlaubt: [q2-fette-1] # optional; Klausuren, mit denen mehr als die Hälfte der Aufgaben gemeinsam sein darf
aufgaben: [fette-iodprobe]         # optional; feste Aufgaben (zählen zuerst in ihrem Abschnitt)
seed: 1                            # Zufall der Auswahl; gleicher Plan + seed = gleiche Klausur
kennung: "Q2 Fette 3"              # sprechender Name: Stufe, Thema, laufende Nummer je Thema (Standard: titel)
nur_geprueft: false                # true: nur Aufgaben mit status geprüft
gruppe: A                          # optional, im Klausurkopf
hinweise: "Hilfsmittel: …"         # optional, Text unter dem Kopf
notenschluessel: skaleneditor      # optional; Datei pool/notenschluessel/<name>.yaml (Standard Sek II: zentralabitur)
absenkung_hinweis: false           # optional; Standard true: Hinweis zur Absenkung (APO-GOSt) unter dem Notenschlüssel
halbe_punkte: erlaubt              # optional; nur `erlaubt`: keine Warnung bei halben Punkten
aufbau: auftraege_zuerst           # optional; material_zuerst (Standard) | auftraege_zuerst (s. u.)
neue_seite_je_aufgabe: true        # optional; mit auftraege_zuerst: Aufgabe 2, 3 … beginnen eine neue Seite
neue_seite_vor_material: [steinreiniger-titration]   # optional; mit auftraege_zuerst: das Material dieser Aufgaben beginnt auf einer neuen Seite
layout: klausur_oberstufe          # optional; Gestaltung wie Abiturklausuren (s. u.); ohne: Arbeitsblatt-Gestaltung
fach: "Chemie"                     # optional; Fach in Kopf und Titel (Standard: Chemie)
bewertungsbogen: false             # optional, nur mit layout; Standard true: Bewertungsbogen in der Lösungsfassung
rueckgabe: false                   # optional, nur mit layout; Standard true: <name>_Rueckgabe.md (EWA für die Lernenden, s. u.)
fusszeile: "Klausur Q2 GK"         # optional, nur mit layout; Standard: „<typ> <kurs> – <datum>“ (ohne Datum: „<typ> <kurs>“)
schule: {name: "…", ort: "…", wappen: "schule/…png", wappen_hoehe_mm: 17}   # optional, nur mit layout;
                                   #   überschreibt schule/schule.yaml (wappen relativ zur Repo-Wurzel, "" = ohne)
ausserhalb_klp: ausschliessen      # optional; erlaubt (Standard) | ausschliessen: Auswahl zieht keine Aufgaben mit klp: ausserhalb
kompetenzcheck: [QGK-UV08-AB11]    # optional; Blätter mit dem Kompetenzcheck zur Klausur (Obermenge, s. o.); ohne: Kompetenzchecks der UV
transfer_geprueft: {…}             # optional; je transfer:-Teilaufgabe {am, beleg}: nicht genau so schon geübt (s. o.)
```

**Namen der Klausuren und Abgleich** (Lehrkraft 19.12.2026). Das Fach-Repo enthält keine Kursdaten (Kursverlauf, Lerngruppen,
Termine); die führt der Kursplaner. Eine Klausur heißt nach Stufe, Thema und laufender Nummer je Thema, als Dateiname
`<stufe>-<thema>-<n>.yaml` und als `kennung` (z. B. `q1-saeuren-basen-12` / „Q1 Säuren und Basen 12“; über mehrere UVs:
`q2-fette-erdoel-1` / „Q2 Fette und Erdöl 1“). Frühere Klausuren ohne Bauplan stehen als kurzer Eintrag in
`pool/bauplaene/frueher/<name>.yaml`:

```yaml
titel: Q1 Säuren und Basen 6        # Pflicht
kennung: Q1 Säuren und Basen 6      # Pflicht, eindeutig
stufe: q1                           # optional, wie im Bauplan
typ: Klausur                        # optional (Klausur, Nachschreibklausur, Test …)
kurs: GK                            # optional, Kursart
aufgaben: [titration-ass-masse, …]  # Pflicht; IDs aus dem Pool
geschaetzt: true                    # optional; Zuordnung aus dem Altbestand rekonstruiert
hinweis: "…"                        # optional
```

Vor jedem Bau vergleicht `klausur_bauen.py` die Auswahl mit allen anderen Klausuren (alle Baupläne in `pool/bauplaene/`,
dazu `frueher/`; ein Bauplan gleichen Dateinamens ist dieselbe Klausur): gleiche Aufgaben oder mehr als die Hälfte der Aufgaben
gemeinsam ist ein Fehler, außer die andere Klausur steht in `ueberlappung_erlaubt`. `ohne:` nennt Klausuren, deren Aufgaben ganz
wegfallen sollen (z. B. frühere Klausuren derselben Stufe und die Parallelfassung); nennen sich zwei Baupläne gegenseitig, zählen im
Kreis nur ihre festen `aufgaben`. `pruefe_pool.py` prüft die Einträge in `frueher/` (Schlüssel, Aufgaben vorhanden, Kennung eindeutig).
Kennungen im alten Feld `verwendet:` der Aufgaben wirken in `ohne:` weiter (Altbestand), neue werden nicht mehr eingetragen.

**`ausserhalb_klp`.** Bei `ausschliessen` wählt die Auswahl nie eine Aufgabe mit `klp: ausserhalb` (auch nicht als
Voraussetzung einer anderen); feste `aufgaben:` bleiben erlaubt, der Hinweis nennt sie dann ausdrücklich. Bei `erlaubt`
(Standard) und bei festen Aufgaben gilt immer: Enthält die gebaute Klausur Aufgaben (oder Material) mit `klp: ausserhalb`,
steht ein Hinweis mit Aufgaben-ID und `klp_hinweis` in der Hinweisliste (Konsole und Lösungsteil, nie im Schülertext), und
die Übersicht der Lösungsfassung vermerkt „· außerhalb KLP“ in der Spalte Status (wie bei `status: Entwurf` ein Hinweis
steht). Ohne den Schlüssel und ohne gekennzeichnete Aufgaben ist die Ausgabe byteweise unverändert.

**`kontext` im Abschnitt.** `- {uv: q1-gk-09, punkte: 30, kontext: kaeltekompresse}` beschränkt die Auswahl dieses Abschnitts
auf Aufgaben, deren Kopf `kontext: kaeltekompresse` trägt (Voraussetzungen aus `setzt_voraus` kommen weiter mit). Kennt der Pool im
UV keine Aufgabe mit diesem Kontext, bricht der Bau mit einer Meldung ab. Zwei Abschnitte
mit verschiedenem `kontext` ergeben zwei getrennte Kontexte; Material wird je Kontext einmal gezeigt. Feste `aufgaben:` mit eigenem `kontext`
zählen nur in dem Abschnitt, der diesen Kontext nennt (zwei Abschnitte desselben UV, Beispiel:
`pool/bauplaene/2026-27-q1-gk-klausur2.yaml`).

**Aufbau `auftraege_zuerst`** (Entscheidung der Lehrkraft 01.12.2026: wie ihre Klausuren und das Abitur). Jede
Pool-Aufgabe wird eine Klausuraufgabe: Überschrift „Aufgabe n: <thema> (<be> BE)“, darunter der Text vor der ersten
Teilaufgabe (Einleitung, Kontext), dann „Arbeitsaufträge“ (a, b, …), dann „Material“ mit den Materialien M1, M2 …,
die diese Aufgabe als erste nutzt (Überschrift h4, Block darf über eine Seite laufen; Abbildungen, Tabellen und
Listen bleiben ganz). Im Lösungsteil folgt der Erwartungshorizont hinter dem Material; ein langer Erwartungshorizont
läuft über Seiten (Zeilen bleiben ganz). Eine Klausur aus zwei Kontext-Aufgaben zu je 30 BE besteht also aus zwei
Pool-Aufgaben zu je 30 BE (Beispiel: `pool/bauplaene/2026-27-q2-gk-klausur2.yaml`). Ohne `aufbau` bleibt alles wie
bisher (Material vor der ersten Aufgabe, die es nutzt; Aufgaben als nummerierte Liste).

**Layout `klausur_oberstufe`** (Wunsch der Lehrkraft 01.12.2026: Gestaltung wie die Abiturklausuren NRW, nachgebaut nur
in der Gestaltung, ohne Texte, Logos oder Behördenangaben; Maße im Kopf von `styles/klausur_oberstufe.css`). Ohne `layout`
bleibt die Ausgabe bytegleich (geprüft: Markdown, HTML, docx; PDF bis auf das Erstellungsdatum).
Entscheidungen der Lehrkraft (01.12.2026): Times bleibt; keine Zeilennummern in Materialtexten; keine Spalte für die
Zweitkorrektur im Bewertungsbogen; Wappen auf allen Seiten (Schüler- und Lehrkraftfassung); Klausur 07.12. im neuen Layout.

- **Seite:** A4, Rand links und rechts 27 mm (Satzspiegel 156 mm), unten 25 mm; oben so viel, wie die Kopfzeile braucht
  (Schülerfassung 44 mm mit Namenszeile, Lösungsfassung 34 mm bei 17 mm Wappen; `rand_oben_mm` im YAML-Kopf).
- **Schrift:** Fließtext Times New Roman (unter Linux die metrisch gleiche Liberation Serif) 12 pt, Zeilenabstand 1,15,
  Blocksatz mit Silbentrennung; Überschriften Arial/Liberation Sans fett (Aufgabe 13 pt, „Arbeitsaufträge“/„Material“
  12 pt), Material „M1: …“ Serif fett 12 pt; Tabellen 11 pt mit schwarzen Linien, Abbildungen mit dünnem Rahmen und
  Unterschrift 10 pt, Quellenangaben 9 pt.
- **Kopfzeile jeder Seite:** links Schulwappen und Schulname, rechts Fach und Kurs (fett 14 pt) und „Seite x von y“
  (11 pt); in der Schülerfassung darunter „Name: ____“ und das Datum. **Fußzeile:** zentriert 9 pt (`fusszeile`).
  Im PDF setzt `tools/html2pdf.cjs` die Elemente `<template id="druck-kopf">`/`"druck-fuss"` aus der Vorlage
  `styles/klausur_oberstufe.html` als Kopf- und Fußzeile jeder Seite ein; Word bekommt ein Referenzdokument mit
  derselben Kopfzeile (`tools/layout.py --referenz-docx`, aufgerufen von `tools/export.sh`).
- **Titelblock** statt Testkopf: Titel 20 pt fett, darunter „Fach, Kurs – Datum“ 16 pt kursiv, Linie; in der
  Lösungsfassung darüber der graue Balken „Unterlagen für die Lehrkraft“.
- **Teilaufgaben** a), b) … mit hängendem Einzug, die BE „(6 BE)“ kursiv rechtsbündig am Ende der letzten Zeile.
- **Erwartungshorizont** schwarz in Tabellen (Teil | Erwartete Leistung | AFB | BE). **Bewertungsbogen** (Lösungsfassung,
  neue Seite; `bewertungsbogen: false` schaltet ab): je Aufgabe eine Zeile je Zeile des Erwartungshorizonts mit
  gekürzter Anforderung („beschreibt den Zusammenhang“, Text bis „z. B.“), max. BE und Spalte „erreicht“, Summe je
  Aufgabe, danach Gesamtsumme, Note, ggf. Absenkung, Datum und Unterschrift.
- **Rückgabefassung des Erwartungshorizonts** (`<name>_Rueckgabe.md`, `rueckgabe: false` schaltet ab): für Klausuren vor
  dem Abitur, die die Lernenden korrigiert zurückbekommen (im Abitur bleibt der Erwartungshorizont intern). Eigenes Dokument
  im selben Layout, Export nur als Schülerfassung (YAML-Kopf `fassungen: [schueler]`, `tools/individuelle_uebung.py --plan`).
  Je Aufgabe die Tabelle „Teil | Erwartete Leistung | max. BE | erreicht“ aus dem Erwartungshorizont, ohne AFB und ohne
  die Abschnitte mit interner Marke (`*Hinweis:*`, `*Hinweis zu c):*`, `*Teilpunkte …:*`, `*Korrektur…:*`, `*Bewertung…:*`
  jeweils bis zur nächsten kursiven Marke); `*Gleichwertig:*`, `*Mögliche Ergänzung:*` u. ä. bleiben, ebenso die
  Lösungsbilder. Danach „Ergebnis“ (BE je Aufgabe, Summe, ggf. Absenkung, Note) und die **Notentabelle** mit Wortnote,
  Notenpunkten und BE-Spanne (Sek II: „sehr gut plus“ = 15 … „ungenügend“ = 0; Sek I: Note 1–6) aus dem gewählten
  Notenschlüssel. Nicht enthalten: Bauplan, seed, Status, Hinweisliste, Übersicht, Kompetenzerwartungen, Rotation.
  Korrekturhinweise, die die Lernenden nicht sehen sollen, gehören deshalb in eine `*Hinweis:*`-Marke.
- **Lange Formeln** dürfen nach „+“ und nach dem Reaktionspfeil umbrechen (Metadatum `formel_umbruch`, Filter).
- Keine Zeilennummern an Materialtexten (die Vorlage hat keine).

**Schulangaben: `schule/schule.yaml`** (fachneutral, für jede Schule austauschbar). Alles Schulspezifische steht dort,
nicht im Code; ein Bauplan kann einzelne Werte mit `schule:` überschreiben. Leere oder fehlende Werte ergeben eine
Kopfzeile ohne Schulname bzw. ohne Wappen (kein Fehler; ein angegebenes, aber fehlendes Wappen meldet der Bau als
Hinweis). Der Bau kopiert das Wappen nach `img/`. Das Wappen steht **nicht** unter CC BY-SA (`NOTICE.md`, Inventur R20).

```yaml
name: "Haranni-Gymnasium"          # Schulname in der Kopfzeile
ort: "Herne"                       # optional, Zeile unter dem Namen
wappen: wappen-schwarz.png         # Bild relativ zu schule/ (Druckfassung schwarz auf transparent), leer = ohne
wappen_hoehe_mm: 17                # Höhe in der Kopfzeile, 5 bis 30 mm
```

Beispiel für eine andere Schule: das eigene Wappen als `schule/wappen.png` ablegen und in `schule/schule.yaml`
`name: "Gesamtschule Musterstadt"`, `ort: "Musterstadt"`, `wappen: wappen.png`, `wappen_hoehe_mm: 15` eintragen; ohne
Wappen `wappen: ""`. Für eine einzelne Klausur genügt im Bauplan z. B. `schule: {wappen: ""}`.

**Schulregeln für die Planung** (`hausaufgaben:` in `schule/schule.yaml`, Lehrkraft 04.12.2026): Einträge mit `fach` (Name der
Operatorenliste, z. B. `chemie`), `bereich` (wie in `lehrplan/stufen.yaml`, z. B. `Sek I`) und `erlaubt: false`. An dieser Schule bekommt die
Sek I in Chemie keine Hausaufgaben: Stundendateien dieser UV tragen `hausaufgabe: "keine (Sek I, Schulregel)"`, Blätter und Verlauf planen
keine Hausaufgabe ein (was nicht in die Stunde passt: Zusatzaufgabe oder nächste Stunde). `tools/pruefe_ustd.py` meldet Abweichungen im
Feld `hausaufgabe` als Fehler; eine andere Schule ändert oder löscht den Eintrag.

**Lösungsbilder im Erwartungshorizont.** Abbildungen im Aufgabentext (meist unter der Tabelle im
`::: erwartungshorizont`) liegen neben der Aufgabe, ihr Dateiname beginnt mit der Aufgaben-ID
(`pool/q2-gk-08/fette-lebensmittellabor-mechanismus.svg`, PNG daneben für Word), und entstehen per Skript in
`tools/diagramme/`. `pruefe_pool.py` meldet fehlende Dateien; der Bau kopiert sie nach `img/`. Sie bekommen keine
Nummer „Abbildung n“, damit die Nummern der Schüler- und der Lösungsfassung gleich bleiben.

**Notenschlüssel aus Datei, mit Prüfstatus.** Die Schemata liegen in `pool/notenschluessel/<name>.yaml`
mit `status` (`ungeprueft` | `geprueft` | `lehrkraft`), `quelle`, optional `sha256` (Prüfsumme der
Quelldatei), `hinweis`, `notenpunkte` (Notenpunkt -> ab Prozent; darunter 0 NP) und/oder `noten`
(Note 1–5 -> ab Prozent; darunter 6). `geprueft` und `lehrkraft` verlangen eine `quelle`.

- **Standard für Sek II (EF und Q-Phase): `zentralabitur.yaml`**, `status: geprueft`. Quelle: MSB NRW,
  Anlage 4 „Schema und Beispiele zur Notenbildung im Zentralabitur“ (QUA-LiS 15.05.2015, geändert
  28.06.2019), Zuweisungstabelle Rohpunkte -> Notenpunkte für 100 Rohpunkte: 15 NP ab 95 %, 14 ab 90,
  13 ab 85, 12 ab 80, 11 ab 75, 10 ab 70, 9 ab 65, 8 ab 60, 7 ab 55, 6 ab 50, 5 ab 45, 4 ab 40, 3 ab 33,
  2 ab 27, 1 ab 20, darunter 0. Für andere Höchstpunktzahlen werden die Schwellen auf ganze Punkte
  aufgerundet (Praxis der Fachschaft, nicht Teil der Quelle). Die Klausur druckt den Schlüssel mit der
  Quelle; der Hinweis „Vorschlag, Schwellen noch nicht an der amtlichen Quelle geprüft“ erscheint nur
  bei `status: ungeprueft` (z. B. für ein neues Schema, dessen Quelle noch fehlt). Quelle eintragen:
  amtliche Tabelle vergleichen, `quelle:` (Titel, Stand, Seite) und möglichst `sha256:` ausfüllen,
  `status: geprueft` setzen.
- **`skaleneditor.yaml`**: der Schlüssel aus der Notensoftware der Lehrkraft (Screenshot 17.11.;
  1+ 95 %, 1 90 %, … 4 44 %, 4- 38 %, 5+ 32 %, 5 26 %, 5- 20 %, 6 ab 0), `status: lehrkraft`; die
  Klausur druckt „Schlüssel der Lehrkraft (Skaleneditor)“. Er weicht von der amtlichen Tabelle in den
  fünf unteren Stufen ab (44/38/32/26 % statt 45/40/33/27 % für 5 bis 2 NP; 1 NP gleich). Wahl im
  Bauplan mit `notenschluessel: skaleneditor`.
- Ohne `notenschluessel` im Bauplan gilt für Sek II `zentralabitur`; für Sek I gibt es keinen Standard
  (Warnung, keine Tabelle). Weitere Schemata (z. B. Sek I) sind weitere Dateien im Ordner und brauchen nur
  `noten` bzw. `notenpunkte`.
- Die Tabelle nennt je Stufe die Grenze in Prozent und in absoluten Punkten, **immer auf ganze
  Punkte aufgerundet** (z. B. 58 BE: 95 % = ab 56 P., 50 % = ab 29 P.).
- Der Bauplan-Schlüssel `absenkung_hinweis` (Standard `true`, `false` schaltet ab) druckt unter dem Schlüssel den Hinweis „Bei gehäuften Verstößen
  gegen die sprachliche Richtigkeit und die äußere Form kann die Bewertung um ein oder zwei
  Notenpunkte herabgesetzt werden (§ 13 (2) APO-GOSt; Quelle: Anlage 4 Zentralabitur).“ – nur ein
  Hinweis, keine Berechnung. In der EF (`stufe: ef` oder `kurs: EF`) lautet er „um eine Notenstufe“
  (QUA-LiS, Hinweise zur Korrektur von Klausuren Chemie; `docs/pruefberichte/2026-11-30_klausurrahmen.md`).

**Klausurdauer.** `pool/klausurzeiten.yaml` (mit `quelle:` SiLP 2.3) gibt Minuten je Stufe und Kurs:
EF 90; Q1 GK 135, LK 180; Q2.1 GK 180, LK 225; Q2.2 unter Abiturbedingungen GK 255, LK 300 (wie im
Abitur; amtlicher Rahmen und Entscheidungen der Lehrkraft: `docs/pruefberichte/2026-11-30_klausurrahmen.md`). Nennt der Bauplan `stufe` und `kurs`, ist das die Kopfangabe
`zeit_min`; ein ausdrückliches `zeit_min` im Bauplan gilt immer vor dem Standard. Eine
Punkte-pro-Minute-Regel gibt es nicht.

**Darstellungsleistung.** Die „darstellungsbezogenen Leistungen“ des SiLP (2.3) werden nicht mit eigenen
Punkten ausgewiesen (Entscheidung der Lehrkraft 17.11.), sondern nur über die Absenkung am Ende
behandelt: der Hinweis unter dem Notenschlüssel (`absenkung_hinweis`, Standard an). Es gibt keinen
Bauplan-Abschnitt `darstellung` und keine Darstellungspunkte in `punkte_gesamt`.

Auswahl (`tools/klausur_bauen.py`): je Abschnitt alle Mengen von Aufgaben des UV, deren BE das Ziel
genau treffen (Aufgabe + Voraussetzungen als Bündel; höchstens ein Mitglied je `familie` in der
ganzen Klausur; ohne `ohne`). Es gewinnt die Menge mit den meisten neuen Kompetenzerwartungen,
dann die kleinste Abweichung von `afb_anteile`; bei Gleichstand entscheidet die mit `seed` gemischte
Reihenfolge. Ist ein Ziel nicht erreichbar, bricht das Werkzeug mit einer Meldung ab (verfügbare
Aufgaben, erreichbare Summen). In der Klausur stehen Voraussetzungen vor den abhängigen Aufgaben,
sonst AFB I vor III.

Ausgabe (Standard `export/klausuren/`): `<name>.md` im Repo-Format (YAML-Kopf mit
`punkte_einheit: BE`, Klausurkopf `::: testkopf`, Material `::::: klausurmaterial` mit `## M1: …`,
Aufgaben 1 … n mit Thema, Lösungsteil mit Übersicht der Aufgaben, Kompetenzerwartungen, AFB-Anteilen,
Notenschlüssel aus der Schemadatei (als **Vorschlag**, solange
`status: ungeprueft`) und Liste der verwendeten Aufgaben), `<name>.verwendet.yaml`, `img/`.
Mit `--export` über `tools/export.sh --docx`: HTML, PDF und Word, je Schüler- und Lösungsfassung.
Warnungen (`WARNUNG:`) und Hinweise erscheinen auf der Konsole und im Lösungsteil.

**Das Bauen ändert keine Pool-Dateien.** Welche Aufgaben eine Klausur hat, steht im Bauplan selbst (bzw. in `frueher/`);
der Abgleich (s. o.) liest das bei jedem Bau. Kurs und Datum für den Druck gibt man beim Bauen mit (`--kurs "Q1 GK1"`,
`--datum 2027-03-10`); sie stehen danach nur in der Ausgabe, nicht im Repo. `--verbuchen` (Kennung in `verwendet:` der
Aufgaben eintragen) ist veraltet und bleibt nur für ältere Fach-Repos.

Website: Gibt es Aufgaben in `pool/`, erzeugt `tools/website.py` die Seite „Aufgabenpool“
(`#aufgabenpool`, Link auf der Startseite) mit Kopfdaten je UV (ID, Thema, Typ, BE, AFB, Operatoren,
Familie, Status, Abzeichen „außerhalb KLP“ mit `klp_hinweis` als Tooltip) – ohne Aufgabentexte und Erwartungshorizonte; Aufgaben mit `freigabe: offen` werden
nur gezählt. Leerer Pool: keine Seite.


## 10. Kurskalender (entfernt)

Kursbuch, Kurse, Kalender, Ferien und Klausurtermine führt nur noch der Kursplaner (eigenes Projekt, MCP-Server mit Daten in
SQLite auf der VM; Entscheidung der Lehrkraft 11.12.2026). Der Reiter „Kurse“, `tools/kurskalender.py`, `kurse_daten.js` und der
Teststand `tests/kurse/` sind mit Issue #106 entfernt (17.12.2026); das frühere Format steht in der Git-Geschichte. Einzige
Schnittstelle zum Kursplaner ist der Material-Index (Abschnitt 11). Klausuren baut die interne Website aus `pool/bauplaene/`
(Seite „Prüfungen“, `tools/klausur_viewer.py`).

## 11. Material-Index: `export/site/material-index.json` (Schnittstelle zum Kursplaner)

Der Kursplaner (Repo `sborowy/kursplaner`) kennt das Material nur über diese Datei, nie über Pfade oder Code dieses Repos; die
Abhängigkeit geht nur vom Kursplaner zum Unterrichtsassistenten (Issue #79, Entscheidung der Lehrkraft 07.12.2026). `tools/website.py`
schreibt sie bei jedem Bau der **internen** Website (nicht bei `--oeffentlich`); allein: `python3 tools/material_index.py --ausgabe DATEI`.
Deterministisch, ohne KI. Test: `tests/material_index/test_material_index.py` (mit `--site` auch gegen die gebaute Datei).

| Feld | Bedeutung |
|---|---|
| `schema_version` | `1.0`; die Hauptversion ändert sich nur, wenn Felder wegfallen oder ihre Bedeutung ändern (der Kursplaner prüft sie) |
| `stand` | Commit, aus dem gebaut wurde (`GITHUB_SHA` bzw. `git rev-parse HEAD`), oder `null` |
| `fassung` | `intern` |
| `stufen[]` | `{id, name, bereich, niveau, seite, uvs[]}`; `id` wie in `lehrplan/stufen.yaml` |
| `stufen[].uvs[]` | `{id, nr, titel, seite, datei, erfasst, stunden[], material[]}`; `id` = `<stufe>/uv<NN>` (z. B. `q2-gk/uv06`); `erfasst: false` = UV nur im Lehrplan, noch ohne Datei |
| `…stunden[]` | `{id, stunden, titel, seite, datei, status, material[], material_fehlt[]}`; `id` = `<uv-id>/std<AA>-<BB>` aus dem Dateinamen (z. B. `q2-gk/uv06/std03-04`); `status` = Stufe aus `tools/stundenstatus.py`; `material` = Blatt-IDs; `material_fehlt` = Material ohne Datei |
| `blaetter{}` | je Blatt-ID (Kennung, z. B. `QGK-UV06-AB06`): `{id, ab, titel, status, dok, uebung, datei}`; `dok` = Dokument-Viewer, `uebung` = Viewer des Ü-Blatts oder `null` |

`seite` und `dok` sind relativ zur Wurzel der internen Website (`seite` ist ein Anker der Ein-Seiten-Website, z. B. `#uv-q2-gk-06`);
der Kursplaner setzt seine Basisadresse davor. `datei` nennt den Pfad im Repo für den Übergang, solange die Kursdateien UV und
Stunden noch mit Pfaden angeben (früheres Kursformat, Abschnitt 10). Die IDs bleiben gleich, solange Stufe, UV-Nummer, Stundenbereich bzw. Kennung gleich
bleiben. Noch nicht enthalten: Aufgabenpool und Klausuren (bleiben intern beim Unterrichtsassistenten), Kompetenzcheck-Punkte.

## 12. Gefährdungsbeurteilungen: `gbu/<stufe>/<jg>/<Name>.md`

Eine Datei je Tätigkeit bzw. Experiment, nachgebaut nach dem **Musterformular Gefährdungsbeurteilung Chemie** des MSB NRW
(Seiten 1–2, Fließdiagramm S. 3–4, „Sonstige Gefahren“ S. 5; Stand 08.03.2022) und der RiSU-NRW 2024. Nur YAML-Kopf; ein Text
unter dem Kopf erscheint unter „Anlagen“. Werkzeug: `tools/gbu.py` (prüfen, exportieren, freigeben, Liste); Regeln und Wortlaute
der H-Sätze stehen als Daten in `fachdaten/chemie/gbu/` (nur aus RiSU und Musterformular übernommen). Die KI füllt Entwürfe aus;
**gültig ist eine GBU erst, wenn die Lehrkraft sie geprüft und freigegeben hat** (Feld `freigabe:`). Bis dahin trägt das PDF
oben „ENTWURF – von der Lehrkraft noch nicht geprüft und nicht freigegeben“.

```yaml
---
typ: gefaehrdungsbeurteilung
titel: "Metalle in Natronlauge mit Knallgasprobe"   # Abschnitt 1, Tätigkeit / Experiment
jgst: 10                       # 5 bis 13
lfd_nr: ""                     # Nummer der Schule, optional
blaetter: [Natronlauge_Aluminium]   # Dateinamen unter blaetter/ (ohne .md), werden geprüft
beschreibung: |                # Tätigkeitsbeschreibung (Markdown)
einsatz: schuelerversuch       # lehrerversuch | schuelerversuch | Liste aus beiden
schutzbeduerftige: false       # besonders schutzbedürftige Personen
schutzbeduerftige_hinweis: ""  # optional: welche (ohne Namen)
stoffe:                        # Abschnitt 2: Edukte, Produkte, Nebenprodukte
  - name: Natronlauge
    konzentration: "c = 1 mol/L (w ≈ 4 %)"
    menge: "etwa 3 mL je Glas"
    rolle: edukt               # edukt | produkt | nebenprodukt | hilfsstoff
    signalwort: Gefahr         # Gefahr | Achtung | ""
    h: [H290, H314]            # nur Codes aus fachdaten/chemie/gbu/h_saetze.yaml; Text kommt von dort
    piktogramme: [GHS05]       # GHS01 … GHS09
    quelle: "GESTIS ZVG 001270, abgerufen 11.12.2026 (…)"   # Pflicht: GESTIS oder Sicherheitsdatenblatt mit Datum
gasbrenner: false
gefahren:                      # Abschnitt 3 und Urteile für das Fließdiagramm
  haut_augen: true             # vorhanden ja/nein
  einatmen: false
  brand_explosion: true
  sonstige: [weitere]          # Schlüssel aus regeln.yaml/sonstige_gefahren: narkotisch, erstickend, tiefkalt, heiss, weitere
  erlaeuterungen: |            # Ggf. Erläuterungen zu weiteren Gefahren
  haut_augen_behebbar: true    # Fließdiagramm: durch Schutzbrille und Handschuhe behebbar?
  inhalativ_aetzend: false     # Fließdiagramm: inhalative Gefährdung durch ätzende Stoffe (AGW ggf. überschritten)?
  geringe_menge: false         # Fließdiagramm: geringe Menge, kurze Dauer, niedrige Exposition (nur nötig ohne H-Treffer)
substitution: |                # Ergebnis der verpflichtenden Substitutionsprüfung
grad: mittel                   # Abschnitt 4: gering | mittel | hoch | sehr_hoch
grad_begruendung: ""           # nötig, wenn grad vom Fließdiagramm abweicht
verwendungsverbote_beachtet: true   # Abschnitt 5
massnahmen:                    # Abschnitt 6, alle sieben Kreuze true/false
  mindeststandard: true
  schutzbrille: true
  handschuhe: true
  abzug: false
  geschlossenes_system: false
  lueften: true
  brandschutz: true
  weitere: ["…"]
  schutzbeduerftige: []
entsorgung: |                  # Abschnitt 7
anlagen: ""
erstellt: {von: "KI-Entwurf (Claude Opus 5.5)", datum: 2026-12-11}
freigabe:
  status: entwurf              # entwurf | freigegeben
  durch: ""                    # Kürzel der Lehrkraft
  datum: ""
  pruefsumme: ""               # setzt `tools/gbu.py freigeben`; leer lassen bei Freigabe von Hand
  anmerkung: ""
---
```

**Prüfung** (`python3 tools/gbu.py pruefen`, auch in der PR-Prüfung): Pflichtfelder; H-Codes nur aus der RiSU-Liste; Weg durch
das Fließdiagramm (S. 3) aus den H-Sätzen und den drei Urteilen, Fehler, wenn `grad` darunter liegt und `grad_begruendung` fehlt;
Schülerversuch gegen RiSU Tabelle 3b (Jahrgang) mit Hinweisen zu Natrium, Kalium, Chloraten, Quecksilber und Wasserstoff;
Warnungen bei Widersprüchen (z. B. H314, aber keine Schutzbrille; Gasbrenner ohne Brandschutz; fehlende Quelle oder
Substitutionsprüfung). Das PDF (`python3 tools/gbu.py export`, nach `export/gbu/`) hat als Anlage den Weg durch das Fließdiagramm
und die Maßnahmen A–D laut S. 4.

**Freigabe:** Die Lehrkraft prüft das PDF und setzt `freigabe.status: freigegeben`, `durch` und `datum`, entweder von Hand (auch im
GitHub-Editor) oder mit `python3 tools/gbu.py freigeben <Datei> --durch <Kürzel>`. Der Befehl legt zusätzlich eine Prüfsumme über den
Inhalt ab; ändert sich danach etwas, meldet die Prüfung „nach der Freigabe geändert“, bis erneut freigegeben ist.
Einstufungen nie aus dem Gedächtnis: GESTIS (gestis.dguv.de) oder Sicherheitsdatenblatt bzw. Etikett der Schule. **Jede Angabe nennt ihre Quelle** (Lehrkraft 11.12.2026): `quelle:` je Stoff mit GESTIS-ZVG-Nummer, URL und Abrufdatum; Annahmen der KI ausdrücklich als solche. Die Anlage des PDF listet alle Quellen (Formular, RiSU-Abschnitte mit Seiten, GESTIS-Einträge).

**Kreuze in Abschnitt 6 (Grundsatz der Lehrkraft 14.12.2026):** Schutzbrille immer (sonst Fehler). Lüften nur, wenn über den
labortypischen Luftwechsel hinaus nötig. Handschuhe, Abzug und geschlossenes System nur, wenn unverzichtbar; dann unter
`weitere` begründen (sonst Warnung). Brandschutz, wenn empfohlen (z. B. Gasbrenner, offene Flamme, entzündbare Stoffe).

**Referenz im Dokument-Viewer:** Eine **freigegebene** GBU (ohne Prüffehler) erscheint automatisch beim Blatt, das unter
`blaetter:` steht, in der Gruppe „Gefährdungsbeurteilungen“ (Abschnitt 7) als druckbare HTML-Seite
(`dok/dateien/<exportname>-GBU-<Name>.html`); das Blatt braucht dafür keinen Eintrag unter `referenzen:`. Entwürfe erscheinen nicht.
`freigabe.durch` ist eine ID aus `herkunft/personen.yaml` (Anzeige mit Namen) oder ein Kürzel.

## 13. Lernszenario je UV: `lernszenarien/<ordner>/<uv>.yaml`

UV-Texte (Themen, fachliche Hinweise, typische Fehler, Promptvorschläge, Lexikon der Fachsprache) für das Lernszenario einer KI-Lernumgebung
(AIS.chat), dazu `lernszenarien/kopf.md` (gemeinsamer Kopf der Instruktionen) und `lernszenarien/konfig.yaml` (Fach, Zeichengrenzen, Vorwissen).
Felder, Kombinieren mehrerer UVs und Prüfung: `docs/lernszenario.md`; Werkzeug `tools/lernszenario.py`.

## 14. Fach des Repos: `fach.yaml`

Eine Datei im Repo-Wurzelordner beschreibt das Fach (Issue #143, Lehrkraft 17.12.2026: Unterbau auch für Informatik). Werkzeuge,
Website, Workflows und Deploy-Skripte lesen Fachangaben nur hier (Python: `tools/fach.py`; Workflows: Schritt „Fachangaben“ mit `yq`;
Lua: `filter/arbeitsblatt.lua` liest `fachfilter`; Shell: `python3 tools/fach.py <feld>`). Schulspezifisches steht in `schule/schule.yaml`.

| Feld | Pflicht | Bedeutung |
|---|---|---|
| `id` | ja | Kleinbuchstaben; Name von `fachdaten/<id>/` (z. B. Gefährdungsbeurteilungen) |
| `name` | ja | Fachname in Titeln, Kopfzeilen, Mails, Prüfmeldungen („Abitur Chemie …“), Kopfzeile der Klausur (wenn der Bauplan kein `fach:` setzt) |
| `titel` | ja | Titel der Website, des Viewers und der GBU-Fußzeile |
| `domain` | ja | öffentliche Adresse ohne `https://` (Kurzpfade, Klausurseiten, Klausurzugang; `{domain}` in `individuelle_uebung.link_muster`) |
| `repo` | ja | `<besitzer>/<name>` des Repos (Prompt der Seite „Medien freigeben“) |
| `vm_pfad` | ja | Ordner auf dem VM-Webserver (`deploy/webserver-einrichten.sh`, Standard für `PFAD`) |
| `operatoren` | ja | Operatorenliste (`operatoren/<fach>.yaml`, nur aus den offiziellen PDFs): `operatoren: [{name, definition, anforderungsbereich}]` oder je offiziellem Dokument `listen: [{id, quelle, gueltig_ab, gueltig_bis, …, operatoren: […]}]` (Werkzeuge nehmen alle Listen, ein Name gilt einmal; `tools/fach.py`, `operatoren()`) |
| `fachberatung` | ja | Rolle im KI-Prompt der Kompaktwoche (`{fachberatung}` in `site/prompts/ki.yaml`) |
| `beispielblatt` | ja | Beispielblatt im Material-Prompt der Kompaktwoche (`{beispiel}`) |
| `leitfrage_schueler` | nein | `leer`: Kasten der Problemfrage (`::: leitfrage`) in der Schülerfassung leer zum Eintragen; sonst gedruckt |
| `fachfilter` | nein | Liste der Pandoc-Filter des Fachs (Pfade ab Repo-Wurzel), laufen vor `filter/arbeitsblatt.lua` (Chemie: `filter/mhchem.lua`) |
| `fachstil` | nein | Liste der Stylesheets des Fachs (Pfade ab Repo-Wurzel), nach `styles/arbeitsblatt.css` eingebunden (`tools/export.sh`; Informatik: `styles/arbeitsblatt-informatik.css` für Code-Blöcke) |

Prüfung: `python3 tools/fach.py --pruefe` (Pflichtfelder, Formate, Dateien vorhanden). Noch fachspezifisch im Code (bewusst, weil rein
fachlich): `tools/gbu.py` (Gefährdungsbeurteilungen), `tools/docx2md.py` (Formeln nach mhchem), `tools/pruefe_klp.py` (Quellen der
Chemie-Lehrpläne), die Zeichenskripte unter `tools/diagramme/` und `filter/mhchem.lua`.

## 15. Kern als Paket `unterrichtsassistent` (Core-Repo) und Weiterleitungen im Fach-Repo

Der fachneutrale Unterbau wird im öffentlichen Repo `sborowy/unterrichtsassistent-core` (EUPL-1.2) gepflegt und als Python-Paket
`unterrichtsassistent` installiert (ab 0.2.0, 18.12.2026; vorher Kopie mit `kern.yaml`). Inhalt des Pakets: `werkzeuge/` (die
Werkzeuge, flach, importieren sich mit ihrem Namen), `filter/`, `site/`, `styles/`, `deploy/`, `docs/`.

- **Pfade** (`werkzeuge/pfade.py`): `KERN` = Paketordner, `ROOT` = Fach-Repo (Umgebungsvariable `UA_FACH`, sonst der erste Ordner ab
  dem Arbeitsverzeichnis aufwärts mit `fach.yaml`). Fachdaten liest ein Werkzeug immer unter `ROOT`, Filter, Vorlagen und Website unter
  `KERN`. Fachliche Werkzeuge des Fach-Repos (`tools/*.py`, z. B. `gbu.py`) können Kernwerkzeuge importieren (`import fach`).
- **Fach-eigene Ergänzungen:** Fachfilter (`fachfilter:` in `fach.yaml`, Pfade im Fach-Repo), Fach-Stylesheets (`fachstil:`), `site/static/` im Fach-Repo (kopiert
  `tools/website.py` über die statischen Dateien des Kerns), Zeichenskripte unter `tools/diagramme/` (nutzen `zeichnen.py` des Kerns).
- **Weiterleitungen:** `python3 -m unterrichtsassistent einrichten` schreibt im Fach-Repo je Kernwerkzeug eine kleine Datei
  `tools/<name>.py` (bzw. `tools/export.sh`, `tools/html2pdf.cjs`, `tools/diagramme/zeichnen.py` …), damit die gewohnten Aufrufe bleiben;
  `--pruefe` meldet fehlende oder veraltete Weiterleitungen (PR-Prüfung). Eine Datei unter `tools/` mit dem Namen eines Kernwerkzeugs,
  die keine Weiterleitung ist, ist ein Fehler. Der Befehl übernimmt auch den Umstieg von der Kopie (entfernt unveränderte Kopien und
  `kern.yaml`).
- **Version:** In `requirements.txt` des Fach-Repos als `unterrichtsassistent @ git+https://github.com/sborowy/unterrichtsassistent-core@<commit>`
  (Commit, weil Tags aus Cloud-Sitzungen nicht gepusht werden können). Zum Entwickeln am Kern: `pip install -e ../unterrichtsassistent-core`.
- **Kerndatei finden:** `python3 -m unterrichtsassistent pfad <name>` (z. B. `export.sh`, `deploy/klausurzugang/probe.php`, `docs`).
- **Neues Fach:** `docs/neues-fach.md`. Kern-Test mit dem Beispielfach: `python3 tests/test_beispiel.py` im Core-Repo.

## 16. Lernlandkarte je UV: Feld `lernlandkarte:` der UV-Datei (Modul `tools/lernlandkarte.py`)

Je UV ein Plakat (SVG) mit dem roten Faden, für Lernende. Das Bild zeichnet ein Skript des Fach-Repos unter `tools/diagramme/`
(Maße in Millimetern über die viewBox; Stationen höchstens 6 cm × 6 cm, damit die Lehrkraft sie mit Haftnotizen abdecken kann;
keine Stundenangaben im Bild). Jede Station ist eine Gruppe `<g data-station="AB 06">`, deren erstes `<rect>` die Kachel ist;
die Kennung ist die Blattnummer eines Blatts des UV oder ein Schlüssel unter `verweise:`.

```yaml
lernlandkarte:
  bild: blaetter/<stufe>/<uv>/img/lernlandkarte/<name>.svg
  blaetter: 2          # Druck: so viele Blätter A3 hochkant nebeneinander (Standard 1)
  seite: <ordner>      # Seite für Lernende: https://<domain>/<ordner>/ (Wörter aus a-z, 0-9 mit -, mindestens 5 Zeichen)
  nur_intern: true     # optional: Seite nur auf der internen Website, nicht auf der Domain und ohne Link zum Teilen
  verweise:            # optional: Station ohne Arbeitsblatt → Adresse (z. B. ein freigegebenes Video)
    Video: https://…
  unterwegs:           # optional, nur online: bewegte Bilder an der Strecke, x und y = Mitte in mm auf der Karte
    - {motiv: destillation, x: 288, y: 90, skala: 0.84}
  reise:               # optional, nur online: was auf dem Faden wandert; hinter dem Schild `bis:` wechselt die Gestalt
    - {motiv: reise_erdoel, bis: ETHEN}
    - {motiv: reise_ethen}
```

- **Seite für Lernende** (mit `seite:`): `tools/klausurseiten.py` baut sie mit den Klausurseiten und lädt sie mit hoch. Sie zeigt
  die Karte mit klickbaren Stationen (Arbeitsblatt in der Vorschau, Knopf zur Lösung), darunter alle Blätter des UV nach Stunden
  (ohne Stundenangabe), neben dem Titel „Druckversion“ (`druck.html`) und „Link teilen“. Die Seite ist **statisch**: Sie zeigt alle
  Stationen und bildet nicht den Stand eines Kurses ab (Kursplanung bleibt außerhalb). Die Startseite listet die Lernlandkarten. Karte und Klausurseite verweisen aufeinander, sobald sie ein Blatt gemeinsam haben; solche Klausurseiten stehen nicht mehr auf der Startseite.
- **Website der Lehrkraft:** Karte oben auf der Seite „Allgemeine Hinweise“ des UV, neben der Überschrift „Druckversion“ und
  „Link zum Teilen kopieren“ und „Klickbare Karte“ (dieselbe Seite für Lernende, auf der internen Website unter `lernende/<seite>/`,
  `werkzeuge/lernende.py`).
- **Bewegte Bilder** (nur Seite für Lernende): Ein Bild der Karte, das sich bewegen soll, ist eine Gruppe
  `<g data-bild="AB 06" data-motiv="cracken" transform="…">` (nicht geschachtelt; gleiches Bild = gleicher Name in allen Karten). Liegt
  im Fach-Repo `site/lernlandkarte/<motiv>.svg` (SVG mit SMIL-Animation, dieselben Koordinaten wie die Gruppe, Kennungen mit eigenem
  Vorsatz), steht diese Fassung zusätzlich in der Seite. Das gezeichnete Bild bleibt als Standbild: im Druck, ohne JavaScript, bei
  „Bewegung reduzieren“ und nach „Animationen aus“. Für `reise:` ist der Faden ein Pfad mit `data-faden="1"` (nur M und L) in
  Laufrichtung, Schilder sind Gruppen `data-schild="NAME"` mit einem `<rect>`.
- **Anordnung je Gerät** (nur Seite für Lernende): `gliedere()` in `werkzeuge/lernlandkarte.py` liest die Halte aus dem Plakat, in der
  Reihenfolge des Fadens: Stationen (`data-station`), Schilder (`data-schild`), Kästen, Nebenroute, Startbild, Ziel; die Etappen sind
  Rechtecke mit `data-etappe`. `site/templates/_landkarte.js` ordnet sie im Browser nach der Breite an, mehrspaltig hin und her. Ab
  2,6 px je mm Kartenbreite (bei 594 mm etwa 1550 px) und im Druck steht das Plakat. Für neue Karten ist nichts weiter anzugeben.
- **Übersicht und Prüfung:** `python3 tools/lernlandkarte.py` listet alle UVs mit und ohne Karte; `--pruefe` meldet fehlende Bilder,
  Stationen ohne Blatt und doppelte Ordner (läuft auch beim Bau der Klausurseiten).

## 17. Kurztest und Übung nach Maß: `selbstcheck/<Pfad unter blaetter/>.yaml` (Modul `tools/selbstcheck.py`)

Hinter dem QR-Code eines Blatts (`https://<domain>/<code>`, `tools/kurzlinks.py`) steht eine Seite im Stil der Lernlandkarte (Motiv und Farbe
der Station aus der Karte des UV). Ein Kurztest schätzt jede Kompetenz des Blatts ein; wer mag, schätzt sich selbst ein oder ändert das
Ergebnis. Danach setzt der Browser zwei PDF zusammen: die passenden Aufgaben und ihre Lösungen. Es läuft keine KI, und die Antworten
werden nicht verschickt; Einschätzung und Beginn der Übung merkt sich nur das Gerät (`localStorage`), damit man später weitermachen kann.

- **Voraussetzung:** `selbsteinschaetzung: online` in `schule/schule.yaml` (`individuelle_uebung`), Kurzcode je Blatt (`tools/kurzlinks.py`).
- **Einschätzung:** zwei Fragen je Kompetenz (beide richtig: sicher, eine: unsicher, keine: noch nicht); bei mehr als 8 Kompetenzen eine Frage.
- **Ziehregel:** *sicher:* die letzte Aufgabe der Kompetenz ohne Tipps; ist alles sicher, alle Aufgaben ohne Tipps. *Unsicher:* alle Aufgaben der
  Kompetenz, Tipps auf dem Kopf. *Noch nicht:* zuerst der Hinweis, was zu lesen ist, dann alle Aufgaben mit offenen Tipps. Zählt eine Aufgabe
  zu mehreren Kompetenzen, gilt die unsicherste Stufe. Die Regel steht in `site/templates/selbstcheck.html` (`ziehe`), die Schwelle in `KURZ_MAX`.
- **Lösung erst nach Wartezeit:** `loesung_nach: 10` (Minuten, `individuelle_uebung` in `schule/schule.yaml`; Standard 10, 0 = sofort). Die Zeit
  beginnt je Aufgabe, wenn sie zum ersten Mal in einer Übung steht, und läuft weiter, wenn die Seite geschlossen wird. Dasselbe gilt für
  „Ohne Auswahl: alle Aufgaben“. Die Sperre ist eine Hürde, kein Schutz: Die Dateien liegen offen auf dem Server.
- **Anzeige:** im Dokument-Viewer der Website. `vorschau/` neben den Kurzpfaden enthält ihn (`viewer.html` mit `eingebettet`, `viewer.js`,
  `viewer.css`); `vorschau.js` übergibt ihm die PDF aus dem Browser.
- **Aufgabenvorrat:** die individuelle Übung des Blatts, Zuordnung über die Verweise im Kompetenzcheck; dazu Zusatzaufgaben aus der YAML-Datei für
  Kompetenzen ohne eigene Ü-Aufgabe. Sie zählen hinter der letzten Aufgabe des Blatts weiter. Bei **Zeichne** und **Skizziere** ist das
  Karofeld mindestens 6 cm hoch (`{.karo mindestens=12}`: Mindesthöhe in Karozeilen, sonst berechnet).
- **Datei:**

```yaml
blatt: blaetter/…/AB06_Titel.md
punkte:
- punkt: "Ich kann …"          # wortgleich wie im Blatt, ohne Verweis
  fragen:
  - frage: '…'
    richtig: '…'
    falsch: ['…', '…']         # zwei oder drei
    warum: '…'                 # Begründung, erscheint nach dem Test
  aufgaben:                    # nur, wenn kein Verweis auf eine Ü-Aufgabe zeigt
  - |
    **Berechne** …

    ::: tipp
    …
    :::

    ::: karo
    :::

    ::: loesung
    …
    :::
```

- **Prüfung:** `--pruefen` meldet fehlende Fragen und Aufgaben, unbekannte Kompetenzen, doppelte Antworten, zu lange Texte und richtige
  Antworten, die durch ihre Länge auffallen. Der Bau bricht ab, wenn in der fertigen Übung nicht umgesetztes Markdown steht,
  wenn ein Bild nicht lädt oder wenn in `vorrat.pdf` etwas neben den gemessenen Abschnitten gedruckt ist (`tinte_daneben`; sonst wären Zeilen zerschnitten).
- **Bau:** `--baue ZIEL [BLATT …]` schreibt `ZIEL/<code>/index.html` und `vorrat.pdf`. `vorrat.pdf` enthält alle Aufgaben ohne Tipps, mit Tipps
  auf dem Kopf, mit offenen Tipps und die Lösungen auf sehr hohen Seiten; die Seite schneidet daraus A4-Seiten, darum sieht die Übung aus wie das
  Ü-Blatt. Zwischenspeicher: `export/.cache/selbstcheck/`.
- **Test:** `tests/selbstcheck/test_selbstcheck.py`.

## 18. Einstiegsfolien: Link auf der Stundenseite (Modul `tools/folien.py`)

Gezeichnete Einstiegsfolien (16:9, `blaetter/…/img/projektion/<name>.svg`, „einstieg“ im Namen) stehen als „Einstiegsfolien (PDF)“ unter
„Material“ der Stundenseite, ohne Vorschaubilder. Der Link öffnet den Dokument-Viewer (`dok/<exportname>_Folien.html`); die PDF
(`material/<exportname>_Folien.pdf`, eine Seite je Folie) lässt sich von dort im neuen Tab öffnen oder herunterladen.

- **Kein eigenes Feld:** Es zählen die Folien, die das Blatt mit Pfad nennt (Verlaufsplan, Lehrkraft-Kasten oder Einbindung), in der
  Reihenfolge der ersten Nennung; Pfade in andere UV-Ordner (`../gk_uv02/img/projektion/…`) gelten auch. Jede Folie mit vollem Namen
  nennen, nicht abgekürzt („…_2“). Beschreibungen in `::: {.abbildung-todo}` zählen nicht; nicht gezeichnete Folien fehlen.
- **Prüfung:** `python3 tools/folien.py --pruefe` meldet Einstiegsfolien, die kein Blatt nennt.

## 19. Testgenerator: `testgenerator/teststellen.yaml` (Modul `tools/testgenerator.py`)

Je Teststelle eine Seite `testgenerator/<nr>.html` der Website, die im Browser einen neuen Test aus dem Aufgabenpool zusammenstellt, ohne KI
und ohne Server. Ohne die Datei gibt es keinen Testgenerator.

```yaml
assistent:                        # KI-Assistent, den nur Lehrkräfte öffnen können (optional)
  plattform: AIS.chat
  start: "https://app.ais-chat.schule"
  url: ""                         # Link auf den Assistenten; leer = die Seite zeigt den Link auf die Plattform und das Einrichten
  materialdatei: Testaufgaben.md  # Dateiname der erzeugten Materialdatei
  zeichen_max: 50000              # Grenze der Instruktion (Prüfung)
stellen:
  - {nr: 9-5, titel: "…", klasse: 9, uv: "UV 9.4", bauplaene: [jg9-molekuele-1, jg9-molekuele-2], weitere: [aufgaben-id]}
```

- **Aufgaben:** alle Pool-Aufgaben mit `typ: Test` und einer `familie` aus den Bauplänen (Abschnitt 9), dazu `weitere:`. Eine neue Fassung einer Aufgabe
  kommt von selbst dazu. Aufgaben mit `setzt_voraus` gehen nicht (Fehler in `--pruefe`).
- **Auswahl:** genaue Punktzahl des Bauplans, Anforderungsbereiche höchstens 10 Prozentpunkte neben dem ersten Bauplan, Zeit, höchstens eine Aufgabe je
  Familie. Gruppe B nimmt je Aufgabe eine andere Fassung mit denselben Punkten. Von Hand lassen sich Fassungen tauschen, weglassen, hinzufügen.
- **Aussehen:** Die Teile setzt Pandoc mit denselben Filtern und Vorlagen wie `export.sh` im Klausurbau; die Seite fügt sie zusammen und
  verlängert Karofelder mit den Funktionen aus `html2pdf.cjs`. Die Schülerfassung ist zeichengleich mit der von `klausur_bauen.py`.
- **Assistent:** Die Seite bietet Materialdatei (alle Aufgaben mit Erwartungshorizont) und Instruktion an (`testgenerator/instruktion.md`, `{{KATALOG}}` =
  Liste aller Aufgaben). Der Assistent antwortet mit `TESTCODE <nr> | A: <id>, … | B: <id>, …`; die Seite baut daraus den Test. Dieselbe Zeile
  steht in jeder Lösung, damit ein Test wiederzufinden ist.
- **Einstieg:** `testgenerator/index.html` mit Materialdatei, Instruktion, Liste der Themen und einem Feld für den TESTCODE.
- **Öffentlich** nur mit `testgenerator: true` in `veroeffentlichung/oeffentlich.yaml` (Standard aus). Grundsatz: immer der Komplettumfang (alle
  Aufgaben, alle Lösungen in einer Datei), damit niemand gezielt für den eigenen Test lernen kann. Die Seiten je Teststelle setzen dort nur eine
  eingefügte Auswahl: kein Knopf „Neuen Test erstellen“, keine Aufgabenliste, keine Listen der fertigen Tests (`vorgaben` leer). Die fertigen Tests und
  alle Klausuren bleiben intern; `tools/oeffentlich.py` bricht sonst ab. Tests, die als Blatt vorliegen, schließt die Freigabeliste mit „!“ aus
  (`blaetter: ["blaetter/**", "!blaetter/*/Test_*.md"]`).
- **Befehle:** `python3 tools/testgenerator.py --pruefe`; ohne Schalter nach `export/testgenerator/`, mit `--nur 9-5` nur eine Stelle.
