// Progressive enhancement only: every page works without this file.
(function () {
  "use strict";

  function initIndex() {
    if (!document.body.classList.contains("page-index")) return;
    const grid = document.querySelector(".grid");
    if (!grid) return;
    const cards = Array.from(grid.querySelectorAll(".card"));
    const chips = Array.from(document.querySelectorAll(".chip"));
    const soldLine = document.querySelector(".sold-toggle");
    const empty = document.querySelector(".empty");
    const hideDefault = soldLine.dataset.hideDefault === "true";
    const soldCount = cards.filter((c) => c.dataset.status === "sold").length;

    // URL hash: "#sport", "#sport,prodane" (show sold), "#bez-prodanych" (hide sold)
    function readHash() {
      const state = { category: "", showSold: !hideDefault };
      location.hash.replace(/^#/, "").split(",").filter(Boolean).forEach((token) => {
        if (token === "prodane") state.showSold = true;
        else if (token === "bez-prodanych") state.showSold = false;
        else state.category = decodeURIComponent(token);
      });
      return state;
    }

    function writeHash() {
      const tokens = [];
      if (state.category) tokens.push(state.category);
      if (state.showSold === hideDefault) tokens.push(state.showSold ? "prodane" : "bez-prodanych");
      const hash = tokens.join(",");
      history.replaceState(null, "", hash ? "#" + hash : location.pathname + location.search);
    }

    const visibleFor = (category) =>
      cards.filter((c) =>
        (!category || c.dataset.category === category) &&
        (state.showSold || c.dataset.status !== "sold"));

    function render() {
      const visible = new Set(visibleFor(state.category));
      cards.forEach((c) => { c.hidden = !visible.has(c); });
      chips.forEach((chip) => {
        const key = chip.dataset.filter;
        const count = visibleFor(key).length;
        chip.querySelector(".count").textContent = count;
        chip.setAttribute("aria-pressed", String(key === state.category));
        chip.hidden = Boolean(key) && count === 0 && key !== state.category;
      });
      empty.hidden = visible.size > 0;
      soldLine.hidden = soldCount === 0;
      soldLine.querySelector(".sold-text").textContent = state.showSold
        ? "Zobrazují se i prodané věci (" + soldCount + ")."
        : "Prodané věci (" + soldCount + ") jsou skryté.";
      soldLine.querySelector("button").textContent = state.showSold ? "Skrýt" : "Zobrazit";
    }

    let state = readHash();
    chips.forEach((chip) => chip.addEventListener("click", () => {
      state.category = chip.dataset.filter;
      writeHash();
      render();
    }));
    soldLine.querySelector("button").addEventListener("click", () => {
      state.showSold = !state.showSold;
      writeHash();
      render();
    });
    empty.querySelector("button").addEventListener("click", () => {
      state = { category: "", showSold: true };
      writeHash();
      render();
    });
    window.addEventListener("hashchange", () => { state = readHash(); render(); });
    render();
  }

  function initGallery() {
    const gallery = document.querySelector(".gallery");
    if (!gallery) return;
    const track = gallery.querySelector(".gallery-track");
    const slides = track.querySelectorAll(".gallery-slide");
    const current = gallery.querySelector(".gallery-current");
    if (slides.length < 2) return;
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const index = () => Math.round(track.scrollLeft / track.clientWidth);
    const go = (i) => {
      const target = Math.max(0, Math.min(slides.length - 1, i));
      track.scrollTo({ left: target * track.clientWidth, behavior: reduceMotion ? "auto" : "smooth" });
    };
    gallery.querySelector(".gallery-prev").addEventListener("click", () => go(index() - 1));
    gallery.querySelector(".gallery-next").addEventListener("click", () => go(index() + 1));
    track.addEventListener("keydown", (e) => {
      if (e.key === "ArrowLeft") { e.preventDefault(); go(index() - 1); }
      if (e.key === "ArrowRight") { e.preventDefault(); go(index() + 1); }
    });
    track.addEventListener("scroll", () => { current.textContent = index() + 1; }, { passive: true });
  }

  function initCopy() {
    if (!navigator.clipboard) return;
    document.querySelectorAll("button.copy").forEach((button) => {
      const email = button.parentElement.querySelector(".email");
      button.hidden = false;
      button.addEventListener("click", () => {
        navigator.clipboard.writeText(email.textContent.trim()).then(() => {
          button.textContent = "Zkopírováno";
          setTimeout(() => { button.textContent = "Kopírovat"; }, 2000);
        });
      });
    });
  }

  initIndex();
  initGallery();
  initCopy();
})();
