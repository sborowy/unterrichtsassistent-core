#!/usr/bin/env bash
# Export eines Arbeitsblatts in den Fassungen Schüler, Lösung und Lehrkraft als HTML und PDF (A4)
# (docs/datenformate.md, Abschnitt „Fassungen“).
# Aufruf aus dem Repo-Wurzelordner: tools/export.sh blaetter/<...>/AB04_Iodprobe.md [--png] [--docx]
# Ausgabe (Ordner per OUT=… änderbar, Standard export/). <Name> ist der Exportname: die Kennung des
# Blatts, dann der Rest des Dateinamens (AB04_Iodprobe.md im UV 8 -> QGK-UV08-AB04_Iodprobe); ohne
# ableitbare Kennung der Dateiname (docs/datenformate.md, Abschnitt 5):
#   <Name>.html|.pdf            Schülerfassung
#   <Name>_Loesung.html|.pdf    Lösung für die Lernenden (ohne ::: lehrkraft)
#   <Name>_Lehrkraft.html|.pdf  Lösung mit ::: lehrkraft – nur, wenn das Blatt einen solchen Block hat;
#                               sonst werden alte <Name>_Lehrkraft.* im Ausgabeordner gelöscht.
#   <Name-UE>…                  Ü-Blatt der individuellen Übung (Entscheidung der Lehrkraft 06.12.2026), nur wenn das Blatt eine hat:
#                               Exportname mit „-UE“ an der Kennung (QGK-UV01-AB03-UE_Protolysen_Uebung), Fassungen wie oben
#                               (Lehrkraft nur mit ::: lehrkraft in der individuellen Übung); sonst werden alte Dateien gelöscht.
#                               Das Hauptblatt zeigt an der Stelle einen Kasten mit dem Verweis (tools/individuelle_uebung.py).
# Mit --docx zusätzlich <Name>.docx, <Name>_Loesung.docx, <Name>_Lehrkraft.docx (wie tools/dokumente.py;
# Zeitstempel SOURCE_DATE_EPOCH, Standard 0).
# Layout: Trägt der YAML-Kopf `layout: <name>` (z. B. klausur_oberstufe aus tools/klausur_bauen.py), gelten die Vorlage
# styles/<name>.html und zusätzlich styles/<name>.css; Word bekommt ein Referenzdokument aus tools/layout.py
# (docs/datenformate.md, Abschnitt 9). Ohne layout bleibt alles wie bisher.
# MAX_SEITEN=n: Exit 1 (nach allen Fassungen), wenn eine Fassung mehr als n Seiten hat.
# Deterministisch, ohne KI. Benötigt: pandoc, node + playwright (Chromium), für --png pdftoppm, für --docx mit SVG-Abbildungen
# rsvg-convert (PNG-Ersatzbild neben dem SVG; ohne rsvg-convert nur das SVG, mit Warnung von Pandoc).
set -euo pipefail
# Kern (Paket unterrichtsassistent): Filter, Vorlagen, Werkzeuge; Aufruf im Fach-Repo (Arbeitsverzeichnis = Repo-Wurzel)
kern=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
w="$kern/werkzeuge"
export UA_FACH="${UA_FACH:-$(pwd)}"
# Node findet playwright im Fach-Repo (node_modules), auch wenn das Paket woanders liegt
export NODE_PATH="$UA_FACH/node_modules${NODE_PATH:+:$NODE_PATH}"
src="$1"; png=""; docx=""
for a in "${@:2}"; do
  case "$a" in
    --png) png=--png ;;
    --docx) docx=--docx ;;
    *) echo "Unbekannte Option: $a" >&2; exit 2 ;;
  esac
done
# aufgelöster Quelltext: bei automatisch nummerierten UV `ab:` und die Platzhalter {{ab:ID}} gesetzt (tools/ab_nummern.py), sonst die Datei selbst
qsrc=$(python3 "$w/ab_nummern.py" --quelle "$src")
dir=$(dirname "$src")
out_dir="${OUT:-export}"
mkdir -p "$out_dir"
# layout: aus dem YAML-Kopf (erste Zeile ---, bis zum nächsten ---)
layout=$(awk 'NR==1 && $0!="---"{exit} NR>1 && $0=="---"{exit} NR>1 && /^layout:/{sub(/^layout:[ \t]*/,""); gsub(/["\047 \t]/,""); print; exit}' "$src")
# OEFFENTLICH=1 (tools/website.py --oeffentlich): interne Herkunftsangaben entfernen (filter/oeffentlich.lua)
oeff=()
[ "${OEFFENTLICH:-}" = 1 ] && oeff=(--lua-filter "$kern/filter/oeffentlich.lua")
# Fachfilter aus fach.yaml (tools/fach.py, z. B. filter/mhchem.lua), laufen vor filter/arbeitsblatt.lua
ff=()
while IFS= read -r f; do [ -n "$f" ] && ff+=(--lua-filter "$f"); done < <(python3 "$w/fach.py" --filter)
vorlage="$kern/styles/arbeitsblatt.html"
css=(--css "$kern/styles/arbeitsblatt.css")
# Fach-Stylesheets aus fach.yaml (tools/fach.py, z. B. styles/arbeitsblatt-informatik.css), nach dem Kern-Stylesheet
while IFS= read -r f; do [ -n "$f" ] && css+=(--css "$UA_FACH/$f"); done < <(python3 "$w/fach.py" --stil)
referenz=()
if [ -n "$layout" ]; then
  if [[ ! "$layout" =~ ^[a-z0-9_]+$ ]] || [ ! -f "$kern/styles/$layout.html" ] || [ ! -f "$kern/styles/$layout.css" ]; then
    echo "Unbekanntes layout: $layout (erwartet styles/<layout>.html und .css)" >&2; exit 2
  fi
  vorlage="$kern/styles/$layout.html"
  css+=(--css "$kern/styles/$layout.css")
  if [ "$docx" = --docx ]; then
    tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
    python3 "$w/layout.py" --referenz-docx "$src" "$tmp/referenz.docx"
    referenz=(--reference-doc "$tmp/referenz.docx")
  fi
fi
# Teile (Hauptblatt, Ü-Blatt der individuellen Übung) mit Exportname, Metadaten für den Filter und Fassungen
# (tools/individuelle_uebung.py --plan; Lehrkraft nur mit ::: lehrkraft bzw. dem ToDo, gleiche Regel wie tools/dokumente.py)
zu_lang=0
mapfile -t teile < <(python3 "$w/individuelle_uebung.py" --plan "$src")
[ "${#teile[@]}" -eq 2 ] || { echo "individuelle_uebung.py --plan: unerwartete Ausgabe" >&2; exit 1; }
for zeile in "${teile[@]}"; do
  read -r teil name meta fassungen_teil <<<"$zeile"
  read -r -a fassungen <<<"${fassungen_teil:-}"
  if [ "${#fassungen[@]}" -eq 0 ]; then
    # Teil gibt es nicht (Blatt ohne individuelle Übung): alte Dateien entfernen
    for z in "" _Loesung _Lehrkraft; do rm -f "$out_dir/${name}${z}".* "$out_dir/${name}${z}"-*.png; done
    continue
  fi
  if [[ " ${fassungen[*]} " != *" lehrkraft "* ]]; then
    rm -f "$out_dir/${name}_Lehrkraft".* "$out_dir/${name}_Lehrkraft"-*.png
  fi
  for fassung in "${fassungen[@]}"; do
    out="$out_dir/$name"
    case "$fassung" in
      loesung) out="${out}_Loesung" ;;
      lehrkraft) out="${out}_Lehrkraft" ;;
    esac
    extra=(-M "fassung=$fassung" -M "blatt_teil=$teil" --metadata-file "$meta")
    pandoc "$qsrc" --from markdown --to html5 \
      "${oeff[@]}" "${ff[@]}" --lua-filter "$kern/filter/arbeitsblatt.lua" "${extra[@]}" \
      --template "$vorlage" "${css[@]}" \
      --metadata pagetitle="$name" --mathml --embed-resources --resource-path "$dir:$kern/styles:." \
      -o "$out.html"
    node "$w/html2pdf.cjs" "$out.html" "$out.pdf"
    if [ "$png" = --png ]; then rm -f "$out"-*.png; pdftoppm -r 70 -png "$out.pdf" "$out"; fi
    if [ "$docx" = --docx ]; then
      command -v rsvg-convert >/dev/null || { echo "rsvg-convert fehlt (Paket librsvg2-bin): nötig für SVG-Abbildungen in Word" >&2; exit 1; }
      SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-0}" pandoc "$qsrc" --from markdown --to docx \
        "${oeff[@]}" "${ff[@]}" --lua-filter "$kern/filter/arbeitsblatt.lua" "${extra[@]}" "${referenz[@]}" \
        --resource-path "$dir:$kern/styles:." -o "$out.docx"
      echo "OK $out.docx"
    fi
    seiten=$(pdfinfo "$out.pdf" | awk '/Pages/{print $2}')
    echo "OK $out.html, $out.pdf ($seiten S.)"
    if [ -n "${MAX_SEITEN:-}" ] && [ "$seiten" -gt "$MAX_SEITEN" ]; then
      echo "WARNUNG: $out.pdf hat $seiten Seiten, erlaubt sind $MAX_SEITEN." >&2; zu_lang=1
    fi
  done
done
exit $zu_lang
