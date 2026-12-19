// Druckseite einer Lernlandkarte -> PDF (Seitenformat aus der Seite, @page) und Vorschau der Karte als PNG.
// Aufruf: node tools/lernlandkarte_pdf.cjs druck.html aus.pdf [karte.svg vorschau.png]
// Die Druckseite schreibt tools/lernlandkarte.py; gebraucht nur, um das Plakat als Datei weiterzugeben.
const { chromium } = require('playwright');
const fs = require('fs');

(async () => {
  const [html, pdf, svg, png] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto('file://' + html);
  await page.pdf({ path: pdf, preferCSSPageSize: true, printBackground: true });
  if (svg && png) {
    const quelle = fs.readFileSync(svg, 'utf8');
    const m = quelle.match(/<svg[^>]*width="([\d.]+)"[^>]*height="([\d.]+)"/);
    const bild = await browser.newPage({ viewport: { width: Math.ceil(+m[1]), height: Math.ceil(+m[2]) }, deviceScaleFactor: 1 });
    await bild.setContent(`<html><body style="margin:0">${quelle}</body></html>`);
    await bild.locator('svg').screenshot({ path: png });
  }
  await browser.close();
})();
