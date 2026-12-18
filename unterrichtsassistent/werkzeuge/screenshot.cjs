// Screenshot einer HTML-Seite (Bildschirmansicht) zur Sichtprüfung.
// Aufruf: node tools/screenshot.cjs seite.html bild.png [breite=1400] [hoehe=900]
// playwright aus dem Fach-Repo (node_modules), auch wenn der Kern als Paket woanders liegt (UA_FACH, sonst Arbeitsverzeichnis)
function ladeModul(name) {
  try { return require(name); } catch (e) {
    const { createRequire } = require('module');
    return createRequire(require('path').join(process.env.UA_FACH || process.cwd(), 'package.json'))(name);
  }
}
const { chromium } = ladeModul('playwright');
const path = require('path');
(async () => {
  const [, , inp, out, w = '1400', h = '900'] = process.argv;
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: +w, height: +h } });
  const url = /^https?:/.test(inp) ? inp : 'file://' + path.resolve(inp);
  await p.goto(url, { waitUntil: 'load' });
  await p.screenshot({ path: out, fullPage: false });
  await b.close();
})();
