/* Navigation, reproducible views and table affordances. No remote requests. */
(() => {
  "use strict";
  const one = s => document.querySelector(s);
  const all = s => [...document.querySelectorAll(s)];
  const directory = one(".ui-directory");
  const show = () => {
    if (!directory.open) directory.showModal();
  };
  all("[data-directory]").forEach(b => b.addEventListener("click", show));
  directory.querySelector(".ui-close").addEventListener("click", () => directory.close());
  directory.addEventListener("click", e => {
    const box = directory.getBoundingClientRect();
    if (e.target === directory &&
      (e.clientX < box.left || e.clientX > box.right || e.clientY < box.top || e.clientY > box.bottom)) directory.close();
  });
  document.addEventListener("keydown", e => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      if (directory.open) directory.close(); else show();
    }
  });

  const reset = one("[data-reset]");
  if (!reset) return;
  const page = document.body.dataset.page;
  const riskPage = page === "risk";
  const plan = () => one("[data-plan][aria-pressed=true]")?.dataset.plan;
  const selects = all("main select[id]");
  const cover = one("#cover");
  const inputs = cover ? [...selects,cover] : selects;
  const defaults = new Map(inputs.map(node => [node.id, node.value]));
  if (page === "allocation") defaults.set("plan","shared");
  if (riskPage) {
    defaults.set("plan","step");
    defaults.set("cover","6");
  }
  const current = () => {
    const values = new Map(inputs.map(node => [node.id, node.value]));
    if (riskPage) values.set("plan",plan());
    return values;
  };
  function apply(params) {
    // Update upstream selectors first, since sample changes rebuild the allowed history lengths.
    for (const input of selects) {
      const value = params.get(input.id);
      if (value !== input.value && [...input.options].some(opt => opt.value === value)) {
        input.value = value;
        input.dispatchEvent(new Event("change"));
      }
    }
    if (riskPage) {
      const target = all("[data-plan]").find(b => b.dataset.plan === params.get("plan"));
      if (target && target.dataset.plan !== plan()) target.click();
      const v = params.get(cover.id);
      if (v !== null && /^(?:[0-9]|1[0-9]|20)$/.test(v)) {
        cover.value = v;
        cover.dispatchEvent(new Event("input"));
      }
    }
  }
  function renderTools() {
    const values = current();
    reset.disabled = [...values].every(([id,v]) => v === defaults.get(id));
    // Only the five feasible standard-budget plans can move between A and B.
    if (page === "allocation" || riskPage) {
      const other = riskPage ? "allocation" : "risk";
      const key = values.get("plan");
      const ok = ["shared","cash","light","step","buffer"].includes(key);
      all('a[data-to="'+other+'"]').forEach(a => {
        a.setAttribute("href","../"+other+"/index.html?plan="+(ok?key:"shared"));
      });
    }
  }
  function viewURL() {
    // Offline previews must never share the computer's file path.
    const url = location.protocol === "file:"
      ? new URL(document.body.dataset.share, "https://josh-vonneumann.github.io/semiconductor-supply-planning/")
      : new URL(location.href);
    url.hash = "";
    url.search = "";
    // A grid selection can differ from the named policy, so serialize both.
    for (const [id,value] of current()) {
      if (defaults.get(id) !== value || (riskPage && id === "cover")) url.searchParams.set(id,value);
    }
    return url.href;
  }
  const params = new URLSearchParams(location.search);
  apply(params);
  const part = one("#part");
  if (part && part.value === params.get("part")) part.closest("details").open = true;
  renderTools();
  function changed() {
    renderTools();
    if (location.protocol.startsWith("http")) {
      const view = new URL(viewURL());
      if (reset.disabled) view.search = "";
      view.hash = location.hash;
      if (view.href !== location.href) history.replaceState(null,"",view.href);
    }
  }
  const content = one("main");
  content.addEventListener("change", changed);
  content.addEventListener("input", renderTools);
  content.addEventListener("click", e => {
    if (e.target.closest("[data-plan],#buy,#add")) queueMicrotask(changed);
  });
  window.addEventListener("pageshow",renderTools);
  reset.addEventListener("click", () => {
    apply(defaults);
    renderTools();
    if (location.protocol.startsWith("http") && location.search) {
      history.replaceState(null, "", location.pathname);
    }
  });
  let expiry;
  one("[data-copy]").addEventListener("click", async () => {
    const url = viewURL();
    const status = one(".ui-copy-status");
    try {
      await navigator.clipboard.writeText(url);
      status.textContent = "View link copied";
      clearTimeout(expiry);
      expiry = setTimeout(() => {status.textContent = ""}, 2600);
    } catch {
      window.prompt("Copy this view link",url);
    }
  });

  // A visible edge and an explicit scroll hint only appear when a table is wider than its viewport.
  function measure(node) {
    const more = node.scrollWidth - node.clientWidth > 2;
    node.classList.toggle("ui-wide",more);
    node.classList.toggle("ui-at-end",node.scrollWidth - node.scrollLeft - node.clientWidth < 2);
    if (more) {
      if (!node.nextElementSibling?.classList.contains("ui-scroll-help")) {
        const hint = document.createElement("span");
        hint.className = "ui-scroll-help";
        hint.textContent = "Scroll sideways for more columns";
        node.after(hint);
      }
      node.tabIndex = 0;
      node.setAttribute("role","region");
      if (!node.hasAttribute("aria-label")) {
        const label = node.querySelector("table")?.getAttribute("aria-label");
        node.setAttribute("aria-label",label || "Scrollable data table");
      }
    } else {
      node.removeAttribute("tabindex");
    }
  }
  all("main .scroll").forEach(node => {
    const observer = new ResizeObserver(() => measure(node));
    node.addEventListener("scroll", () => measure(node), {passive:true});
    observer.observe(node);
    if (node.querySelector("table")) observer.observe(node.querySelector("table"));
    measure(node);
  });
})();
