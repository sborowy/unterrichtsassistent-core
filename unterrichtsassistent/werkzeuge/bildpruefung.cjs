// Misst eine SVG-Abbildung im Browser aus (für tools/bildauftrag.py pruefe): Texte mit Lage und Schriftgröße, abgeschnittene,
// überlappende und verdeckte Texte, Linien durch Text, Kontrast. Schreibt nur Messwerte (JSON); die Bewertung macht bildauftrag.py.
// Aufruf: node bildpruefung.cjs < auftrag.json   mit [{"svg": "a.svg", "png": "vorschau.png" oder null}, …]
// playwright aus dem Fach-Repo (node_modules), auch wenn der Kern als Paket woanders liegt (UA_FACH, sonst Arbeitsverzeichnis)
function ladeModul(name) {
  try { return require(name); } catch (e) {
    const { createRequire } = require('module');
    return createRequire(require('path').join(process.env.UA_FACH || process.cwd(), 'package.json'))(name);
  }
}
const { chromium } = ladeModul('playwright');
const fs = require('fs');

function messen() {
  const svg = document.querySelector('svg');
  const R = svg.getBoundingClientRect();
  const kurz = (s) => s.replace(/\s+/g, ' ').trim();
  const farbe = (s) => { const m = /rgba?\(([^)]+)\)/.exec(s || ''); if (!m) return null; const t = m[1].split(',').map(Number); return t.length > 3 && t[3] < 0.5 ? null : t.slice(0, 3); };
  const hell = (c) => { const l = c.map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * l[0] + 0.7152 * l[1] + 0.0722 * l[2]; };
  const kontrast = (a, b) => { const [x, y] = [hell(a), hell(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const sichtbar = (e) => { const s = getComputedStyle(e); return s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > 0.05; };
  const texte = [];
  for (const t of svg.querySelectorAll('text')) {
    if (!kurz(t.textContent) || !sichtbar(t) || t.closest('[aria-hidden="true"]')) continue;   // aria-hidden: Schmuck, z. B. Farbrand
    const m = t.getScreenCTM();
    const skala = Math.sqrt(Math.abs(m.a * m.d - m.b * m.c));
    const b = t.getBoundingClientRect();
    // Kasten der Buchstaben statt der Zeile: oben und unten Luft abziehen (nur bei waagerechtem Text)
    const gedreht = Math.abs(m.b) > 0.01;
    const fs0 = parseFloat(getComputedStyle(t).fontSize) * skala;
    const luft = gedreht ? 0 : Math.min(b.height * 0.2, fs0 * 0.24);
    const klein = Math.min(fs0, ...[...t.querySelectorAll('tspan')].filter((x) => kurz(x.textContent)).map((x) => parseFloat(getComputedStyle(x).fontSize) * skala));
    texte.push({ e: t, text: kurz(t.textContent), px: fs0, pxKlein: klein, gedreht, x: b.left - R.left, y: b.top - R.top + luft, w: b.width, h: b.height - 2 * luft });
  }
  const aus = { breite: R.width, hoehe: R.height, texte: [], abgeschnitten: [], ueberlappt: [], verdeckt: [], linie: [], kontrast: [],
    fremd: [...svg.querySelectorAll('image, foreignObject')].map((e) => e.tagName).concat([...svg.querySelectorAll('[href]')].map((e) => e.getAttribute('href')).filter((h) => !h.startsWith('#'))) };
  for (const t of texte) {
    const tol = 1;
    if (t.x < -tol || t.y < -tol || t.x + t.w > R.width + tol || t.y + t.h > R.height + tol) aus.abgeschnitten.push(t.text);
  }
  for (let i = 0; i < texte.length; i++) for (let j = i + 1; j < texte.length; j++) {
    const a = texte[i], b = texte[j];
    if (a.gedreht || b.gedreht) continue;
    const dx = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x), dy = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
    if (dx > 1.5 && dy > 1.5 && dx * dy > 0.08 * Math.min(a.w * a.h, b.w * b.h)) aus.ueberlappt.push([a.text, b.text]);
  }
  for (const t of texte) {
    const punkte = [0.15, 0.5, 0.85].map((q) => [R.left + t.x + q * t.w, R.top + t.y + 0.5 * t.h]);
    let zu = 0, schlecht = null;
    for (const [x, y] of punkte) {
      const stapel = document.elementsFromPoint(x, y).filter((e) => svg.contains(e) && e !== svg);
      const i = stapel.findIndex((e) => e === t.e || t.e.contains(e));
      if (i < 0) continue;
      if (stapel.slice(0, i).some((e) => { const s = getComputedStyle(e); return e.tagName !== 'text' && e.tagName !== 'tspan' && farbe(s.fill) && +s.fillOpacity > 0.5 && +s.opacity > 0.5; })) zu++;
      const grund = stapel.slice(i + 1).find((e) => !t.e.contains(e) && e.tagName !== 'text' && e.tagName !== 'tspan' && farbe(getComputedStyle(e).fill) && +getComputedStyle(e).fillOpacity > 0.5 && +getComputedStyle(e).opacity > 0.5);
      const vorn = farbe(getComputedStyle(t.e).fill), hinten = grund ? farbe(getComputedStyle(grund).fill) : [255, 255, 255];
      if (vorn && hinten) { const k = kontrast(vorn, hinten); if (schlecht === null || k > schlecht) schlecht = k; }
    }
    if (zu >= 2) aus.verdeckt.push(t.text);
    if (schlecht !== null && schlecht < 4.5) aus.kontrast.push([t.text, +schlecht.toFixed(1)]);
  }
  for (const l of svg.querySelectorAll('path, line, polyline')) {
    if (l.closest('defs, marker, clipPath, mask') || !sichtbar(l)) continue;
    const s = getComputedStyle(l);
    if (!farbe(s.stroke) || (l.tagName !== 'line' && farbe(s.fill))) continue;
    const m = l.getScreenCTM(); let len = 0;
    try { len = l.getTotalLength(); } catch (e) { continue; }
    const n = Math.min(400, Math.max(2, Math.ceil(len / 3)));
    const treffer = new Map();
    for (let k = 0; k <= n; k++) {
      const p = l.getPointAtLength((len * k) / n).matrixTransform(m);
      const x = p.x - R.left, y = p.y - R.top;
      for (const t of texte) {
        if (t.gedreht || !(l.compareDocumentPosition(t.e) & 6)) continue;
        if (x > t.x + 1.5 && x < t.x + t.w - 1.5 && y > t.y + t.h * 0.15 && y < t.y + t.h * 0.85) treffer.set(t, (treffer.get(t) || 0) + 1);
      }
    }
    for (const [t, z] of treffer) {
      // Liegt zwischen Linie und Text eine gefüllte Fläche (Schild auf der Linie), ist das gewollt.
      const st = document.elementsFromPoint(R.left + t.x + t.w / 2, R.top + t.y + t.h / 2);
      const schild = st.some((e) => e !== t.e && svg.contains(e) && e !== svg && !['text', 'tspan'].includes(e.tagName) && farbe(getComputedStyle(e).fill)
        && (l.compareDocumentPosition(e) & 4) && (e.compareDocumentPosition(t.e) & 4));
      if (!schild && z * (len / n) > 3) aus.linie.push(t.text);
    }
  }
  aus.linie = [...new Set(aus.linie)];
  // Waagerechte Linien und Rechtecke: Schreiblinien und leere Kästen im Gerüst (Schreibplatz, bewertet in bildauftrag.py)
  aus.waagerecht = []; aus.kaesten = [];
  for (const l of svg.querySelectorAll('path, line, polyline')) {
    if (l.closest('defs, marker, clipPath, mask') || !sichtbar(l) || !farbe(getComputedStyle(l).stroke)) continue;
    const b = l.getBoundingClientRect(), dick = parseFloat(getComputedStyle(l).strokeWidth) || 1;
    if (b.width >= 8 && b.height <= dick + 1.5) aus.waagerecht.push({ x: b.left - R.left, y: b.top - R.top + b.height / 2, w: b.width });
  }
  for (const r of svg.querySelectorAll('rect')) {
    if (r.closest('defs, marker, clipPath, mask') || !sichtbar(r)) continue;
    const b = r.getBoundingClientRect(), s = getComputedStyle(r);
    if (b.width >= R.width * 0.97 && b.height >= R.height * 0.97) continue;
    if (farbe(s.stroke) || farbe(s.fill)) aus.kaesten.push({ x: b.left - R.left, y: b.top - R.top, w: b.width, h: b.height });
  }
  aus.texte = texte.map(({ e, ...r }) => r);
  return aus;
}

(async () => {
  const auftrag = JSON.parse(fs.readFileSync(0, 'utf8'));
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1200 } });
  const aus = [];
  for (const { svg, png } of auftrag) {
    const quelle = fs.readFileSync(svg, 'utf8').replace(/<\?xml[^>]*\?>/, '');
    await page.setContent(`<html><body style="margin:0;background:#fff">${quelle}</body></html>`);
    const mass = await page.evaluate(() => { const r = document.querySelector('svg').getBoundingClientRect(); return [Math.ceil(r.width), Math.ceil(r.height)]; });
    await page.setViewportSize({ width: Math.max(mass[0], 10), height: Math.max(mass[1], 10) });
    aus.push({ svg, ...(await page.evaluate(messen)) });
    if (png) await page.locator('svg').screenshot({ path: png });
  }
  await browser.close();
  process.stdout.write(JSON.stringify(aus));
})().catch((e) => { console.error(String(e)); process.exit(1); });
