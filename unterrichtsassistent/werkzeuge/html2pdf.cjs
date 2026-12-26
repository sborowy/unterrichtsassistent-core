// HTML -> PDF (A4) mit headless Chromium (Playwright).
// Aufruf: node tools/html2pdf.cjs in.html out.pdf [in2.html out2.pdf ...]
// Mehrere Paare in einem Browserstart (schneller für die Website).
// Chromium statt WeasyPrint, weil WeasyPrint keine MathML-Formeln darstellt.
//
// Karo-Schreibfelder auffüllen (docs/formatspezifikation.md, 4.14): Endet eine Aufgabe mit einem
// Karo-Schreibfeld (.karo als letztes Element) und beginnt die nächste Einheit auf der folgenden Seite
// (Aufgabe darf nicht umbrechen, Umbruch davor), wird das Feld um ganze 5-mm-Zeilen bis zum Seitenende
// verlängert. Nur .karo, nie Freiflächen. Die Seitenumbrüche werden vorab mit der Mehrspalten-Layout-Engine
// von Chromium nachgebildet (eine Spalte = eine Seite); zur Sicherheit gilt die verlängerte Fassung nur,
// wenn das PDF danach dieselbe Seitenzahl hat wie ohne Verlängerung. Höchstens um die Hälfte des Feldes, mindestens aber
// um DEHNEN_MIN Zeilen: Ein Feld über die ganze Seite für einen Satz lässt eine viel zu lange Antwort erwarten.
//
// Fast leere letzte Seite vermeiden: Steht auf der letzten Seite weniger als LETZTE_SEITE_MIN ihrer Höhe, werden alle berechneten
// Karofelder und Tabellenzeilen (data-berechnet, filter/arbeitsblatt.lua) um höchstens STAUCHEN kürzer gesetzt, nie unter 3 Zeilen; es gilt nur,
// wenn dadurch eine Seite wegfällt. Von Hand gesetzte Felder (zeilen=) bleiben unverändert.
//
// Kopf- und Fußzeile je Seite (Layout klausur_oberstufe, styles/klausur_oberstufe.html): Enthält das Dokument
// <template id="druck-kopf"> bzw. <template id="druck-fuss">, wird ihr Inhalt als Kopf- bzw. Fußzeile jeder PDF-Seite
// gedruckt (Chromium; <span class="pageNumber"> und <span class="totalPages"> zählen die Seiten). Ohne diese
// Elemente bleibt der Export unverändert.
// playwright aus dem Fach-Repo (node_modules), auch wenn der Kern als Paket woanders liegt (UA_FACH, sonst Arbeitsverzeichnis)
function ladeModul(name) {
  try { return require(name); } catch (e) {
    const { createRequire } = require('module');
    return createRequire(require('path').join(process.env.UA_FACH || process.cwd(), 'package.json'))(name);
  }
}
const { chromium } = ladeModul('playwright');
const path = require('path');

const MM = 96 / 25.4;        // CSS-Pixel je Millimeter
const SEITE_INNEN = 267;     // Höhe des Satzspiegels in mm (A4 297 mm, @page margin 15 mm oben und unten)
const ERSTE_SEITE_PLUS = 5.2; // Seite 1: Rand oben 9,8 statt 15 mm
const DEHNEN = 0.5, DEHNEN_MIN = 4;  // Verlängerung höchstens um diesen Anteil bzw. um so viele Zeilen
const STAUCHEN = 0.15;       // berechnete Felder höchstens um diesen Anteil kürzer
const LETZTE_SEITE_MIN = 0.25; // darunter gilt die letzte Seite als fast leer
const RESERVE = 1.5;         // mm, die am Seitenende frei bleiben

// Läuft im Browser: bildet die Seitenumbrüche nach und liefert [{index, zeilen}] (index = Nummer des .karo)
function messen({ MM, SEITE_INNEN, ERSTE_SEITE_PLUS, RESERVE, DEHNEN, DEHNEN_MIN }) {
  const karos = [...document.querySelectorAll('.karo')];
  if (!karos.length) return { plan: [], letzte: 1 };
  const hoehe = SEITE_INNEN * MM;
  const breite = 175 * MM, luecke = 20 * MM;
  // Erzwungene Seitenumbrüche (break-before/after: page) wirken in Spalten als Spaltenumbruch
  const st = document.createElement('style');
  let regeln = '';
  for (const sheet of document.styleSheets) {
    let rs; try { rs = sheet.cssRules; } catch (e) { continue; }
    for (const r of rs) {
      if (!r.style || !r.selectorText) continue;
      if (/^(page|always)$/.test(r.style.breakBefore)) regeln += `${r.selectorText}{break-before:column !important}`;
      if (/^(page|always)$/.test(r.style.breakAfter)) regeln += `${r.selectorText}{break-after:column !important}`;
    }
  }
  const wrap = document.createElement('div');
  wrap.id = 'karo-emulation';
  regeln += `#karo-emulation{width:${breite}px;height:${hoehe}px;column-width:${breite}px;column-gap:${luecke}px;` +
    'column-fill:auto;margin:0;padding:0;overflow:visible}' +
    `#karo-emulation>:first-child{margin-bottom:-${ERSTE_SEITE_PLUS}mm !important}`;
  st.textContent = regeln;
  document.head.appendChild(st);
  const body = document.body;
  while (body.firstChild) wrap.appendChild(body.firstChild);
  body.appendChild(wrap);
  const w0 = wrap.getBoundingClientRect();
  const spalte = r => Math.floor((r.left - w0.left + 1) / (breite + luecke));
  const erg = [];
  const alle = [...wrap.querySelectorAll('*')];
  karos.forEach((k, index) => {
    if (k.parentElement.lastElementChild !== k) return;          // Karo muss die Aufgabe abschließen
    const r = k.getBoundingClientRect();
    if (r.height === 0) return;
    const sp = spalte(r);
    // nächste Einheit nach dem Feld (nicht in k, nicht Vorfahre von k)
    let nach = null;
    for (let i = alle.indexOf(k) + 1; i < alle.length; i++) {
      const e = alle[i];
      if (k.contains(e) || e.contains(k)) continue;
      if (e.getBoundingClientRect().height === 0) continue;
      nach = e; break;
    }
    if (!nach || spalte(nach.getBoundingClientRect()) <= sp) return;   // nächste Einheit steht auf derselben Seite
    const frei = w0.top + hoehe - r.bottom - RESERVE * MM;
    const eigene = Math.round(r.height / (5 * MM));
    const zeilen = Math.min(Math.floor(frei / (5 * MM)), Math.max(DEHNEN_MIN, Math.round(eigene * DEHNEN)));
    if (window.__karoDebug) console.log('karo', index, 'spalte', sp, 'frei(mm)', (frei / MM).toFixed(1));
    if (zeilen >= 1) erg.push({ index, zeilen });
  });
  // Füllstand der letzten Seite: Unterkante des untersten Elements in der letzten Spalte
  let letzteSpalte = 0, unten = 0;
  for (const e of alle) {
    if (e.closest('svg') && e.tagName.toLowerCase() !== 'svg') continue;
    for (const r of e.getClientRects()) {
      if (!r.height) continue;
      const sp = spalte(r);
      if (sp > letzteSpalte) { letzteSpalte = sp; unten = r.bottom; } else if (sp === letzteSpalte) unten = Math.max(unten, r.bottom);
    }
  }
  return { plan: erg, letzte: letzteSpalte ? (unten - w0.top) / hoehe : 1 };
}

// Läuft im Browser: kürzt die berechneten Karofelder um höchstens den Anteil; liefert, ob sich etwas geändert hat
function stauchen(anteil) {
  let geaendert = false;
  for (const k of document.querySelectorAll('.karo[data-berechnet]')) {
    const svg = k.querySelector('svg');
    if (!svg) continue;
    const [, , vw, vh] = svg.getAttribute('viewBox').split(' ').map(Number);
    const alt = Math.round(vh / 5), neu = Math.max(3, Math.ceil(alt * (1 - anteil))), w = Math.round(vw - 0.2);
    if (neu >= alt) continue;
    let d = '';
    for (let x = 0; x <= w; x += 5) d += `M${x} 0V${neu * 5}`;
    for (let y = 0; y <= neu * 5; y += 5) d += `M0 ${y}H${w}`;
    svg.querySelector('path').setAttribute('d', d);
    svg.setAttribute('viewBox', `-0.1 -0.1 ${w + 0.2} ${neu * 5 + 0.2}`);
    svg.setAttribute('height', (neu * 5 + 0.2).toFixed(1) + 'mm');
    geaendert = true;
  }
  // Zeilen von Tabellen zum Ausfüllen: ebenso, nie unter 8 mm
  for (const z of document.querySelectorAll('td[data-berechnet]')) {
    const alt = parseFloat(z.style.height), neu = Math.max(8, alt * (1 - anteil));
    if (neu < alt) { z.style.height = neu.toFixed(1) + 'mm'; geaendert = true; }
  }
  return geaendert;
}

// Läuft im Browser: verlängert das Karo-Raster (SVG vom Filter) um n Zeilen
function verlaengern(plan) {
  const karos = document.querySelectorAll('.karo');
  for (const { index, zeilen } of plan) {
    const svg = karos[index].querySelector('svg');
    if (!svg) continue;
    const p = svg.querySelector('path');
    const [, , vw, vh] = svg.getAttribute('viewBox').split(' ').map(Number);
    const alt = Math.round(vh - 0.2), neu = alt + zeilen * 5, w = Math.round(vw - 0.2);
    let d = p.getAttribute('d').replace(/V\d+/g, 'V' + neu);
    for (let y = alt + 5; y <= neu; y += 5) d += `M0 ${y}H${w}`;
    p.setAttribute('d', d);
    svg.setAttribute('viewBox', `-0.1 -0.1 ${w + 0.2} ${neu + 0.2}`);
    svg.setAttribute('height', (neu + 0.2).toFixed(1) + 'mm');
    svg.style.margin = '-0.1mm';
  }
}

const seiten = buf => (buf.toString('latin1').match(/\/Type\s*\/Page(?![s\w])/g) || []).length;

async function exportiere(page, von, nach) {
  const url = 'file://' + path.resolve(von);
  const opt = { preferCSSPageSize: true, printBackground: true };
  await page.goto(url, { waitUntil: 'load' });
  await page.emulateMedia({ media: 'print' });
  const [kopf, fuss] = await page.evaluate(() => ['druck-kopf', 'druck-fuss'].map(id => {
    const t = document.getElementById(id);
    return t ? t.innerHTML : null;
  }));
  if (kopf !== null || fuss !== null) {
    Object.assign(opt, { displayHeaderFooter: true, headerTemplate: kopf || '<span></span>', footerTemplate: fuss || '<span></span>' });
  }
  const masse = { MM, SEITE_INNEN, ERSTE_SEITE_PLUS, RESERVE, DEHNEN, DEHNEN_MIN };
  let { plan, letzte } = await page.evaluate(messen, masse);
  await page.goto(url, { waitUntil: 'load' });
  let ohne = await page.pdf(opt), gestaucht = false;
  if (letzte < LETZTE_SEITE_MIN && await page.evaluate(stauchen, STAUCHEN)) {
    const kurz = await page.pdf(opt);
    if (seiten(kurz) < seiten(ohne)) {
      ohne = kurz; gestaucht = true;
      ({ plan } = await page.evaluate(messen, masse));
    }
  }
  if (process.env.KARO_DEBUG) console.error(von, JSON.stringify({ plan, letzte, gestaucht }));
  let buf = ohne;
  if (plan.length) {
    await page.goto(url, { waitUntil: 'load' });
    if (gestaucht) await page.evaluate(stauchen, STAUCHEN);
    await page.evaluate(verlaengern, plan);
    const mit = await page.pdf(opt);
    if (seiten(mit) === seiten(ohne)) buf = mit;
    else console.error(`Hinweis html2pdf: Karo-Verlängerung für ${von} verworfen (Seitenzahl ${seiten(ohne)} -> ${seiten(mit)})`);
  }
  require('fs').writeFileSync(nach, buf);
}

(async () => {
  const args = process.argv.slice(2);
  if (args.length < 2 || args.length % 2) { console.error('Paare: in.html out.pdf'); process.exit(2); }
  const browser = await chromium.launch();
  const page = await browser.newPage();
  for (let i = 0; i < args.length; i += 2) {
    await exportiere(page, args[i], args[i + 1]);
  }
  await browser.close();
})();
