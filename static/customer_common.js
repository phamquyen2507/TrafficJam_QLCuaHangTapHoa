(() => {
  "use strict";
  function fallback(img) {
    if (!(img instanceof HTMLImageElement) || !img.hasAttribute("data-product-image") || img.getAttribute("src") === "/static/img/product-default.png") return;
    img.src = "/static/img/product-default.png";
  }
  document.addEventListener("error", e => fallback(e.target), true);
  document.querySelectorAll("img[data-product-image]").forEach(img=>{if(img.complete&&!img.naturalWidth)fallback(img);});
  const key = "tsa-cart-v1";
  function updateHeader() {
    const badge = document.getElementById("header-cart-count");
    if (!badge) return;
    let count = 0;
    try {
      const rows = JSON.parse(sessionStorage.getItem(key) || "[]");
      if (Array.isArray(rows)) count = rows.reduce((n, r) => n + (Number.isSafeInteger(r.sl) && r.sl > 0 ? r.sl : 0), 0);
    } catch (_) {}
    badge.textContent = String(count);
    badge.hidden = !count;
  }
  updateHeader();
  document.addEventListener("tsa:cart-updated", updateHeader);
  document.getElementById("customer-logout")?.addEventListener("submit", () => {
    try { sessionStorage.removeItem(key); } catch (_) {}
  });
})();
