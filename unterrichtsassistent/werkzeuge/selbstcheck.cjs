// Aufgabenvorrat eines Blatts für die Übung nach Maß (tools/selbstcheck.py): je Ordner auftrag.json, schueler.html, loesung.html
//   -> vorrat.pdf und vorrat.json.
// Aufruf: node selbstcheck.cjs ORDNER [ORDNER …]
//
// vorrat.pdf hat bis zu fünf sehr hohe Seiten („Bahnen“): 0 Kopf und Kompetenzen, 1 Aufgaben ohne Tipps, 2 mit Tipps auf dem Kopf,
// 3 mit offenen Tipps, 4 Lösungen (2 und 3 nur, wenn es Tipps gibt; die Lösungen werden eine eigene PDF). vorrat.json nennt je Abschnitt (Aufgabe, gemeinsamer Text davor)
// die unteilbaren Stücke [oben, unten] in mm. Die Seite schneidet daraus im Browser A4-Seiten (site/templates/selbstcheck.html):
// kein Neusatz, darum sieht die Übung aus wie das Ü-Blatt, und ein Umbruch trifft nie eine Textzeile oder ein Bild.
function ladeModul(name) {
  try { return require(name); } catch (e) {
    const { createRequire } = require('module');
    return createRequire(require('path').join(process.env.UA_FACH || process.cwd(), 'package.json'))(name);
  }
}
const { chromium } = ladeModul('playwright');
const fs = require('fs'), path = require('path');
const MM = 96 / 25.4;

// Läuft im Browser: baut die Bahnen und misst sie
async function bauen({ a, loesung, MM }) {
  for (const sheet of document.styleSheets) {
    try { for (let i = sheet.cssRules.length - 1; i >= 0; i--) if (sheet.cssRules[i].type === CSSRule.PAGE_RULE) sheet.deleteRule(i); } catch (e) { /* fremdes Stylesheet */ }
  }
  const inhalt = doc => {
    const d = document.createElement('div');
    for (const e of [...doc.body.children]) if (!e.matches('header, h1.titel, script, style, .uebungskasten')) d.append(document.importNode(e, true));
    for (const e of d.querySelectorAll('.aufgabenkopf')) e.remove();
    return d;
  };
  const schueler = inhalt(document), loes = inhalt(new DOMParser().parseFromString(loesung, 'text/html'));
  const st = document.createElement('style');
  st.textContent = `html,body{margin:0;padding:0}.bahn{box-sizing:border-box;width:210mm;padding:5mm 17.5mm 0;break-before:page}.bahn:first-child{break-before:auto}.bahn *{break-before:auto!important;break-after:auto!important}
    .sc-teil{display:flow-root;padding-bottom:2mm}.sc-kopf{display:grid;grid-template-columns:1fr auto;align-items:end;border-bottom:1.2mm solid #D7263D;padding-bottom:2mm}
    .sc-kopf b{display:block;font-size:17pt;line-height:1.15;color:#14233A}.sc-kopf span{font-size:9.5pt;color:#3c4657}
    .sc-lz{border-bottom-color:#3D8B4F}
    .sc-punkt{display:grid;grid-template-columns:23mm 1fr;gap:4mm;font-size:10pt;line-height:1.3;align-items:start}
    .sc-punkt i{font:bold 9pt Arial,'Liberation Sans',sans-serif;text-align:center;border-radius:1.5mm;padding:1mm 0;border:.35mm solid #14233A;-webkit-print-color-adjust:exact;print-color-adjust:exact}
    .sc-punkt small{display:block;font-size:9pt;color:#3c4657}
    .ohne .tipp,.loesungsteil .tipp{display:none}.offen .tipptext{transform:none}`;
  document.head.append(st);
  document.body.textContent = '';
  const bahn = klasse => { const d = document.createElement('div'); d.className = 'bahn ' + klasse; document.body.append(d); return d; };
  const teil = (b, html) => { const d = document.createElement('div'); d.className = 'sc-teil'; d.innerHTML = html; b.append(d); return d; };
  const kopf = bahn('sc-start'), farben = ['#CDE7C6', '#FFE08A', '#F6C3B4'];
  const fest = { kopf: teil(kopf, `<div class="sc-kopf"><div><span>${a.kurs} · ${a.ab}</span><b>Deine Übung: ${a.titel}</b></div><span>Name: ____________________</span></div>`),
    loesung: teil(kopf, `<div class="sc-kopf sc-lz"><div><span>${a.kurs} · ${a.ab}</span><b>Lösung: ${a.titel}</b></div></div>`) };
  const punkte = a.punkte.map(p => a.stufen.map((s, i) => teil(kopf,
    `<div class="sc-punkt"><i style="background:${farben[i]}">${s}</i><div>${p.text}${i === 2 && p.lies ? `<small>${p.lies}</small>` : ''}</div></div>`)));
  const tipps = schueler.querySelector('.tipp') !== null;
  const bahnen = [kopf];
  for (const [klasse, quelle] of [['ohne', schueler], ...(tipps ? [['kopfueber', schueler], ['offen', schueler]] : []), ['loesungsteil', loes]]) {
    const b = bahn(klasse); b.append(...quelle.cloneNode(true).childNodes); bahnen.push(b);
  }

  // Eingesetzte Bilder laden erst jetzt: vorher sind sie 0 mm hoch, und alle Schnitte darunter lägen zu weit oben (Streifen in der PDF)
  await Promise.all([...document.images].map(i => i.decode().catch(() => { throw new Error('Bild lädt nicht: ' + (i.alt || i.src).slice(0, 80)); })));
  await document.fonts.ready;

  const nr = li => { const ol = li.parentElement; return (ol.start || 1) + [...ol.children].indexOf(li); };
  // Abschnitte in Lesereihenfolge: Aufgaben (li direkt in der Liste eines .aufgaben) und Gemeinsames davor
  const abschnitte = b => {
    const aus = [];
    const geh = (el, inAufgaben) => {
      for (const e of el.children) {
        if (inAufgaben && e.tagName === 'OL') for (const li of e.children) aus.push({ el: li, nr: nr(li) });
        else if (e.tagName === 'DIV' && (e.classList.contains('aufgaben') || (!e.className.trim() && e.querySelector('.aufgaben')) || e.querySelector(':scope > .aufgaben'))) geh(e, e.classList.contains('aufgaben'));
        else if (e.getBoundingClientRect().height > 1) aus.push({ el: e, nr: null });
      }
    };
    geh(b, false);
    return aus;
  };
  const ganz = '.tipp, .freiflaeche, .infokasten, .beispiel, .merkkasten, .wissenssicherung, .wortspeicher, .materialkasten, figure, tr, svg, img, .schreibzeilen, .loesung, .sc-kopf, .sc-punkt';
  const stuecke = (el, oben) => {
    const iv = [], lies = r => { if (r.height > 0.5 && r.width > 0.5) iv.push([r.top, r.bottom]); };
    const karos = [...el.querySelectorAll('.karo')].filter(k => k.querySelector('svg'));
    for (const e of [el, ...el.querySelectorAll(ganz)]) {
      if (e === el && !el.matches(ganz)) continue;
      if (e.closest('.karo') || (e.closest('svg') && e.tagName !== 'svg') || e.parentElement.closest('svg')) continue;
      const r = e.getBoundingClientRect();
      if (r.height < 180 * MM || e.matches('svg, img, tr')) lies(r);
    }
    const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), b = document.createRange(), zeilen = new Map();
    while (w.nextNode()) {
      const t = w.currentNode; if (!t.data.trim() || t.parentElement.closest('svg')) continue;
      b.selectNodeContents(t);
      // Absätze zusammenhalten (bis 8 Zeilen), sonst zeilenweise
      const p = t.parentElement.closest('p, li, td, th, h2, h3, h4, dt, dd') || t.parentElement;
      for (const r of b.getClientRects()) if (r.height) { const x = zeilen.get(p) || [Infinity, -Infinity, []]; x[0] = Math.min(x[0], r.top); x[1] = Math.max(x[1], r.bottom); x[2].push([r.top, r.bottom]); zeilen.set(p, x); }
    }
    for (const [p, [o, u, z]] of zeilen) { if (u - o < 45 * MM) iv.push([o, u]); else iv.push(...z); if (/^H\d$/.test(p.tagName)) iv.push([o, u + 14 * MM]); }
    const grenzen = [];
    for (const k of karos) {
      const r = k.querySelector('svg').getBoundingClientRect(), n = Math.round(r.height / (5 * MM)), h = r.height / n;
      const text = [...zeilen.values()].map(x => x[1]).filter(u => u <= r.top + 2);
      const davor = Math.max(...text, -Infinity), t = [...zeilen.values()].find(x => x[1] === davor);
      if (n <= 6) iv.push([t && r.top - davor < 40 ? t[0] : r.top, r.bottom + 1]);
      else { iv.push([t && r.top - davor < 40 ? t[0] : r.top, r.top + 3 * h]); for (let i = 3; i < n - 3; i++) iv.push([r.top + i * h, r.top + (i + 1) * h]); iv.push([r.bottom - 3 * h, r.bottom + 1]); }
    }
    if (karos.length) {      // Vorspann, Auftrag und Anfang des ersten Schreibfelds bleiben zusammen (bis 11 cm)
      const o = el.getBoundingClientRect().top, r = karos[0].querySelector('svg').getBoundingClientRect(), u = Math.min(r.bottom + 1, r.top + 15 * MM);
      if (u - o < 110 * MM) iv.push([o, u]);
    }
    for (const t of el.querySelectorAll('.tipp')) {       // Tipp bleibt beim Auftrag davor
      const r = t.getBoundingClientRect(), d = [...zeilen.values()].filter(x => x[1] <= r.top + 2 && r.top - x[1] < 40).map(x => x[0]);
      if (r.height && d.length) iv.push([Math.max(...d), r.bottom]);
    }
    for (const t of el.querySelectorAll('table')) {      // Auftrag, Kopf und erste Zeile bleiben zusammen
      const r = [...t.rows]; if (r.length > 1) { const o = r[0].getBoundingClientRect().top; const d = [...zeilen.values()].filter(x => x[1] <= o + 2 && o - x[1] < 40).map(x => x[0]); iv.push([Math.min(o, ...d), r[1].getBoundingClientRect().bottom]); }
    }
    iv.sort((x, y) => x[0] - y[0]);
    const aus = [];
    for (const [o, u] of iv) { const l = aus[aus.length - 1]; if (l && o < l[1] - 0.6) l[1] = Math.max(l[1], u); else aus.push([o, u]); }
    return aus.map(([o, u]) => [+((o - oben) / MM).toFixed(2), +((u - oben) / MM).toFixed(2)]);
  };
  const roh = document.body.textContent.match(/.{0,40}(:{3,}|\\ce\{|\\pu\{|\*\*).{0,40}/);     // nicht umgesetztes Markdown (z. B. falsche Einrückung)
  if (roh) return { roh: roh[0] };
  const lage = { bahnen: [], kopf: [], punkte: [] };
  const o0 = kopf.getBoundingClientRect().top;
  lage.kopf = stuecke(fest.kopf, o0); lage.loesungskopf = stuecke(fest.loesung, o0);
  lage.punkte = punkte.map(p => p.map(e => stuecke(e, o0)));
  for (const b of bahnen.slice(1)) lage.bahnen.push(abschnitte(b).map(x => ({ nr: x.nr, st: stuecke(x.el, b.getBoundingClientRect().top) })).filter(x => x.st.length));
  lage.tipps = tipps;
  lage.hoehe = Math.ceil(Math.max(...bahnen.map(b => b.getBoundingClientRect().height)) / MM) + 12;
  return lage;
}

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: Math.round(210 * MM), height: 1200 }, deviceScaleFactor: 4 });
  for (const o of process.argv.slice(2)) {
    const f = n => path.join(o, n);
    await page.goto('file://' + path.resolve(f('schueler.html')), { waitUntil: 'load' });
    await page.emulateMedia({ media: 'print' });
    const lage = await page.evaluate(bauen, { a: JSON.parse(fs.readFileSync(f('auftrag.json'), 'utf8')), loesung: fs.readFileSync(f('loesung.html'), 'utf8'), MM });
    if (lage.roh) throw new Error(`${o}: nicht umgesetztes Markdown in der Übung: „${lage.roh}“`);
    if (lage.hoehe > 5000) throw new Error(`${o}: Aufgabenvorrat zu lang (${lage.hoehe} mm)`);
    const pdf = await page.pdf({ width: '210mm', height: lage.hoehe + 'mm', printBackground: true, margin: { top: 0, right: 0, bottom: 0, left: 0 } });
    const n = (pdf.toString('latin1').match(/\/Type\s*\/Page(?![s\w])/g) || []).length;
    if (n !== lage.bahnen.length + 1) throw new Error(`${o}: ${n} Seiten statt ${lage.bahnen.length + 1}`);
    fs.writeFileSync(f('vorrat.pdf'), pdf);
    fs.writeFileSync(f('vorrat.json'), JSON.stringify(lage));
  }
  await browser.close();
})().catch(e => { console.error(e.message); process.exit(1); });
