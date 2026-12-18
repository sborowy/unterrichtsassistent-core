-- Öffentliche Fassung (tools/website.py --oeffentlich, tools/export.sh mit OEFFENTLICH=1):
-- entfernt interne Angaben, die im privaten Repo bleiben (Entscheidung der Lehrkraft 07.12.2026):
--  * Metadaten hinweis, info, herkunft (landen sonst z. B. in docProps/custom.xml der Word-Datei),
--  * Medien-Todos (::: medien-todo, noch nicht freigegebene Vorschläge),
--  * Herkunftsverweise <sammlung>/<id> im Text, z. B. [q1-boro/daf535daa44c] (Sammlungen: herkunft/*.yaml).
-- Läuft vor filter/arbeitsblatt.lua. Die Schlussprüfung (tools/oeffentlich.py) prüft das Ergebnis unabhängig.

local INTERN = { "hinweis", "info", "herkunft" }

-- Medien-Todos (docs/medien/medien-todo.md): Vorschläge sind noch nicht freigegeben und bleiben intern
function Div(el)
  if el.classes:includes("medien-todo") then return {} end
end

function Meta(m)
  for _, k in ipairs(INTERN) do m[k] = nil end
  return m
end

-- Verweis als ganzes Wort, optional in eckigen Klammern, mit nachfolgenden Satzzeichen
local function rest_ohne_verweis(s)
  local vor, nach = s:match("^(%(?)%[?[%w%-]+/%x%x%x%x%x%x+%]?([%.,;:%)]*)$")
  if vor then return vor .. nach end
  return nil
end

local function ohne_leerraum(out)
  if #out > 0 and (out[#out].t == "Space" or out[#out].t == "SoftBreak") then out:remove(#out) end
end

function Inlines(inl)
  local out = pandoc.List()
  for _, el in ipairs(inl) do
    local rest
    if el.t == "Str" then
      rest = rest_ohne_verweis(el.text)
    elseif el.t == "Code" and el.text:match("^[%w%-]+/%x%x%x%x%x%x+$") then
      rest = ""
    end
    if rest then
      ohne_leerraum(out)
      -- „…, Herkunft <Verweis>“: das Wort „Herkunft“ und das Komma davor gehen mit
      if #out > 0 and out[#out].t == "Str" and out[#out].text:match("^[Hh]erkunft:?$") then
        out:remove(#out); ohne_leerraum(out)
        if #out > 0 and out[#out].t == "Str" then out[#out] = pandoc.Str((out[#out].text:gsub(",$", ""))) end
      end
      if rest ~= "" then out:insert(pandoc.Str(rest)) end
    else
      out:insert(el)
    end
  end
  return out
end
