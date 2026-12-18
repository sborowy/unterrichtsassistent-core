--[[
lernszenario.lua – Arbeitsblatt als Textfassung für die Wissensdatei eines KI-Lernszenarios (Pandoc-Lua-Filter)

Läuft NACH filter/arbeitsblatt.lua mit -M fassung=loesung (ohne ::: lehrkraft, ohne Medien-Todos) und vor dem
Markdown-Writer (tools/lernszenario.py, docs/lernszenario.md):
  pandoc quelle.md -t gfm --lua-filter filter/arbeitsblatt.lua -M fassung=loesung --lua-filter filter/lernszenario.lua

- Lösungen (::: loesung, ::: erwartungshorizont, [..]{.loesung}, Lücken [..]{.luecke}, Inhalt gefüllter Freiflächen) werden in
  ⟦LÖSUNG … ⟧ eingeschlossen: Das Sprachmodell prüft damit Antworten und gibt sie nicht aus.
- Kästen bekommen ein fettes Stichwort (Leitfrage:, Merke:, Tipp:, …); Köpfe der Bausteine
  (… kopf) werden zu fetten Zeilen. Alle anderen Div- und Span-Hüllen entfallen, ihr Inhalt bleibt.
- Tabellen werden einzeilig (Zellen zu einer Zeile zusammengezogen, ohne Spaltenbreiten), damit sie als
  Pipe-Tabelle erscheinen; Spalten, die nur Ankreuzkästchen (☐) enthalten (Ampel des Kompetenzchecks), entfallen.
- Teilaufgaben mit Buchstaben (a), b) …) werden zu Absätzen „a) …“, weil Markdown nur Ziffern kennt.
- Gemeinsame Aufgaben (::: gemeinsam) bekommen ihre Nummern G1, G2 … als Text.
- Abbildungen werden zu „(Abbildung: Bildunterschrift ‹Pfad›)“; tools/lernszenario.py setzt statt ‹Pfad› die Beschriftungen
  eines SVG ein (die Datei enthält keine Bilder).
- Rohes HTML/LaTeX entfällt. Formeln bleiben als TeX ($\ce{…}$), das Sprachmodell liest sie.
Deterministisch, ohne KI.
]]

local STICHWORT = {
  leitfrage = 'Leitfrage', infokasten = 'Info', merkkasten = 'Merke', wortspeicher = nil,
  beispiel = nil, tipp = 'Tipp', wissenssicherung = nil, kompetenzcheck = nil, entsorgung = nil,
  qr = nil, versuch = 'Versuch',
}

local function hat(el, k) return el.classes and el.classes:includes(k) end

local function loesungsblock(inhalt)
  local erg = pandoc.List({ pandoc.Para({ pandoc.Str('⟦LÖSUNG'), pandoc.Space(), pandoc.Str('–'), pandoc.Space(),
    pandoc.Str('nur'), pandoc.Space(), pandoc.Str('zum'), pandoc.Space(), pandoc.Str('Prüfen,'), pandoc.Space(),
    pandoc.Str('nie'), pandoc.Space(), pandoc.Str('ausgeben:') }) })
  erg:extend(inhalt)
  erg:insert(pandoc.Para({ pandoc.Str('⟧') }))
  return erg
end

local function ist_kopf(el)
  for _, c in ipairs(el.classes) do
    if c:match('kopf$') then return true end
  end
  return false
end

local function fett_zeile(blocks)
  local inl = pandoc.utils.blocks_to_inlines(blocks, { pandoc.Space() })
  return pandoc.Para({ pandoc.Strong(inl) })
end

local function bildtext(el)
  -- „(Abbildung: Unterschrift ‹img/datei.svg›)“; tools/lernszenario.py ersetzt ‹…› durch die Beschriftungen im SVG
  local t = pandoc.utils.stringify(el.caption or el.content or {})
  local src = el.src or ''
  if t == '' then t = src:gsub('.*/', '') end
  return pandoc.Emph({ pandoc.Str('(Abbildung: ' .. t .. ' ‹' .. src .. '›)') })
end

local Div_
Div_ = function(el)
  if hat(el, 'loesung') or hat(el, 'erwartungshorizont') then
    -- Kopf „Erwartungshorizont“ o. ä. weglassen, Inhalt markieren
    local inhalt = pandoc.List()
    for _, b in ipairs(el.content) do
      if not (b.t == 'Div' and ist_kopf(b)) then inhalt:insert(b) end
    end
    return loesungsblock(inhalt)
  end
  if hat(el, 'gemeinsam') then
    -- Nummern G1, G2 … wie auf dem Blatt (filter/arbeitsblatt.lua setzt sie nur per CSS bzw. in Word)
    local erg = pandoc.List()
    for _, b in ipairs(el.content) do
      if b.t == 'OrderedList' then
        local nr = b.listAttributes.start or 1
        for _, item in ipairs(b.content) do
          local first = item[1]
          local marke = pandoc.Strong(pandoc.Inlines('G' .. nr .. '.'))
          if first and (first.t == 'Para' or first.t == 'Plain') then
            first.content:insert(1, pandoc.Space())
            first.content:insert(1, marke)
            erg:extend(item)
          else
            erg:insert(pandoc.Para({ marke }))
            erg:extend(item)
          end
          nr = nr + 1
        end
      else
        erg:insert(b)
      end
    end
    return erg
  end
  if hat(el, 'freiflaecheinhalt') then return loesungsblock(el.content) end
  if hat(el, 'geruest') then return {} end
  -- Beschreibung eines gezeichneten Bilds (Zeichenauftrag auf Englisch, im HTML verborgen): nicht in die Wissensdatei
  if hat(el, 'abbildung-beschreibung') or el.attributes.hidden then return {} end
  if ist_kopf(el) then
    local t = pandoc.utils.stringify(el)
    if t == '' then return {} end
    return fett_zeile(el.content)
  end
  local wort = nil
  for _, c in ipairs(el.classes) do
    if STICHWORT[c] then wort = STICHWORT[c] end
  end
  if wort then
    local erg = pandoc.List({ pandoc.Para({ pandoc.Strong({ pandoc.Str(wort .. ':') }) }) })
    erg:extend(el.content)
    return erg
  end
  return el.content
end

local function zelle_flach(zelle)
  local inl = pandoc.utils.blocks_to_inlines(zelle.contents, { pandoc.Space() })
  inl = inl:walk({ LineBreak = function() return pandoc.Space() end, SoftBreak = function() return pandoc.Space() end })
  zelle.contents = { pandoc.Plain(inl) }
  return zelle
end

local function Table_(tbl)
  local zeilen = pandoc.List()
  for _, r in ipairs(tbl.head.rows) do zeilen:insert(r) end
  for _, body in ipairs(tbl.bodies) do
    for _, r in ipairs(body.head) do zeilen:insert(r) end
    for _, r in ipairs(body.body) do zeilen:insert(r) end
  end
  for _, r in ipairs(tbl.foot.rows) do zeilen:insert(r) end
  -- Spalten nur mit ☐ (oder leer) im Rumpf entfallen
  local n = #tbl.colspecs
  local weg = {}
  for i = 1, n do
    local nur = true
    local irgendwas = false
    for _, body in ipairs(tbl.bodies) do
      for _, r in ipairs(body.body) do
        local c = r.cells[i]
        if c then
          local t = pandoc.utils.stringify(c.contents):gsub('%s', '')
          if t ~= '' then irgendwas = true end
          if t ~= '' and t:gsub('☐', '') ~= '' then nur = false end
        end
      end
    end
    weg[i] = nur and irgendwas
  end
  local function filtere(r)
    local neu = pandoc.List()
    for i, c in ipairs(r.cells) do
      if not weg[i] then neu:insert(zelle_flach(c)) end
    end
    r.cells = neu
  end
  for _, r in ipairs(zeilen) do filtere(r) end
  local specs = pandoc.List()
  for i, s in ipairs(tbl.colspecs) do
    if not weg[i] then specs:insert({ s[1], pandoc.ColWidthDefault }) end
  end
  tbl.colspecs = specs
  return tbl
end

-- Teilaufgaben a), b), c) (Liste mit Buchstaben): gfm kennt nur Ziffern und würde 1), 2) schreiben; die Lösungen sagen
-- aber „a)“. Darum werden die Punkte zu Absätzen mit dem Buchstaben davor.
local BUCHSTABEN = 'abcdefghijklmnopqrstuvwxyz'
local function OrderedList_(el)
  local stil = el.listAttributes.style
  if stil ~= 'LowerAlpha' and stil ~= 'UpperAlpha' then return nil end
  local erg = pandoc.List()
  local nr = el.listAttributes.start or 1
  for _, item in ipairs(el.content) do
    local b = BUCHSTABEN:sub(nr, nr)
    if stil == 'UpperAlpha' then b = b:upper() end
    local marke = pandoc.RawInline('gfm', b .. ')')   -- roh, sonst schreibt gfm „a\)“
    local first = item[1]
    if first and (first.t == 'Para' or first.t == 'Plain') then
      first.content:insert(1, pandoc.Space())
      first.content:insert(1, marke)
      erg:insert(pandoc.Para(first.content))
      for i = 2, #item do erg:insert(item[i]) end
    else
      erg:insert(pandoc.Para({ marke }))
      erg:extend(item)
    end
    nr = nr + 1
  end
  return erg
end

return {
  {
    -- erst Abbildungen und Rohformate (vor dem Auspacken der Hüllen)
    Figure = function(el) return pandoc.Para({ bildtext(el) }) end,
    Image = function(el)
      if (el.src or ''):match('qr_[%w]+%.svg$') then return {} end   -- QR-Code der individuellen Übung
      return bildtext(el)
    end,
    RawBlock = function() return {} end,
    RawInline = function() return {} end,
  },
  {
    Span = function(el)
      if hat(el, 'loesung') then
        local erg = pandoc.List({ pandoc.Str('⟦LÖSUNG:'), pandoc.Space() })
        erg:extend(el.content)
        erg:insert(pandoc.Str('⟧'))
        return erg
      end
      return el.content
    end,
    -- Lücke im Lückentext ([Wort]{.luecke}): in der Lösungsfassung unterstrichen (filter/arbeitsblatt.lua)
    Underline = function(el)
      local erg = pandoc.List({ pandoc.Str('⟦LÖSUNG:'), pandoc.Space() })
      erg:extend(el.content)
      erg:insert(pandoc.Str('⟧'))
      return erg
    end,
    Div = Div_,
  },
  { Table = Table_, OrderedList = OrderedList_ },
}
