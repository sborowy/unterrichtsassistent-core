--[[
arbeitsblatt.lua – Bausteine eines Arbeitsblatts (Pandoc-Lua-Filter)

Eine Markdown-Quelle ergibt drei Fassungen (docs/datenformate.md, Abschnitt „Fassungen“):
  pandoc blatt.md --lua-filter filter/arbeitsblatt.lua                       -> Schülerfassung
  pandoc blatt.md --lua-filter filter/arbeitsblatt.lua -M fassung=loesung    -> Lösung (für die Lernenden)
  pandoc blatt.md --lua-filter filter/arbeitsblatt.lua -M fassung=lehrkraft  -> Lehrkraft (Lösung + ::: lehrkraft)
  Alter Schalter: -M loesung (=true) wirkt wie fassung=loesung (ohne ::: lehrkraft).
  „Lösungsfassung“ heißt unten: Lösung und Lehrkraft (beide zeigen Lösungen).

- ::: loesung ... :::  und  [Text]{.loesung}  erscheinen nur in der Lösungsfassung.
- ::: schueler ... :::  erscheint nur in der Schülerfassung (Gegenstück zu ::: loesung), ohne Rahmen.
- ::: leitfrage  Kasten mit der Problemfrage. Mit `leitfrage_schueler: leer` in fach.yaml ist er in der Schülerfassung leer
  (Kopf „Unsere Problemfrage“, Platz zum Schreiben), die Lösungsfassung zeigt die Frage als Vorschlag; Ausnahme je Kasten:
  ::: {.leitfrage gedruckt=ja}; hoehe=12 (mm, Standard 16) macht den leeren Kasten niedriger, wenn das Blatt sonst eine Seite länger wird.
- ::: karo :::  (Karoraster) erscheint nur in der Schülerfassung (breite=140: schmaler, z. B. neben QR-Code); die Höhe berechnet
  der Filter aus der Lösung derselben Aufgabe (schreibfelder). {.karo zeilen=4}: feste Höhe 4 × 5 mm für Zeichnungen und Felder
  ohne Lösung. Vor einem Seitenumbruch verlängert tools/html2pdf.cjs ein Karofeld am Aufgabenende
  bis zum Seitenende (nur PDF, nur Karofelder).
- ::: {.begleit karte="blaetter/…/AB02_….md"}  Begleitblatt zu einer Karte zum mehrfachen Gebrauch (schreibraum: karte im Kopf
  der Karte): wird durch die Aufgaben des Hauptblatts der Karte ersetzt (ohne Tipps und individuelle Übung), mit Karofeldern;
  die Karte selbst zeigt keine Karofelder (Lehrkraft 10.12.2026).
- ::: schreibtabelle  um eine Tabelle zum Ausfüllen ohne [Antwort]{.loesung} in den Zellen: hohe Zeilen (17 mm), nur CSS
  (styles/arbeitsblatt.css). Mit Antworten in den Zellen berechnet der Filter Zeilenhöhe und Spaltenbreite (schreibzellen).
- ::: aufgaben  erhält den Aufgabenkopf „Bearbeite folgende Aufgaben:“; die
  nummerierten Listen darin werden über das ganze Blatt fortlaufend nummeriert.
  ::: {.aufgaben kopf=nein}  setzt die Aufgaben nach einem Zwischenabschnitt ohne
  erneuten Aufgabenkopf fort (Nummerierung läuft weiter).
  ::: {.aufgaben kopf="A1 Lückentext (3 min)" nummer=neu}  setzt einen eigenen
  Aufgabenkopf (Übungsblätter mit benannten Aufgaben); nummer=neu beginnt wieder bei 1.
- ::: wortspeicher  erhält das Stichwort „Wortspeicher:“ (Kasten).
- ::: infokasten (Text-/Versuchskasten) und ::: qr (Text links, QR-Code rechts) sind
  reine Layout-Bausteine (styles/arbeitsblatt.css).
- ::: {.ar-modell modell=hex2en_iod_addition}  3D-Modell aus ar/ für AR Quick Look: Text wie im Baustein, dazu Link und
  QR-Code (Metadatum ar_modelle von tools/ar_modelle.py), Layout wie ::: qr, alle Fassungen.
- Abbildung mit Unterschrift „Abbildung n: Text“: „Abbildung n:“ wird fett.
- ::: entsorgung  erhält das Stichwort „Entsorgung:“.
- Metadaten: titel bekommt „ – Lösung“, ab bekommt „ L“ in der Lösungsfassung. kennung (Randfeld,
  z. B. „QGK-UV06-AB01“, Lösungsfassung „… L“) leitet Meta aus uv und ab ab; Schema in
  lehrplan/kennung.yaml (docs/datenformate.md, Abschnitt 5, „Kennung der Blätter“).
- Tests: [2]{.punkte} hinter einer Aufgabe wird zu „(2 P.)“. ::: {.testkopf gruppe=A}
  ergibt die Zeile Name | Gruppe | Punkte ___ von <Summe> | Note; die Summe zählt alle
  .punkte-Spans des Blatts (nur im Aufgabentext verwenden, nicht in Lösungen). Mit
  punkte=15 am testkopf warnt der Filter, wenn die Summe abweicht.
- Klausuren (tools/klausur_bauen.py): Metadatum punkte_einheit: BE ergibt „(2 BE)“ statt
  „(2 P.)“ und „BE:“ statt „Punkte:“ im Testkopf.
- ::: kompetenzcheck  umschließt eine Checkliste (`- [ ] Ich kann … → AB 05, Aufgabe 3`); der Filter
  setzt die kleine Überschrift „Kompetenzcheck“ und den Satz „Wiederhole, was du nicht ankreuzen
  kannst, mit den genannten Aufgaben.“ davor. Verweise prüft tools/pruefe_verweise.py
  (docs/datenformate.md Abschnitt 6). Optional: titel="Selbsteinschätzung" (Überschrift),
  satz="…" (Satz davor, leer = keiner; „|“ im Satz beginnt eine neue Zeile), ampel="sicher, unsicher, noch nicht" (Checkliste wird
  Tabelle mit je einem Kästchen pro Stufe; Kopf der Stufen grün, gelb, rot getönt; ein Verweis
  „→ AB 02, …“ steht in der Zeile unter dem „Ich kann …“).
- ::: erwartungshorizont  (Aufgabenpool, docs/datenformate.md Abschnitt 9) erscheint wie
  ::: loesung nur in der Lösungsfassung, mit dem Stichwort „Erwartungshorizont“ davor.
Erarbeitung (docs/formatspezifikation.md, Kapitel „Erarbeitung“, docs/erarbeitung-checkliste.md):
- ::: {.freiflaeche titel="Mechanismus" hoehe=70 hinweis="Zeichne: …"}  Freifläche für das, was
  gemeinsam an der Tafel entsteht. Schülerfassung: leerer Rahmen (Höhe in mm) mit Kopf
  „Gemeinsam an der Tafel: <titel>“ (anderer Kopf mit kopf="Allein oder zu zweit") und dem Hinweis klein
  im Rahmen; der Inhalt entfällt.
  Lösungsfassung: derselbe Rahmen mit dem Inhalt (fertiges Diagramm, Text).
  ::: geruest im Block: Gerüst für die Schülerfassung (z. B. Bild mit leeren Rahmen und Überschriften der
  Teilbilder); erscheint im Rahmen unter dem Hinweis, nur in der Schülerfassung.
- ::: {.abbildung-todo id="…" titel="…" fassungen="schueler loesung" hoehe=50}  vorgemerkte Abbildung
  (docs/abbildungen/abbildung-todo.md). Die Beschreibung (Englisch, für das Zeichenmodell) erscheint in keiner
  Fassung. Ohne ersetzt="img/…": in den genannten Fassungen ein gestrichelter Rahmen der Höhe hoehe (mm) mit
  „Abbildung folgt: <titel>“. Mit ersetzt="img/…" (Überarbeitung einer vorhandenen Abbildung): keine Ausgabe.
- ::: {.medien-todo id="…" art=video zweck="…" einsatz="Schritt 2, 4 min" medienwunsch="M3"}  vorgemerktes Medium
  (Video, Animation …) an der Einsatzstelle (docs/medien/medien-todo.md). Nur in der Fassung Lehrkraft: Kasten
  „Medium gesucht …“ mit Zweck, Einsatz und den Vorschlägen (je Vorschlag `1. <URL>`, darunter eingerückt `Titel:`, `Kanal:`, `Dauer:`, `Hinweis:`),
  dazu die Kennung (für die Seite „Medien freigeben“ der Website). In Schüler- und Lösungsfassung keine Ausgabe.
- [Wort]{.luecke}  Lücke im Lückentext: Schülerfassung Schreiblinie passender Breite
  (breite=30mm setzt sie fest), Lösungsfassung das Wort unterstrichen.
- ::: beispiel  vollständig vorgerechnetes/vorgemachtes Beispiel mit Kopf „Beispiel“ bzw.
  „Beispiel: <titel>“; Absätze, die mit **Schritt n:** beginnen, werden als Schritte markiert.
  In beiden Fassungen.
- ::: gemeinsam  Aufgaben, die gemeinsam bearbeitet werden: Kopf „Gemeinsam bearbeiten:“ (kopf=…),
  Nummern G1, G2 … mit eigenem Zähler (fortlaufend über das Blatt, nummer=neu beginnt bei G1);
  die Nummerierung der ::: aufgaben bleibt unberührt.
- ::: wissenssicherung  Kasten „Wissenssicherung“ (Kopfleiste und Rahmen gedecktes Violett, blass violetter
  Grund) um die Merksätze am Ende einer Karte; bleibt zusammen. docx: einzellige Tabelle.
- ::: lehrkraft  Auftrag an die Lehrkraft: nur in der Fassung Lehrkraft, Kopf „Für dich als Lehrkraft“.
- ::: tipp  Tipp auf dem Kopf (Individuelle Übung): HTML/PDF kleiner Block mit dem Text um 180° gedreht
  (ohne Präfix, blasses Grau); docx normaler Absatz ohne Präfix.
- Metadatum formel_umbruch: true (Layout klausur_oberstufe, tools/klausur_bauen.py): lange Formeln im Text
  (mehr als 30 sichtbare Zeichen, z. B. Reaktionsgleichungen mit Halbstrukturformeln) dürfen in HTML/PDF nach
  „+“ und nach dem Reaktionspfeil umbrechen (die Formel wird dort in mehrere Formeln geteilt). Ohne das
  Metadatum bleibt alles unverändert.
Individuelle Übung als eigenes Blatt (Entscheidung der Lehrkraft 06.12.2026; docs/datenformate.md, Abschnitt 5):
- Teile der individuellen Übung (oberste Ebene: Überschrift „Individuelle Übung …“ oder mit Klasse .individuell samt
  Abschnitt, ::: {.individuell}, ::: {.aufgaben kopf="Individuelle Übung …"}) trennt der Filter ab. Metadatum blatt_teil:
  haupt (Standard): an der Stelle des ersten Teils ein Kasten „Individuelle Übung (freiwillig)“ mit den Aufgabennummern und
  dem Verweis (uebung_text; mit uebung_link und uebung_qr zusätzlich Link und QR-Code), Fassung Lehrkraft dazu der Kasten
  „Für dich als Lehrkraft“ mit dem ToDo (uebung_todo); die übrigen Teile entfallen.
  uebung: nur die Teile, davor ein Kasten (freiwillig, Bezug zum Hauptblatt); Titel „Individuelle Übung: …“, Kennung und ab
  mit „-Ü“. Aufgabennummern zählen in beiden Teilen über das ganze Blatt (wie im Quelltext).
- ue_verweise (Liste „<Blatt>|<Aufgaben>|<G-Aufgaben>“, z. B. „AB 03|5,6,7|“): Verweise in Checklisten (→ AB 03, Aufgabe 5)
  auf Aufgaben, die auf einem Ü-Blatt stehen, bekommen „(Ü-Blatt)“ (uebung_zusatz) bzw. „(teils Ü-Blatt)“.
  Die Werte setzt tools/individuelle_uebung.py (Konfiguration schule/schule.yaml, individuelle_uebung); gleiche Erkennung
  der Teile in tools/pruefe_verweise.py.
- docx: Rahmen als einzellige Tabelle (OpenXML). Abbildungen *.svg bleiben SVG: Pandoc legt das SVG und ein
  PNG-Ersatzbild (rsvg-convert, Größe des SVG) in die docx; Word ab 2019/365 zeigt das SVG, ältere Programme das PNG.
Deterministisch, ohne KI.
]]

local loesung = false      -- Lösungen zeigen (Fassungen loesung und lehrkraft)
local formel_umbruch = false   -- lange Formeln an + und Pfeil teilbar (Metadatum formel_umbruch)
local lehrkraft_fassung = false   -- ::: lehrkraft zeigen (nur Fassung lehrkraft)
local einheit = 'P.'
-- Individuelle Übung als eigenes Blatt (Metadaten blatt_teil, uebung_*, ue_verweise; Meta setzt die Werte)
local UE_TITEL = 'Individuelle Übung'
local blatt_teil = 'haupt'
local karte = false            -- schreibraum: karte (Meta)
local ue = { text = nil, zusatz = 'Ü-Blatt', todo = nil, link = nil, qr = nil, verweise = {},
             titel = '', bezug = '', eigenes = nil }
-- AR-Modelle (::: {.ar-modell modell=…}): Link und QR-Code je Modell aus dem Metadatum ar_modelle (tools/ar_modelle.py)
local ar_modelle = {}

local function is_true(v)
  if v == nil then return false end
  if type(v) == 'boolean' then return v end
  local s = pandoc.utils.stringify(v)
  return s ~= '' and s ~= 'false' and s ~= 'nein'
end

-- Kennung der Blätter (z. B. QGK-UV06-AB01; docs/datenformate.md, Abschnitt 5): Schema aus
-- lehrplan/kennung.yaml (einzige Stelle, Zeile muster: "…"), Ableitung wie kennung() in
-- tools/dokumente.py; Gleichheit prüft tests/dokumente/test_kennung.py.
-- Pfad im Fach-Repo: Wurzel aus der Umgebungsvariable UA_FACH (Paket unterrichtsassistent, werkzeuge/pfade.py), sonst das
-- Arbeitsverzeichnis (Pandoc läuft dort aus der Repo-Wurzel)
local function fach_pfad(rel)
  local wurzel = os.getenv('UA_FACH')
  if wurzel and wurzel ~= '' and not rel:match('^/') then return pandoc.path.join({ wurzel, rel }) end
  return rel
end

-- Kasten der Problemfrage in der Schülerfassung leer lassen (fach.yaml, `leitfrage_schueler: leer`); der Kurs trägt sie ein
local leitfrage_leer_cache = nil
local function leitfrage_leer()
  if leitfrage_leer_cache == nil then
    leitfrage_leer_cache = false
    local f = io.open(fach_pfad('fach.yaml'), 'r')
    if f then
      local w = ('\n' .. f:read('a')):match('\nleitfrage_schueler:[ \t]*"?([%a]+)')
      f:close()
      leitfrage_leer_cache = w == 'leer'
    end
  end
  return leitfrage_leer_cache
end

local kennung_muster_cache = nil
local function kennung_muster()
  if kennung_muster_cache ~= nil then return kennung_muster_cache end
  kennung_muster_cache = false
  local datei = fach_pfad('lehrplan/kennung.yaml')
  local f = io.open(datei, 'r')
  if not f then
    io.stderr:write('WARNUNG arbeitsblatt.lua: ' .. datei .. ' fehlt, Randfeld zeigt ab\n')
    return false
  end
  local text = f:read('a')
  f:close()
  local m = ('\n' .. text):match('\nmuster:[ \t]*"([^"\n]*)"')
  if not m then
    io.stderr:write('WARNUNG arbeitsblatt.lua: Zeile muster: "…" fehlt in ' .. datei .. '\n')
    return false
  end
  kennung_muster_cache = m
  return m
end

local function kennung_blatt(ab)
  local w = {}
  for x in ab:gmatch('%S+') do w[#w + 1] = x end
  if #w == 2 and w[2]:match('^[0-9]+$') and not w[1]:find('[0-9%p]') then
    return pandoc.text.upper(w[1] .. w[2])
  end
  return pandoc.text.upper(table.concat(w, '-'))
end

local function kennung_teile(uv)
  uv = uv:gsub('^%s+', ''):gsub('%s+$', '')
  local ordner, datei = ('/' .. uv):match('/unterrichtsvorhaben/([^/]+)/([^/]+)%.md$')
  if not ordner then return nil end
  local stufe, kurs, nr
  local praefix, zahl, n = datei:match('^([a-z]+)([0-9]*)_uv([0-9]+)_')
  if praefix then
    if praefix == 'jg' and zahl ~= '' then
      stufe, kurs = 'J' .. zahl, ''
    elseif (praefix == 'gk' or praefix == 'lk') and zahl == '' then
      -- Qualifikationsphase: UV-Nummern laufen über Q1 und Q2 durch -> q1, q2 ergeben Q
      stufe, kurs = pandoc.text.upper((ordner:gsub('[0-9]+$', ''))), pandoc.text.upper(praefix)
    else
      return nil
    end
    nr = n
  else
    nr = datei:match('^uv([0-9]+)_')
    if not nr then return nil end
    stufe, kurs = pandoc.text.upper(ordner), ''
  end
  return { stufe = stufe, kurs = kurs, uv = ('%02d'):format(tonumber(nr)) }
end

-- Kennung aus ab und uv (Strings); ohne ableitbares uv die Angabe ab unverändert.
local function kennung(ab, uv)
  ab = (ab or ''):gsub('\194\160', ' '):gsub('%s+', ' '):gsub('^ ', ''):gsub(' $', '')
  local teile = uv and kennung_teile(uv)
  local muster = teile and ab ~= '' and kennung_muster()
  if not muster then return ab end
  teile.blatt = kennung_blatt(ab)
  return (muster:gsub('{(%a+)}', function(k) return teile[k] end))
end

-- Kennung fürs Randfeld als HTML: nach jedem Bindestrich eine Umbruchmöglichkeit (<wbr>), „ L“ bleibt
-- mit dem Blattteil zusammen (geschütztes Leerzeichen). Nur HTML/PDF; styles/arbeitsblatt.css (.abnr).
local function kennung_umbruch(k)
  local teile = pandoc.Inlines{}
  local rest = (k:gsub(' L$', '\194\160L'))
  while true do
    local i = rest:find('-', 1, true)
    if not i then break end
    teile:insert(pandoc.Str(rest:sub(1, i)))
    teile:insert(pandoc.RawInline('html', '<wbr>'))
    rest = rest:sub(i + 1)
  end
  if rest ~= '' then teile:insert(pandoc.Str(rest)) end
  return teile
end

-- Fassung: schueler | loesung | lehrkraft (Metadatum fassung); ohne fassung gilt der alte
-- Schalter loesung (=true -> loesung). Unbekannte Werte: Warnung, Schülerfassung.
local function Meta(m)
  local fassung = m.fassung and pandoc.utils.stringify(m.fassung) or (is_true(m.loesung) and 'loesung' or 'schueler')
  if fassung ~= 'schueler' and fassung ~= 'loesung' and fassung ~= 'lehrkraft' then
    io.stderr:write('WARNUNG arbeitsblatt.lua: unbekannte fassung „' .. fassung .. '“ (schueler | loesung | lehrkraft)\n')
    fassung = 'schueler'
  end
  loesung = fassung ~= 'schueler'
  lehrkraft_fassung = fassung == 'lehrkraft'
  m.fassung = fassung
  if m.punkte_einheit then einheit = pandoc.utils.stringify(m.punkte_einheit) end
  formel_umbruch = is_true(m.formel_umbruch)
  -- Karte zum mehrfachen Gebrauch (schreibraum: karte): Karofelder nicht auf der Karte, sondern auf dem Begleitblatt (::: begleit)
  karte = m.schreibraum and pandoc.utils.stringify(m.schreibraum) == 'karte'
  -- Randfeld: Kennung (QGK-UV06-AB01) aus uv und ab, in Lösung und Lehrkraft mit „ L“
  -- (kennung_html: dieselbe Kennung mit Umbruchmöglichkeiten nach jedem Bindestrich)
  local k = ''
  if m.ab then k = kennung(pandoc.utils.stringify(m.ab), m.uv and pandoc.utils.stringify(m.uv)) end
  -- Individuelle Übung: Teil, Texte aus der Konfiguration, Bezug zum Hauptblatt (vor den Zusätzen „-Ü“ und „ L“)
  blatt_teil = m.blatt_teil and pandoc.utils.stringify(m.blatt_teil) or 'haupt'
  if blatt_teil ~= 'haupt' and blatt_teil ~= 'uebung' then
    io.stderr:write('WARNUNG arbeitsblatt.lua: unbekannter blatt_teil „' .. blatt_teil .. '“ (haupt | uebung)\n')
    blatt_teil = 'haupt'
  end
  ue.text = m.uebung_text
  if m.uebung_zusatz then ue.zusatz = pandoc.utils.stringify(m.uebung_zusatz) end
  ue.todo = m.uebung_todo
  ue.link = m.uebung_link and pandoc.utils.stringify(m.uebung_link) or nil
  ue.qr = m.uebung_qr and pandoc.utils.stringify(m.uebung_qr) or nil
  ue.online = m.uebung_selbstcheck ~= nil and pandoc.utils.stringify(m.uebung_selbstcheck) == 'online'
  for _, e in ipairs(m.ar_modelle or {}) do
    local name, link, qr = pandoc.utils.stringify(e):match('^(.-)|(.-)|(.*)$')
    if name then ar_modelle[name] = { link = link, qr = qr } end
  end
  for _, e in ipairs(m.ue_verweise or {}) do
    local label, a, g = pandoc.utils.stringify(e):match('^(.-)|([%d,]*)|([%d,]*)$')
    if label then
      local eintrag = { a = {}, g = {} }
      for n in a:gmatch('%d+') do eintrag.a[tonumber(n)] = true end
      for n in g:gmatch('%d+') do eintrag.g[tonumber(n)] = true end
      ue.verweise[label] = eintrag
    end
  end
  ue.titel = m.titel and pandoc.utils.stringify(m.titel) or ''
  ue.eigenes = m.ab and pandoc.utils.stringify(m.ab):gsub('\u{00A0}', ' ') or nil   -- „AB 14“, für Verweise auf das eigene Blatt
  ue.bezug = k ~= '' and k or (m.ab and pandoc.utils.stringify(m.ab) or '')
  if blatt_teil == 'uebung' then
    if m.titel then m.titel = pandoc.MetaInlines(pandoc.Inlines(UE_TITEL .. ': ' .. ue.titel)) end
    if m.ab then m.ab = pandoc.MetaInlines(pandoc.Inlines(pandoc.utils.stringify(m.ab) .. '-Ü')) end
    if k ~= '' then k = k .. '-Ü' end
  end
  if k ~= '' then
    k = k .. (loesung and ' L' or '')
    m.kennung = pandoc.MetaString(k)
    m.kennung_html = pandoc.MetaInlines(kennung_umbruch(k))
  end
  if loesung then
    local zusatz = lehrkraft_fassung and ' – Lösung für Lehrkräfte' or ' – Lösung'
    if m.titel then m.titel = pandoc.MetaInlines(pandoc.Inlines(pandoc.utils.stringify(m.titel) .. zusatz)) end
    if m.ab then m.ab = pandoc.MetaInlines(pandoc.Inlines(pandoc.utils.stringify(m.ab) .. ' L')) end
    m.loesung = true
  else
    m.loesung = nil
  end
  m.lehrkraft = lehrkraft_fassung or nil
  return m
end

local aufgabe_nr = 0
local gemeinsam_nr = 0

-- Karoraster als Vektorgrafik: 35 × z Kästchen à 5 mm (Breite w mm, Standard 175), Linien 0,5 pt (0,176 mm) D9D9D9.
-- Echte Linien statt Hintergrundbild, damit das PDF scharf bleibt.
function karo_svg(z, w)
  w = w or 175
  local h = z * 5
  local d = {}
  for x = 0, w, 5 do d[#d + 1] = ('M%d 0V%d'):format(x, h) end
  for y = 0, h, 5 do d[#d + 1] = ('M0 %dH%d'):format(y, w) end
  -- 0,1 mm Zuschlag rundum, damit die Randlinien nicht abgeschnitten werden; Bildgröße
  -- und viewBox wachsen gleich, der Maßstab bleibt exakt 1 Einheit = 1 mm.
  return ('<svg xmlns="http://www.w3.org/2000/svg" width="%.1fmm" height="%.1fmm" '
    .. 'viewBox="-0.1 -0.1 %.1f %.1f" style="margin:-0.1mm"><path d="%s" stroke="#D9D9D9" '
    .. 'stroke-width="0.176" fill="none" stroke-linecap="square"/></svg>')
    :format(w + 0.2, h + 0.2, w + 0.2, h + 0.2, table.concat(d))
end

-- ---------------------------------------------------------------- Erarbeitung
local function is_docx() return FORMAT == 'docx' end

local function xml_esc(t)
  return (t:gsub('&', '&amp;'):gsub('<', '&lt;'):gsub('>', '&gt;'):gsub('"', '&quot;'))
end

-- docx: einzellige Tabelle mit Rahmen als OpenXML; der Inhalt (Pandoc-Blöcke) steht zwischen
-- Anfang und Ende in der Zelle. stil: rahmen ('dashed'|'single'), farbe, fuell, kopffarbe, hoehe_mm
-- titel= und hinweis= sind reiner Text; für Formelzeichen gelten darin ~tief~ und *kursiv* („p*K*~S~-Wert“).
-- Unicode-Ziffern „CO₂“, „Zn²⁺“ werden wie im Text gesetzt (die fertigen Zeichen der Schrift sind winzig und stehen anders).
local TIEF = { ['₀'] = '0', ['₁'] = '1', ['₂'] = '2', ['₃'] = '3', ['₄'] = '4', ['₅'] = '5', ['₆'] = '6', ['₇'] = '7', ['₈'] = '8', ['₉'] = '9' }
local HOCH = { ['⁰'] = '0', ['¹'] = '1', ['²'] = '2', ['³'] = '3', ['⁴'] = '4', ['⁵'] = '5', ['⁶'] = '6', ['⁷'] = '7', ['⁸'] = '8', ['⁹'] = '9',
               ['⁺'] = '+', ['⁻'] = '−' }
local function zeichenlauf(text, tafel, mache, aus)      -- Text mit Folgen aus tafel; mache setzt eine Folge, aus nimmt den Rest auf
  local rest, folge = '', ''
  local function zu()
    if folge ~= '' then
      if rest ~= '' then aus(rest) end
      mache(folge)
      rest, folge = '', ''
    end
  end
  for _, c in utf8.codes(text) do
    local z = utf8.char(c)
    if tafel[z] then folge = folge .. tafel[z] else zu(); rest = rest .. z end
  end
  zu()
  if rest ~= '' then aus(rest) end
end
local function indexziffern(inls)
  return inls:walk({ Str = function(x)
    if not x.text:find('[\xC2\xE2]') then return nil end
    local aus = pandoc.Inlines({})
    zeichenlauf(x.text, TIEF, function(f) aus:insert(pandoc.Subscript(f)) end, function(t)
      zeichenlauf(t, HOCH, function(f) aus:insert(pandoc.Superscript(f)) end, function(u) aus:insert(pandoc.Str(u)) end)
    end)
    return aus
  end })
end
local function auszeichnen(text)
  local aus, i = pandoc.Inlines({}), 1
  while i <= #text do
    local a, e, art, innen = text:find('([~%*])([^%s~%*]+)%1', i)
    if not a then break end
    if a > i then aus:extend(pandoc.Inlines(text:sub(i, a - 1))) end
    aus:insert(art == '~' and pandoc.Subscript(innen) or pandoc.Emph(innen))
    i = e + 1
  end
  if i <= #text then aus:extend(pandoc.Inlines(text:sub(i))) end
  return indexziffern(aus)
end

local function docx_kasten(kopf, inhalt, stil)
  local twips = 9921 -- 175 mm
  local rand = ('w:val="%s" w:sz="8" w:space="0" w:color="%s"'):format(stil.rahmen or 'single', stil.farbe or 'A6A6A6')
  local fuell = stil.fuell and ('<w:shd w:val="clear" w:color="auto" w:fill="%s"/>'):format(stil.fuell) or ''
  local hoehe = stil.hoehe_mm and ('<w:trPr><w:trHeight w:val="%d" w:hRule="atLeast"/></w:trPr>')
    :format(math.floor(stil.hoehe_mm * 56.7 + 0.5)) or ''
  local anfang = ('<w:tbl><w:tblPr><w:tblW w:w="%d" w:type="dxa"/><w:tblBorders><w:top %s/><w:left %s/>'
    .. '<w:bottom %s/><w:right %s/></w:tblBorders><w:tblCellMar><w:left w:w="108" w:type="dxa"/>'
    .. '<w:right w:w="108" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid><w:gridCol w:w="%d"/></w:tblGrid>'
    .. '<w:tr>%s<w:tc><w:tcPr><w:tcW w:w="%d" w:type="dxa"/>%s</w:tcPr>')
    :format(twips, rand, rand, rand, rand, twips, hoehe, twips, fuell)
  if kopf and kopf ~= '' then
    anfang = anfang .. ('<w:p><w:r><w:rPr><w:b/><w:color w:val="%s"/></w:rPr><w:t xml:space="preserve">%s</w:t></w:r></w:p>')
      :format(stil.kopffarbe or '002060', xml_esc((kopf:gsub('([~%*])([^%s~%*]+)%1', '%2'))))
  end
  local blocks = pandoc.Blocks({ pandoc.RawBlock('openxml', anfang) })
  blocks:extend(inhalt)
  -- Zelle muss mit einem Absatz enden; nach der Tabelle ein leerer Absatz als Abstand
  blocks:insert(pandoc.RawBlock('openxml', '<w:p/></w:tc></w:tr></w:tbl><w:p/>'))
  return blocks
end

local function kopfdiv(text, klasse)
  return pandoc.Div(pandoc.Para(auszeichnen(text)), pandoc.Attr('', { klasse }))
end

local KREISZAHL = { ['\u{2460}'] = 1, ['\u{2461}'] = 2, ['\u{2462}'] = 3, ['\u{2463}'] = 4, ['\u{2464}'] = 5, ['\u{2465}'] = 6,
                    ['\u{2466}'] = 7, ['\u{2467}'] = 8, ['\u{2468}'] = 9 }
-- Aufträge einer Freifläche (hinweis="Zeichne … Schreibe … Zähle …"): jeder Satz und jede Nummer ①, ② … auf einer eigenen Zeile
-- (Lehrkraft 24.12.2026: Schritte nie nebeneinander). Kein Schnitt in Klammern, in „…“ und nach Abkürzungen („z. B.“, „Std.“) oder Zahlen.
local KEIN_SATZENDE = { ['Std.'] = true, ['Nr.'] = true, ['Abb.'] = true, ['Tab.'] = true, ['bzw.'] = true, ['ca.'] = true,
                        ['usw.'] = true, ['vgl.'] = true, ['max.'] = true, ['min.'] = true, ['evtl.'] = true }
local function auftraege(text)
  local zeilen, zeile, tiefe = {}, {}, 0
  local function fertig()
    if #zeile > 0 then zeilen[#zeilen + 1] = table.concat(zeile, ' ') end
    zeile = {}
  end
  local vorher
  for wort in text:gmatch('%S+') do
    local gross = wort:find('^%u') or wort:find('^Ä') or wort:find('^Ö') or wort:find('^Ü') or wort:find('^„')
    local ende = vorher and vorher:find('[%.!%?][“%)]*$') and not KEIN_SATZENDE[vorher]
                 and not vorher:find('^%(?%a%.$') and not vorher:find('^%d+%.$')
    -- ① … nur am Satz- oder Gliedende („Spalten: ① …“), nicht im Satz („Berechne ① und ②“)
    local nummer = false
    for z in pairs(KREISZAHL) do nummer = nummer or wort:sub(1, #z) == z end
    if tiefe <= 0 and vorher and ((gross and ende) or (nummer and (ende or vorher:find('[:;,]$')))) then
      fertig()
    end
    zeile[#zeile + 1] = wort
    local function zahl(z) return select(2, wort:gsub(z, '')) end
    tiefe = tiefe + zahl('%(') - zahl('%)') + zahl('„') - zahl('“')
    vorher = wort
  end
  fertig()
  return zeilen
end
local function auftragsabsatz(text, docx)
  local zeilen = auftraege(text)
  if #zeilen < 2 then return auszeichnen(text) end
  local aus = pandoc.Inlines({})
  for k, z in ipairs(zeilen) do
    local nummer = false
    for kz in pairs(KREISZAHL) do nummer = nummer or z:sub(1, #kz) == kz end
    if not nummer then z = '\u{2022}\u{00A0}' .. z end
    if docx then
      if k > 1 then aus:insert(pandoc.LineBreak()) end
      aus:extend(auszeichnen(z))
    else
      if k > 1 then aus:insert(pandoc.Space()) end
      aus:insert(pandoc.Span(auszeichnen(z), pandoc.Attr('', { 'auftragszeile' })))
    end
  end
  return aus
end

local function freiflaeche(el)
  local titel = el.attributes.titel or ''
  local hoehe = tonumber(el.attributes.hoehe or '60') or 60
  local hinweis = el.attributes.hinweis
  -- kopf="Allein oder zu zweit": eigener Kopf statt „Gemeinsam an der Tafel“ (Freifläche für selbstständige Arbeit)
  local kopf = (el.attributes.kopf or 'Gemeinsam an der Tafel') .. (titel ~= '' and (': ' .. titel) or '')
  -- ::: geruest im Block: Gerüst (Rahmen und Überschriften der Teilbilder) nur in der Schülerfassung
  local geruest, inhalt_l = pandoc.Blocks({}), pandoc.Blocks({})
  for _, b in ipairs(el.content) do
    if b.t == 'Div' and b.classes:includes('geruest') then geruest:extend(b.content) else inhalt_l:insert(b) end
  end
  if is_docx() then
    local inhalt = pandoc.Blocks({})
    if loesung then
      inhalt = inhalt_l
    else
      if hinweis and hinweis ~= '' then
        inhalt:insert(pandoc.Para({ pandoc.Emph(auftragsabsatz(hinweis, true)) }))
      end
      inhalt:extend(geruest)
    end
    return docx_kasten(kopf, inhalt, { rahmen = 'dashed', farbe = 'A6A6A6',
                                       hoehe_mm = (not loesung) and hoehe or nil })
  end
  local blocks = pandoc.Blocks({ kopfdiv(kopf, 'freiflaechekopf') })
  if loesung then
    blocks:insert(pandoc.Div(inhalt_l, pandoc.Attr('', { 'freiflaecheinhalt' })))
    return pandoc.Div(blocks, pandoc.Attr(el.identifier, { 'freiflaeche', 'gefuellt' }))
  end
  if hinweis and hinweis ~= '' then
    blocks:insert(pandoc.Div(pandoc.Para(auftragsabsatz(hinweis, false)), pandoc.Attr('', { 'freiflaechehinweis' })))
  end
  if #geruest > 0 then
    blocks:insert(pandoc.Div(geruest, pandoc.Attr('', { 'freiflaechegeruest' })))
  end
  return pandoc.Div(blocks, pandoc.Attr(el.identifier, { 'freiflaeche' },
    -- mit Gerüst nur Mindesthöhe: Ein höheres Bild ragt sonst aus dem Rahmen über den folgenden Text
    { style = (#geruest > 0 and 'min-height:%smm' or 'height:%smm'):format(hoehe) }))
end

-- Nummerierte Schritte stehen untereinander, nie nebeneinander im Fließtext (Lehrkraft 24.12.2026): „(1) … (2) …“, „① … ② …“ und
-- „Schritt 1: … Schritt 2: …“ in einem Absatz bekommen je Schritt eine eigene Zeile. Als Schritt zählt eine Nummer nur am Satz- oder
-- Gliedanfang und nur in lückenloser Folge ab 1; Verweise im Satz („verschiebt (1) nach rechts“) und Gewichte („Preis (1)“) bleiben.
-- Ebenso Fälle, Quellen und Angebote „A: … B: … C: …“ (Schülertest 26.12.2026).
-- „1. … 2. …“ im Fließtext wird nicht umgesetzt (Verwechslung mit „1. Schale“): Dort gehört eine Liste ins Blatt.
local function schritt_nummer(inls, i)
  local x = inls[i]
  local art = ''
  if (x.t == 'Strong' or x.t == 'Emph') and #x.content > 0 then
    -- Fälle „**A:** … **B:** …“, „*Stapel A:* … *Stapel B:* …“: Kennbuchstabe am Ende der Hervorhebung
    local b = pandoc.utils.stringify(x):match('^%a*%s?([A-H]):$')
    if b then return 'fall', b:byte() - 64 end
  end
  if x.t == 'Strong' and #x.content > 0 then inls, i, x, art = x.content, 1, x.content[1], 'fett ' end
  if x.t ~= 'Str' then return nil end
  if art == '' and x.text:match('^[A-H]:$') then return 'fall', x.text:byte() - 64 end
  if KREISZAHL[x.text] then return art .. 'kreis', KREISZAHL[x.text] end
  local n = x.text:match('^%((%d)%)$')
  if n then return art .. 'klammer', tonumber(n) end
  if x.text == 'Schritt' then
    local r = inls[i + 2]
    n = r and r.t == 'Str' and r.text:match('^(%d)[:%.]$')
    local danach = inls[i + 4]
    if not n and r and r.t == 'Str' and ((danach and danach.t == 'Str' and danach.text:match('^%(')) or (art ~= '' and not inls[i + 3])) then
      n = r.text:match('^(%d)$')                          -- „Schritt 2 (Minuspol mal 2): …“
    end
    if n then return art .. 'wort', tonumber(n) end
    -- „Schritt 3 und 4:“ zählt als ein Glied und führt die Folge bis zur zweiten Nummer weiter
    local u, z = inls[i + 4], inls[i + 6]
    n = r and r.t == 'Str' and r.text:match('^(%d)$')
    local m = n and u and u.t == 'Str' and u.text == 'und' and z and z.t == 'Str' and z.text:match('^(%d):$')
    if m then return art .. 'wort', tonumber(n), tonumber(m) end
  end
end
local function ist_abstand(x) return x.t == 'Space' or x.t == 'SoftBreak' or x.t == 'LineBreak' end
local function gliedende(inls, i)      -- steht vor inls[i] der Absatzanfang, ein Zeilenumbruch oder ein Satz- oder Gliedende?
  local j = i - 1
  if j > 0 and inls[j].t == 'LineBreak' then return true end
  while j > 0 and ist_abstand(inls[j]) do j = j - 1 end
  if j == 0 then return true end
  if j == i - 1 then return false end
  local x = inls[j]
  while (x.t == 'Strong' or x.t == 'Emph' or x.t == 'Span') and #x.content > 0 do x = x.content[#x.content] end
  if x.t == 'Math' then return true end
  return x.t == 'Str' and (x.text:find('[%.,;:!%?%)]$') ~= nil or x.text:find('“$') ~= nil or x.text:find('–$') ~= nil)
end
-- Vorspann und Schritte eines Absatzes; nil, wenn keine Folge darin steht. „Schritt n:“ darf am Absatzanfang auch später beginnen (4, 5).
local function schritte_teilen(inls)
  local start, folge, naechste = {}, nil, 1
  for i = 1, #inls do
    local art, n, bis = schritt_nummer(inls, i)
    if art and i == 1 and art:find('wort') then naechste = n end
    if art and n == naechste and (folge == nil or art == folge) and gliedende(inls, i) then
      start[#start + 1] = i
      folge, naechste = art, (bis or n) + 1
    end
  end
  if #start < 2 then return nil end
  local aus = pandoc.Inlines({})
  for i = 1, start[1] - 1 do aus:insert(inls[i]) end
  while #aus > 0 and ist_abstand(aus[#aus]) do aus:remove(#aus) end
  local schritte = {}
  for k = 1, #start do
    local z = pandoc.Inlines({})
    for i = start[k], (start[k + 1] or #inls + 1) - 1 do z:insert(inls[i]) end
    while #z > 0 and ist_abstand(z[#z]) do z:remove(#z) end
    schritte[k] = z
  end
  return aus, schritte
end
local function Schritte_untereinander(el)
  local aus, schritte = schritte_teilen(el.content)
  if not aus then return nil end
  local kurz = #pandoc.utils.stringify(aus) <= 3           -- „a) ① …“: Der erste Schritt bleibt hinter dem Buchstaben.
  for k, z in ipairs(schritte) do
    if k == 1 and #aus > 0 and kurz then
      aus:insert(pandoc.Space())
      aus:extend(z)
    elseif is_docx() then
      if #aus > 0 then aus:insert(pandoc.LineBreak()) end
      aus:extend(z)
    else
      -- Leerzeichen dazwischen, damit der Text beim Kopieren und in Suchen lesbar bleibt
      if #aus > 0 then aus:insert(pandoc.Space()) end
      aus:insert(pandoc.Span(z, pandoc.Attr('', { 'schrittzeile' })))
    end
  end
  el.content = aus
  return el
end
-- Drei oder mehr Arbeitsanweisungen als Satzkette („Stelle … . Miss … . Notiere …“) stehen untereinander, je Anweisung eine Zeile
-- (Schülertest 23.–26.12.2026: Lernende führen die erste aus und übersehen den Rest). Sätze ohne Anweisung bleiben bei der Anweisung
-- davor. Gilt in der ganzen Schülersicht, nicht in Lösung, Lehrkraft-Kasten und Beispiel.
local BEFEHL = {}
for w in ([[
  Bau Befestig Begründ Beobacht Berechn Beschreib Beschrift Beurteil Bestimm Bewert Deut Drück Entscheid
  Entzünd Erhitz Erklär Erläuter Ermittl Ergänz Erstell Fass Formulier Füll Gieß Halt Häng Kennzeichn Kreuz
  Lass Leg Leit Les Lös Markier Mess Misch Nehm Nenn Notier Nutz Ordn Prüf Rechn Reib Rühr Schalt Schließ
  Schneid Schreib Schüttel Setz Skizzier Spül Stell Tauch Tausch Teil Trag Trockn Tropf Tupf Verbind
  Vergleich Verschließ Verwend Wähl Wart Wieg Wiederhol Zähl Zeichn Zieh Zünd
]]):gmatch('%S+') do
  for _, e in ipairs({ '', 'e', 't', 'et' }) do BEFEHL[w .. e] = true end
end
for w in ('Gib Gebt Lies Miss Nimm Nehmt Messt Lest'):gmatch('%S+') do BEFEHL[w] = true end
local OHNE_AUFTRAG = { 'loesung', 'erwartungshorizont', 'lehrkraft', 'beispiel', 'tipp', 'karo', 'wissenssicherung', 'merkkasten',
                       'abbildung-todo', 'abbildung-beschreibung', 'medien-todo' }
local AUFTRAGSKETTE = 3
local function anweisungskette(el)
  local inls = el.content
  if schritte_teilen(inls) then return nil end
  local starts, folge, laengste = {}, 0, 0
  for i, x in ipairs(inls) do
    if x.t == 'LineBreak' then return nil end                        -- schon von Hand gegliedert
    local vor = inls[i - 2]
    while vor and (vor.t == 'Strong' or vor.t == 'Emph') and #vor.content > 0 do vor = vor.content[#vor.content] end
    local satzanfang = i == 1 or (ist_abstand(inls[i - 1]) and vor and
                                  ((vor.t == 'Str' and vor.text:gsub('“', ''):find('[%.!%?:]%)?$') ~= nil) or false))
    if satzanfang then
      local wort = pandoc.utils.stringify(x):match('^[%aÄÖÜäöüß\128-\255]+')
      if wort and BEFEHL[wort] then
        starts[#starts + 1] = i
        folge = folge + 1
        laengste = math.max(laengste, folge)
      else
        folge = 0
      end
    end
  end
  if laengste < AUFTRAGSKETTE then return nil end
  local aus = pandoc.Inlines({})
  for i = 1, starts[1] - 1 do aus:insert(inls[i]) end
  for k = 1, #starts do
    local z = pandoc.Inlines({ pandoc.Str('\u{2022}\u{00A0}') })
    for i = starts[k], (starts[k + 1] or #inls + 1) - 1 do z:insert(inls[i]) end
    while ist_abstand(z[#z]) do z:remove(#z) end
    if is_docx() then
      if #aus > 0 then aus:insert(pandoc.LineBreak()) end
      aus:extend(z)
    else
      if #aus > 0 and not ist_abstand(aus[#aus]) then aus:insert(pandoc.Space()) end
      aus:insert(pandoc.Span(z, pandoc.Attr('', { 'auftragszeile' })))
    end
  end
  el.content = aus
  return el
end
local function Auftraege_untereinander(doc)
  return doc:walk({
    traverse = 'topdown',
    Div = function(d)
      for _, k in ipairs(OHNE_AUFTRAG) do if d.classes:includes(k) then return d, false end end
    end,
    Table = function(t) return t, false end,
    Para = anweisungskette,
    Plain = anweisungskette,
  })
end
local function Schrittlisten(l)          -- Listenpunkte ohne Absatz (Plain); Tabellenzellen bleiben unberührt
  for _, punkt in ipairs(l.content) do
    for i, b in ipairs(punkt) do
      if b.t == 'Plain' then punkt[i] = Schritte_untereinander(b) or b end
    end
  end
  return l
end

-- Absätze, die mit **Schritt n:** beginnen, als Schritt markieren
local function ist_schritt(b)
  if (b.t ~= 'Para' and b.t ~= 'Plain') or not b.content[1] or b.content[1].t ~= 'Strong' then return false end
  return pandoc.utils.stringify(b.content[1]):match('^Schritt') ~= nil
end

local function beispiel(el)
  local titel = el.attributes.titel
  local kopf = 'Beispiel' .. ((titel and titel ~= '') and (': ' .. titel) or '')
  local inhalt = pandoc.Blocks({})
  -- mehrere fette Schritte in einem Absatz: je Schritt ein eigener Absatz (mit eigenem Balken)
  local bloecke = pandoc.Blocks({})
  for _, b in ipairs(el.content) do
    local vorspann, schritte
    if ist_schritt(b) then vorspann, schritte = schritte_teilen(b.content) end
    if schritte and #vorspann == 0 then
      for _, z in ipairs(schritte) do bloecke:insert(pandoc.Para(z)) end
    else
      bloecke:insert(b)
    end
  end
  for _, b in ipairs(bloecke) do
    if ist_schritt(b) and not is_docx() then
      inhalt:insert(pandoc.Div({ b }, pandoc.Attr('', { 'schritt' })))
    else
      inhalt:insert(b)
    end
  end
  if is_docx() then
    return docx_kasten(kopf, inhalt, { rahmen = 'single', farbe = '002060' })
  end
  inhalt:insert(1, kopfdiv(kopf, 'beispielkopf'))
  return pandoc.Div(inhalt, pandoc.Attr(el.identifier, { 'beispiel' }))
end

-- Wissenssicherung: Kasten mit eingeschlossenem Titel „Wissenssicherung“ (gedecktes Violett), wie das
-- Beispiel aufgebaut; bleibt auf einer Seite zusammen. Eine eingeschlossene ::: merkkasten wird aufgelöst.
local function wissenssicherung(el)
  local inhalt = pandoc.Blocks({})
  for _, b in ipairs(el.content) do
    if b.t == 'Div' and b.classes:includes('merkkasten') then inhalt:extend(b.content) else inhalt:insert(b) end
  end
  -- titel="…" ersetzt die Kopfzeile, z. B. „Wissenssicherung 2: Alkalimetalle und Erdalkalimetalle“
  local titel = el.attributes.titel or 'Wissenssicherung'
  if is_docx() then
    return docx_kasten(titel, inhalt, { rahmen = 'single', farbe = '7B6A99', fuell = 'F4F1F9',
                                        kopffarbe = '5B4A7A' })
  end
  inhalt:insert(1, kopfdiv(titel, 'wissenssicherungkopf'))
  return pandoc.Div(inhalt, pandoc.Attr(el.identifier, { 'wissenssicherung' }))
end

local function lehrkraft(el)
  if not lehrkraft_fassung then return {} end
  if is_docx() then
    return docx_kasten('Für dich als Lehrkraft', el.content,
      { rahmen = 'single', farbe = 'C9A227', fuell = 'FFF8E5', kopffarbe = '7A5C00' })
  end
  el.content:insert(1, kopfdiv('Für dich als Lehrkraft', 'lehrkraftkopf'))
  return el
end

local function gemeinsam(el)
  local kopf = el.attributes.kopf
  el.attributes.kopf = nil
  if el.attributes.nummer == 'neu' then
    gemeinsam_nr = 0
    el.attributes.nummer = nil
  end
  local blocks = pandoc.Blocks({})
  if kopf ~= 'nein' then
    blocks:insert(kopfdiv((kopf and kopf ~= '') and kopf or 'Gemeinsam bearbeiten:', 'aufgabenkopf'))
  end
  for _, b in ipairs(el.content) do
    if b.t == 'OrderedList' then
      if is_docx() then
        -- Word kennt keine Nummern „G1“: Nummer als Text vor den ersten Absatz
        for _, item in ipairs(b.content) do
          gemeinsam_nr = gemeinsam_nr + 1
          local nr = pandoc.Strong(pandoc.Inlines('G' .. gemeinsam_nr .. '.'))
          local first = item[1]
          if first and (first.t == 'Para' or first.t == 'Plain') then
            first.content:insert(1, pandoc.Space())
            first.content:insert(1, nr)
          else
            blocks:insert(pandoc.Para({ nr }))
          end
          blocks:extend(item)
        end
      else
        b.listAttributes = pandoc.ListAttributes(gemeinsam_nr + 1, 'Decimal', 'Period')
        gemeinsam_nr = gemeinsam_nr + #b.content
        blocks:insert(b)
      end
    else
      blocks:insert(b)
    end
  end
  el.content = blocks
  return el
end

-- Problemfrage: in der Schülerfassung leerer Kasten zum Eintragen (siehe leitfrage_leer)
local function leitfrage(el)
  local hoehe = tonumber(el.attributes.hoehe)
  if loesung or not leitfrage_leer() or el.attributes.gedruckt == 'ja' then
    el.attributes.gedruckt, el.attributes.hoehe = nil, nil
    return el
  end
  if is_docx() then
    return docx_kasten('Unsere Problemfrage', pandoc.Blocks({ pandoc.Para({ pandoc.Str('\u{a0}') }), pandoc.Para({ pandoc.Str('\u{a0}') }) }),
                       { rahmen = 'single', farbe = 'D9D9D9', fuell = 'FBFBFB', kopffarbe = '002060' })
  end
  return pandoc.Div({ kopfdiv('Unsere Problemfrage', 'leitfragekopf') }, pandoc.Attr(el.identifier, { 'leitfrage', 'leer' }, hoehe and { style = 'height:' .. hoehe .. 'mm' } or {}))
end

-- Tipp auf dem Kopf: Die Lernenden lesen ihn erst, wenn sie das Blatt drehen (Drehung und Farbe im CSS).
local function tipp(el)
  if FORMAT:match('html') then
    return pandoc.Div({ pandoc.Div(el.content, pandoc.Attr('', { 'tipptext' })) },
                      pandoc.Attr(el.identifier, { 'tipp' }))
  end
  return el
end

local function luecke(el)
  local wort = pandoc.utils.stringify(el.content)
  if loesung then
    el.classes:insert('geloest')
    el.attributes.breite = nil
    el.content = { pandoc.Underline(el.content) }
    return el
  end
  local n = utf8.len(wort) or #wort
  if is_docx() then
    return pandoc.Str(('_'):rep(math.max(8, math.floor(n * 1.6 + 4))))
  end
  local breite = el.attributes.breite or ('%.1fem'):format(math.max(4, n * 0.75 + 2))
  -- breite= ist ein Wunsch: Das Lösungswort muss in Handschrift hineinpassen (2,5 mm je Zeichen und 4 mm Rand, höchstens 100 mm)
  local mm = tonumber((el.attributes.breite or ''):match('^([%d.]+)mm$'))
  local rechnung = false
  el.content:walk({ Math = function() rechnung = true end })
  if mm and not rechnung then breite = ('%gmm'):format(math.max(mm, math.min(100, math.ceil(n * 2.5 + 4)))) end
  el.attributes.breite = nil
  el.attributes.style = 'width:' .. breite
  el.content = { pandoc.Str('\u{00A0}') }
  return el
end

-- Verweis eines Punkts (→ AB 02, …) in eine eigene Zeile: Zeilenumbruch statt des Leerzeichens vor dem Pfeil
local function verweis_zeile(inl)
  for k = 2, #inl do
    if inl[k].t == 'Str' and inl[k].text:sub(1, 3) == '\u{2192}' and (inl[k - 1].t == 'Space' or inl[k - 1].t == 'SoftBreak') then
      inl[k - 1] = pandoc.LineBreak()
      return
    end
  end
end

local SELBSTCHECK_MAX = 8   -- bis so viele Punkte ist die Checkliste die Selbsteinschätzung eines Blatts, darüber der Kompetenzcheck eines UV

-- Verweise eines Punkts nur auf das eigene Blatt („→ AB 14, Aufgabe G1; AB 14, Aufgabe 2“ in AB 14): ohne die Bezeichnung des
-- Blatts („→ Aufgabe G1, Aufgabe 2“). Zeigt einer auf ein anderes Blatt, bleibt alles stehen. Rückgabe: true, wenn gekürzt.
local function verweis_kuerzen(inl)
  if not ue.eigenes or ue.eigenes == '' then return false end
  local start
  for k, x in ipairs(inl) do
    if x.t == 'Str' and x.text:sub(1, 3) == '\u{2192}' then start = k break end
  end
  if not start then return false end
  local rest = pandoc.Inlines({})
  for k = start, #inl do
    local t = inl[k].t
    if t ~= 'Str' and t ~= 'Space' and t ~= 'SoftBreak' then return false end
    rest:insert(inl[k])
  end
  local text = pandoc.utils.stringify(rest):gsub('\u{00A0}', ' '):gsub('^\u{2192}%s*', '')
  local teile, vorn = {}, ue.eigenes .. ', '
  for teil in text:gmatch('[^;]+') do
    teil = teil:match('^%s*(.-)%s*$')
    if teil:sub(1, #vorn) ~= vorn then return false end
    teile[#teile + 1] = teil:sub(#vorn + 1)
  end
  if #teile == 0 then return false end
  while #inl >= start do inl:remove(#inl) end
  inl:extend(pandoc.Inlines('\u{2192} ' .. table.concat(teile, ', ')))
  return true
end

-- Kompetenzcheck mit ampel="sicher, unsicher, noch nicht": jede Checkliste (`- [ ] Ich kann …`)
-- wird eine Tabelle mit dem Text links und je einem Kästchen pro Stufe (Kopfzeile = Stufen).
function ampel_tabelle(blocks, ampel)
  local stufen = {}
  for s in ampel:gmatch('[^,]+') do stufen[#stufen + 1] = s:match('^%s*(.-)%s*$') end
  local function kaestchen()
    if FORMAT:match('html') then
      return { pandoc.Plain({ pandoc.RawInline('html', '<span class="ampelbox"></span>') }) }
    end
    return { pandoc.Plain(pandoc.Inlines('\u{2610}')) }
  end
  local summe = 0
  for _, b in ipairs(blocks) do if b.t == 'BulletList' then summe = summe + #b.content end end
  local aus = pandoc.Blocks({})
  for _, b in ipairs(blocks) do
    local ist_check = b.t == 'BulletList'
    if ist_check then
      for _, item in ipairs(b.content) do
        local p = item[1]
        if not (p and (p.t == 'Plain' or p.t == 'Para') and p.content[1] and p.content[1].t == 'Str'
                and (p.content[1].text == '\u{2610}' or p.content[1].text == '\u{2612}')) then
          ist_check = false
        end
      end
    end
    if ist_check then
      local breiten, ausr = { 1 - 0.1 * #stufen }, { 'AlignLeft' }
      local kopf = { { pandoc.Plain(pandoc.Inlines('')) } }
      for _, s in ipairs(stufen) do
        breiten[#breiten + 1] = 0.1
        ausr[#ausr + 1] = 'AlignCenter'
        kopf[#kopf + 1] = { pandoc.Plain(pandoc.Inlines(s)) }
      end
      local zeilen = {}
      for _, item in ipairs(b.content) do
        local inl = pandoc.Inlines(item[1].content)
        inl:remove(1)
        if inl[1] and inl[1].t == 'Space' then inl:remove(1) end
        -- Selbsteinschätzung eines Blatts: gekürzter Verweis direkt hinter dem Satz. Kompetenzcheck eines UV (lange Liste): jeder
        -- Verweis in eigener Zeile, damit alle Punkte gleich aussehen.
        if not verweis_kuerzen(inl) or summe > SELBSTCHECK_MAX then verweis_zeile(inl) end
        local z = { { pandoc.Plain(inl) } }
        for _ = 1, #stufen do z[#z + 1] = kaestchen() end
        zeilen[#zeilen + 1] = z
      end
      aus:insert(pandoc.utils.from_simple_table(pandoc.SimpleTable({}, ausr, breiten, kopf, zeilen)))
    else
      aus:insert(b)
    end
  end
  return aus
end

local function abbildung_todo(el)
  if el.attributes.ersetzt and el.attributes.ersetzt ~= '' then return {} end
  local fassung = lehrkraft_fassung and 'lehrkraft' or (loesung and 'loesung' or 'schueler')
  local liste = ' ' .. (el.attributes.fassungen or 'schueler loesung lehrkraft') .. ' '
  if not liste:find(' ' .. fassung .. ' ', 1, true) then return {} end
  local titel = el.attributes.titel or ''
  local text = 'Abbildung folgt' .. (titel ~= '' and (': ' .. titel) or '')
  local hoehe = tonumber(el.attributes.hoehe or '50') or 50
  if is_docx() then
    return docx_kasten(text, pandoc.Blocks({ pandoc.Para({}) }),
      { rahmen = 'dashed', farbe = 'A6A6A6', kopffarbe = '7F7F7F', hoehe_mm = hoehe })
  end
  return pandoc.Div({ pandoc.Para(pandoc.Inlines(text)) },
    pandoc.Attr(el.identifier, { 'abbildung-folgt' }, { style = ('min-height: %dmm;'):format(hoehe) }))
end

-- ::: abbildung-beschreibung: bleibende Beschreibung eines gezeichneten Bilds (docs/abbildungen/abbildung-todo.md).
-- PDF und docx zeigen sie nicht; im HTML steht sie verborgen (hidden) mit id, titel und modell als data-Attribute,
-- damit die Website maschinenlesbar beschreibt, was das Bild zeigt. Nur in den Fassungen aus fassungen=.
local function abbildung_beschreibung(el)
  local fassung = lehrkraft_fassung and 'lehrkraft' or (loesung and 'loesung' or 'schueler')
  local liste = ' ' .. (el.attributes.fassungen or 'schueler loesung lehrkraft') .. ' '
  if is_docx() or not liste:find(' ' .. fassung .. ' ', 1, true) then return {} end
  -- Attribute als Liste, damit die Reihenfolge im HTML fest ist (deterministischer Export)
  local attr = {}
  local id = el.identifier ~= '' and el.identifier or el.attributes.id
  if id then table.insert(attr, { 'data-id', id }) end
  for _, k in ipairs({ 'titel', 'modell', 'geruest' }) do
    if el.attributes[k] then table.insert(attr, { 'data-' .. k, el.attributes[k] }) end
  end
  table.insert(attr, { 'lang', 'en' })
  table.insert(attr, { 'hidden', 'hidden' })
  -- Zeilen der Beschreibung bleiben Zeilen (Felder TYPE, PURPOSE … je auf einer eigenen Zeile)
  local inhalt = el.content:walk({ SoftBreak = function() return pandoc.LineBreak() end })
  return pandoc.Div(inhalt, pandoc.Attr('', { 'abbildung-beschreibung' }, attr))
end

-- Medien im Allgemeinen (Lehrkraft 15.12.2026); gleiche Liste wie ARTEN in tools/medien_todos.py
local MEDIEN_ARTEN = { video = 'Video', animation = 'Animation', audio = 'Audio', simulation = 'Simulation',
  interaktiv = 'Interaktiver Inhalt', modell = '3D-Modell', foto = 'Foto', grafik = 'Grafik', quelle = 'Quelle' }

-- ::: {.ar-modell modell=<Name>}: Text für die Lernenden, dazu Link und QR-Code zum USDZ (AR Quick Look), als ::: qr
local function ar_modell(el)
  local name = el.attributes.modell or ''
  local eintrag = ar_modelle[name]
  local inhalt = pandoc.Blocks(el.content)
  if not eintrag then
    io.stderr:write('WARNUNG arbeitsblatt.lua: AR-Modell „' .. name .. '“ ohne Link (Metadatum ar_modelle, tools/ar_modelle.py)\n')
    return pandoc.Div(inhalt, pandoc.Attr('', { 'ar-modell' }))
  end
  inhalt:insert(pandoc.Para({ pandoc.Link(pandoc.Inlines((eintrag.link:gsub('^https?://', ''))), eintrag.link) }))
  if eintrag.qr ~= '' then
    inhalt:insert(pandoc.Para({ pandoc.Image({}, eintrag.qr, '', pandoc.Attr('', {}, { width = '20mm' })) }))
  end
  return pandoc.Div(inhalt, pandoc.Attr('', { 'qr', 'ar-modell' }, { modell = name }))
end

-- ::: medien-todo: vorgemerktes Medium (docs/medien/medien-todo.md), nur in der Fassung Lehrkraft
local function medien_todo(el)
  if not lehrkraft_fassung then return {} end
  local a = el.attributes
  local art = MEDIEN_ARTEN[a.art or 'video'] or (a.art or 'Medium')
  local kopf = art .. ' gesucht (noch nicht freigegeben)'
  local inhalt = pandoc.Blocks({})
  local zeile = pandoc.Inlines({})
  if a.zweck and a.zweck ~= '' then
    zeile:insert(pandoc.Strong(pandoc.Inlines('Zweck:'))); zeile:insert(pandoc.Space()); zeile:extend(pandoc.Inlines(a.zweck))
  end
  if a.einsatz and a.einsatz ~= '' then
    if #zeile > 0 then zeile:insert(pandoc.Str('.')); zeile:insert(pandoc.Space()) end
    zeile:insert(pandoc.Strong(pandoc.Inlines('Einsatz:'))); zeile:insert(pandoc.Space()); zeile:extend(pandoc.Inlines(a.einsatz))
  end
  if #zeile > 0 then zeile:insert(pandoc.Str('.')) end
  if #zeile > 0 then inhalt:insert(pandoc.Para(zeile)) end
  local vorschlaege = 0
  for _, b in ipairs(el.content) do
    if b.t == 'OrderedList' then
      local items = {}
      for _, item in ipairs(b.content) do
        -- Zeilen des Eintrags: 1. <URL>, dann „Titel: …“, „Kanal: …“, „Dauer: …“, „Hinweis: …“ (SoftBreak trennt)
        local zeilen, akt = {}, pandoc.Inlines({})
        for _, blk in ipairs(item) do
          if blk.t == 'Plain' or blk.t == 'Para' then
            for _, x in ipairs(blk.content) do
              if x.t == 'SoftBreak' or x.t == 'LineBreak' then zeilen[#zeilen + 1] = akt; akt = pandoc.Inlines({})
              else akt:insert(x) end
            end
            zeilen[#zeilen + 1] = akt; akt = pandoc.Inlines({})
          end
        end
        local url = zeilen[1] and pandoc.utils.stringify(zeilen[1]):match('^%s*(.-)%s*$') or ''
        local feld = {}
        for k = 2, #zeilen do
          local t = pandoc.utils.stringify(zeilen[k])
          local name, wert = t:match('^%s*(%a+):%s*(.-)%s*$')
          if name then feld[name] = wert end
        end
        local titel, kanal, dauer = feld.Titel or url, feld.Kanal or '', feld.Dauer or ''
        local rest = {}
        if feld.Hinweis and feld.Hinweis ~= '' then rest[1] = feld.Hinweis end
        local inl = pandoc.Inlines({})
        inl:insert(pandoc.Strong(pandoc.Inlines(titel)))
        local angaben = {}
        if kanal ~= '' then angaben[#angaben + 1] = kanal end
        if dauer ~= '' then angaben[#angaben + 1] = dauer .. ' min' end
        if #angaben > 0 then inl:insert(pandoc.Space()); inl:extend(pandoc.Inlines('(' .. table.concat(angaben, ', ') .. ')')) end
        if #rest > 0 then inl:insert(pandoc.Str(';')); inl:insert(pandoc.Space()); inl:extend(pandoc.Inlines(table.concat(rest, '; '))) end
        inl:insert(pandoc.LineBreak())
        inl:insert(pandoc.Link(pandoc.Inlines(url), url))
        items[#items + 1] = { pandoc.Plain(inl) }
        vorschlaege = vorschlaege + 1
      end
      inhalt:insert(pandoc.OrderedList(items))
    else
      inhalt:insert(b)
    end
  end
  local id = el.identifier or ''
  inhalt:insert(pandoc.Para(pandoc.Inlines((vorschlaege > 0 and 'Freigabe auf der Seite „Medien freigeben“ der Website. ' or '')
    .. 'Kennung: ' .. id)))
  if is_docx() then
    return docx_kasten(kopf, inhalt, { rahmen = 'dashed', farbe = 'C9A227', fuell = 'FFF8E5', kopffarbe = '7A5C00' })
  end
  inhalt:insert(1, kopfdiv(kopf, 'lehrkraftkopf'))
  return pandoc.Div(inhalt, pandoc.Attr('medien-' .. id, { 'lehrkraft', 'medien-todo' }))
end

local function Div(el)
  local c = el.classes
  if c:includes('abbildung-todo') then return abbildung_todo(el) end
  if c:includes('abbildung-beschreibung') then return abbildung_beschreibung(el) end
  if c:includes('medien-todo') then return medien_todo(el) end
  if c:includes('ar-modell') then return ar_modell(el) end
  if c:includes('loesung') and not loesung then return {} end
  -- ::: schueler: Inhalt nur in der Schülerfassung (z. B. Bild mit Lücken statt der fertigen Lösung)
  if c:includes('schueler') then
    if loesung then return {} end
    return el.content
  end
  if c:includes('leitfrage') then return leitfrage(el) end
  if c:includes('freiflaeche') then return freiflaeche(el) end
  if c:includes('beispiel') then return beispiel(el) end
  if c:includes('wissenssicherung') then return wissenssicherung(el) end
  if c:includes('lehrkraft') then return lehrkraft(el) end
  if c:includes('gemeinsam') then return gemeinsam(el) end
  if c:includes('tipp') then return tipp(el) end
  if c:includes('erwartungshorizont') then
    if not loesung then return {} end
    el.content:insert(1, pandoc.Para({ pandoc.Strong(pandoc.Inlines('Erwartungshorizont')) }))
    -- Spaltenbreiten der Tabelle: Teil, AFB, BE schmal (je 8 %), Text teilt sich den Rest
    el = el:walk({ Table = function(t)
      local kopf = t.head.rows[1]
      if not kopf then return nil end
      local schmal, n = {}, #t.colspecs
      for i, zelle in ipairs(kopf.cells) do
        local k = pandoc.utils.stringify(zelle.contents):lower()
        schmal[i] = (k == 'teil' or k == 'afb' or k == 'be')
      end
      local anz = 0
      for i = 1, n do if schmal[i] then anz = anz + 1 end end
      if anz == 0 or anz == n then return nil end
      for i = 1, n do
        t.colspecs[i] = { t.colspecs[i][1], schmal[i] and 0.08 or (1 - 0.08 * anz) / (n - anz) }
      end
      return t
    end })
    if not el.classes:includes('loesung') then el.classes:insert('loesung') end
    return el
  end
  if c:includes('kompetenzcheck') then
    local titel = el.attributes.titel or 'Kompetenzcheck'
    local satz = el.attributes.satz or 'Wiederhole, was du nicht ankreuzen kannst, mit den genannten Aufgaben.'
    local ampel = el.attributes.ampel
    el.attributes.titel, el.attributes.satz, el.attributes.ampel = nil, nil, nil
    if ampel and ampel ~= '' then
      el.content = ampel_tabelle(el.content, ampel)
      el.classes:insert('ampel')
    else
      for _, b in ipairs(el.content) do
        if b.t == 'BulletList' then
          for _, item in ipairs(b.content) do
            if item[1] and (item[1].t == 'Plain' or item[1].t == 'Para') then
              local inl = pandoc.Inlines(item[1].content)
              -- nur, wenn der Satz eine Zeile füllt und der Verweis nicht mehr dahinter passt (sonst käme eine Zeile dazu)
              local text = pandoc.utils.stringify(inl)
              local satz = text:match('^(.-)%s*\u{2192}') or text
              if (utf8.len(text) or 0) > 95 and (utf8.len(satz) or 0) <= 95 then verweis_zeile(inl) end
              item[1].content = inl
            end
          end
        end
      end
    end
    if satz ~= '' then
      -- „|“ im Satz trennt Zeilen (Zeilenumbruch im Absatz)
      local inl = pandoc.Inlines({})
      for teil in (satz .. '|'):gmatch('(.-)|') do
        teil = teil:match('^%s*(.-)%s*$')
        if teil ~= '' then
          if #inl > 0 then inl:insert(pandoc.LineBreak()) end
          inl:extend(pandoc.Inlines(teil))
        end
      end
      el.content:insert(1, pandoc.Para(inl))
    end
    el.content:insert(1, pandoc.Div(pandoc.Para(pandoc.Inlines(titel)),
                                    pandoc.Attr('', { 'kompetenzcheckkopf' })))
    return el
  end
  if c:includes('karo') then
    if loesung then return {} end
    if karte and blatt_teil == 'haupt' then return {} end   -- Karte: Karofelder stehen auf dem Begleitblatt
    local z = tonumber(el.attributes.zeilen or '3') or 3   -- ohne zeilen=: berechnet (schreibfelder)
    -- breite=<mm> (Vielfaches von 5, höchstens 175), z. B. 140 für ein Karofeld neben einem QR-Code
    local b = tonumber(el.attributes.breite or '175') or 175
    b = math.max(5, math.min(175, math.floor(b / 5) * 5))
    el.attributes.zeilen = nil
    el.attributes.breite = nil
    el.attributes.grund = nil
    if FORMAT:match('html') then
      el.content = { pandoc.RawBlock('html', karo_svg(z, b)) }
    end
    return el
  end
  if c:includes('entsorgung') then
    local first = el.content[1]
    if first and (first.t == 'Para' or first.t == 'Plain') then
      first.content:insert(1, pandoc.Space())
      first.content:insert(1, pandoc.Strong(pandoc.Inlines('Entsorgung:')))
    end
    return el
  end
  if c:includes('wortspeicher') then
    local first = el.content[1]
    if first and (first.t == 'Para' or first.t == 'Plain') then
      first.content:insert(1, pandoc.Space())
      first.content:insert(1, pandoc.Strong(pandoc.Inlines('Wortspeicher:')))
    end
    return el
  end
  if c:includes('aufgaben') then
    local blocks = pandoc.Blocks({})
    local kopf = el.attributes.kopf
    el.attributes.kopf = nil
    if el.attributes.nummer == 'neu' then
      aufgabe_nr = 0
      el.attributes.nummer = nil
    end
    if kopf ~= 'nein' then
      local text = (kopf and kopf ~= '') and kopf or 'Bearbeite folgende Aufgaben:'
      blocks:insert(pandoc.Div(pandoc.Para(pandoc.Inlines(text)),
                               pandoc.Attr('', { 'aufgabenkopf' })))
    end
    for _, b in ipairs(el.content) do
      if b.t == 'OrderedList' then
        b.listAttributes = pandoc.ListAttributes(aufgabe_nr + 1, 'Decimal', 'Period')
        aufgabe_nr = aufgabe_nr + #b.content
      end
      blocks:insert(b)
    end
    el.content = blocks
    return el
  end
end

-- 4.15 Abbildung: „Abbildung n:“ am Anfang der Bildunterschrift fett
local function Figure(el)
  local cap = el.caption and el.caption.long and el.caption.long[1]
  if not cap or not cap.content then return nil end
  local il = cap.content
  if #il >= 3 and il[1].t == 'Str' and il[1].text == 'Abbildung' and il[2].t == 'Space'
     and il[3].t == 'Str' and il[3].text:match('^%d+:$') then
    local label = pandoc.Strong({ il[1], il[2], il[3] })
    il:remove(1); il:remove(1); il:remove(1)
    il:insert(1, label)
    cap.content = il
    return el
  end
end

-- Tabellenunterschrift: Absatz „Tabelle n: …“ wie die Bildunterschrift (9 pt, zentriert, „Tabelle n:“ fett;
-- Tabelle und Abbildung mit demselben Unterschriftstil)
local function Tabellenunterschrift(el)
  local il = el.content
  if #il >= 3 and il[1].t == 'Str' and il[1].text == 'Tabelle' and il[2].t == 'Space'
     and il[3].t == 'Str' and il[3].text:match('^%d+:$') then
    local rest = pandoc.Inlines({ pandoc.Strong({ il[1], il[2], il[3] }) })
    for i = 4, #il do rest:insert(il[i]) end
    return pandoc.Div({ pandoc.Para(rest) }, pandoc.Attr('', { 'tabellenunterschrift' }))
  end
end

-- Formeln nie umbrechen: Formel samt direkt angrenzendem Text ohne Leerzeichen
-- (Radikalpunkt, Bindestrich, Klammer, Satzzeichen, weitere Formel) in eine Span .formel (white-space: nowrap).
-- Umbrechen darf der Browser nur an Leerzeichen; innerhalb einer Formel bricht MathML in Chromium ohnehin nicht um.
local function Formeln_zusammenhalten(inls)
  if not FORMAT:match('html') then return nil end
  local aus, lauf, geaendert = pandoc.Inlines({}), {}, false
  local function abschluss()
    local mit_math = false
    for _, x in ipairs(lauf) do if x.t == 'Math' then mit_math = true end end
    if #lauf > 1 and mit_math then
      aus:insert(pandoc.Span(lauf, pandoc.Attr('', { 'formel' })))
      geaendert = true
    else
      for _, x in ipairs(lauf) do aus:insert(x) end
    end
    lauf = {}
  end
  for _, x in ipairs(inls) do
    if x.t == 'Space' or x.t == 'SoftBreak' or x.t == 'LineBreak' or x.t == 'Note' then
      abschluss(); aus:insert(x)
    elseif x.t == 'Str' or x.t == 'Math' or x.t == 'Strong' or x.t == 'Emph' or x.t == 'Subscript' or x.t == 'Superscript' then
      lauf[#lauf + 1] = x
    else
      abschluss(); aus:insert(x)
    end
  end
  abschluss()
  if geaendert then return aus end
end

-- Reaktionspfeil im Text (→ zwischen Formeln, z. B. „$\ce{Br}$• + $\ce{CH4}$ → …“) wie in Formeln lang: ⟶.
-- Nur, wenn links oder rechts (über ein Leerzeichen hinweg) eine Formel oder ein Radikalpunkt steht; Verweispfeile
-- („→ AB 08, Aufgabe 2“) und Pfeile zwischen Wörtern bleiben.
local function formelnah(x)
  return x and (x.t == 'Math' or (x.t == 'Str' and x.text:find('•', 1, true) ~= nil))
end
local function Textpfeile(inls)
  local geaendert = false
  for i, x in ipairs(inls) do
    if x.t == 'Str' and x.text == '\u{2192}' then
      local l = inls[i - 1]; if l and l.t == 'Space' then l = inls[i - 2] end
      local r = inls[i + 1]; if r and r.t == 'Space' then r = inls[i + 2] end
      if formelnah(l) or formelnah(r) then inls[i] = pandoc.Str('\u{27F6}'); geaendert = true end
    end
  end
  if geaendert then return inls end
end

-- Feste Leerzeichen, wo ein Umbruch das Lesen stört: Zahl und Einheit („100 °C“), Verweis und Nummer („AB 05“, „Aufgabe 1“),
-- Abkürzungen („z. B.“), Vorzahl und Formel („3 H₂“), kleine Anzahl und Nomen („2 Atome“), Pfeil und „+“ mit dem Wort danach (umbrochen wird also vor dem Pfeil).
local function menge(t) local m = {}; for w in t:gmatch('%S+') do m[w] = true end; return m end
local EINHEITEN = menge('°C °F K % ‰ t kg g mg µg L mL cL m km dm cm mm nm pm cm³ dm³ m³ cm² m² s min h d J kJ kcal MJ V mV A mA W kW kWh Pa '
  .. 'hPa bar mol mmol u N ppm BE Minuten Minute Sekunden Stunden Tropfen g/mol g/L mg/L mol/L mmol/L g/cm³ g/mL kg/m³ kJ/mol kJ/g kJ/kg km/h')
local VERWEISE = menge('AB Ü Aufgabe Aufgaben Teilaufgabe Abbildung Abb. Tabelle Tab. Schritt Schritte Schritten Seite S. Std. UV Kapitel Teil Versuch '
  .. 'Klasse Jahrgang Jg. Nr. Beispiel Satz Punkt Karte Kasten Bild Station Material')
local ABKUERZUNG = { ['z.'] = 'B.', ['d.'] = 'h.', ['u.'] = 'a.', ['o.'] = 'Ä.', ['s.'] = 'o.' }
local function fest(l, r)
  if not l or l.t ~= 'Str' or not r then return false end
  local lt = l.text:gsub('^[%(%[]+', ''):gsub('^„', ''):gsub('^–', '')
  if lt == '\u{2192}' or lt == '\u{27F6}' or lt == '+' then return true end
  if r.t == 'Math' then return lt:match('^%d+$') ~= nil or lt == '·' end
  if r.t ~= 'Str' then return false end
  local rt = r.text
  if lt:match('%d$') then
    local e = rt:gsub('[%.,;:!%?%)%]]+$', ''):gsub('“$', ''):gsub('[%.,;:!%?%)%]]+$', '')
    if EINHEITEN[e] then return true end
    -- kleine Anzahl und kurzes Nomen („1 Becherglas“, „2 Atome“)
    if lt:match('^%d%d?$') and rt:match('^%u%l') and #e <= 12 then return true end
  end
  if VERWEISE[lt] then return rt:match('^%d') ~= nil or rt:match('^G%d') ~= nil or rt:match('^%u[%.,;:%)]*$') ~= nil end
  return ABKUERZUNG[lt] ~= nil and rt:sub(1, #ABKUERZUNG[lt]) == ABKUERZUNG[lt]
end
local function Feste_Abstaende(inls)
  local geaendert = false
  for i = 2, #inls - 1 do
    if (inls[i].t == 'Space' or inls[i].t == 'SoftBreak') and fest(inls[i - 1], inls[i + 1]) then
      inls[i] = pandoc.Str('\u{00A0}'); geaendert = true
    end
  end
  if geaendert then return inls end
end

local function Span(el)
  if el.classes:includes('loesung') and not loesung then return {} end
  if el.classes:includes('luecke') then return luecke(el) end
  if el.classes:includes('punkte') then
    el.content = pandoc.Inlines('(' .. pandoc.utils.stringify(el.content) .. ' ' .. einheit .. ')')
    return el
  end
end

-- Tests: Punktsumme vorab zählen (alle [n]{.punkte}), dann den Testkopf füllen.
local punkte_summe = 0
local function zaehle_punkte(doc)
  doc:walk({ Span = function(el)
    if el.classes:includes('punkte') then
      local n = tonumber((pandoc.utils.stringify(el.content):gsub(',', '.')))
      if n then punkte_summe = punkte_summe + n
      else io.stderr:write('WARNUNG arbeitsblatt.lua: Punkte keine Zahl: ' .. pandoc.utils.stringify(el.content) .. '\n') end
    end
  end })
end

local function zahl(n)
  return (n == math.floor(n)) and tostring(math.floor(n)) or (tostring(n):gsub('%.', ','))
end

local function Testkopf(el)
  if not el.classes:includes('testkopf') then return nil end
  local soll = tonumber(el.attributes.punkte or '')
  if soll and soll ~= punkte_summe then
    io.stderr:write(('WARNUNG arbeitsblatt.lua: Testkopf punkte=%s, Summe der Aufgaben %s\n')
      :format(zahl(soll), zahl(punkte_summe)))
  end
  local function zelle(t) return { pandoc.Plain(pandoc.Inlines(t)) } end
  local tab = pandoc.utils.from_simple_table(pandoc.SimpleTable(
    {}, { 'AlignLeft', 'AlignLeft', 'AlignLeft', 'AlignLeft' }, { 0.4, 0.16, 0.26, 0.18 }, {},
    { { zelle('Name:'), zelle('Gruppe: ' .. (el.attributes.gruppe or '')),
        zelle((einheit == 'BE' and 'BE:' or 'Punkte:') .. ('\u{00A0}'):rep(10) .. 'von ' .. zahl(punkte_summe)), zelle('Note:') } }))
  return pandoc.Div({ tab }, pandoc.Attr('', { 'testkopf' }))
end

-- Index hinter einer Klammer (Mg(NO3)2) wie im Schriftsatz an die Klammer setzen: MathML nimmt sonst die ganze Gruppe „(NO3)“ als
-- Basis und rückt die Zahl unter den Index in der Klammer. Nur Summenformeln (\text und Index in der Klammer), nur HTML.
local function klammerindex(tex)
  local function flach(auf, zu)
    return function(k)
      if not k:find('\\text', 1, true) then return nil end
      return '\\text{' .. auf .. '}' .. k:sub(2, -2) .. '\\text{' .. zu .. '}{}_'
    end
  end
  -- „MgCl₂“: Die Unterlänge des g zöge den Index nach unten.
  tex = tex:gsub('(\\text{%a*[gpqy]%a*})_', '%1{}_')
  tex = tex:gsub('(%b())_', flach('(', ')')):gsub('(%b[])_', flach('[', ']'))
  -- „ΔH(MgCl₂)“: Auch ohne Index dahinter zieht die mitwachsende Klammer den inneren Index nach unten.
  if tex:find('\\left', 1, true) then return tex end
  return (tex:gsub('%b()', function(k)
    if k:sub(1, 2) == '(}' then return nil end              -- schon als Text gesetzt
    if not (k:find('\\text', 1, true) and k:find('_', 1, true)) or k:find('frac', 1, true) then return nil end
    return '\\text{(}' .. k:sub(2, -2) .. '\\text{)}'
  end))
end

-- Lange Formel (TeX nach mhchem.lua) auf oberster Ebene nach „+“ und nach Reaktionspfeilen in mehrere Formeln teilen,
-- damit der Browser dort umbrechen kann (MathML bricht in Chromium nicht um). Nur mit formel_umbruch, nur HTML.
local PFEILE = { '\\longrightarrow', '\\mathrel{\u{27F6}}', '\\rightleftharpoons', '\\longleftarrow', '\\longleftrightarrow' }
local function formel_teilen(el)
  if not formel_umbruch or el.mathtype ~= 'InlineMath' or not FORMAT:match('html') then return nil end
  local s = el.text
  local sichtbar = s:gsub('\\%a+', ''):gsub('[{}_^%s]', '')
  if utf8.len(sichtbar) == nil or utf8.len(sichtbar) <= 30 then return nil end
  local innen = s:match('^{(.*)}$')
  if innen then   -- äußere Klammer nur entfernen, wenn sie die ganze Formel umfasst
    local tiefe = 0
    for i = 1, #innen do
      local c = innen:sub(i, i)
      if c == '{' then tiefe = tiefe + 1 elseif c == '}' then tiefe = tiefe - 1 end
      if tiefe < 0 then innen = nil break end
    end
    if innen then s = innen end
  end
  local teile, start, tiefe = {}, 1, 0
  for i = 1, #s do
    local c = s:sub(i, i)
    if c == '{' then tiefe = tiefe + 1
    elseif c == '}' then tiefe = tiefe - 1
    elseif c == ' ' and tiefe == 0 then
      local davor = s:sub(start, i - 1)
      local schnitt = davor:match('%+$') ~= nil
      for _, p in ipairs(PFEILE) do
        if davor:match(p .. '$') then schnitt = true end
      end
      if schnitt and s:sub(i + 1):match('%S') then
        teile[#teile + 1] = davor
        start = i + 1
      end
    end
  end
  if #teile == 0 then return nil end
  teile[#teile + 1] = s:sub(start)
  local aus = pandoc.Inlines({})
  for k, t in ipairs(teile) do
    if k > 1 then aus:insert(pandoc.Space()) end
    aus:insert(pandoc.Math('InlineMath', '{' .. t .. '}'))
  end
  return aus
end

local function Math(el)
  if not FORMAT:match('html') then return nil end
  -- Dezimalkomma ohne Lücke: 1{,}4 setzt MathML sonst als Aufzählung „1, 4“
  -- Ladungszahl in Klammern („2 · (3+)“) und Bindungsstriche aus der Formel ohne den Abstand eines Rechenzeichens
  local text = klammerindex(el.text):gsub('%((%d)([+%-])%)', function(z, v)
    return '\\text{(' .. z .. (v == '+' and '+' or '\u{2212}') .. ')}'
  end)
  text = text:gsub('{=}', '\\text{=}'):gsub('{%-}', '\\text{\u{2013}}'):gsub('{\\equiv}', '\\text{\u{2261}}'):gsub('(%d){,}(%d)', '%1\\text{,}%2')
  if text ~= el.text then el.text = text end
  local geteilt = formel_teilen(el)
  return geteilt or el
end

-- ---------------------------------------------------------------- Individuelle Übung als eigenes Blatt
-- Erkennung wie ist_ue_kopf/ist_ue_div in tools/pruefe_verweise.py (nur oberste Ebene).
local function norm_text(t)
  return (t:gsub('\194\160', ' '):gsub('%s+', ' '):gsub('^ ', ''))
end

local function beginnt_ue(t) return norm_text(t):sub(1, #UE_TITEL) == UE_TITEL end

local function ist_ue_kopf(h)
  return h.classes:includes('individuell') or beginnt_ue(pandoc.utils.stringify(h.content))
end

local function ist_ue_div(d)
  return d.classes:includes('individuell')
    or (d.classes:includes('aufgaben') and beginnt_ue(d.attributes.kopf or ''))
end

-- Verweise in Checklisten (→ AB 03, Aufgabe 5; …): steht die Aufgabe auf einem Ü-Blatt (ue_verweise), „(Ü-Blatt)“ anhängen.
local function verweis_zusatz(teil)
  local t = norm_text(pandoc.utils.stringify(teil)):gsub('\226\128\147', '-'):gsub('%s+$', '')
  local label, g, von, bis = t:match('^(.-), Aufgabe (G?)(%d+)%-?G?(%d*)$')
  local e = label and ue.verweise[label]
  if not e then return nil end
  von = tonumber(von)
  bis = tonumber(bis) or von
  local menge = g == 'G' and e.g or e.a
  local n, n_ue = 0, 0
  for k = von, bis do
    n = n + 1
    if menge[k] then n_ue = n_ue + 1 end
  end
  if n > 0 and n_ue == n then return '(' .. ue.zusatz .. ')' end
  if n_ue > 0 then return '(teils ' .. ue.zusatz .. ')' end
  return nil
end

local function verweise_markieren(inl)
  local start
  for i, x in ipairs(inl) do
    if x.t == 'Str' and x.text:sub(1, 3) == '\226\134\146' then start = i break end
  end
  if not start then return nil end
  local aus = pandoc.Inlines({})
  for i = 1, start do aus:insert(inl[i]) end
  local teil = pandoc.Inlines({})
  local function abschliessen(semikolon)
    local z = verweis_zusatz(teil)
    aus:extend(teil)
    if z then
      aus:insert(pandoc.Space())
      aus:insert(pandoc.Str(z))
    end
    if semikolon then aus:insert(pandoc.Str(';')) end
    teil = pandoc.Inlines({})
  end
  for i = start + 1, #inl do
    local x = inl[i]
    if x.t == 'Str' and x.text:sub(-1) == ';' then
      if #x.text > 1 then teil:insert(pandoc.Str(x.text:sub(1, -2))) end
      abschliessen(true)
    else
      teil:insert(x)
    end
  end
  abschliessen(false)
  return aus
end

-- Vor den Bausteinen: Teile der individuellen Übung in Div.ue-teil fassen (die Bausteine zählen darin weiter wie sonst),
-- Verweise auf Ü-Aufgaben in Checklisten markieren.
local function ue_markieren(doc)
  local aus, gruppe, ebene = pandoc.Blocks({}), nil, nil
  local function schliessen()
    if gruppe then aus:insert(gruppe) end
    gruppe = nil
  end
  for _, b in ipairs(doc.blocks) do
    local im = false
    if b.t == 'Header' then
      if ebene and b.level <= ebene then ebene = nil; schliessen() end
      if not ebene and ist_ue_kopf(b) then
        ebene = b.level
        schliessen()
        -- automatisch erkannte Überschrift „Individuelle Übung“: entfällt auf dem Ü-Blatt (steht dort im Titel)
        if not b.classes:includes('individuell') then b.attributes['ue-kopf'] = 'ja' end
      end
    end
    if ebene then
      im = true
    elseif b.t == 'Div' and ist_ue_div(b) then
      im = true
      schliessen()
    end
    if im then
      gruppe = gruppe or pandoc.Div({}, pandoc.Attr('', { 'ue-teil' }))
      gruppe.content:insert(b)
      if not ebene then schliessen() end
    else
      schliessen()
      aus:insert(b)
    end
  end
  schliessen()
  doc.blocks = aus
  if next(ue.verweise) then
    doc = doc:walk({ BulletList = function(bl)
      for _, item in ipairs(bl.content) do
        local p = item[1]
        if p and (p.t == 'Plain' or p.t == 'Para') and p.content[1] and p.content[1].t == 'Str'
           and (p.content[1].text == '\u{2610}' or p.content[1].text == '\u{2612}') then
          local neu = verweise_markieren(p.content)
          if neu then p.content = neu end
        end
      end
      return bl
    end })
  end
  return doc
end

-- Nummern der Aufgaben (direkte Listen in ::: aufgaben) in den Blöcken, nach dem Durchlauf der Bausteine
local function aufgaben_nummern(blocks)
  local nr = {}
  pandoc.Div(blocks):walk({ Div = function(d)
    if d.classes:includes('aufgaben') then
      for _, x in ipairs(d.content) do
        if x.t == 'OrderedList' then
          local s = x.listAttributes.start or 1
          for k = 0, #x.content - 1 do nr[#nr + 1] = s + k end
        end
      end
    end
  end })
  table.sort(nr)
  return nr
end

-- „Aufgabe 5“, „Aufgaben 5 und 6“, „Aufgaben 5 bis 7“, „Aufgaben 5, 7 und 9“
local function nummern_text(nr)
  if #nr == 0 then return 'Die Aufgaben' end
  if #nr == 1 then return 'Aufgabe ' .. nr[1] end
  local lueckenlos = true
  for i = 2, #nr do if nr[i] ~= nr[i - 1] + 1 then lueckenlos = false end end
  if lueckenlos and #nr > 2 then return 'Aufgaben ' .. nr[1] .. ' bis ' .. nr[#nr] end
  local t = {}
  for i = 1, #nr - 1 do t[#t + 1] = tostring(nr[i]) end
  return 'Aufgaben ' .. table.concat(t, ', ') .. ' und ' .. nr[#nr]
end

local function meta_inlines(v, standard)
  if v == nil then return pandoc.Inlines(standard) end
  if type(v) == 'string' then return pandoc.Inlines(v) end
  if v.t == 'MetaBlocks' or (type(v) == 'table' and v[1] and v[1].t == 'Para') then
    return pandoc.utils.blocks_to_inlines(v)
  end
  return pandoc.Inlines(v)
end

-- Kasten der individuellen Übung (Stil wie ::: infokasten, mit Kopfzeile)
local function ue_kasten(inhalt, mit_qr, titel)
  local kopf = titel or (UE_TITEL .. ' (freiwillig)')
  if is_docx() then
    return docx_kasten(kopf, inhalt, { rahmen = 'single', farbe = 'A6A6A6', fuell = 'F2F2F2', kopffarbe = '002060' })
  end
  inhalt:insert(1, kopfdiv(kopf, 'uebungkopf'))
  local klassen = { 'uebungskasten' }
  if mit_qr then klassen[#klassen + 1] = 'qr' end
  return pandoc.Blocks({ pandoc.Div(inhalt, pandoc.Attr('', klassen)) })
end

-- Selbsteinschätzung und individuelle Übung in einem Kasten (Lehrkraft 26.12.2026): links die Ampel-Tabelle, rechts eine schmale
-- Spalte mit Aufgaben, QR-Code und Kurzlink. Nur HTML/PDF mit QR-Code, nur wenn die Selbsteinschätzung direkt davor steht und
-- höchstens SELBSTCHECK_MAX Punkte hat (der Kasten bleibt auf einer Seite); sonst der Kasten über die ganze Breite.
local function selbstcheck(davor, aufgaben)
  if not FORMAT:match('html') or not (ue.link and ue.link ~= '' and ue.qr and ue.qr ~= '') then return nil end
  if not (davor and davor.t == 'Div' and davor.classes:includes('kompetenzcheck') and davor.classes:includes('ampel')) then return nil end
  local punkte = 0
  davor:walk({ Table = function(t) for _, k in ipairs(t.bodies) do punkte = punkte + #k.body end end })
  if punkte > SELBSTCHECK_MAX then return nil end
  local anzeige, code = ue.link:gsub('^https?://', ''):match('^(.*/)([^/]*)$')
  local link = anzeige and pandoc.Inlines({ pandoc.Str(anzeige), pandoc.RawInline('html', '<wbr>'), pandoc.Str(code) })
    or pandoc.Inlines(ue.link)
  local spalte = pandoc.Blocks({
    kopfdiv(UE_TITEL, 'uebungkopf'),
    pandoc.Para(pandoc.Inlines('freiwillig: ' .. aufgaben)),
    pandoc.Para({ pandoc.Image({}, ue.qr, '', pandoc.Attr('', {}, { width = '15mm' })) }),
    pandoc.Para({ pandoc.Link(link, ue.link) }),
  })
  return pandoc.Div({ davor, pandoc.Div(spalte, pandoc.Attr('', { 'uebungskasten', 'schmal' })) }, pandoc.Attr('', { 'selbstcheck' }))
end

-- Selbstcheck online (Lehrkraft 26.12.2026, schule.yaml: individuelle_uebung.selbsteinschaetzung: online): Statt der Ampel-Tabelle
-- steht auf dem Blatt nur der QR-Code zu Kurztest, Selbsteinschätzung und Übung (tools/selbstcheck.py). Lange Checklisten
-- (Kompetenzcheck am Ende eines UV, mehr als SELBSTCHECK_MAX Punkte) bleiben zusätzlich gedruckt.
local function ist_ampel(b)
  if not (b.t == 'Div' and b.classes:includes('kompetenzcheck') and b.classes:includes('ampel')) then return false end
  local punkte = 0
  b:walk({ Table = function(t) for _, k in ipairs(t.bodies) do punkte = punkte + #k.body end end })
  return punkte > 0, punkte
end

-- ohne_ue: Blatt ohne individuelle Übung, der Kasten kommt an die Stelle der Tabelle (leerer ue-teil als Platzhalter)
local function ohne_ampel(blocks, ohne_ue)
  local da = false
  local aus = pandoc.Blocks({})
  -- Es zählt die Summe aller Listen des Blatts (wie KURZ_MAX in selbstcheck.py): Sonst fehlten im Druck die kurzen Teile
  -- eines Kompetenzchecks, der in mehrere Listen (Teil A, B, C) gegliedert ist.
  local summe = 0
  for _, b in ipairs(blocks) do
    local ampel, punkte = ist_ampel(b)
    if ampel then summe = summe + punkte end
  end
  local kurz = summe <= SELBSTCHECK_MAX
  for _, b in ipairs(blocks) do
    local ampel = ist_ampel(b)
    da = da or ampel
    if not (ampel and kurz) then aus:insert(b) end
    if ampel and ohne_ue then aus:insert(pandoc.Div({}, pandoc.Attr('', { 'ue-teil' }))) end
  end
  return aus, da
end

local UE_STANDARD_TEXT = 'Die Blätter für die individuelle Übung liegen im Kursverlauf.'

local function ue_aufteilen(doc)
  local teile = {}
  for _, b in ipairs(doc.blocks) do
    if b.t == 'Div' and b.classes:includes('ue-teil') then teile[#teile + 1] = b end
  end
  local alle = pandoc.Blocks({})
  for _, t in ipairs(teile) do alle:extend(t.content) end
  local nr = aufgaben_nummern(alle)
  if blatt_teil == 'uebung' then
    if #teile == 0 then
      io.stderr:write('WARNUNG arbeitsblatt.lua: blatt_teil=uebung, aber das Blatt hat keine individuelle Übung\n')
    end
    local bezug = ue.bezug ~= '' and ('Arbeitsblatt ' .. ue.bezug) or 'Arbeitsblatt'
    local text = 'Freiwillige Übung zum ' .. bezug .. (ue.titel ~= '' and (' „' .. ue.titel:gsub('„', '‚'):gsub('“', '‘') .. '“') or '')
      .. ': für alle, die mehr üben oder sich vertiefen möchten. Die Nummern der Aufgaben laufen wie im Arbeitsblatt weiter ('
      .. nummern_text(nr) .. '). Kontrolliere deine Lösungen mit der Lösung zu diesem Blatt.'
    local aus = ue_kasten(pandoc.Blocks({ pandoc.Para(pandoc.Inlines(text)) }), false)
    for _, t in ipairs(teile) do
      for _, b in ipairs(t.content) do
        if not (b.t == 'Header' and b.attributes['ue-kopf']) then aus:insert(b) end
      end
    end
    doc.blocks = aus
    return doc
  end
  if #teile == 0 and not (ue.online and ue.link and ue.link ~= '') then return nil end
  local aus, gesetzt = pandoc.Blocks({}), false
  local online = false
  if ue.online and ue.link and ue.link ~= '' then doc.blocks, online = ohne_ampel(doc.blocks, #teile == 0) end
  for _, b in ipairs(doc.blocks) do
    if b.t == 'Div' and b.classes:includes('ue-teil') then
      if not gesetzt then
        gesetzt = true
        local mit_qr = ue.link and ue.link ~= ''
        local satz = pandoc.Inlines(nummern_text(nr) .. (#nr == 1 and ' steht' or ' stehen') .. ' auf einem eigenen Blatt'
          .. (mit_qr and '. ' or ', freiwillig für alle, die mehr üben oder sich vertiefen möchten. '))
        if online then
          satz = pandoc.Inlines('Teste dich online: Was kannst du schon? Danach bekommst du passende Übungen als PDF:')
        else
          satz:extend(meta_inlines(ue.text, UE_STANDARD_TEXT))
        end
        local inhalt = pandoc.Blocks({ pandoc.Para(satz) })
        if mit_qr then   -- flache Zeile: Text und Link links, kleiner QR-Code rechts
          satz:insert(pandoc.Space())
          satz:insert(pandoc.Link(pandoc.Inlines((ue.link:gsub('^https?://', ''))), ue.link))   -- Anzeige ohne https://
          inhalt[1].content = satz
          if ue.qr and ue.qr ~= '' then
            inhalt:insert(pandoc.Para({ pandoc.Image({}, ue.qr, '', pandoc.Attr('', {}, { width = '15mm' })) }))
          end
        end
        local zusammen = not online and selbstcheck(aus[#aus], nummern_text(nr))
        if zusammen then aus[#aus] = zusammen else aus:extend(ue_kasten(inhalt, mit_qr, online and 'Kurztest und individuelle Übung')) end
        if ue.todo then
          local todo = meta_inlines(ue.todo, '')
          if #todo > 0 then
            todo:insert(1, pandoc.Space())
            todo:insert(1, pandoc.Strong(pandoc.Inlines('ToDo:')))
            local lk = lehrkraft(pandoc.Div({ pandoc.Para(todo) }, pandoc.Attr('', { 'lehrkraft', 'uebung-todo' })))
            if lk.t == 'Div' then aus:insert(lk) else aus:extend(lk) end
          end
        end
      end
    else
      aus:insert(b)
    end
  end
  doc.blocks = aus
  return doc
end

-- Begleitblatt zu einer Karte (Lehrkraft 10.12.2026): ::: {.begleit karte="blaetter/…/AB02_….md"} wird durch die Aufgaben
-- (::: aufgaben, ::: gemeinsam) des Hauptblatts der Karte ersetzt, ohne individuelle Übung und ohne Tipps; Karofelder und
-- Fachfilter aus fach.yaml (Liste `fachfilter:`, Pfade relativ zur Repo-Wurzel; tools/fach.py), gelesen mit Pandocs YAML-Leser
local function fachfilter()
  local f = io.open(fach_pfad('fach.yaml'), 'r')
  if not f then return {} end
  local text = f:read('a')
  f:close()
  local liste = {}
  for _, x in ipairs(pandoc.read('---\n' .. text .. '\n---\n', 'markdown').meta.fachfilter or {}) do
    table.insert(liste, pandoc.utils.stringify(x))
  end
  return liste
end

-- Lösungen bleiben (die Karte selbst zeigt mit schreibraum: karte keine Karofelder). Pfad relativ zur Repo-Wurzel.
local function begleit_aufgaben(pfad)
  local f = io.open(fach_pfad(pfad), 'r')
  if not f then
    io.stderr:write('FEHLER arbeitsblatt.lua: Begleitblatt: Karte ' .. pfad .. ' nicht gefunden\n')
    return pandoc.Blocks({})
  end
  local text = f:read('a')
  f:close()
  local karte_doc = pandoc.read(text, 'markdown')
  -- Fachfilter (fach.yaml, z. B. mhchem.lua für \ce, \pu) wie beim Export der Karte; sie laufen vor diesem Filter,
  -- erreichen die eingefügten Blöcke also nicht
  for _, pfad in ipairs(fachfilter()) do
    local ok, mh = pcall(dofile, fach_pfad(pfad))
    if ok and type(mh) == 'table' then
      for _, f in ipairs(mh) do karte_doc = karte_doc:walk(f) end
    else
      io.stderr:write('WARNUNG arbeitsblatt.lua: Begleitblatt: Fachfilter ' .. pfad .. ' nicht geladen\n')
    end
  end
  local aus, ebene = pandoc.Blocks({}), nil
  for _, b in ipairs(karte_doc.blocks) do
    if b.t == 'Header' then
      if ebene and b.level <= ebene then ebene = nil end
      if not ebene and ist_ue_kopf(b) then ebene = b.level end
    end
    if not ebene and b.t == 'Div' and not ist_ue_div(b)
       and (b.classes:includes('aufgaben') or b.classes:includes('gemeinsam')) then
      aus:insert(b:walk({ Div = function(d) if d.classes:includes('tipp') then return {} end end }))
    end
  end
  if #aus == 0 then io.stderr:write('WARNUNG arbeitsblatt.lua: Begleitblatt: keine Aufgaben in ' .. pfad .. '\n') end
  return aus
end

local function begleit_einbinden(doc)
  return doc:walk({ Div = function(d)
    if d.classes:includes('begleit') and d.attributes.karte then
      local bl = pandoc.Blocks(d.content)
      bl:extend(begleit_aufgaben(d.attributes.karte))
      return bl
    end
  end })
end

-- ---------------------------------------------------------------- Schreibfelder aus der Lösung berechnen
-- Regel (Lehrkraft 19.11.2026): etwa 3 Karozeilen (15 mm) je getippter Zeile der Lösung, lieber eine Seite mehr als zu enge
-- Felder. Ein Karofeld ohne zeilen= bekommt seine Höhe aus der Lösung (bzw. dem Erwartungshorizont), die ihm in derselben
-- Aufgabe folgt. zeilen= steht nur, wo der Text das nicht hergibt (Zeichnung, Feld ohne Lösung); tools/pruefe_schreibraum.py prüft das.
local KARO_JE_ZEILE = 3        -- Karozeilen je getippter Zeile
local ZEICHEN_JE_ZEILE = 95    -- getippte Zeichen je Zeile auf 175 mm
local KARO_MIN = 3             -- kleinstes Feld
local KEINE_ANTWORT = { lehrkraft = true, tipp = true, karo = true, schueler = true, ['abbildung-todo'] = true,
                        ['abbildung-beschreibung'] = true, ['medien-todo'] = true }

-- Länge eines Absatzes, wie die Lernenden ihn schreiben (TeX-Befehle zählen nicht), und ob ein Bruch vorkommt
local function schreiblaenge(inls)
  local n, bruch = 0, false
  pandoc.Span(inls):walk({
    Math = function(m)
      local t = m.text
      if t:find('\\d?frac') then bruch = true end
      t = t:gsub('\\%a+', ''):gsub('[{}%^_%$\\%s]', '')
      n = n + (utf8.len(t) or #t)
    end,
    Str = function(x) n = n + (utf8.len(x.text) or #x.text) end,
    Space = function() n = n + 1 end,
    SoftBreak = function() n = n + 1 end,
  })
  return n, bruch
end

local function karozeilen_text(inls, breite)
  local summe, teil = 0, pandoc.Inlines({})
  local function zu()
    local n, bruch = schreiblaenge(teil)
    if n > 0 then
      summe = summe + math.max(bruch and 4 or 2, math.ceil(KARO_JE_ZEILE * n / (ZEICHEN_JE_ZEILE * breite)))
    end
    teil = pandoc.Inlines({})
  end
  for _, i in ipairs(inls) do
    if i.t == 'LineBreak' then zu() else teil:insert(i) end
  end
  zu()
  return summe
end

-- Karozeilen, die eine Lösung handschriftlich braucht; breite: Anteil der Satzspiegelbreite (Tabellenspalten)
local function karozeilen(blocks, breite)
  local z = 0
  for _, b in ipairs(blocks) do
    -- „**Erwartungshorizont …“ nach der Musterantwort richtet sich an die Prüfenden: niemand schreibt ihn ins Feld
    if z > 0 and b.t == 'Para' and b.content[1] and b.content[1].t == 'Strong'
      and pandoc.utils.stringify(b.content[1]):match('^Erwartungshorizont') then break end
    if b.t == 'Para' or b.t == 'Plain' then
      z = z + karozeilen_text(b.content, breite)
    elseif b.t == 'BulletList' or b.t == 'OrderedList' then
      for _, punkt in ipairs(b.content) do z = z + karozeilen(punkt, breite) end
    elseif b.t == 'LineBlock' then
      for _, zeile in ipairs(b.content) do z = z + karozeilen_text(zeile, breite) end
    elseif b.t == 'Table' then
      local reihen = pandoc.List({})
      reihen:extend(b.head.rows)
      for _, k in ipairs(b.bodies) do reihen:extend(k.body) end
      for _, r in ipairs(reihen) do
        local hoch = 0
        for _, zelle in ipairs(r.cells) do hoch = math.max(hoch, karozeilen(zelle.contents, breite / #b.colspecs)) end
        z = z + hoch
      end
    elseif b.t == 'BlockQuote' then
      z = z + karozeilen(b.content, breite)
    elseif b.t == 'Div' then
      local zaehlt = true
      for _, k in ipairs(b.classes) do if KEINE_ANTWORT[k] then zaehlt = false end end
      if zaehlt then z = z + karozeilen(b.content, breite) end
    end
  end
  return z
end

local function ist_karo(b) return b.t == 'Div' and b.classes:includes('karo') end

local function schreibfelder(blocks)
  for i, b in ipairs(blocks) do
    if ist_karo(b) and not b.attributes.zeilen then
      local z = 0
      for j = i + 1, #blocks do
        local n = blocks[j]
        if ist_karo(n) then break end
        if n.t == 'Div' and (n.classes:includes('loesung') or n.classes:includes('erwartungshorizont')) then
          z = karozeilen(n.content, (tonumber(b.attributes.breite) or 175) / 175)
          break
        end
      end
      if z == 0 then
        io.stderr:write('WARNUNG arbeitsblatt.lua: Karofeld ohne zeilen= und ohne Lösung mit Text in derselben Aufgabe\n')
      end
      b.attributes.zeilen = tostring(math.max(KARO_MIN, tonumber(b.attributes.mindestens) or 0, z))
      b.attributes.mindestens = nil
      b.attributes['data-berechnet'] = '1'
    end
  end
  return blocks
end

-- Tabellen zum Ausfüllen: Zellen mit [Antwort]{.loesung} bekommen dieselbe Rechnung wie die Karofelder. Die Zeile wird so hoch, wie die
-- längste Antwort in ihrer Spaltenbreite braucht; kurze Antworten (Zahl, Wort) 8 mm. Ohne Breitenangabe in der Quelle richtet sich die
-- Spaltenbreite nach Text und Antwort, sonst würden gerade die leeren Spalten der Schülerfassung schmal.
local KURZE_ANTWORT = 12       -- Zeichen
local ZELLE_KURZ, ZELLE_RAND = 8, 2     -- mm; Rand: Innenabstand oben und unten
local function mit_loesung(blocks)
  local ja = false
  pandoc.Div(blocks):walk({ Span = function(x) if x.classes:includes('loesung') then ja = true end end })
  return ja
end
local function textlaenge(blocks)
  local laengste, wort = 0, 0
  for _, b in ipairs(blocks) do
    if b.content and (b.t == 'Plain' or b.t == 'Para') then
      laengste = math.max(laengste, (schreiblaenge(b.content)))
      for w in pandoc.utils.stringify(b):gmatch('%S+') do wort = math.max(wort, utf8.len(w) or #w) end
    end
  end
  return laengste, wort
end
local function schreibzellen(t)
  if loesung or not FORMAT:match('html') then return nil end
  local reihen, offen = pandoc.List({}), false
  for _, k in ipairs(t.bodies) do reihen:extend(k.body) end
  for _, r in ipairs(reihen) do for _, z in ipairs(r.cells) do offen = offen or mit_loesung(z.contents) end end
  if not offen then return nil end
  -- Zeilenhöhen (mm) bei gegebenen Spaltenbreiten; 0: keine Antwort in der Zeile
  local function hoehen(breit)
    local aus, summe = {}, 0
    for k, r in ipairs(reihen) do
      aus[k] = 0
      for i, z in ipairs(r.cells) do
        if mit_loesung(z.contents) then
          local n = textlaenge(z.contents)
          local mm = n <= KURZE_ANTWORT and ZELLE_KURZ
            or math.max(2, karozeilen(z.contents, (z.col_span == 1 and #r.cells == #breit and breit[i]) or 1 / #r.cells)) * 5 + ZELLE_RAND
          aus[k] = math.max(aus[k], mm)
        end
      end
      summe = summe + aus[k]
    end
    return aus, summe
  end
  -- Spaltenbreiten nach Text und Antwort
  local rechnung, gewicht, mindest, gesamt, frei = {}, {}, {}, 0, 1
  for i = 1, #t.colspecs do gewicht[i], mindest[i] = 6, 0 end
  local alle = pandoc.List({})
  alle:extend(t.head.rows)
  alle:extend(reihen)
  for _, r in ipairs(alle) do
    if #r.cells == #t.colspecs then
      for i, z in ipairs(r.cells) do
        local n, w = textlaenge(z.contents)
        local antwort = mit_loesung(z.contents)
        gewicht[i] = math.max(gewicht[i], antwort and math.min(90, math.max(12, 1.6 * n)) or math.min(60, n))
        if not antwort then mindest[i] = math.max(mindest[i], (w + 3) / ZEICHEN_JE_ZEILE) end
      end
    end
  end
  for i = 1, #gewicht do gesamt = gesamt + gewicht[i]; frei = frei - mindest[i] end
  for i = 1, #gewicht do rechnung[i] = frei > 0 and mindest[i] + frei * gewicht[i] / gesamt or gewicht[i] / gesamt end
  local hoch, summe = hoehen(rechnung)
  -- Breiten aus der Quelle gelten nur, wenn sie gewählt sind („|---|---|“ macht Pandoc bei Zeilen über 72 Zeichen zu gleich breiten
  -- Spalten) und die Antworten darin nicht deutlich mehr Höhe brauchen als mit den berechneten.
  local breit, gewaehlt = {}, false
  for i, c in ipairs(t.colspecs) do
    breit[i] = c[2]
    if c[2] == nil then breit = nil; break end
    gewaehlt = gewaehlt or math.abs(c[2] - t.colspecs[1][2]) >= 0.01
  end
  local hoch_quelle, summe_quelle
  if breit and gewaehlt then hoch_quelle, summe_quelle = hoehen(breit) end
  if summe_quelle and summe_quelle <= 1.2 * summe then
    hoch = hoch_quelle
  else
    for i, c in ipairs(t.colspecs) do t.colspecs[i] = { c[1], rechnung[i] } end
  end
  local k = 0
  for _, koerper in ipairs(t.bodies) do
    for _, r in ipairs(koerper.body) do
      k = k + 1
      if hoch[k] > 0 then
        for _, z in ipairs(r.cells) do
          z.attr.attributes.style = ((z.attr.attributes.style or '') .. ';height:' .. hoch[k] .. 'mm'):gsub('^;', '')
          z.attr.attributes['data-berechnet'] = '1'
        end
      end
    end
  end
  return t
end

-- Meta zuerst (Lösungsschalter), dann Begleitblatt einbinden, Teile der individuellen Übung markieren, Spans/Divs, zuletzt Haupt- bzw. Ü-Blatt.
return {
  { Meta = Meta },
  { Pandoc = begleit_einbinden },
  { Blocks = schreibfelder },
  { Pandoc = Auftraege_untereinander },
  { Table = schreibzellen },
  { Pandoc = ue_markieren },
  { Pandoc = function(doc) zaehle_punkte(doc) end },
  { Div = Testkopf },
  { Span = Span, Div = Div, Figure = Figure, Math = Math },
  { Para = Tabellenunterschrift },
  { Inlines = Textpfeile },
  { Para = Schritte_untereinander, BulletList = Schrittlisten, OrderedList = Schrittlisten },
  { Inlines = Feste_Abstaende },
  { Inlines = Formeln_zusammenhalten },
  { Pandoc = ue_aufteilen },
}
