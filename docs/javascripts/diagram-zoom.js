/* Zooming and panning of the stock-and-flow diagrams (see docs/diagrams.py).
   Buttons, pinch or Ctrl/Cmd + wheel to zoom, drag to move. Without JavaScript the
   diagram is shown fitted to the page width. */
(function () {
  const MIN = 0.1, MAX = 6;

  function setup(box) {
    if (box.dataset.ready) return;
    box.dataset.ready = "1";
    const frame = box.querySelector(".sf-frame");
    const svg = box.querySelector(".sf-diagram");
    const vb = svg.viewBox.baseVal;
    const bar = document.createElement("div");
    bar.className = "sf-bar";
    const level = document.createElement("span");
    let scale = 1;

    /* zoom to s and keep the point (cx, cy) of the frame where it is */
    function zoom(s, cx, cy) {
      s = Math.min(MAX, Math.max(MIN, s));
      if (cx === undefined) { cx = frame.clientWidth / 2; cy = frame.clientHeight / 2; }
      const x = (frame.scrollLeft + cx) / scale, y = (frame.scrollTop + cy) / scale;
      scale = s;
      svg.style.width = vb.width * s + "px";
      svg.style.height = vb.height * s + "px";
      frame.scrollLeft = x * s - cx;
      frame.scrollTop = y * s - cy;
      level.textContent = Math.round(s * 100) + "%";
    }
    const fit = () => zoom(Math.min(frame.clientWidth / vb.width,
      (document.fullscreenElement === box ? frame.clientHeight : Infinity) / vb.height));

    function button(text, title, action) {
      const b = document.createElement("button");
      b.type = "button"; b.textContent = text; b.title = title;
      b.setAttribute("aria-label", title);
      b.addEventListener("click", action);
      bar.appendChild(b);
    }
    button("−", "Zoom out", () => zoom(scale / 1.3));
    bar.appendChild(level);
    button("+", "Zoom in", () => zoom(scale * 1.3));
    button("Fit", "Fit the whole diagram", fit);
    button("100%", "Original size", () => zoom(1));
    if (box.requestFullscreen) {
      button("Full screen", "Full screen", () =>
        document.fullscreenElement ? document.exitFullscreen() : box.requestFullscreen());
      box.addEventListener("fullscreenchange", () => requestAnimationFrame(fit));
    }
    const hint = document.createElement("small");
    hint.textContent = "Drag to move, pinch or Ctrl/Cmd + scroll to zoom";
    bar.appendChild(hint);
    box.insertBefore(bar, frame);
    box.classList.add("sf-zoomable");

    frame.addEventListener("wheel", (e) => {
      if (!e.ctrlKey && !e.metaKey) return;      /* plain scrolling is left alone */
      e.preventDefault();
      const r = frame.getBoundingClientRect();
      /* a trackpad pinch sends many small steps, a mouse wheel few large ones */
      const step = Math.sign(e.deltaY) * Math.min(0.18, Math.abs(e.deltaY) * 0.012);
      zoom(scale * Math.exp(-step), e.clientX - r.left, e.clientY - r.top);
    }, { passive: false });

    let start = null, moved = false;
    frame.addEventListener("pointerdown", (e) => {
      if (e.button !== 0 || e.pointerType === "touch") return;
      moved = false;
      start = { x: e.clientX, y: e.clientY, l: frame.scrollLeft, t: frame.scrollTop };
    });
    window.addEventListener("pointermove", (e) => {
      if (!start) return;
      const dx = e.clientX - start.x, dy = e.clientY - start.y;
      if (!moved && Math.hypot(dx, dy) < 4) return;
      moved = true;
      frame.classList.add("sf-dragging");
      frame.scrollLeft = start.l - dx;
      frame.scrollTop = start.t - dy;
    });
    window.addEventListener("pointerup", () => {
      start = null;
      frame.classList.remove("sf-dragging");
    });
    /* the end of a drag is not a click on a variable */
    frame.addEventListener("click", (e) => {
      if (moved) { e.preventDefault(); e.stopPropagation(); moved = false; return; }
      if (e.target.closest("a") && document.fullscreenElement) document.exitFullscreen();
    }, true);
    frame.addEventListener("dragstart", (e) => e.preventDefault());
    fit();
  }

  const all = () => document.querySelectorAll(".sf-box").forEach(setup);
  /* the theme loads pages without a full reload and announces them here */
  if (window.document$) window.document$.subscribe(all);
  else document.addEventListener("DOMContentLoaded", all);
})();
