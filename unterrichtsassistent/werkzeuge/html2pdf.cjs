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
// Leerraum begrenzen (Lehrkraft 26.12.2026, Versuch), nur mit berechneten Feldern (data-berechnet, filter/arbeitsblatt.lua), vorab in
// derselben Nachbildung der Seiten gerechnet (satz):
//   1. Endet das Blatt (oder der Teil vor einem begründeten Umbruch) mit einer weniger als halb gefüllten Seite, werden Karofelder und Tabellenzeilen um den kleinsten der Anteile
//      STAUCHEN (höchstens 20 %) kürzer, auf ganze Karozeilen aufgerundet und nie unter 3 Zeilen, wenn dadurch eine Seite wegfällt.
//   2. Bleiben auf einer Seite mehr als LEER_MAX (25 %) frei, rückt der Inhalt der nächsten auf: Das erste Karofeld dort wird geteilt
//      (mindestens TEIL_MIN Zeilen je Teil), ein zusammengehaltener Kasten oder eine Aufgabe am Seitenanfang darf umbrechen, oder die
//      Felder davor werden bis zu 20 % kürzer, oder die Abstände zwischen den Blöcken der Seite werden bis zu einem Viertel enger. Abbildungen, Tabellenzeilen, Absätze und Freiflächen bleiben ganz. Nicht vor begründeten Umbrüchen
//      (.neueseite) und nicht auf der letzten Seite. Was nicht teilbar ist (Bild, Freifläche), kann eine Lücke lassen;
//      tools/pruefe_leerraum.py nennt die Stellen.
// Von Hand gesetzte Felder (zeilen=) bleiben unverändert.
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
const STAUCHEN = [0.05, 0.1, 0.15, 0.2];  // Anteile, um die berechnete Felder kürzer werden dürfen (kleinster passender)
const LETZTE_SEITE_MIN = 0.5; // darunter wird versucht, die letzte Seite einzusparen
const LEER_MAX = 0.25;       // höchstens dieser Anteil einer Seite bleibt frei
const ABSTAND_MIN = 0.75;    // Abstände zwischen Blöcken höchstens um ein Viertel enger
const TEIL_MIN = 3;          // Karozeilen je Teil eines geteilten Feldes
const RESERVE = 1.5;         // mm, die am Seitenende frei bleiben

// Läuft im Browser: Hilfen für satz, messen und verlaengern (window.UA)
function hilfen({ MM, SEITE_INNEN, ERSTE_SEITE_PLUS, ABSTAND_MIN }) {
  const hoehe = SEITE_INNEN * MM, breite = 175 * MM, luecke = 20 * MM;
  // Seiten als Spalten nachbilden; erzwungene Seitenumbrüche (break-before/after: page) wirken als Spaltenumbruch
  const einwickeln = () => {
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
    st.textContent = regeln + `#karo-emulation{width:${breite}px;height:${hoehe}px;column-width:${breite}px;column-gap:${luecke}px;` +
      'column-fill:auto;margin:0;padding:0;overflow:visible}' +
      `#karo-emulation>:first-child{margin-bottom:-${ERSTE_SEITE_PLUS}mm !important}`;
    document.head.appendChild(st);
    while (document.body.firstChild) wrap.appendChild(document.body.firstChild);
    document.body.appendChild(wrap);
    return wrap;
  };
  const zeilen = k => Math.round(k.querySelector('svg').getAttribute('viewBox').split(' ').map(Number)[3] / 5);
  // Raster eines Karofelds auf n Zeilen setzen (wie karo_svg in filter/arbeitsblatt.lua)
  const raster = (k, n) => {
    const svg = k.querySelector('svg'), w = Math.round(Number(svg.getAttribute('viewBox').split(' ')[2]) - 0.2);
    let d = '';
    for (let x = 0; x <= w; x += 5) d += `M${x} 0V${n * 5}`;
    for (let y = 0; y <= n * 5; y += 5) d += `M0 ${y}H${w}`;
    svg.querySelector('path').setAttribute('d', d);
    svg.setAttribute('viewBox', `-0.1 -0.1 ${w + 0.2} ${n * 5 + 0.2}`);
    svg.setAttribute('height', (n * 5 + 0.2).toFixed(1) + 'mm');
  };
  // Stand herstellen: zeilen = {Nummer: Zeilen}, teile = {Nummer: Zeilen des ersten Teils}, offen = {Nummer des Blocks: 1}, eng = {Nummer des Elements: 1}, tabellen = {Nummer der Zelle: Höhe in mm}
  const karos = [...document.querySelectorAll('.karo')], zellen = [...document.querySelectorAll('td[data-berechnet]')];
  const urzeilen = karos.map(k => (k.querySelector('svg') ? zeilen(k) : 0)), urhoehe = zellen.map(z => parseFloat(z.style.height));
  // Blöcke, die zusammengehalten werden, aber umbrechen dürfen, wenn sonst zu viel frei bleibt (Freigabe über stand.offen)
  const bloecke = [...document.querySelectorAll('div, section, ol, ul, table, blockquote')].filter(e =>
    /avoid/.test(getComputedStyle(e).breakInside) && !e.closest('figure, svg, .karo, .freiflaeche, .uebungskasten, .selbstcheck'));
  // Abstände zwischen den Blöcken einer Seite dürfen etwas enger werden, wenn ein unteilbarer Block nur um wenige Millimeter nicht passt
  const abstaende = [...document.querySelectorAll('p, div, ul, ol, table, figure, h1, h2, h3, h4')].filter(e => !e.closest('figure figure, svg, .karo'))
    .map(e => { const c = getComputedStyle(e); return [e, parseFloat(c.marginTop) || 0, parseFloat(c.marginBottom) || 0]; });
  const setze = stand => {
    abstaende.forEach(([e, o, u], i) => {
      const k = stand.eng[i];
      if (o > 0) e.style.marginTop = k ? o * ABSTAND_MIN + 'px' : '';
      if (u > 0) e.style.marginBottom = k ? u * ABSTAND_MIN + 'px' : '';
    });
    bloecke.forEach((e, i) => { if (stand.offen[i]) e.style.setProperty('break-inside', 'auto', 'important'); else e.style.breakInside = ''; });
    for (const t of document.querySelectorAll('.karo.fortsetzung')) t.remove();
    for (const e of document.querySelectorAll('[data-teilbar]')) { e.style.breakInside = ''; e.removeAttribute('data-teilbar'); }
    karos.forEach((k, i) => {
      if (!k.hasAttribute('data-berechnet') || !urzeilen[i]) return;
      const n = stand.zeilen[i] || urzeilen[i], t = stand.teile[i];
      if (t) {
        const zwei = k.cloneNode(true);
        zwei.classList.add('fortsetzung');
        zwei.style.marginTop = '0'; k.style.marginBottom = '0';
        raster(k, t); raster(zwei, n - t);
        k.after(zwei);
        for (let e = k.parentElement; e && e !== document.body && e.id !== 'karo-emulation'; e = e.parentElement) {
          e.style.setProperty('break-inside', 'auto', 'important'); e.setAttribute('data-teilbar', '');
        }
      } else { k.style.marginBottom = ''; if (zeilen(k) !== n) raster(k, n); }
    });
    zellen.forEach((z, i) => { z.style.height = (stand.tabellen[i] || urhoehe[i]).toFixed(1) + 'mm'; });
  };
  window.UA = { einwickeln, setze, bloecke, abstaende, karos, zellen, urzeilen, urhoehe, hoehe, breite, luecke };
}

// Läuft im Browser: sucht den Stand (Feldhöhen, geteilte Felder) mit wenig Leerraum; Regeln 1 und 2 oben
function satz({ MM, RESERVE, STAUCHEN, LETZTE_SEITE_MIN, LEER_MAX, TEIL_MIN }) {
  const U = window.UA, wrap = U.einwickeln();
  const messe = () => {
    const w0 = wrap.getBoundingClientRect(), seiten = [];
    const spalte = r => Math.floor((r.left - w0.left + 1) / (U.breite + U.luecke));
    const s = i => { while (seiten.length <= i) seiten.push({ unten: 0, oben: Infinity, fest: false, felder: [] }); return seiten[i]; };
    const zaehle = r => {
      if (!r.height || !r.width) return;
      const x = s(spalte(r));
      x.unten = Math.max(x.unten, r.bottom - w0.top); x.oben = Math.min(x.oben, r.top - w0.top);
    };
    // Textzeilen statt Absatzkästen: Rückt der Rest eines Absatzes auf die nächste Seite, reicht sein Kasten trotzdem bis zum Seitenende
    const texte = document.createTreeWalker(wrap, NodeFilter.SHOW_TEXT), bereich = document.createRange();
    while (texte.nextNode()) {
      const t = texte.currentNode;
      if (!t.data.trim() || t.parentElement.closest('svg, style, script')) continue;
      bereich.selectNodeContents(t);
      for (const r of bereich.getClientRects()) zaehle(r);
    }
    for (const e of wrap.querySelectorAll('svg, img, .freiflaeche, tr')) {
      if (!e.parentElement.closest('svg')) for (const r of e.getClientRects()) zaehle(r);
    }
    for (const e of wrap.querySelectorAll('.neueseite')) {
      const r = e.getBoundingClientRect();
      const i = spalte(r);
      if (seiten[i]) seiten[i].fest = seiten[i].fest || r.top - w0.top < 40;
    }
    U.karos.forEach((k, i) => {
      const r = k.getBoundingClientRect();
      if (r.height && seiten[spalte(r)]) seiten[spalte(r)].felder.push({ i, oben: r.top - w0.top });
    });
    return seiten;
  };
  const kopie = a => JSON.parse(JSON.stringify(a));
  const stauchen = (stand, anteil, nur) => {
    U.karos.forEach((k, i) => {
      if (!k.hasAttribute('data-berechnet') || !U.urzeilen[i] || (nur && !nur.has(i))) return;
      stand.zeilen[i] = Math.min(stand.zeilen[i] || U.urzeilen[i], Math.max(Math.min(3, U.urzeilen[i]), Math.ceil(U.urzeilen[i] * (1 - anteil) - 1e-9)));
    });
    if (!nur) U.zellen.forEach((z, i) => { stand.tabellen[i] = Math.min(U.urhoehe[i], Math.max(8, U.urhoehe[i] * (1 - anteil))); });
    return stand;
  };
  const leer = x => 1 - x.unten / U.hoehe;
  const lauf = stand => { U.setze(stand); return messe(); };
  // Regel 2: Lücken von vorn nach hinten schließen
  const aufruecken = stand => {
    let seiten = lauf(stand);
    for (let p = 0; p < seiten.length - 1; p++) {
      if (leer(seiten[p]) <= LEER_MAX || seiten[p + 1].fest) continue;
      const vorher = leer(seiten[p]), frei = U.hoehe - seiten[p].unten - RESERVE * MM;
      let gut = null;
      // nimmt den Stand v, wenn er die Lücke schließt; sonst merkt er sich die deutlichste Verbesserung
      const probe = v => {
        const s = lauf(v);
        if (s.length > seiten.length || !s[p]) return false;
        const l = leer(s[p]);
        if (l < vorher - 0.1 && (!gut || l < gut[2] - 0.02)) gut = [v, s, l];
        return l <= LEER_MAX;
      };
      let zu = false;
      const erstes = [...seiten[p + 1].felder].sort((a, b) => a.oben - b.oben)[0];
      if (erstes && U.karos[erstes.i].hasAttribute('data-berechnet') && !stand.teile[erstes.i]) {
        const n = stand.zeilen[erstes.i] || U.urzeilen[erstes.i];
        const passt = Math.floor((frei - (erstes.oben - seiten[p + 1].oben) - 4 * MM) / (5 * MM));
        for (let t = Math.min(passt, n - TEIL_MIN); !zu && t >= TEIL_MIN && t >= passt - 3; t--) {
          const v = kopie(stand); v.teile[erstes.i] = t;
          zu = probe(v);
        }
      }
      if (!zu) {
        lauf(stand);
        const w0 = wrap.getBoundingClientRect(), v = kopie(stand);
        const oben = U.bloecke.map((e, i) => [i, e.getClientRects()[0]]).filter(([i, r]) => r && r.height && !v.offen[i] &&
          Math.floor((r.left - w0.left + 1) / (U.breite + U.luecke)) === p + 1 && r.top - w0.top - seiten[p + 1].oben < 0.3 * U.hoehe);
        for (const [i] of oben.slice(0, 5)) { v.offen[i] = 1; if ((zu = probe(kopie(v)))) break; }
      }
      if (!zu) {
        const nur = new Set(seiten[p].felder.map(f => f.i)); if (erstes) nur.add(erstes.i);
        for (const a of STAUCHEN) {
          const v = stauchen(kopie(stand), a, nur);
          for (const i of nur) if (v.teile[i]) v.zeilen[i] = stand.zeilen[i] || U.urzeilen[i];
          if ((zu = probe(v))) break;
        }
      }
      if (!zu) {
        lauf(stand);
        const w0 = wrap.getBoundingClientRect(), v = kopie(stand);
        U.abstaende.forEach(([e], i) => {
          const r = e.getClientRects()[0];
          if (r && Math.floor((r.left - w0.left + 1) / (U.breite + U.luecke)) === p) v.eng[i] = 1;
        });
        probe(v);
      }
      if (gut) [stand, seiten] = gut;
    }
    seiten = lauf(stand);
    return { stand, seiten };
  };
  const neu = () => ({ zeilen: {}, teile: {}, offen: {}, eng: {}, tabellen: {} });
  let basis = neu(), erg = aufruecken(basis);
  // Regel 1: letzte Seite einsparen, ebenso die letzte Seite vor einem begründeten Umbruch
  for (let p = 1; p < erg.seiten.length; p++) {
    const ende = p === erg.seiten.length - 1 || erg.seiten[p + 1].fest;
    if (!ende || erg.seiten[p].fest || 1 - leer(erg.seiten[p]) >= LETZTE_SEITE_MIN) continue;
    let a0 = p; while (a0 > 0 && !erg.seiten[a0].fest) a0--;
    const ganz = a0 === 0 && p === erg.seiten.length - 1;
    const nur = ganz ? null : new Set(erg.seiten.slice(a0, p + 1).flatMap(x => x.felder.map(f => f.i)));
    for (const a of STAUCHEN) {
      const b = stauchen(kopie(basis), a, nur), v = aufruecken(kopie(b));
      if (v.seiten.length < erg.seiten.length) { basis = b; erg = v; p--; break; }
    }
  }
  return { stand: erg.stand, leer: erg.seiten.map(x => +leer(x).toFixed(2)), fest: erg.seiten.map((x, i) => (x.fest ? i + 1 : 0)).filter(Boolean) };
}

// Läuft im Browser: bildet die Seitenumbrüche nach und liefert [{index, zeilen}] (index = Nummer des .karo)
function messen({ MM, RESERVE, DEHNEN, DEHNEN_MIN }) {
  const karos = [...document.querySelectorAll('.karo')];
  if (!karos.length) return [];
  const { hoehe, breite, luecke } = window.UA, wrap = window.UA.einwickeln();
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
  return erg;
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
  const masse = { MM, SEITE_INNEN, ERSTE_SEITE_PLUS, RESERVE, DEHNEN, DEHNEN_MIN, STAUCHEN, LETZTE_SEITE_MIN, LEER_MAX, TEIL_MIN, ABSTAND_MIN };
  // Seite frisch laden und den Stand herstellen
  const lade = async stand => {
    await page.goto(url, { waitUntil: 'load' });
    await page.evaluate(hilfen, masse);
    if (stand) await page.evaluate(s => window.UA.setze(s), stand);
  };
  let buf = await page.pdf(opt), stand = null;
  await page.evaluate(hilfen, masse);
  if (await page.evaluate(() => document.querySelector('.klausur-oberstufe, .testkopf') === null)) {  // Klausuren und Tests: Umbruch wie gesetzt
    const erg = await page.evaluate(satz, masse);
    if (['zeilen', 'teile', 'offen', 'eng', 'tabellen'].some(k => Object.keys(erg.stand[k]).length)) {
      await lade(erg.stand);
      const neu = await page.pdf(opt);
      if (seiten(neu) <= seiten(buf)) { buf = neu; stand = erg.stand; }
      else console.error(`Hinweis html2pdf: Satz mit weniger Leerraum für ${von} verworfen (Seitenzahl ${seiten(buf)} -> ${seiten(neu)})`);
    }
    if (process.env.KARO_DEBUG) console.error(von, JSON.stringify(erg));
  }
  await lade(stand);
  const plan = await page.evaluate(messen, masse);
  if (process.env.KARO_DEBUG) console.error(von, JSON.stringify({ plan }));
  if (plan.length) {
    await lade(stand);
    await page.evaluate(verlaengern, plan);
    const mit = await page.pdf(opt);
    if (seiten(mit) === seiten(buf)) buf = mit;
    else console.error(`Hinweis html2pdf: Karo-Verlängerung für ${von} verworfen (Seitenzahl ${seiten(buf)} -> ${seiten(mit)})`);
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
