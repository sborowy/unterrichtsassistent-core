// kompaktwoche.js – Kompaktwoche: Unterrichtsmaterial mit den Kompetenzerwartungen abgleichen.
// Die KI-Arbeit macht AIS.chat (Land NRW) per Kopieren und Einfügen; diese Seite schickt nichts ins
// Internet. Ablauf in nummerierten Schritten (site/templates/kompaktwoche.html):
//   1–3 Abgleich: Analysepaket kopieren -> Antwort (JSON) einfügen -> Listen sicher/wahrscheinlich/nicht
//   4–5 Rückfragen: Antworten eintragen -> Paket für Neubewertung kopieren -> Antwort einfügen
//   6–7 Kompaktmaterial: Auftrag kopieren -> Antwort (JSON oder Markdown) einfügen -> kopieren/.md speichern
// Dateien werden im Browser gelesen (Text, Markdown; docx mit mammoth, PDF mit pdf.js aus vendor/).
// Prompts aus window.ASSISTENT_PROMPTS (site/prompts/ki.yaml), Kompetenzerwartungen aus
// window.ASSISTENT_DATEN (beides in daten.js, erzeugt von tools/website.py).
(function () {
  "use strict";
  const $ = (s, w = document) => w.querySelector(s);
  const esc = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const BIBLIOTHEKEN = {      // relative Pfade: die Seite läuft unter jedem Pfad und per file://
    mammoth: ["vendor/mammoth-1.6.0/mammoth.browser.min.js"],
    pdf: ["vendor/pdfjs-3.11.174/pdf.min.js", "vendor/pdfjs-3.11.174/pdf.worker.min.js"],
  };
  const geladen = {};
  function lade(name) {
    if (!geladen[name]) geladen[name] = BIBLIOTHEKEN[name].reduce((p, url) => p.then(() => new Promise((ok, nein) => {
      const s = document.createElement("script"); s.src = url; s.onload = ok;
      s.onerror = () => nein(new Error("Bibliothek fehlt: " + url)); document.head.appendChild(s);
    })), Promise.resolve());
    return geladen[name];
  }

  // ------------------------------------------------------------ Antworten aus AIS.chat lesen
  class AntwortFehler extends Error {}

  // Sucht ein JSON-Objekt im Text, auch in ```json-Blöcken und mit Text davor/danach.
  // Liefert {objekt} oder {offen: true} (Klammer schließt nicht) oder {kaputt: Meldung} oder {}.
  function findeJSON(text, pflichtfeld) {
    const t = String(text || "");
    const kandidaten = [];
    for (const m of t.matchAll(/```[a-zA-Z]*[ \t]*\n?([\s\S]*?)```/g)) kandidaten.push(m[1]);
    const offenerZaun = /```(?:json)?[ \t]*\n([\s\S]*)$/i.exec(t);       // Zaun ohne Ende (abgebrochen)
    if (offenerZaun) kandidaten.push(offenerZaun[1]);
    kandidaten.push(t);
    let offen = false, kaputt = "";
    for (const k of kandidaten) {
      for (const stueck of objekte(k)) {
        if (stueck.offen) { offen = true; continue; }
        for (const versuch of [stueck.text, stueck.text.replace(/,\s*([}\]])/g, "$1")]) {
          try {
            const o = JSON.parse(versuch);
            if (o && typeof o === "object" && !Array.isArray(o) && (!pflichtfeld || pflichtfeld in o)) return { objekt: o };
            if (o && typeof o === "object" && !kaputt) kaputt = `Im JSON fehlt das Feld „${pflichtfeld}“.`;
            break;
          } catch (e) { if (!kaputt) kaputt = e.message; }
        }
      }
    }
    return offen ? { offen } : kaputt ? { kaputt } : {};
  }
  // Alle äußeren {...}-Blöcke eines Textes (Zeichenketten werden beachtet).
  function objekte(t) {
    const erg = [];
    let i = t.indexOf("{");
    while (i >= 0) {
      let tiefe = 0, inText = false, ende = -1;
      for (let j = i; j < t.length; j++) {
        const c = t[j];
        if (inText) { if (c === "\\") j++; else if (c === '"') inText = false; continue; }
        if (c === '"') inText = true;
        else if (c === "{") tiefe++;
        else if (c === "}" && --tiefe === 0) { ende = j; break; }
      }
      if (ende < 0) { erg.push({ offen: true }); break; }
      erg.push({ text: t.slice(i, ende + 1) });
      i = t.indexOf("{", ende + 1);
    }
    return erg;
  }
  const TIPP_NEU = "Schreibe in AIS.chat: „Bitte gib das vollständige JSON noch einmal aus, ohne weiteren Text.“ " +
    "Füge dann die neue Antwort hier ein.";
  function leseJSON(text, pflichtfeld) {
    if (!String(text || "").trim()) throw new AntwortFehler("Das Feld ist leer. Kopiere die Antwort aus AIS.chat und füge sie hier ein (Strg+V).");
    const r = findeJSON(text, pflichtfeld);
    if (r.objekt) return r.objekt;
    if (r.offen) throw new AntwortFehler("Die Antwort ist unvollständig: das JSON hört mittendrin auf " +
      "(AIS.chat hat die Antwort wohl abgebrochen, oder sie wurde nicht ganz kopiert). " + TIPP_NEU +
      " Tipp: Mit einem einzelnen UV wird die Antwort kürzer.");
    if (r.kaputt) throw new AntwortFehler("Die Antwort enthält kein gültiges JSON (" + r.kaputt + "). " + TIPP_NEU);
    throw new AntwortFehler("In der Antwort steht kein JSON (es fehlt die Klammer „{“). Hast du die ganze Antwort kopiert? " + TIPP_NEU);
  }

  const STATUS = { sicher: "sicher", "sicher abgedeckt": "sicher", wahrscheinlich: "wahrscheinlich",
    "wahrscheinlich abgedeckt": "wahrscheinlich", nicht: "nicht", "nicht abgedeckt": "nicht" };
  // Ergebnis gegen die erwarteten Kompetenzerwartungen prüfen und ergänzen.
  function ordneEin(objekt, ke) {
    const liste = objekt.ergebnisse;
    if (!Array.isArray(liste)) throw new AntwortFehler("Im JSON ist „ergebnisse“ keine Liste. " + TIPP_NEU);
    const nachId = {};
    for (const e of liste) {
      if (!e || typeof e !== "object") continue;
      const id = String(e.ke_id || "").trim().toLowerCase();
      nachId[id] = { ...e, ke_id: id, status: STATUS[String(e.status || "").trim().toLowerCase()] || "wahrscheinlich",
        belege: Array.isArray(e.belege) ? e.belege : [], begruendung: String(e.begruendung || ""), rueckfrage: String(e.rueckfrage || "") };
    }
    const treffer = ke.filter((k) => nachId[k.id.toLowerCase()]).length;
    if (!treffer) throw new AntwortFehler("Keine Kennung (z. B. „" + (ke[0]?.id || "") + "“) aus dem Paket kommt in der Antwort vor. " +
      "Passt die Antwort zum Paket? Stufe und UV müssen dieselben sein wie beim Kopieren.");
    const fehlend = ke.length - treffer;
    const ergebnisse = ke.map((k) => {
      const e = nachId[k.id.toLowerCase()] || { ke_id: k.id, status: "wahrscheinlich", belege: [],
        begruendung: "In der Antwort von AIS.chat nicht bewertet.", rueckfrage: "Wurde diese Kompetenzerwartung in der Kompaktwoche behandelt?" };
      if (e.status === "wahrscheinlich" && !e.rueckfrage) e.rueckfrage = "Wurde das in der Kompaktwoche so behandelt?";
      return { ...e, ke_id: k.id, ke_text: k.text };
    });
    return { zusammenfassung: String(objekt.zusammenfassung || ""), ergebnisse, fehlend };
  }

  // Kompaktmaterial: JSON nach Schema oder reines Markdown (auch in ```markdown-Block).
  function leseMaterial(text) {
    const t = String(text || "").trim();
    if (!t) throw new AntwortFehler("Das Feld ist leer. Kopiere die Antwort aus AIS.chat und füge sie hier ein (Strg+V).");
    const r = findeJSON(t, "markdown");
    if (r.objekt && typeof r.objekt.markdown === "string" && r.objekt.markdown.trim()) {
      const o = r.objekt;
      return { titel: String(o.titel || titelAus(o.markdown)), dateiname: dateiname(o.dateiname || o.titel || titelAus(o.markdown)),
        markdown: o.markdown.replace(/\s*$/, "\n"), hinweise: String(o.hinweise || "") };
    }
    const zaun = /```(?:markdown|md)?[ \t]*\n([\s\S]*?)```/i.exec(t);
    let md = zaun && !/^\s*\{/.test(zaun[1]) ? zaun[1] : (/^\s*[{`]/.test(t) ? "" : t.slice(Math.max(0, t.search(/^(---|#|:::)/m))));
    if (md && /^(---|#{1,3} |:::)/m.test(md)) {
      return { titel: titelAus(md), dateiname: dateiname(titelAus(md)), markdown: md.replace(/\s*$/, "\n"), hinweise: "" };
    }
    if (r.offen) leseJSON(t, "markdown");        // wirft die Meldung „unvollständig“
    throw new AntwortFehler("Ich finde in der Antwort weder JSON mit dem Feld „markdown“ noch ein Markdown-Arbeitsblatt. " + TIPP_NEU);
  }
  function titelAus(md) {
    const m = /^titel:\s*["']?(.+?)["']?\s*$/m.exec(md) || /^#{1,2}\s+(.+)$/m.exec(md);
    return m ? m[1].trim() : "Kompaktmaterial";
  }
  function dateiname(s) {
    const n = String(s || "").replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/Ä/g, "Ae")
      .replace(/Ö/g, "Oe").replace(/Ü/g, "Ue").replace(/ß/g, "ss").replace(/\.md$/i, "")
      .replace(/[^A-Za-z0-9_-]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 60);
    return n || "Kompaktmaterial";
  }

  // ------------------------------------------------------------ Kopieren (auch ohne HTTPS)
  // navigator.clipboard gibt es nur in „sicheren“ Umgebungen (https, localhost, file://), nicht bei
  // http://<IP-Adresse>. Dann hilft execCommand("copy"); sonst steht der Text im Feld darunter.
  async function kopiere(text, feld) {
    feld.value = text;
    try { if (navigator.clipboard) { await navigator.clipboard.writeText(text); return true; } } catch (e) { /* weiter */ }
    try {
      const box = feld.closest("details"); const warOffen = box?.open; if (box) box.open = true;
      feld.focus(); feld.select();
      const ok = document.execCommand("copy");
      if (box && ok) box.open = warOffen;
      return ok;
    } catch (e) { return false; }
  }

  // ------------------------------------------------------------ Dateien lesen
  async function lies(datei) {
    const name = datei.name, endung = name.toLowerCase().split(".").pop();
    if (["png", "jpg", "jpeg", "webp", "gif"].includes(endung)) return { name, bild: true };
    if (["txt", "md"].includes(endung)) return { name, text: await datei.text() };
    if (endung === "docx") {
      await lade("mammoth");
      const r = await window.mammoth.extractRawText({ arrayBuffer: await datei.arrayBuffer() });
      return { name, text: r.value };
    }
    if (endung === "pdf") {
      await lade("pdf");   // pdf.worker als Skript geladen: pdf.js nutzt ihn ohne eigenen Worker-Thread (geht auch per file://)
      const doc = await window.pdfjsLib.getDocument({ data: new Uint8Array(await datei.arrayBuffer()), isEvalSupported: false }).promise;
      const seiten = [];
      for (let i = 1; i <= doc.numPages; i++) {
        const t = await (await doc.getPage(i)).getTextContent();
        seiten.push(`[Seite ${i}]\n` + t.items.map((x) => x.str).join(" "));
      }
      return { name, text: seiten.join("\n\n") };
    }
    return { name, text: "(Dateityp nicht unterstützt, nicht ausgewertet)" };
  }

  // ------------------------------------------------------------ Kompetenzerwartungen und Pakete
  function keListe(stufeId, uvNr) {
    const st = (window.ASSISTENT_DATEN?.stufen || []).find((s) => s.id === stufeId);
    if (!st) throw new AntwortFehler("Unbekannte Stufe.");
    if (uvNr) {
      const uv = st.uvs.find((u) => String(u.nr) === String(uvNr));
      if (!uv) throw new AntwortFehler("Unterrichtsvorhaben nicht gefunden.");
      return { ke: uv.ke.map((t, i) => ({ id: `uv${uv.nr}-k${i + 1}`, text: t })), kontext: `${st.name}, UV ${uv.nr}: ${uv.titel}`, niveau: st.niveau };
    }
    if (!st.klp_ke.length) throw new AntwortFehler("Für diese Stufe liegen keine KLP-Daten vor. Bitte ein UV wählen.");
    return { ke: st.klp_ke, kontext: `${st.name}, alle Kompetenzerwartungen des Kernlehrplans`, niveau: st.niveau };
  }
  const SCHLUSS = "\nWichtig: Gib nur das JSON aus, vollständig und ohne Kürzungen, ohne Text davor oder danach.\n";

  function analysepaket(ke, kontext, dateien) {
    const P = window.ASSISTENT_PROMPTS.abgleich;
    const bilder = dateien.filter((d) => d.bild).map((d) => d.name);
    return `${P.system}

Antworte ausschließlich mit einem JSON-Objekt nach diesem Schema:
${JSON.stringify(P.schema)}

Kontext: ${kontext}

Kompetenzerwartungen:
${ke.map((k) => `- ${k.id}: ${k.text}`).join("\n")}

Unterrichtsmaterial der Kompaktwoche:
${dateien.filter((d) => d.text).map((d) => `=== Datei: ${d.name} ===\n${d.text}`).join("\n\n") || "(nur Bilder, siehe Anhang)"}
${bilder.length ? "\nZusätzlich als Bilder angehängt: " + bilder.join(", ") + "\n" : ""}${SCHLUSS}`;
  }

  function neubewertungspaket(betroffen, alt, antworten, kontext) {
    const P = window.ASSISTENT_PROMPTS.abgleich;
    return `Neubewertung (zur Analyse weiter oben in diesem Chat). Die Lehrkraft hat Rückfragen beantwortet.
Bewerte nur die folgenden Kompetenzerwartungen neu, nach denselben Regeln wie vorher:

${P.system}

Die Antworten der Lehrkraft gelten als Beleg; gib sie bei "belege" mit "datei": "Antwort der Lehrkraft" an.
Antworte ausschließlich mit einem JSON-Objekt nach diesem Schema (in "ergebnisse" nur die genannten IDs):
${JSON.stringify(P.schema)}

Kontext: ${kontext}

${betroffen.map((k) => `- ${k.id}: ${k.text}\n  Rückfrage: ${alt[k.id].rueckfrage}\n  Antwort der Lehrkraft: ${antworten[k.id]}`).join("\n")}
${SCHLUSS}`;
  }

  function materialauftrag(ke, kontext, niveau) {
    const P = window.ASSISTENT_PROMPTS.material;
    return `${P.system.replace(/\{niveau\}/g, niveau || "").replace(/\{nr\}/g, "01")}

Antworte ausschließlich mit einem JSON-Objekt nach diesem Schema (das Arbeitsblatt als Markdown im Feld "markdown"):
${JSON.stringify(P.schema)}

Kontext: ${kontext}

Nicht abgedeckte Kompetenzerwartungen, für die das Material sein soll:
${ke.map((k) => `- ${k.id}: ${k.text}`).join("\n")}
${SCHLUSS}`;
  }

  // ------------------------------------------------------------ Oberfläche
  function start(wurzel, vorauswahl) {
    const form = $("#kw-form", wurzel);
    form.addEventListener("submit", (ev) => ev.preventDefault());
    const stufeSel = $("#kw-stufe", wurzel), uvSel = $("#kw-uv", wurzel), dateiFeld = $("#kw-dateien", wurzel);
    const schritt = (n) => $("#kw-schritt-" + n, wurzel);
    const melde = (n, text, art = "ok") => {
      const p = $(".kw-meldung", schritt(n)); p.textContent = text; p.dataset.art = art;
    };
    const leereMeldungen = () => wurzel.querySelectorAll(".kw-meldung").forEach((p) => { p.textContent = ""; delete p.dataset.art; });

    if (vorauswahl?.stufe) stufeSel.value = vorauswahl.stufe;
    const filtere = () => {
      for (const o of uvSel.options) o.hidden = !!o.dataset.stufe && o.dataset.stufe !== stufeSel.value;
      if (uvSel.selectedOptions[0]?.hidden) uvSel.value = "";
    };
    filtere();
    if (vorauswahl?.uv) uvSel.value = vorauswahl.uv;
    // Auswahl im Anker festhalten (#kompaktwoche?stufe=…&uv=…), damit Neuladen sie behält
    const merke = () => {
      const p = new URLSearchParams({ stufe: stufeSel.value });
      if (uvSel.value) p.set("uv", uvSel.value);
      history.replaceState(null, "", "#kompaktwoche?" + p.toString());
    };
    const neueAuswahl = () => { zustand = null; $("#kw-ergebnis", wurzel).hidden = true; leereMeldungen(); };
    stufeSel.addEventListener("change", () => { filtere(); merke(); neueAuswahl(); });
    uvSel.addEventListener("change", () => { merke(); neueAuswahl(); });

    let zustand = null;   // {ke, kontext, niveau, ergebnis}
    const auswahl = () => keListe(stufeSel.value, uvSel.value);

    async function knopf(id, n, arbeit) {
      $(id, wurzel).addEventListener("click", async (ev) => {
        const b = ev.currentTarget; b.disabled = true;
        try { await arbeit(); }
        catch (e) { melde(n, (e instanceof AntwortFehler ? "" : "Fehler: ") + e.message, "fehler"); }
        b.disabled = false;
      });
    }

    // Schritt 2: Analysepaket
    knopf("#kw-paket", 2, async () => {
      const { ke, kontext } = auswahl();
      if (!dateiFeld.files.length) throw new AntwortFehler("Bitte in Schritt 1 mindestens eine Datei auswählen.");
      const dateien = [];
      for (const f of dateiFeld.files) { melde(2, `Lese ${f.name} …`); dateien.push(await lies(f)); }
      const ok = await kopiere(analysepaket(ke, kontext, dateien), $("#kw-paket-text", wurzel));
      const n = dateien.filter((d) => d.text).length;
      melde(2, ok ? `Analysepaket kopiert (${ke.length} Kompetenzerwartungen, ${n} Datei${n === 1 ? "" : "en"} gelesen). Jetzt in AIS.chat einfügen.`
        : "Kopieren hat nicht geklappt. Das Paket steht im Feld unten: hineinklicken, Strg+A, Strg+C.", ok ? "ok" : "fehler");
      if (!ok) $("#kw-paket-text", wurzel).closest("details").open = true;
    });

    // Schritt 3: Antwort auswerten
    knopf("#kw-auswerten", 3, async () => {
      const { ke, kontext, niveau } = auswahl();
      const erg = ordneEin(leseJSON($("#kw-antwort", wurzel).value, "ergebnisse"), ke);
      zustand = { ke, kontext, niveau, ergebnis: erg };
      zeige();
      melde(3, "Ausgewertet." + (erg.fehlend ? ` ${erg.fehlend} Kompetenzerwartung(en) fehlten in der Antwort; sie stehen unter „wahrscheinlich“ mit Rückfrage.` : "") +
        " Weiter unten geht es mit Schritt 4 weiter.");
    });

    // Schritt 4: Paket für Neubewertung
    knopf("#kw-neu-paket", 4, async () => {
      if (!zustand) throw new AntwortFehler("Bitte zuerst Schritt 3 erledigen.");
      const antworten = {};
      for (const t of schritt(4).querySelectorAll("textarea[name]")) if (t.value.trim()) antworten[t.name] = t.value.trim();
      const betroffen = zustand.ke.filter((k) => antworten[k.id]);
      if (!betroffen.length) throw new AntwortFehler("Bitte mindestens eine Rückfrage beantworten.");
      const alt = Object.fromEntries(zustand.ergebnis.ergebnisse.map((e) => [e.ke_id, e]));
      zustand.neu = betroffen;
      const ok = await kopiere(neubewertungspaket(betroffen, alt, antworten, zustand.kontext), $("#kw-neu-paket-text", wurzel));
      melde(4, ok ? `Paket kopiert (${betroffen.length} Antwort${betroffen.length === 1 ? "" : "en"}). Im selben AIS.chat-Chat einfügen, dann Schritt 5.`
        : "Kopieren hat nicht geklappt. Das Paket steht im Feld unten: hineinklicken, Strg+A, Strg+C.", ok ? "ok" : "fehler");
    });

    // Schritt 5: Neubewertung einfügen
    knopf("#kw-neu-auswerten", 5, async () => {
      if (!zustand?.neu) throw new AntwortFehler("Bitte zuerst in Schritt 4 das Paket für die Neubewertung kopieren.");
      const neu = ordneEin(leseJSON($("#kw-neu-antwort", wurzel).value, "ergebnisse"), zustand.neu);
      const alt = Object.fromEntries(zustand.ergebnis.ergebnisse.map((e) => [e.ke_id, e]));
      // nur tatsächlich neu bewertete übernehmen (nicht die von ordneEin ergänzten Platzhalter)
      const ids = new Set(leseJSON($("#kw-neu-antwort", wurzel).value, "ergebnisse").ergebnisse.map((e) => String(e?.ke_id || "").trim().toLowerCase()));
      let n = 0;
      for (const e of neu.ergebnisse) if (ids.has(e.ke_id.toLowerCase())) { alt[e.ke_id] = e; n++; }
      zustand.ergebnis.ergebnisse = zustand.ke.map((k) => alt[k.id]);
      zeige();
      melde(5, `Neu bewertet: ${n} Kompetenzerwartung(en). Die Listen oben sind aktualisiert.`);
    });

    // Schritt 6: Auftrag für Kompaktmaterial
    knopf("#kw-material-paket", 6, async () => {
      if (!zustand) throw new AntwortFehler("Bitte zuerst Schritt 3 erledigen.");
      const ids = [...schritt(6).querySelectorAll("input[name=ke]:checked")].map((i) => i.value);
      const ke = zustand.ke.filter((k) => ids.includes(k.id));
      if (!ke.length) throw new AntwortFehler("Bitte mindestens eine Kompetenzerwartung auswählen.");
      const ok = await kopiere(materialauftrag(ke, zustand.kontext, zustand.niveau), $("#kw-material-paket-text", wurzel));
      melde(6, ok ? `Auftrag kopiert (${ke.length} Kompetenzerwartung${ke.length === 1 ? "" : "en"}). In AIS.chat einfügen, dann Schritt 7.`
        : "Kopieren hat nicht geklappt. Der Auftrag steht im Feld unten: hineinklicken, Strg+A, Strg+C.", ok ? "ok" : "fehler");
    });

    // Schritt 7: Kompaktmaterial übernehmen
    knopf("#kw-material-uebernehmen", 7, async () => {
      const erg = leseMaterial($("#kw-material-antwort", wurzel).value);
      zeigeMaterial(erg);
      melde(7, `Material übernommen: ${erg.dateiname}.md. Unten kopieren oder herunterladen.`);
    });

    let blobUrl = null;
    function zeigeMaterial(erg) {
      const box = $("#kw-material-ergebnis", wurzel);
      if (blobUrl) URL.revokeObjectURL(blobUrl);
      blobUrl = URL.createObjectURL(new Blob([erg.markdown], { type: "text/markdown;charset=utf-8" }));
      box.innerHTML = `<h3>${esc(erg.titel)} <span class="tag frage">KI-Entwurf – fachlich prüfen</span></h3>
        ${erg.hinweise ? `<p class="klein">${esc(erg.hinweise)}</p>` : ""}
        <div class="knopfreihe">
          <a class="knopf zweit" id="kw-md-datei" href="${blobUrl}" download="${esc(erg.dateiname)}.md">Als ${esc(erg.dateiname)}.md herunterladen</a>
          <button type="button" class="knopf zweit" id="kw-md-kopie">Markdown kopieren</button>
        </div>
        <label class="unsichtbar" for="kw-md-text">Markdown des Materials</label>
        <textarea id="kw-md-text" class="md-quelle" rows="12" readonly></textarea>`;
      $("#kw-md-text", box).value = erg.markdown;
      $("#kw-md-kopie", box).addEventListener("click", async () => {
        const ok = await kopiere(erg.markdown, $("#kw-md-text", box));
        melde(7, ok ? "Markdown kopiert." : "Kopieren hat nicht geklappt: im Feld unten markieren (Strg+A) und kopieren (Strg+C).", ok ? "ok" : "fehler");
      });
    }

    function zeige() {
      const e = zustand.ergebnis; $("#kw-ergebnis", wurzel).hidden = false;
      $("#kw-zusammenfassung", wurzel).textContent = e.zusammenfassung;
      const listen = { sicher: $("#kw-sicher", wurzel), wahrscheinlich: $("#kw-wahrscheinlich", wurzel), nicht: $("#kw-nicht", wurzel) };
      // eingetragene Antworten behalten, wenn die Listen neu gezeichnet werden
      const entwurf = {};
      for (const t of listen.wahrscheinlich.querySelectorAll("textarea[name]")) entwurf[t.name] = t.value;
      Object.values(listen).forEach((l) => (l.innerHTML = ""));
      for (const x of e.ergebnisse) {
        const belege = (x.belege || []).map((b) => `${esc(b?.datei)}: ${esc(b?.hinweis)}`).join("; ");
        let html = `<strong>${esc(x.ke_text)}</strong><br>${esc(x.begruendung)}`;
        if (belege) html += `<br><span class="beleg">Belege: ${belege}</span>`;
        if (x.status === "wahrscheinlich") html += `<br><em>Rückfrage:</em> ${esc(x.rueckfrage)}<label class="unsichtbar" for="a-${esc(x.ke_id)}">Antwort</label><textarea id="a-${esc(x.ke_id)}" name="${esc(x.ke_id)}" placeholder="Deine Antwort"></textarea>`;
        if (x.status === "nicht") html = `<label><input type="checkbox" name="ke" value="${esc(x.ke_id)}" checked> ${html}</label>`;
        const li = document.createElement("li"); li.innerHTML = html;
        (listen[x.status] || listen.nicht).appendChild(li);
        const t = li.querySelector("textarea"); if (t && entwurf[x.ke_id]) t.value = entwurf[x.ke_id];
      }
      const leer = { 4: !listen.wahrscheinlich.children.length, 5: !listen.wahrscheinlich.children.length,
        6: !listen.nicht.children.length, 7: !listen.nicht.children.length };
      for (const [n, ist] of Object.entries(leer)) {
        $(".kw-leer", schritt(n)).hidden = !ist; $(".kw-voll", schritt(n)).hidden = ist;
      }
      if (!listen.sicher.children.length) listen.sicher.innerHTML = '<li class="leer">keine</li>';
    }
  }

  window.Kompaktwoche = { start, _test: { findeJSON, leseJSON, leseMaterial } };
})();
