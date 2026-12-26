// Lernlandkarte: ordnet die Halte (JSON in data-landkarte, tools/lernlandkarte.py gliedere()) nach der Breite des Geräts an.
// Breite Bildschirme zeigen das Plakat, sonst laufen die Stationen in 2, 3, 4 … Spalten am Faden entlang. Maße in Millimetern der Karte.
// Liefert {ordne(bewegt)}; ordne() misst die Breite und baut nur neu, wenn sich etwas ändert.
const landkarte = (svg, kasten) => {
  const NS = 'http://www.w3.org/2000/svg';
  const d = JSON.parse(svg.dataset.landkarte);
  const KACHEL = 60, RAND = 5, SCHILD = 1.3, FADEN = '#D7263D', FADEN_D = '#8E1626', TINTE = '#14233A';
  const PLAKAT_AB = 2.6, PLAKAT_BIS = 3.4, FLUSS_AB = 2.5;            // Pixel je mm: darunter wird die Schrift zu klein
  const el = (name, attr = {}, text) => {
    const e = document.createElementNS(NS, name);
    for (const [k, v] of Object.entries(attr)) e.setAttribute(k, typeof v === 'number' ? +v.toFixed(2) : v);
    if (text) e.textContent = text;
    return e;
  };
  const gruppen = d.teile.map((_, i) => svg.querySelector(`[data-lk="${i}"]`));
  // Startbild und Ziel haben im Plakat keinen Rahmen: am gezeichneten Bild messen, bevor sich etwas bewegt
  const mass = d.teile.map((m, i) => { if (m) return m; const b = gruppen[i].getBBox(); return [b.x, b.y, b.width, b.height]; });
  const plakat = [...svg.querySelectorAll('.lk-plakat')];
  const reise = svg.querySelector('[data-reise]'), reisePlakat = reise && reise.innerHTML;
  const boden = el('g'), weg = el('g');                               // Etappen; Faden, Kästen und Schilder an der Etappe
  svg.insertBefore(boden, svg.firstChild);
  svg.insertBefore(weg, plakat[0] && plakat[0].parentNode === svg ? plakat[0] : svg.firstChild.nextSibling);
  let stand = '';

  const setze = (nr, x, y, s) => { const m = mass[nr]; gruppen[nr].setAttribute('transform', `translate(${(x - s * m[0]).toFixed(2)} ${(y - s * m[1]).toFixed(2)}) scale(${s.toFixed(4)})`); };
  const messer = el('text', {visibility: 'hidden', 'font-weight': 'bold'});
  const breiteVon = (text, groesse) => { messer.setAttribute('font-size', groesse); messer.textContent = text; svg.appendChild(messer); const b = messer.getComputedTextLength(); messer.remove(); return b; };
  const zeilenVon = (text, groesse, platz) => {
    const aus = [''];
    for (const wort of text.split(/\s+/)) {
      const neu = (aus[aus.length - 1] + ' ' + wort).trim();
      if (aus[aus.length - 1] && breiteVon(neu, groesse) > platz) aus.push(wort); else aus[aus.length - 1] = neu;
    }
    return aus;
  };
  const texte = (ziel, zeilen, x, y, groesse, attr) => zeilen.forEach((z, i) => ziel.appendChild(el('text', {x, y: y + i * groesse * 1.25, 'font-size': groesse, 'text-anchor': 'middle', 'font-weight': 'bold', ...attr}, z)));

  // Ein Halt als Kasten: Breite, Höhe, Zellen, Anker des Fadens (von oben) und eine Funktion, die ihn an (x, y) zeichnet
  const bauHalt = (h, n, luecke, bewegt, innen) => {
    const bild = nr => { const m = mass[nr], s = Math.min(1.1, 50 / m[2], 42 / m[3]); return {b: s * m[2], h: s * m[3], s}; };
    const mitTafel = (nr, start) => {                                 // Bild über dem Schild, Startbild ohne Schild möglich
      const p = bild(nr), sch = h.teile[0], m = sch === undefined ? null : mass[sch], s = m ? Math.min(SCHILD, (KACHEL - 2) / m[2]) : 1;
      const sh = m ? s * m[3] : 0, hoch = p.h + (m ? sh + 3 : 0) + (start ? 0 : 6);
      return {b: KACHEL, h: hoch, z: 1, anker: m ? hoch - sh / 2 : hoch / 2, zeichne: (x, y) => {
        if (!start) weg.appendChild(el('rect', {x: x + 1, y, width: KACHEL - 2, height: hoch - (m ? sh / 2 : 0), rx: 5, fill: '#fff'}));
        setze(nr, x + (KACHEL - p.b) / 2, y + (start ? 0 : 4), p.s);
        if (m) setze(sch, x + (KACHEL - s * m[2]) / 2, y + hoch - sh, s);
      }};
    };
    if (h.t === 'start') return mitTafel(h.bild, true);
    if (h.wegbild !== undefined && bewegt) return mitTafel(h.wegbild, false);
    if (h.t === 'bild') return null;                                  // nur als bewegtes Bild vorhanden
    if (h.t === 'schild') {
      const m = mass[h.teile[0]], s = Math.min(SCHILD, (KACHEL - 2) / m[2]);
      return {b: s * m[2], h: s * m[3], z: 1, schmal: true, anker: s * m[3] / 2, zeichne: (x, y) => setze(h.teile[0], x, y, s)};
    }
    if (h.t === 'ziel') {
      const m = mass[h.teile[0]];
      return {b: m[2], h: m[3], z: 1, anker: m[3] * 0.5, zeichne: (x, y) => setze(h.teile[0], x, y, 1)};
    }
    if (h.t === 'kasten') {
      const c = Math.min(n, h.spalten), b = c * KACHEL + (c - 1) * luecke, pad = 4;
      const k = Math.min(KACHEL, (b - pad * (c + 1)) / c), zeilen = Math.ceil(h.teile.length / c), titel = zeilenVon(h.titel, 4.2, b - 8);
      const kopf = 5 + titel.length * 5.25, hoch = kopf + zeilen * (k + pad);
      return {b, h: hoch, z: c, anker: hoch / 2, zeichne: (x, y) => {
        weg.appendChild(el('rect', {x, y, width: b, height: hoch, rx: 5, fill: h.hell, stroke: h.farbe, 'stroke-width': 0.9, 'stroke-dasharray': '3 1.6'}));
        texte(weg, titel, x + b / 2, y + 6.6, 4.2, {fill: h.farbe});
        h.teile.forEach((nr, i) => {
          const r = Math.floor(i / c), inZeile = Math.min(c, h.teile.length - r * c), frei = (b - inZeile * k - (inZeile - 1) * pad) / 2;
          setze(nr, x + frei + (i % c) * (k + pad), y + kopf + r * (k + pad), k / mass[nr][2]);
        });
      }};
    }
    if (h.t === 'neben') {                                            // Abstecher: Der Faden läuft am Rand vorbei, die Nebenroute geht ab und kommt zurück
      const spur = 14, anz = h.teile.length, k = Math.min(KACHEL, (innen - spur - 6 - (anz - 1) * 5) / anz), titel = zeilenVon(h.titel, 4.2, innen - spur - 18);
      const kopf = 2 + titel.length * 5.25 + 2, hoch = kopf + k + 12;
      return {b: innen, h: hoch, z: n, spur, neben: true, zeichne: (x, y, links, rx) => {
        const r = links ? 1 : -1, ab = i => rx + r * (spur + i * (k + 5)), mitte = y + kopf + k / 2, unten = y + hoch - 3, ende = ab(anz) - r * 2;
        const pfad = `M${rx} ${y + 4}C${rx + r * 2} ${mitte} ${rx + r * 6} ${mitte} ${rx + r * spur} ${mitte}H${ab(anz - 1) + r * k / 2}` +
          `V${unten - 6}Q${ab(anz - 1) + r * k / 2} ${unten} ${ab(anz - 1) + r * (k / 2 - 6)} ${unten}H${rx + r * 5}Q${rx} ${unten} ${rx} ${unten + 5}`;
        weg.append(el('path', {d: pfad, fill: 'none', stroke: '#fff', 'stroke-width': 3.6, opacity: 0.85}),
          el('path', {d: pfad, fill: 'none', stroke: h.farbe, 'stroke-width': 1.8, 'stroke-dasharray': '4.5 3', 'stroke-linecap': 'round'}));
        h.teile.forEach((nr, i) => setze(nr, links ? ab(i) : ab(i) - k, y + kopf, k / mass[nr][2]));
        const tb = Math.max(...titel.map(z => breiteVon(z, 4.2))), tx = (rx + r * spur + ende) / 2;
        // Titel über den Stationen, neben der abgehenden Linie
        const mx = Math.min(Math.max(tx, rx - (links ? 0 : innen) + tb / 2), rx + (links ? innen : 0) - tb / 2);
        titel.forEach((z, i) => weg.appendChild(el('text', {x: mx, y: y + 5.6 + i * 5.25, 'font-size': 4.2, 'text-anchor': 'middle', 'font-weight': 'bold', 'font-style': 'italic', fill: h.farbe,
          stroke: d.etappen[h.e].farbe, 'stroke-width': 1.6, 'paint-order': 'stroke'}, z)));
        weg.append(...[y + 4, unten + 5].map(cy => el('circle', {cx: rx, cy, r: 2.4, fill: '#fff', stroke: FADEN_D, 'stroke-width': 0.9, class: 'lk-knoten'})));
      }};
    }
    const nr = h.teile[0], s = KACHEL / mass[nr][2];
    return {b: KACHEL, h: KACHEL, z: 1, anker: KACHEL / 2, zeichne: (x, y) => setze(nr, x, y, s)};
  };

  const fluss = (n, V, bewegt) => {
    const luecke = n === 2 ? 10 : 14, innen = V - 2 * RAND - 4, x0 = RAND + 2;
    boden.textContent = ''; weg.textContent = '';
    d.teile.forEach((_, i) => gruppen[i].removeAttribute('display'));
    const punkte = [], pfeile = [], spaeter = [];                     // punkte: Abschnitte des Grundwegs als Pfadstücke
    const anfang = {};                                                // Schild → Punkt auf dem Weg
    let y = 4, vor = null, links = true;
    const verbinde = (a, b, art, y1, y2) => {
      if (art === 'reihe') punkte.push(`C${(a.x + b.x) / 2} ${a.y} ${(a.x + b.x) / 2} ${b.y} ${b.x} ${b.y}`);
      else {
        const m = (y1 + y2) / 2;
        punkte.push(`L${a.x} ${y1}C${a.x} ${Math.abs(a.x - b.x) < 1 ? m : y2} ${b.x} ${Math.abs(a.x - b.x) < 1 ? m : y1} ${b.x} ${y2}L${b.x} ${b.y}`);
        pfeile.push({x: (a.x + b.x) / 2, y: m});
      }
    };
    d.etappen.forEach((etappe, e) => {
      const halte = d.halte.filter(h => h.e === e).map(h => ({h, m: bauHalt(h, n, luecke, bewegt, innen)})).filter(q => q.m);
      if (!halte.length) return;
      const reihen = [];
      let frei = 0;
      for (const q of halte) {
        const allein = q.m.neben || (n === 2 && q.m.schmal);          // Handy: Schilder in eigener Zeile
        if (!reihen.length || allein || q.m.z > frei) { reihen.push([]); frei = n; }
        reihen[reihen.length - 1].push(q);
        frei = allein ? 0 : frei - q.m.z;
      }
      const oben = y, kopf = zeilenVon(etappe.titel, 4.8, V - 34);
      const tafel = {b: Math.max(breiteVon(etappe.name, 3.9) * 1.1, ...kopf.map(z => breiteVon(z, 4.8))) + 10, h: 9 + kopf.length * 6};
      y += 5;
      const tafelOben = y;
      y += tafel.h + 9;
      let tafelX = null;
      reihen.forEach((reihe, r) => {
        const hoch = Math.max(...reihe.map(q => q.m.h));
        if (vor && reihe.length > 1) links = vor.x <= V / 2;
        const summe = reihe.reduce((s, q) => s + q.m.b, 0), eng = reihe.length > 1 ? (innen - summe) / (reihe.length - 1) : 0;
        // volle Reihen bis an den Rand, lückige gleichmäßig verteilt
        const voll = eng <= luecke * 2.2, abstand = voll ? eng : (innen - summe) / (reihe.length + 1);
        let x = reihe.length === 1 ? x0 + (innen - summe) / 2 : x0 + (voll ? 0 : abstand);
        const plaetze = reihe.map(q => { const p = {q, x, y: y + (hoch - q.m.h) / 2}; x += q.m.b + abstand; return p; });
        if (reihe.length > 1 && !links) {                             // von rechts nach links: Plätze spiegeln
          for (const p of plaetze) p.x = V - p.x - p.q.m.b;
        }
        plaetze.forEach((p, i) => {
          const m = p.q.m;
          if (m.neben) {
            const seite = !vor || vor.x <= V / 2, rx = seite ? x0 + 3 : V - x0 - 3;
            const a = {x: rx, y: p.y + 4}, b = {x: rx, y: p.y + m.h + 2};
            if (tafelX === null) tafelX = rx;
            verbinde(vor, a, 'zeile', vor.unten, r ? p.y - 1 : tafelOben);
            punkte.push(`L${b.x} ${b.y}`);
            vor = {x: rx, y: b.y, unten: y + hoch + 2};
            spaeter.push(() => m.zeichne(p.x, p.y, seite, rx));
            return;
          }
          const ziel = p.q.h.t === 'ziel', a = {x: p.x + m.b / 2, y: p.y + m.anker, unten: y + hoch};
          if (ziel) Object.assign(a, i ? {x: links ? p.x - 1 : p.x + m.b + 2} : {x: p.x + 1, y: p.y});   // Faden endet vor der Fahne bzw. an der Spitze der Stange
          if (tafelX === null) tafelX = a.x;
          if (!vor) punkte.push(`M${a.x} ${a.y}`);
          else if (i) {
            verbinde(vor, a, 'reihe');
            const v = plaetze[i - 1], von = links ? v.x + v.q.m.b : v.x, bis = ziel ? a.x : links ? p.x : p.x + m.b;
            if (Math.abs(bis - von) >= 9) pfeile.push({x: (von + bis) / 2, y: null, von: vor, nach: a});
          } else verbinde(vor, a, 'zeile', vor.unten, r || e === 0 ? y - 1 : tafelOben);
          if (p.q.h.name) anfang[p.q.h.name] = a;
          vor = a;
          spaeter.push(() => m.zeichne(p.x, p.y));
        });
        y += hoch + (r < reihen.length - 1 ? 13 : 9);
      });
      boden.appendChild(el('rect', {x: RAND - 3, y: oben, width: V - 2 * RAND + 6, height: y - oben, rx: 6, fill: etappe.farbe}));
      const tx = e === 0 ? x0 + tafel.b / 2 : Math.min(Math.max(tafelX, x0 + tafel.b / 2), V - x0 - tafel.b / 2);
      spaeter.push(() => {
        weg.appendChild(el('rect', {x: tx - tafel.b / 2, y: tafelOben, width: tafel.b, height: tafel.h, rx: 4, fill: '#fff'}));
        texte(weg, [etappe.name.toUpperCase()], tx, tafelOben + 6.2, 3.9, {fill: '#B23A1F', 'letter-spacing': 0.5});
        texte(weg, kopf, tx, tafelOben + 12.4, 4.8, {fill: TINTE});
      });
      y += 9;
    });
    const H = y - 5;
    boden.insertBefore(el('rect', {width: V, height: H, fill: '#F6F3EC'}), boden.firstChild);
    // Faden: Grundweg, leicht gewellt
    const grund = el('path', {d: punkte.join('')});
    const lang = grund.getTotalLength(), schritte = Math.ceil(lang / 1.5), wellen = Math.max(1, Math.round(lang / 26)), linie = [];
    for (let i = 0; i <= schritte; i++) {
      const s = lang * i / schritte, p = grund.getPointAtLength(s), a = grund.getPointAtLength(Math.max(0, s - 1)), b = grund.getPointAtLength(Math.min(lang, s + 1));
      const w = Math.hypot(b.x - a.x, b.y - a.y) || 1, aus = 1.7 * Math.sin(2 * Math.PI * wellen * i / schritte);
      linie.push([p.x - (b.y - a.y) / w * aus, p.y + (b.x - a.x) / w * aus]);
    }
    const faden = 'M' + linie.map(p => p.map(z => z.toFixed(1)).join(' ')).join('L');
    weg.append(el('path', {d: faden, fill: 'none', stroke: '#fff', 'stroke-width': 4.2, 'stroke-linejoin': 'round', opacity: 0.85}),
      el('path', {d: faden, fill: 'none', stroke: FADEN, 'stroke-width': 2.4, 'stroke-linejoin': 'round', class: 'lk-faden'}));
    const nah = (x, y0) => { let k = 0, best = 1e9; linie.forEach((p, i) => { const q = Math.hypot(p[0] - x, p[1] - y0); if (q < best) { best = q; k = i; } }); return k; };
    for (const p of pfeile) {
      const k = Math.min(Math.max(nah(p.x, p.y === null ? (p.von.y + p.nach.y) / 2 : p.y), 1), linie.length - 2), a = linie[k - 1], b = linie[k + 1];
      weg.appendChild(el('path', {d: 'M3.6 0L-2.8 -3.6L-1.2 0L-2.8 3.6Z', fill: FADEN_D, stroke: '#fff', 'stroke-width': 0.5, 'stroke-linejoin': 'round',
        transform: `translate(${linie[k][0].toFixed(2)} ${linie[k][1].toFixed(2)}) rotate(${(Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI).toFixed(0)})`}));
    }
    const reiseOrt = el('g');
    weg.appendChild(reiseOrt);
    spaeter.forEach(f => f());
    if (reise) {                                                      // Wanderer auf dem neuen Weg, Wechsel weiter hinter den Schildern
      reise.innerHTML = reisePlakat;
      const wanderer = [...reise.children], laenge = linie.reduce((s, p, i) => i ? s + Math.hypot(p[0] - linie[i - 1][0], p[1] - linie[i - 1][1]) : 0, 0), dauer = (laenge / d.tempo).toFixed(1);
      const ort = name => anfang[name] ? nah(anfang[name].x, anfang[name].y) / (linie.length - 1) : 1;
      wanderer.forEach((w, i) => {
        const zeit = {dur: dauer + 's', begin: (-dauer * i / wanderer.length).toFixed(2) + 's'};
        let von = 0;
        for (const kind of [...w.children]) {
          if (kind.localName === 'animateMotion') { kind.replaceWith(el('animateMotion', {...zeit, path: faden, repeatCount: 'indefinite', calcMode: 'paced'})); continue; }
          const bis = kind.dataset.bis ? ort(kind.dataset.bis) : 1, stufen = [...(von > 0 ? [[0, 0]] : []), [von, 1], ...(bis < 1 ? [[bis, 0]] : [])];
          kind.querySelector(':scope > animate').replaceWith(el('animate', {...zeit, attributeName: 'opacity', calcMode: 'discrete', repeatCount: 'indefinite',
            values: stufen.map(s => s[1]).join(';'), keyTimes: stufen.map(s => s[0].toFixed(4)).join(';')}));
          von = bis;
        }
      });
      reiseOrt.appendChild(reise);
    }
    svg.setAttribute('viewBox', `0 0 ${V.toFixed(2)} ${H.toFixed(2)}`);
  };

  const reisePlatz = reise && {eltern: reise.parentNode, vor: reise.nextSibling};
  const ordne = (bewegt, druck) => {                               // druck: immer das Plakat
    const B = kasten.clientWidth;
    if (!B && !druck) return;
    const q = B / d.breite, alsPlakat = druck || q >= PLAKAT_AB && q <= PLAKAT_BIS;
    const luecke = n => n === 2 ? 10 : 14, bedarf = n => n * KACHEL + (n - 1) * luecke(n) + 2 * RAND + 4;
    // Spalten: so viele, wie lesbar hineinpassen, höchstens die Zellen der längsten Etappe
    const zellen = Math.max(2, ...d.etappen.map((_, e) => d.halte.filter(h => h.e === e && h.t !== 'neben').reduce((s, h) => s + (h.t === 'bild' ? (bewegt ? 1 : 0) : h.spalten || 1), 0)));
    let n = 2;
    while (n < zellen && B / bedarf(n + 1) >= FLUSS_AB) n++;
    const V = Math.max(bedarf(n), B / PLAKAT_BIS), neu = alsPlakat ? 'plakat' : `${n}/${V.toFixed(1)}/${bewegt}`;
    if (neu === stand) return;
    stand = neu;
    kasten.parentElement.dataset.ansicht = alsPlakat ? 'plakat' : 'fluss';
    if (!alsPlakat) { fluss(n, V, bewegt); return; }
    boden.textContent = ''; 
    if (reise) { reise.innerHTML = reisePlakat; reisePlatz.eltern.insertBefore(reise, reisePlatz.vor); }
    weg.textContent = '';
    gruppen.forEach(g => g.removeAttribute('transform'));
    svg.setAttribute('viewBox', `0 0 ${d.breite} ${d.hoehe}`);
  };
  return {ordne};
};
