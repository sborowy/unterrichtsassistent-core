// viewer.js – Dokument-Viewer (dok/<name>.html, erzeugt von tools/dokumente.py).
// Seitenleisten ein-/ausblenden, Miniaturen ↔ Seiten (Raster), Zoom, Schließen, Menü „Exportieren“, „Teilen“.
// Die Seiten zeichnet pdf.js aus der PDF (keine Bilddateien). PDF und Word sind normale Links (Word als
// Download). Ohne JavaScript bleiben Miniaturen (Anker-Links), PDF-Link und Referenzen nutzbar.
(function () {
  "use strict";
  const $ = (s, w = document) => w.querySelector(s);
  const $$ = (s, w = document) => Array.from(w.querySelectorAll(s));
  const rahmen = $("#v-rahmen"), mitte = $("#v-seiten");
  // Tablet, Handy und schmale Fenster: Leisten als Schubladen über den Seiten (gleiche Abfrage wie viewer.css)
  const SCHUBLADEN = window.matchMedia("(max-width: 1023px), (pointer: coarse)");
  const schublade = () => SCHUBLADEN.matches;
  const merke = {
    lesen(k) { try { return localStorage.getItem("viewer-" + k); } catch (e) { return null; } },
    schreiben(k, v) { try { localStorage.setItem("viewer-" + k, v); } catch (e) { /* privat/blockiert */ } },
  };

  // ------------------------------------------------------------ Seitenleisten
  // Desktop: Leisten ein-/ausblenden, Wahl bleibt gespeichert. Schubladen: beim Start zu, höchstens eine offen,
  // Schleier und Escape schließen; nichts wird gespeichert.
  const umschalter = $$(".v-umschalter");
  const setzeLeiste = (knopf, offen) => {
    rahmen.classList.toggle("ohne-" + knopf.dataset.leiste.slice(2), !offen);
    knopf.setAttribute("aria-expanded", String(offen));
  };
  const schliesseSchubladen = () => { if (schublade()) umschalter.forEach((k) => setzeLeiste(k, false)); };
  function grundzustand() {
    umschalter.forEach((k) => setzeLeiste(k, schublade() ? false : merke.lesen(k.dataset.leiste) !== "zu"));
  }
  grundzustand();
  SCHUBLADEN.addEventListener("change", grundzustand);
  umschalter.forEach((knopf) => {
    knopf.addEventListener("click", () => {
      const offen = knopf.getAttribute("aria-expanded") !== "true";
      if (schublade()) umschalter.forEach((k) => { if (k !== knopf) setzeLeiste(k, false); });
      setzeLeiste(knopf, offen);
      if (!schublade()) merke.schreiben(knopf.dataset.leiste, offen ? "auf" : "zu");
      if (offen && schublade()) {
        const leiste = document.getElementById(knopf.dataset.leiste);
        const mini = leiste.querySelector(".v-mini[aria-current]");
        if (mini) mini.scrollIntoView({ block: "nearest" });
      }
    });
  });
  // Höhe des Menübands für die Schubladen (sie beginnen darunter, viewer.css --band-h)
  const band = $(".v-band");
  const bandHoehe = () => rahmen.style.setProperty("--band-h", band.getBoundingClientRect().height + "px");
  bandHoehe();
  if (window.ResizeObserver) new ResizeObserver(bandHoehe).observe(band); else window.addEventListener("resize", bandHoehe);
  const schleier = $("#v-schleier");
  if (schleier) schleier.addEventListener("click", schliesseSchubladen);
  document.addEventListener("keydown", (ev) => {
    if (ev.key !== "Escape" || !schublade() || ev.defaultPrevented) return;
    const offen = umschalter.find((k) => k.getAttribute("aria-expanded") === "true");
    if (offen) { ev.preventDefault(); setzeLeiste(offen, false); offen.focus(); }
  });

  // ------------------------------------------------------------ Miniaturen und aktuelle Seite
  const minis = $$(".v-mini"), seiten = $$(".v-seite"), seitenzahl = $("#v-seitenzahl b");
  function markiere(nr) {
    if (seitenzahl) seitenzahl.textContent = String(nr);
    minis.forEach((m) => {
      if (m.dataset.seite === String(nr)) {
        if (!m.hasAttribute("aria-current")) {
          m.setAttribute("aria-current", "true");
          const leiste = $("#v-links");
          const r = m.getBoundingClientRect(), l = leiste.getBoundingClientRect();
          if (r.top < l.top || r.bottom > l.bottom || r.left < l.left || r.right > l.right)
            m.scrollIntoView({ block: "nearest", inline: "nearest" });
        }
      } else m.removeAttribute("aria-current");
    });
  }
  // Seite oben in den sichtbaren Bereich holen (die Seiten scrollen in allen Fassungen in der Mitte)
  function zeigeSeite(ziel) { ziel.scrollIntoView({ block: "start" }); }
  // Während des Sprungs (weiches Scrollen) die Markierung nicht nachführen
  let springe = null, blinke = null;
  const sprungEnde = () => { if (springe) { clearTimeout(springe); springe = null; plane(); } };
  function geheZu(nr, fokus) {
    const ziel = document.getElementById("seite-" + nr);
    if (!ziel) return;
    clearTimeout(springe);
    springe = setTimeout(sprungEnde, 1500);
    zeigeSeite(ziel);
    gewaehlt = String(nr);
    markiere(nr);
    seiten.forEach((x) => x.classList.toggle("v-gewaehlt", x === ziel));
    clearTimeout(blinke);
    blinke = setTimeout(() => ziel.classList.remove("v-gewaehlt"), 1600);
    try { history.replaceState(null, "", "#seite-" + nr); } catch (e) { /* file:// in manchen Browsern */ }
    if (fokus) { ziel.setAttribute("tabindex", "-1"); ziel.focus({ preventScroll: true }); }
  }
  minis.forEach((m, i) => {
    m.addEventListener("click", (ev) => { ev.preventDefault(); schliesseSchubladen(); geheZu(m.dataset.seite, false); });
    m.addEventListener("keydown", (ev) => {
      const ziel = { ArrowDown: i + 1, ArrowRight: i + 1, ArrowUp: i - 1, ArrowLeft: i - 1, Home: 0, End: minis.length - 1 }[ev.key];
      if (ziel === undefined) return;
      ev.preventDefault();
      const n = Math.max(0, Math.min(minis.length - 1, ziel));
      minis[n].focus();
      geheZu(minis[n].dataset.seite, false);
    });
  });
  // Aktuelle Seite = erste Seite (in Leserichtung) der Zeile, die die Oberkante des sichtbaren
  // Bereichs überdeckt; eine per Klick gewählte Seite behält die Markierung, solange sie in dieser Zeile liegt.
  let gewaehlt = null;
  let geplant = false;
  function aktualisiere() {
    geplant = false;
    if (!seiten.length || springe) return;
    const oben = mitte.getBoundingClientRect().top + 40;
    let zeile = seiten[0].getBoundingClientRect().top;
    for (const s of seiten) { const t = s.getBoundingClientRect().top; if (t <= oben) zeile = t; else break; }
    const inZeile = seiten.filter((s) => Math.abs(s.getBoundingClientRect().top - zeile) < 3);
    let aktuell = inZeile[0];
    // Ganz unten angekommen: letzte Seite (kann bei kurzer letzter Zeile nie oben stehen)
    const unten = mitte.scrollTop + mitte.clientHeight >= mitte.scrollHeight - 2;
    if (unten && mitte.scrollTop > 0) { aktuell = seiten[seiten.length - 1]; inZeile.push(aktuell); }
    const pin = gewaehlt && inZeile.find((s) => s.dataset.seite === gewaehlt);
    if (pin) aktuell = pin; else gewaehlt = null;
    markiere(aktuell.dataset.seite);
  }
  const plane = () => { if (!geplant) { geplant = true; requestAnimationFrame(aktualisiere); } };
  mitte.addEventListener("scrollend", sprungEnde);
  window.addEventListener("scrollend", sprungEnde);
  mitte.addEventListener("scroll", plane, { passive: true });
  window.addEventListener("scroll", plane, { passive: true });
  window.addEventListener("resize", plane);
  const start = /^#seite-(\d+)$/.exec(location.hash);
  if (start) requestAnimationFrame(() => geheZu(start[1], false));

  // ------------------------------------------------------------ Zoom
  // 100 % = 794 px Seitenbreite (A4 bei 96 dpi). Anfangs 85 % (zwei Seiten nebeneinander bei
  // geöffneten Leisten); „zoom“ = vom Benutzer gewählt, „passend“ = eine Spalte, Breite des Bereichs
  // bis höchstens PASSEND_MAX. Die Spaltenzahl ergibt sich aus der verfügbaren Breite (CSS-Raster).
  const A4 = 794, ANFANG = 85, MIN = 40, MAX = 300, PASSEND_MAX = 900;
  const zwert = $(".v-zwert");
  const zeigeProzent = () => {
    if (!zwert || !seiten.length) return;
    const b = seiten[0].getBoundingClientRect().width;
    if (b > 0) zwert.textContent = Math.round(b / A4 * 100) + " %";
  };
  function setzeZoom(art, prozent) {
    const aktuell = ($(".v-mini[aria-current]") || {}).dataset?.seite;
    mitte.classList.toggle("zoom", art === "zoom");
    mitte.classList.toggle("passend", art === "passend");
    const px = art === "passend" ? PASSEND_MAX : A4 * (art === "zoom" ? prozent : ANFANG) / 100;
    mitte.style.setProperty("--sb", px + "px");
    zeigeProzent();
    if (aktuell) { const s = document.getElementById("seite-" + aktuell); if (s) zeigeSeite(s); }
  }
  function zoomSchritt(richtung) {
    const jetzt = seiten.length ? Math.round(seiten[0].getBoundingClientRect().width / A4 * 100) : ANFANG;
    const ziel = richtung > 0 ? (Math.floor(jetzt / 10) + 1) * 10 : (Math.ceil(jetzt / 10) - 1) * 10;
    setzeZoom("zoom", Math.max(MIN, Math.min(MAX, ziel)));
  }
  $$(".v-zk").forEach((k) => k.addEventListener("click", () => {
    const art = k.dataset.zoom;
    if (art === "0") setzeZoom("passend");
    else zoomSchritt(art === "+" ? 1 : -1);
  }));
  document.addEventListener("keydown", (ev) => {
    if (ev.ctrlKey || ev.metaKey || ev.altKey || ev.defaultPrevented) return;
    const t = ev.target;
    if (t && (/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) || t.isContentEditable)) return;
    if (ev.key === "+" || ev.key === "=") { ev.preventDefault(); zoomSchritt(1); }
    else if (ev.key === "-" || ev.key === "\u2212") { ev.preventDefault(); zoomSchritt(-1); }
    else if (ev.key === "0") { ev.preventDefault(); setzeZoom("passend"); }
  });
  // Tablet und Handy: von Anfang an eine Seite in voller Breite (bis PASSEND_MAX)
  if (schublade() && seiten.length) { mitte.classList.add("passend"); mitte.style.setProperty("--sb", PASSEND_MAX + "px"); }
  if (seiten.length) {
    if (window.ResizeObserver) new ResizeObserver(zeigeProzent).observe(seiten[0]);
    else window.addEventListener("resize", zeigeProzent);
    zeigeProzent();
  }

  // ------------------------------------------------------------ Seiten zeichnen (pdf.js)
  // Keine Bilddateien: jede .v-bild (Miniatur und große Seite) bekommt beim Sichtbarwerden ein Canvas in
  // der angezeigten Breite × Pixeldichte (höchstens MAX_PX); wird sie größer (Zoom, Fenster), neu gezeichnet.
  // Per file:// darf pdf.js die PDF nicht laden: dann nur der Hinweis mit Link „PDF öffnen“.
  const MAX_PX = 2400, WORKER = "../vendor/pdfjs-3.11.174/pdf.worker.min.js";
  const pdfUrl = mitte.dataset.pdf, bilder = $$(".v-bild"), hinweis = $("#v-ohne-vorschau");
  const ohneVorschau = (fehler) => {
    if (!hinweis) return;
    hinweis.hidden = false;
    if (fehler) $(".v-fehler", hinweis).textContent = " (" + fehler + ")";
  };
  if (pdfUrl && bilder.length) {
    if (location.protocol === "file:" || !window.pdfjsLib) ohneVorschau(location.protocol === "file:" ? "" : "pdf.js fehlt");
    else {
      window.pdfjsLib.GlobalWorkerOptions.workerSrc = WORKER;
      // Am Stück laden (keine Teilanfragen): funktioniert auch aus einem Zwischenspeicher (Offline-Fassung)
      const dok = window.vorschauDokument ? Promise.resolve(window.vorschauDokument)      // schon geladen (vorschau.js)
        : window.pdfjsLib.getDocument({ url: pdfUrl, disableRange: true, disableStream: true, isEvalSupported: false }).promise;
      dok.catch((e) => ohneVorschau("PDF nicht geladen: " + (e && e.message || e)));
      const sichtbar = new Set();
      async function zeichne(el) {
        const px = Math.min(MAX_PX, Math.round(el.clientWidth * (window.devicePixelRatio || 1)));
        if (!px || el._laeuft || (el._px || 0) >= px) return;
        el._laeuft = true;
        try {
          const seite = await (await dok).getPage(Number(el.dataset.seite));
          const vp = seite.getViewport({ scale: px / seite.getViewport({ scale: 1 }).width });
          const c = document.createElement("canvas");
          c.width = Math.round(vp.width); c.height = Math.round(vp.height);
          await seite.render({ canvasContext: c.getContext("2d"), viewport: vp }).promise;
          el.replaceChildren(c);
          el._px = px;
          el.dataset.gezeichnet = String(px);
        } catch (e) { /* Fehler beim Laden zeigt ohneVorschau */ }
        el._laeuft = false;
        if (sichtbar.has(el)) zeichne(el);       // inzwischen größer geworden?
      }
      if (window.IntersectionObserver) {
        const io = new IntersectionObserver((eintraege) => eintraege.forEach((e) => {
          if (e.isIntersecting) { sichtbar.add(e.target); zeichne(e.target); } else sichtbar.delete(e.target);
        }), { rootMargin: "400px" });
        bilder.forEach((b) => io.observe(b));
      } else bilder.forEach((b) => { sichtbar.add(b); zeichne(b); });
      let warte = null;
      const neu = () => { clearTimeout(warte); warte = setTimeout(() => sichtbar.forEach(zeichne), 200); };
      if (window.ResizeObserver) { const ro = new ResizeObserver(neu); bilder.forEach((b) => ro.observe(b)); }
      else window.addEventListener("resize", neu);
    }
  }

  // ------------------------------------------------------------ Schließen
  // Tab schließen; lässt der Browser das nicht zu (Tab nicht per Skript geöffnet), zurück zum Assistenten.
  const schliessen = $("#v-schliessen");
  if (schliessen) schliessen.addEventListener("click", () => {
    if (window.frameElement && window.frameElement.vorschau) { window.frameElement.dispatchEvent(new Event("zu")); return; }
    try { window.close(); } catch (e) { /* ignorieren */ }
    setTimeout(() => { location.href = "../index.html"; }, 150);
  });

  // ------------------------------------------------------------ Menü „Exportieren“
  const knopf = $("#v-export-knopf"), menue = $("#v-export-menue");
  const eintraege = () => $$("[role=menuitem]", menue);
  function oeffne(fokusIndex = 0) {
    menue.hidden = false;
    knopf.setAttribute("aria-expanded", "true");
    const e = eintraege();
    if (e.length) e[Math.max(0, Math.min(e.length - 1, fokusIndex < 0 ? e.length - 1 : fokusIndex))].focus();
  }
  function schliesse(zurueck) {
    if (menue.hidden) return;
    menue.hidden = true;
    knopf.setAttribute("aria-expanded", "false");
    if (zurueck) knopf.focus();
  }
  knopf.addEventListener("click", () => (menue.hidden ? oeffne(0) : schliesse(false)));
  knopf.addEventListener("keydown", (ev) => {
    if (ev.key === "ArrowDown") { ev.preventDefault(); oeffne(0); }
    if (ev.key === "ArrowUp") { ev.preventDefault(); oeffne(-1); }
  });
  menue.addEventListener("keydown", (ev) => {
    const e = eintraege(), i = e.indexOf(document.activeElement);
    const ziel = { ArrowDown: (i + 1) % e.length, ArrowUp: (i - 1 + e.length) % e.length, Home: 0, End: e.length - 1 }[ev.key];
    if (ziel !== undefined) { ev.preventDefault(); e[ziel].focus(); }
    else if (ev.key === "Escape") { ev.preventDefault(); schliesse(true); }
    else if (ev.key === "Tab") schliesse(false);
  });
  document.addEventListener("click", (ev) => {
    if (!menue.hidden && !menue.contains(ev.target) && !knopf.contains(ev.target)) schliesse(false);
  });
  $$("a[role=menuitem]", menue).forEach((a) => a.addEventListener("click", () => schliesse(false)));

  // ------------------------------------------------------------ Teilen (Goodnotes u. a., Lehrkraft 14.12.2026)
  // Goodnotes hat keinen Link, über den eine Website ein PDF importieren kann. Stattdessen übergibt „Teilen“ die
  // PDF-Datei selbst an das Share-Sheet (Web Share API mit files): auf dem iPad ein Tipp, dann Goodnotes wählen.
  // Nur wo der Browser Dateien teilen kann, erscheinen der Knopf im Menüband (Fassung dieser Seite) und je PDF ein
  // Teilen-Symbol im Menü; sonst bleibt alles wie bisher (Herunterladen). Die Datei wird vorab geladen, weil
  // Safari navigator.share nur kurz nach dem Tippen erlaubt; dauert das Laden zu lange, reicht ein zweiter Tipp.
  const kannTeilen = (() => {
    try {
      return location.protocol !== "file:" && typeof navigator.share === "function" && typeof navigator.canShare === "function"
        && navigator.canShare({ files: [new File(["%PDF"], "probe.pdf", { type: "application/pdf" })] });
    } catch (e) { return false; }
  })();
  const ICON_TEILEN = '<svg class="v-icon" width="20" height="20" viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
    + '<path d="M12 14V3m0 0L8 7m4-4l4 4M8.5 10H6.5A1.5 1.5 0 0 0 5 11.5v8A1.5 1.5 0 0 0 6.5 21h11a1.5 1.5 0 0 0 1.5-1.5v-8A1.5 1.5 0 0 0 17.5 10h-2" '
    + 'fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  const dateien = new Map();     // URL -> {fertig: File|null, laden: Promise<File>}
  function ladeDatei(url, name) {
    let d = dateien.get(url);
    if (!d) {
      d = { fertig: null };
      d.laden = fetch(url).then((r) => { if (!r.ok) throw new Error("HTTP " + r.status); return r.blob(); })
        .then((b) => (d.fertig = new File([b], name, { type: "application/pdf" })));
      d.laden.catch(() => dateien.delete(url));
      dateien.set(url, d);
    }
    return d;
  }
  function herunterladen(url, name) {
    const a = document.createElement("a");
    a.href = url; a.download = name; a.hidden = true;
    document.body.appendChild(a); a.click(); a.remove();
  }
  async function teile(url, name, knopf) {
    const d = ladeDatei(url, name);
    knopf.classList.add("v-laedt");
    let datei;
    try { datei = d.fertig || await d.laden; }
    catch (e) { knopf.classList.remove("v-laedt"); herunterladen(url, name); return; }
    knopf.classList.remove("v-laedt");
    try { await navigator.share({ files: [datei] }); }
    catch (e) {
      if (e && e.name === "AbortError") return;              // im Share-Sheet abgebrochen
      if (e && e.name === "NotAllowedError" && !d.fertigBeimTippen) {
        knopf.classList.add("v-nochmal");                    // Datei ist jetzt da: nächster Tipp teilt sofort
        knopf.title = "Bereit: bitte noch einmal tippen";
        return;
      }
      herunterladen(url, name);
    }
  }
  if (kannTeilen) {
    const knoepfe = [];
    const neuerKnopf = (url, name, art) => {
      const k = document.createElement("button");
      k.type = "button";
      k.dataset.pdf = url;
      k.dataset.name = name;
      k.addEventListener("click", (ev) => {
        ev.preventDefault();
        const d = dateien.get(url);
        if (d) d.fertigBeimTippen = !!d.fertig;
        k.classList.remove("v-nochmal");
        k.title = art === "band" ? "PDF teilen, z. B. an Goodnotes" : "PDF teilen (z. B. Goodnotes)";
        if (art === "menue") schliesse(true);
        teile(url, name, k);
      });
      knoepfe.push(k);
      return k;
    };
    $$("a.v-pdf-dl", menue).forEach((dl) => {
      const k = neuerKnopf(dl.getAttribute("href"), dl.getAttribute("download"), "menue");
      k.setAttribute("role", "menuitem");
      k.className = "v-ico v-pdf-teilen";
      k.title = "PDF teilen (z. B. Goodnotes)";
      if (dl.hasAttribute("aria-describedby")) k.setAttribute("aria-describedby", dl.getAttribute("aria-describedby"));
      k.innerHTML = ICON_TEILEN + '<span class="v-sr">PDF teilen</span>';
      dl.after(k);
      const info = dl.closest(".v-fmt").querySelector(".v-menue-info");
      if (info) info.textContent = "ansehen, herunterladen oder teilen";
    });
    // Knopf im Menüband: PDF der Fassung dieser Seite
    const eigen = $$("a.v-pdf-dl", menue).find((a) => a.getAttribute("href") === mitte.dataset.pdf);
    if (eigen) {
      const k = neuerKnopf(eigen.getAttribute("href"), eigen.getAttribute("download"), "band");
      k.className = "v-teilen-knopf";
      k.id = "v-teilen-knopf";
      k.title = "PDF teilen, z. B. an Goodnotes";
      k.innerHTML = ICON_TEILEN + '<span class="v-teilen-text">Teilen</span>';
      $(".v-export").before(k);
      ladeDatei(eigen.getAttribute("href"), eigen.getAttribute("download"));   // kommt aus dem Cache (pdf.js lädt dieselbe Datei)
    }
    // Andere Fassungen erst laden, wenn das Menü aufgeht
    knopf.addEventListener("click", () => { if (!menue.hidden) knoepfe.forEach((k) => ladeDatei(k.dataset.pdf, k.dataset.name)); });
  }

  // ------------------------------------------------------------ Kurzlink kopieren (Lehrkraft 26.12.2026)
  // Kopiert „Kennung: Titel“ als formatierten Link (text/html, wie Strg+K in Word, Outlook oder Teams) und als reinen Text mit
  // Adresse für Programme ohne Formatierung. navigator.clipboard gibt es nur über https; die VM läuft über http, dort (und wenn
  // der Browser ablehnt) kopiert der ältere Weg eine unsichtbare Markierung. Klappt beides nicht, zeigt ein Dialog die Adresse.
  const linkKnopf = $("#v-link-knopf");
  if (linkKnopf && location.protocol === "file:") linkKnopf.hidden = true;     // ohne Webserver keine gültige Adresse
  else if (linkKnopf) {
    const text = linkKnopf.dataset.text, url = new URL(linkKnopf.dataset.url, location.href).href.replace(/\/$/, "");
    const a = document.createElement("a");
    a.href = url; a.textContent = text;
    const alsHtml = a.outerHTML, alsText = text + " – " + url;
    function kopiereMarkierung() {
      const halter = document.createElement("div");
      halter.style.cssText = "position:fixed;left:0;top:0;opacity:0;pointer-events:none;font:16px sans-serif;user-select:text;-webkit-user-select:text";
      halter.append(a);
      document.body.append(halter);
      const auswahl = getSelection(), bereich = document.createRange();
      bereich.selectNodeContents(halter);
      auswahl.removeAllRanges(); auswahl.addRange(bereich);
      const setze = (ev) => {
        ev.preventDefault(); ev.stopImmediatePropagation();
        ev.clipboardData.setData("text/html", alsHtml); ev.clipboardData.setData("text/plain", alsText);
      };
      document.addEventListener("copy", setze, true);
      let ok = false;
      try { ok = document.execCommand("copy"); } catch (e) { /* ok bleibt false */ }
      document.removeEventListener("copy", setze, true);
      auswahl.removeAllRanges(); halter.remove();
      return ok;
    }
    async function kopiere() {
      if (window.isSecureContext && navigator.clipboard && navigator.clipboard.write && window.ClipboardItem) {
        try {
          await navigator.clipboard.write([new ClipboardItem({
            "text/html": new Blob([alsHtml], { type: "text/html" }), "text/plain": new Blob([alsText], { type: "text/plain" }) })]);
          return true;
        } catch (e) { /* älterer Weg */ }
      }
      return kopiereMarkierung();
    }
    const anzeige = $(".v-link-text", linkKnopf), normal = anzeige.innerHTML;
    let zurueck = null;
    linkKnopf.addEventListener("click", async () => {
      if (!await kopiere()) { window.prompt("Kurzlink zum Kopieren:", url); return; }
      anzeige.textContent = "Kopiert";
      linkKnopf.classList.add("v-kopiert");
      clearTimeout(zurueck);
      zurueck = setTimeout(() => { anzeige.innerHTML = normal; linkKnopf.classList.remove("v-kopiert"); }, 2000);
    });
  }

})();
