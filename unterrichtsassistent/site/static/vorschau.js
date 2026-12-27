// vorschau.js – Dokument-Viewer für eine PDF, die erst im Browser entsteht oder ohne Viewer-Seite auf dem Server liegt
// (Kurztest-Seiten, tools/selbstcheck.py). Die Seite aus viewer.html (eingebettet) liegt in einem iframe; dessen Element trägt
// die Eigenschaft vorschau = {daten: Uint8Array, url, name, kennung, titel}. Hier entstehen daraus Seiten, Miniaturen und Links,
// danach übernimmt viewer.js wie bei jedem anderen Dokument. „Schließen“ löst am iframe das Ereignis „zu“ aus.
(async function () {
  "use strict";
  const a = window.frameElement && window.frameElement.vorschau, $ = (s) => document.querySelector(s);
  if (!a) { location.replace("../../"); return; }
  document.title = a.titel;
  $(".v-kennung").textContent = a.kennung;
  $(".v-titel h1").textContent = a.titel;
  $("#v-seiten").dataset.pdf = a.url;
  $(".v-pdf").href = $(".v-pdf-dl").href = a.url;
  $(".v-pdf-dl").download = a.name;
  const weiter = () => { const s = document.createElement("script"); s.src = "../viewer.js"; document.body.append(s); };
  try {
    window.pdfjsLib.GlobalWorkerOptions.workerSrc = "../vendor/pdfjs-3.11.174/pdf.worker.min.js";
    const dok = window.vorschauDokument = await window.pdfjsLib.getDocument({ data: a.daten, isEvalSupported: false }).promise;
    const mini = $(".v-miniaturen li"), seite = $(".v-seite");
    for (let nr = 1; nr <= dok.numPages; nr++) {
      const { width, height } = (await dok.getPage(nr)).getViewport({ scale: 1 }), m = mini.cloneNode(true), s = seite.cloneNode(true);
      m.firstElementChild.href = "#seite-" + nr;
      m.querySelector("span:last-child").textContent = "Seite " + nr;
      if (nr > 1) m.firstElementChild.removeAttribute("aria-current");
      s.id = "seite-" + nr;
      s.firstElementChild.setAttribute("aria-label", `Seite ${nr} von ${dok.numPages}`);
      for (const e of [m, s]) {
        for (const x of [e, ...e.querySelectorAll("[data-seite]")]) if (x.dataset.seite) x.dataset.seite = nr;
        e.querySelector(".v-bild").style.aspectRatio = width + " / " + height;
      }
      mini.before(m); seite.before(s);
    }
    mini.remove(); seite.remove();
    $("#v-seitenzahl").lastChild.textContent = " / " + dok.numPages;
  } catch (e) {
    window.vorschauDokument = null;
    $("#v-ohne-vorschau").hidden = false;
    $("#v-ohne-vorschau a").href = a.url;
    console.error(e);
  }
  weiter();
})();
