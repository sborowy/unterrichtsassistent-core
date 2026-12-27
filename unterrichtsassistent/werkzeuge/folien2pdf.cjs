// Folien (SVG, 16:9) -> PDF mit einer Seite je Folie, mit headless Chromium (Vektorgrafik, Schrift bleibt Text).
// Aufruf (tools/folien.py): node folien2pdf.cjs < auftraege.json   mit [{"pdf": "…", "folien": ["….svg", …]}, …]
function ladeModul(name) {      // playwright aus dem Fach-Repo (wie html2pdf.cjs)
  try { return require(name); } catch (e) {
    const { createRequire } = require('module');
    return createRequire(require('path').join(process.env.UA_FACH || process.cwd(), 'package.json'))(name);
  }
}
const { chromium } = ladeModul('playwright');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { pathToFileURL } = require('url');

(async () => {
  const auftraege = JSON.parse(fs.readFileSync(0, 'utf8'));
  const ordner = fs.mkdtempSync(path.join(os.tmpdir(), 'folien-'));
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    for (const a of auftraege) {
      const bilder = a.folien.map(f => `<img src="${pathToFileURL(f).href}" alt="">`).join('');
      const html = path.join(ordner, 'folien.html');
      fs.writeFileSync(html, `<!DOCTYPE html><html lang="de"><meta charset="utf-8"><title>${path.basename(a.pdf, '.pdf')}</title>
<style>@page{size:320mm 180mm;margin:0}*{margin:0}img{display:block;width:320mm;height:180mm;object-fit:contain;break-after:page}
img:last-child{break-after:auto}</style>${bilder}</html>`);
      await page.goto(pathToFileURL(html).href, { waitUntil: 'load' });
      const kaputt = await page.evaluate(() => [...document.images].filter(i => !i.naturalWidth).map(i => i.src));
      if (kaputt.length) throw new Error('Folie nicht lesbar: ' + kaputt.join(', '));
      await page.pdf({ path: a.pdf, preferCSSPageSize: true, printBackground: true });
    }
  } finally {
    await browser.close();
    fs.rmSync(ordner, { recursive: true, force: true });
  }
})().catch(e => { console.error(e); process.exit(1); });
