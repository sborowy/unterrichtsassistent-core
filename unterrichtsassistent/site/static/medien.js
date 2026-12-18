// medien.js – Seite „Medien freigeben“ (seiten/medien.html, tools/website.py, docs/medien/medien-todo.md).
// Die Seite ist statisch und ändert nichts: Die Knöpfe setzen einen Prompt zusammen und kopieren ihn in die
// Zwischenablage. Die Lehrkraft schickt ihn dem Assistenten, der dann tools/medien_todos.py freigeben ausführt.
// Vorgemerkte Freigaben bleiben im Browser (localStorage), bis sie kopiert sind.
(function () {
  "use strict";
  const SPEICHER = "medien-vormerkungen";

  const datum = () => {
    const d = new Date();
    const zwei = (n) => String(n).padStart(2, "0");
    return { de: `${zwei(d.getDate())}.${zwei(d.getMonth() + 1)}.${d.getFullYear()}`,
             iso: `${d.getFullYear()}-${zwei(d.getMonth() + 1)}-${zwei(d.getDate())}` };
  };

  function zeile(el) {
    // Prompt-Zeile des Knopfs plus Anmerkung des Todos (Eingabefeld im selben Abschnitt)
    const abschnitt = el.closest(".medien-todo-eintrag");
    const anm = abschnitt && abschnitt.querySelector("[data-medien-anmerkung]");
    const text = anm && anm.value.trim();
    return el.dataset.prompt + (text ? `; Anmerkung der Lehrkraft: ${text}` : "");
  }

  function prompt(wurzel, zeilen) {
    const d = datum();
    const f = (s) => s.replace("{datum}", d.de).replace("{iso}", d.iso);
    return [f(wurzel.dataset.kopf), ...zeilen, f(wurzel.dataset.fuss)].join("\n");
  }

  async function kopiere(wurzel, text) {
    const status = wurzel.querySelector(".medien-status");
    const vorschau = wurzel.querySelector(".medien-vorschau pre");
    if (vorschau) vorschau.textContent = text;
    let ok = false;
    try {
      if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(text); ok = true; }
    } catch (e) { ok = false; }
    if (!ok) {                                   // Rückfall (http ohne TLS, file://): Textfeld markieren und kopieren
      const ta = document.createElement("textarea");
      ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      ta.remove();
    }
    if (status) status.textContent = ok ? "Prompt kopiert. Füge ihn beim Assistenten ein."
      : "Kopieren nicht möglich: Prompt unten unter „Zuletzt kopierter Prompt“ markieren und kopieren.";
    if (!ok && vorschau) vorschau.closest("details").open = true;
    return ok;
  }

  function start(inhalt) {
    const wurzel = inhalt.querySelector(".medien-seite");
    if (!wurzel) return;
    const auswahlKnopf = wurzel.querySelector("[data-medien-auswahl]");
    const kaesten = [...wurzel.querySelectorAll("[data-medien-vormerken]")];
    let gemerkt = [];
    try { gemerkt = JSON.parse(localStorage.getItem(SPEICHER) || "[]"); } catch (e) { gemerkt = []; }
    kaesten.forEach((k) => { k.checked = gemerkt.includes(k.dataset.prompt); });
    const aktualisiere = () => {
      const n = kaesten.filter((k) => k.checked).length;
      auswahlKnopf.disabled = n === 0;
      auswahlKnopf.textContent = `Vorgemerkte kopieren (${n})`;
      try { localStorage.setItem(SPEICHER, JSON.stringify(kaesten.filter((k) => k.checked).map((k) => k.dataset.prompt))); }
      catch (e) { /* ohne Speicher weiter */ }
    };
    kaesten.forEach((k) => k.addEventListener("change", aktualisiere));
    wurzel.querySelectorAll("[data-medien-kopieren]").forEach((b) =>
      b.addEventListener("click", () => kopiere(wurzel, prompt(wurzel, [zeile(b)]))));
    auswahlKnopf.addEventListener("click", async () => {
      const gewaehlt = kaesten.filter((k) => k.checked);
      if (await kopiere(wurzel, prompt(wurzel, gewaehlt.map(zeile)))) {
        gewaehlt.forEach((k) => { k.checked = false; });
        aktualisiere();
      }
    });
    aktualisiere();
  }

  window.Medien = { start };
})();
