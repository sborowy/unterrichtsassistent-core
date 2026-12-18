// SVG -> PNG (dreifache Auflösung) mit Chromium über Playwright, für die docx-Fassung.
// Aufruf: node tools/diagramme/svg2png.cjs a.svg [b.svg …]  -> a.png daneben
// Deterministisch für dieselbe Chromium-Version; die SVG-Datei bleibt die Quelle.
// playwright aus dem Fach-Repo (node_modules), auch wenn der Kern als Paket woanders liegt (UA_FACH, sonst Arbeitsverzeichnis)
function ladeModul(name) {
  try { return require(name); } catch (e) {
    const { createRequire } = require('module');
    return createRequire(require('path').join(process.env.UA_FACH || process.cwd(), 'package.json'))(name);
  }
}
const { chromium } = ladeModul('playwright');
const fs = require('fs');
const path = require('path');

(async () => {
  const browser = await chromium.launch();
  for (const datei of process.argv.slice(2)) {
    const svg = fs.readFileSync(datei, 'utf8');
    const m = svg.match(/<svg[^>]*width="([\d.]+)"[^>]*height="([\d.]+)"/);
    const [w, h] = [Math.ceil(+m[1]), Math.ceil(+m[2])];
    const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 3 });
    await page.setContent(`<html><body style="margin:0">${svg}</body></html>`);
    const ziel = datei.replace(/\.svg$/, '.png');
    await page.locator('svg').screenshot({ path: ziel });
    await page.close();
    console.log('OK', path.relative(process.cwd(), ziel));
  }
  await browser.close();
})();
