// app.js – Hauptseite des Unterrichtsassistenten (export/site/index.html, statisch auf jedem Webserver).
// Lädt die Seiten als Bausteine aus seiten/<name>.html (erzeugt von tools/website.py) und steuert die
// Navigation über den Anker: #uv-q2-gk-08, #kompaktwoche?stufe=q2-gk&uv=8. Direktlinks und Neuladen
// funktionieren, weil der Anker die ganze Auswahl enthält. Nur relative Adressen: die Seite läuft
// unter jedem Pfad. Per file:// (Ordner direkt geöffnet) darf der Browser seiten/*.html nicht lesen;
// dann kommen dieselben Bausteine aus seiten.js.
(function () {
  "use strict";
  const $ = (s, w = document) => w.querySelector(s);
  const inhalt = $("#inhalt");

  const esc = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  // „uv-q2-gk-08.html“ bzw. „kompaktwoche.html?stufe=q2-gk“ (Links in den Vorlagen) -> {name, query}
  const seiteAusHref = (href) => {
    const m = /^([a-z0-9-]+)\.html(?:\?(.*))?$/i.exec(href || "");
    return m ? { name: m[1] === "index" ? "start" : m[1], query: m[2] || "" } : null;
  };
  const ausAnker = () => {
    const h = decodeURIComponent(location.hash.slice(1));
    const i = h.indexOf("?");
    return { name: (i < 0 ? h : h.slice(0, i)) || "start", query: i < 0 ? "" : h.slice(i + 1) };
  };

  // ------------------------------------------------------------ Navigation
  function markiereNavigation(name, query) {
    // Die Kompaktwoche steht je Stufe in der Navigation (?stufe=…): aktiv ist der Eintrag der
    // gewählten Stufe, sonst der erste.
    let kwStufe = "";
    if (name === "kompaktwoche") {
      const stufe = new URLSearchParams(query).get("stufe") || "";
      const kw = [...document.querySelectorAll('nav.links a[data-stufe]')];
      const passend = kw.find((a) => a.dataset.stufe === stufe) || kw[0];
      kwStufe = passend ? passend.dataset.stufe : "";
    }
    document.querySelectorAll("nav.links a").forEach((a) => {
      const z = seiteAusHref(a.dataset.ziel);
      const aktiv = z && z.name === name && (name === "kompaktwoche" ? (a.dataset.stufe || "") === kwStufe : true);
      if (aktiv) {
        a.setAttribute("aria-current", "page");
        for (let d = a.closest("details"); d; d = d.parentElement.closest("details")) d.open = true;
      } else a.removeAttribute("aria-current");
    });
  }

  // Links auf Seiten werden zu Anker-Links (#name?query); Dokumente öffnen in einem neuen Tab.
  function bindeLinks(wurzel) {
    wurzel.querySelectorAll("a[href]").forEach((a) => {
      const href = a.getAttribute("href");
      if (/^(dok|material)\//.test(href)) { a.target = "_blank"; a.rel = "noopener"; return; }
      const z = seiteAusHref(href);
      if (!z) return;
      a.dataset.ziel = href;
      a.setAttribute("href", "#" + z.name + (z.query ? "?" + z.query : ""));
    });
  }

  // ------------------------------------------------------------ Seiten laden
  let seitenJs = null;
  function ladeSeitenJs() {
    if (!seitenJs) seitenJs = new Promise((ok, nein) => {
      const s = document.createElement("script"); s.src = "seiten.js"; s.onload = ok;
      s.onerror = () => nein(new Error("seiten.js fehlt")); document.head.appendChild(s);
    });
    return seitenJs;
  }
  async function holeSeite(name) {
    if (location.protocol === "file:") {
      await ladeSeitenJs();
      const h = (window.ASSISTENT_SEITEN || {})[name];
      if (typeof h !== "string") throw new Error("404");
      return h;
    }
    const r = await fetch("seiten/" + encodeURIComponent(name) + ".html");
    if (!r.ok) throw new Error(r.status);
    return r.text();
  }

  // ZIP aller Arbeitsblätter eines UV: erst beim Klick im Browser aus den vorhandenen PDF- und Word-Dateien
  // zusammengesetzt (vendor/fflate), data-dateien = [[Pfad im ZIP, Adresse], …] (tools/website.py, zip_listen).
  let fflate = null;
  function ladeFflate() {
    if (!fflate) fflate = new Promise((ok, nein) => {
      const s = document.createElement("script"); s.src = "vendor/fflate-0.8.3/fflate.min.js";
      s.onload = () => ok(window.fflate); s.onerror = () => { fflate = null; nein(new Error("fflate fehlt")); };
      document.head.appendChild(s);
    });
    return fflate;
  }
  async function ladeZip(knopf) {
    const status = knopf.parentElement.querySelector(".zip-status");
    const melde = (t) => { if (status) status.textContent = t; };
    if (location.protocol === "file:") { melde("Das ZIP lässt sich nur über den Webserver zusammenstellen."); return; }
    knopf.disabled = true;
    try {
      const liste = JSON.parse(knopf.dataset.dateien || "[]");
      const lib = await ladeFflate();
      const dateien = {}, zeit = new Date(1980, 0, 1);       // feste Zeit: gleiches ZIP bei gleichem Stand
      let fertig = 0;
      melde(`Dateien werden geladen … 0 von ${liste.length}`);
      await Promise.all(liste.map(async ([pfad, adresse]) => {
        const r = await fetch(adresse);
        if (!r.ok) throw new Error(`${adresse}: ${r.status}`);
        dateien[pfad] = [new Uint8Array(await r.arrayBuffer()), { mtime: zeit }];
        melde(`Dateien werden geladen … ${++fertig} von ${liste.length}`);
      }));
      const geordnet = {};
      liste.forEach(([pfad]) => { geordnet[pfad] = dateien[pfad]; });
      const daten = lib.zipSync(geordnet, { level: 6 });
      const url = URL.createObjectURL(new Blob([daten], { type: "application/zip" }));
      const a = document.createElement("a");
      a.href = url; a.download = knopf.dataset.zip; document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
      melde("");
    } catch (e) {
      melde("ZIP konnte nicht erstellt werden (" + (e && e.message || e) + ").");
    } finally {
      knopf.disabled = false;
    }
  }

  // ------------------------------------------------------------ Text kopieren (Lernszenario, data-kopieren="<id>")
  // Kopiert den Text des Elements mit der id (verborgenes <textarea>). Rückfall ohne sichere Umgebung (http im
  // Schulnetz, file://): Textfeld markieren und document.execCommand("copy"); klappt auch das nicht, Feld aufklappen.
  async function kopiereText(knopf) {
    const quelle = document.getElementById(knopf.dataset.kopieren);
    const status = knopf.parentElement.querySelector(".kopier-status");
    if (!quelle) return;
    const text = quelle.value || quelle.textContent;
    let ok = false;
    try {
      if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(text); ok = true; }
    } catch (e) { ok = false; }
    if (!ok) {
      const ta = document.createElement("textarea");
      ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      ta.remove();
    }
    if (status) status.textContent = ok ? `Kopiert (${text.length.toLocaleString("de-DE")} Zeichen).`
      : "Kopieren nicht möglich: Text unten markieren und kopieren.";
    if (!ok) { const d = quelle.closest("details"); if (d) d.open = true; }
  }

  async function zeige() {
    const { name, query } = ausAnker();
    inhalt.setAttribute("aria-busy", "true");
    let html;
    try {
      html = await holeSeite(name);
    } catch (e) {
      inhalt.innerHTML = `<h1>Seite nicht gefunden</h1><p>Die Seite „${esc(name)}“ gibt es nicht. <a href="#start">Zur Startseite</a></p>`;
      inhalt.removeAttribute("aria-busy");
      return;
    }
    const tmp = document.createElement("div");
    tmp.innerHTML = html;
    const titel = ($(".f-titel", tmp)?.innerHTML || "").trim();
    const grund = document.body.dataset.titel || "";   // Titel der Website (fach.yaml bzw. Freigabeliste)
    document.title = titel && titel !== grund ? titel + " – " + grund : grund;
    inhalt.innerHTML = "";
    const block = $(".f-inhalt", tmp);
    while (block && block.firstChild) inhalt.appendChild(block.firstChild);
    bindeLinks(inhalt);
    inhalt.querySelectorAll("[data-drucken]").forEach((b) => b.addEventListener("click", () => window.print()));
    inhalt.querySelectorAll("[data-zip]").forEach((b) => b.addEventListener("click", () => ladeZip(b)));
    inhalt.querySelectorAll("[data-kopieren]").forEach((b) => b.addEventListener("click", () => kopiereText(b)));
    markiereNavigation(name, query);
    inhalt.removeAttribute("aria-busy");
    if (name === "kompaktwoche" && window.Kompaktwoche) {
      const p = new URLSearchParams(query);
      window.Kompaktwoche.start(inhalt, { stufe: p.get("stufe") || "", uv: p.get("uv") || "" });
    }
    if (name === "medien" && window.Medien) window.Medien.start(inhalt);
    window.scrollTo(0, 0);
  }

  // ------------------------------------------------------------ Navigation als Schublade (Tablet, Handy)
  // Bis 1023 px liegt die Navigation als Schublade über dem Inhalt (site.css); der Menüknopf öffnet sie,
  // Schleier, Escape und jeder Link schließen sie. Breiter: feste Spalte, der Knopf ist ausgeblendet.
  const nav = $("nav.links"), menueKnopf = $("#menue-knopf"), schleier = $("#schleier");
  const schublade = window.matchMedia("(max-width: 1023px)");
  function setzeNav(offen, fokus) {
    if (!menueKnopf) return;
    offen = offen && schublade.matches;
    document.body.classList.toggle("nav-offen", offen);
    menueKnopf.setAttribute("aria-expanded", String(offen));
    menueKnopf.setAttribute("aria-label", offen ? "Navigation schließen" : "Navigation öffnen");
    if (offen && fokus) (nav.querySelector("[aria-current]") || nav.querySelector("a, summary"))?.focus({ preventScroll: true });
    if (offen) nav.querySelector("[aria-current]")?.scrollIntoView({ block: "center" });
    if (!offen && fokus) menueKnopf.focus();
  }
  if (menueKnopf && nav) {
    menueKnopf.addEventListener("click", () => setzeNav(!document.body.classList.contains("nav-offen"), false));
    if (schleier) schleier.addEventListener("click", () => setzeNav(false, false));
    document.addEventListener("keydown", (ev) => {
      if (ev.key === "Escape" && document.body.classList.contains("nav-offen")) { ev.preventDefault(); setzeNav(false, true); }
    });
    nav.addEventListener("click", (ev) => { if (ev.target.closest("a[href]")) setzeNav(false, false); });
    schublade.addEventListener("change", () => setzeNav(false, false));
  }

  // ------------------------------------------------------------ Start
  bindeLinks($("nav.links")); bindeLinks($(".kopfleiste"));
  window.addEventListener("hashchange", zeige);
  zeige();
})();
