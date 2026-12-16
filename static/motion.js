"use strict";

// Bewegung in der Oberfläche (nach allen anderen Skripten geladen, unabhängig von ihnen):
// Reiter und Segmente bekommen eine gleitende Markierung („Pille“), die beim Wechsel zum
// gewählten Eintrag gleitet. Die Ansichten zeichnen Reiter und Segmente oft per innerHTML neu;
// deshalb merkt sich das Skript die letzte Position je Leiste und lässt die neue Markierung von
// dort aus starten. Ohne aktiven Eintrag bleibt die normale Darstellung aus app.css.
// Gestaltung in app.css (Abschnitt „Bewegung“), unter prefers-reduced-motion ohne Übergang.
(() => {
  const BARS = ".segments, .tabs-inner";
  const last = new Map();             // Schlüssel der Leiste → letzte Position der Markierung
  const sizes = new WeakMap();         // Leiste → zuletzt gemessene Breite (ResizeObserver)
  let queued = false, instant = false;

  // Stabiler Schlüssel einer Leiste, auch wenn sie neu gezeichnet wurde
  function barKey(bar) {
    if (bar.id) return bar.id;
    const host = bar.parentElement?.closest("[id]");
    const index = host ? [...host.querySelectorAll(BARS)].indexOf(bar) : 0;
    return `${host?.id || "body"}:${index}:${bar.getAttribute("aria-label") || ""}`;
  }

  const resized = new ResizeObserver((entries) => {
    for (const { target, contentRect } of entries) {
      if (sizes.get(target) === contentRect.width) continue;  // erste Meldung nach observe()
      sizes.set(target, contentRect.width);
      schedule(true);
    }
  });

  function place(bar) {
    if (!bar.offsetParent) return;                            // ausgeblendet: Position bleibt gemerkt
    const active = bar.querySelector(":scope > .active");
    let pill = bar.querySelector(":scope > .glide");
    if (!active) {
      bar.classList.toggle("gliding", false);
      if (pill && !pill.hidden) pill.hidden = true;
      return;
    }
    const pos = { x: active.offsetLeft, y: active.offsetTop, w: active.offsetWidth, h: active.offsetHeight };
    const key = barKey(bar), before = last.get(key);
    if (!pill) {
      pill = document.createElement("span");
      pill.className = "glide";
      pill.setAttribute("aria-hidden", "true");
      bar.prepend(pill);
      if (!sizes.has(bar)) { sizes.set(bar, bar.getBoundingClientRect().width); resized.observe(bar); }
      if (before && !instant) {                               // neu gezeichnet: von der alten Stelle aus gleiten
        pill.style.transition = "none";
        apply(pill, before);
        void pill.offsetWidth;
        pill.style.transition = "";
      }
    }
    if (pill.hidden) pill.hidden = false;
    bar.classList.toggle("gliding", true);
    bar.classList.toggle("glide-instant", instant);
    apply(pill, pos);
    last.set(key, pos);
  }

  function apply(pill, { x, y, w, h }) {
    const transform = `translate(${x}px, ${y}px)`;
    if (pill.style.transform !== transform) pill.style.transform = transform;
    if (pill.style.width !== `${w}px`) pill.style.width = `${w}px`;
    if (pill.style.height !== `${h}px`) pill.style.height = `${h}px`;
  }

  function run() {
    queued = false;
    for (const bar of document.querySelectorAll(BARS)) place(bar);
    instant = false;
  }

  function schedule(now = false) {
    instant = instant || now;
    if (!queued) { queued = true; requestAnimationFrame(run); }
  }

  // Klassen und hidden nur bei echter Änderung setzen (toggle mit force), sonst entsteht eine Endlosschleife.
  // Nur Struktur, Klassen und Sichtbarkeit beobachten, nie style: sonst löst die eigene Positionierung neue Durchläufe aus
  new MutationObserver(() => schedule()).observe(document.body,
    { subtree: true, childList: true, attributes: true, attributeFilter: ["class", "hidden"] });
  window.addEventListener("resize", () => schedule(true));
  document.fonts?.ready.then(() => schedule(true));
  schedule(true);
})();
