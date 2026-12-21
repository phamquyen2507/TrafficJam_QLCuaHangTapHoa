const $ = (id) => document.getElementById(id);
const cart = new Map();
let activePromotion = null;
let preview = {
  tong_tien_hang: 0,
  tien_giam: 0,
  tong_thanh_toan: 0,
  items: [],
};
const money = (n) =>
  new Intl.NumberFormat("vi-VN").format(Number(n || 0)) + " đ";
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
async function api(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await res
    .json()
    .catch(() => ({ detail: "Không đọc được phản hồi máy chủ." }));
  if (!res.ok) throw new Error(data.detail || "Có lỗi xảy ra.");
  return data;
}
async function loadProducts(keyword = "") {
  try {
    const items = await api(
      "/admin/api/sales/products?keyword=" + encodeURIComponent(keyword),
    );
    $("product-count").textContent = items.length + " sản phẩm";
    $("product-results").innerHTML = items.length
      ? items
          .map(
            (p) =>
              `<article class="sales-product-card"><h3>${esc(p.ten_sp)}</h3><div class="sales-product-meta">Mã: ${p.ma_sp} · ${esc(p.don_vi_tinh || "")}</div><div class="sales-product-meta">Tồn kho: ${p.so_luong_ton}</div><div class="sales-product-price">${money(p.gia_ban)}</div><button class="sales-add-btn" data-add="${p.ma_sp}" ${p.so_luong_ton <= 0 ? "disabled" : ""}>${p.so_luong_ton > 0 ? "Thêm vào giỏ" : "Hết hàng"}</button></article>`,
          )
          .join("")
      : '<div class="sales-empty">Không tìm thấy sản phẩm.</div>';
  } catch (e) {
    $("product-results").innerHTML =
      `<div class="sales-empty">${esc(e.message)}</div>`;
  }
}
function renderCart() {
  const rows = [...cart.values()];
  if (!rows.length) {
    $("cart-body").innerHTML =
      '<tr><td colspan="5" class="sales-empty">Chưa có sản phẩm.</td></tr>';
    preview = {
      tong_tien_hang: 0,
      tien_giam: 0,
      tong_thanh_toan: 0,
      items: [],
    };
  } else
    $("cart-body").innerHTML = rows
      .map(
        (p) =>
          `<tr><td class="cart-name">${esc(p.ten_sp)}</td><td>${money(p.gia_ban)}</td><td><div class="cart-qty"><button data-minus="${p.ma_sp}" aria-label="Giảm">−</button><span>${p.so_luong}</span><button data-plus="${p.ma_sp}" aria-label="Tăng">+</button></div></td><td>${money(p.gia_ban * p.so_luong)}</td><td><button class="cart-remove" data-remove="${p.ma_sp}" aria-label="Xóa">×</button></td></tr>`,
      )
      .join("");
  updateTotals();
}
async function updateTotals() {
  const rows = [...cart.values()].map((p) => ({
    ma_sp: p.ma_sp,
    so_luong: p.so_luong,
  }));
  if (rows.length) {
    try {
      preview = await api("/admin/api/sales/cart/preview", {
        method: "POST",
        body: JSON.stringify({
          items: rows,
          ma_kh: Number($("customer-select").value) || null,
          voucher: $("pos-code").value.trim().toUpperCase() || null,
          ma_km: activePromotion,
        }),
      });
    } catch (e) {
      preview = {
        tong_tien_hang: rows.reduce(
          (sum, r) => sum + cart.get(r.ma_sp).gia_ban * r.so_luong,
          0,
        ),
        tien_giam: 0,
        tong_thanh_toan: 0,
        items: [],
      };
      setMessage(e.message);
    }
  }
  $("subtotal").textContent = money(preview.tong_tien_hang);
  $("discount").textContent = money(preview.tien_giam);
  $("payable").textContent = money(preview.tong_thanh_toan);
  const cash = Number($("cash-received").value || 0);
  $("change").textContent = money(Math.max(0, cash - preview.tong_thanh_toan));
}
function setMessage(msg, success = false) {
  $("sales-message").textContent = msg || "";
  $("sales-message").className = "sales-message" + (success ? " success" : "");
}
$("product-results").addEventListener("click", async (e) => {
  const btn = e.target.closest("[data-add]");
  if (!btn) return;
  const id = Number(btn.dataset.add);
  try {
    const p = await api("/admin/api/sales/products?keyword=" + id);
    const found = p.find((x) => x.ma_sp === id);
    if (!found) throw new Error("Không tìm thấy sản phẩm.");
    const old = cart.get(id);
    if (old) {
      if (old.so_luong + 1 > found.so_luong_ton)
        throw new Error(`Sản phẩm chỉ còn ${found.so_luong_ton}.`);
      old.so_luong++;
    } else {
      if (found.so_luong_ton < 1) throw new Error("Sản phẩm đã hết hàng.");
      cart.set(id, { ...found, so_luong: 1 });
    }
    activePromotion = null;
    $("promotion-id").value = "";
    renderCart();
    setMessage("Đã thêm sản phẩm vào giỏ.", true);
  } catch (err) {
    setMessage(err.message);
  }
});
$("cart-body").addEventListener("click", (e) => {
  const plus = e.target.closest("[data-plus]"),
    minus = e.target.closest("[data-minus]"),
    remove = e.target.closest("[data-remove]");
  if (plus) {
    const id = Number(plus.dataset.plus);
    const p = cart.get(id);
    if (p.so_luong + 1 > p.so_luong_ton) {
      setMessage(`Sản phẩm chỉ còn ${p.so_luong_ton}.`);
      return;
    }
    p.so_luong++;
    activePromotion = null;
  } else if (minus) {
    const id = Number(minus.dataset.minus),
      p = cart.get(id);
    p.so_luong--;
    if (p.so_luong <= 0) cart.delete(id);
    activePromotion = null;
  } else if (remove) {
    cart.delete(Number(remove.dataset.remove));
    activePromotion = null;
  } else return;
  renderCart();
});
$("search-btn").addEventListener("click", () =>
  loadProducts($("product-search").value),
);
$("product-search").addEventListener("keydown", (e) => {
  if (e.key === "Enter") loadProducts(e.target.value);
});
$("clear-cart").addEventListener("click", () => {
  cart.clear();
  activePromotion = null;
  $("promotion-id").value = "";
  renderCart();
  setMessage("Đã xóa giỏ hàng.");
});
$("apply-promotion").addEventListener("click", async () => {
  const id = Number($("promotion-id").value);
  if (!id) {
    activePromotion = null;
    await updateTotals();
    setMessage("Đã bỏ khuyến mãi.");
    return;
  }
  activePromotion = id;
  await updateTotals();
  if (preview.khuyen_mai?.hop_le)
    setMessage(preview.khuyen_mai.thong_bao, true);
  else {
    setMessage(preview.khuyen_mai?.thong_bao || "Khuyến mãi không hợp lệ.");
    activePromotion = null;
    await updateTotals();
  }
});
$("cash-received").addEventListener("input", updateTotals);
$("payment-method").addEventListener("change", () => {
  if ($("payment-method").value !== "tien_mat") {
    $("cash-received").value = preview.tong_thanh_toan;
    updateTotals();
  }
});
$("cash-exact").addEventListener("click", () => {
  $("cash-received").value = preview.tong_thanh_toan;
  updateTotals();
});
$("pos-code").onchange = updateTotals;
$("customer-select").addEventListener("change", updateTotals);
$("checkout-btn").addEventListener("click", async () => {
  const items = [...cart.values()].map((p) => ({
    ma_sp: p.ma_sp,
    so_luong: p.so_luong,
  }));
  if (!items.length) {
    setMessage("Giỏ hàng đang trống.");
    return;
  }
  const btn = $("checkout-btn");
  btn.disabled = true;
  setMessage("Đang xử lý thanh toán...");
  try {
    if ($("pos-code").value || activePromotion) {
      await updateTotals();
      if (
        !preview.items.length ||
        !confirm(
          [
            preview.canh_bao,
            ...preview.items
              .filter((i) => i.tang)
              .map((i) => "Tặng " + i.so_luong + " × " + i.ten_sp + " (0đ)"),
            "Thanh toán " + money(preview.tong_thanh_toan) + "?",
          ]
            .filter(Boolean)
            .join("\n"),
        )
      )
        return;
    }
    const result = await api("/admin/api/sales/checkout", {
      method: "POST",
      body: JSON.stringify({
        items,
        voucher: $("pos-code").value.trim().toUpperCase() || null,
        ma_km: activePromotion,
        ma_kh: $("customer-select").value
          ? Number($("customer-select").value)
          : null,
        tien_khach_dua:
          $("payment-method").value === "tien_mat"
            ? Number($("cash-received").value || 0)
            : null,
        phuong_thuc: $("payment-method").value,
      }),
    });
    $("pos-code").value = "";
    $("receipt-number").textContent = "Mã hóa đơn: " + result.ma_don_hang;
    $("receipt-summary").innerHTML =
      `<div>Tổng tiền hàng: <b>${money(result.tong_tien_hang)}</b></div><div>Tiền giảm: <b>${money(result.tien_giam)}</b></div><div>Thanh toán: <b>${money(result.tong_thanh_toan)}</b></div><div>Tiền khách đưa: <b>${money(result.tien_khach_dua)}</b></div><div>Tiền thừa: <b>${money(result.tien_thua)}</b></div>`;
    $("receipt-detail-link").href =
      "/admin/invoices?keyword=" + result.ma_don_hang;
    $("receipt-modal").hidden = false;
    cart.clear();
    activePromotion = null;
    $("promotion-id").value = "";
    $("customer-search").value = "";
    $("customer-search").dispatchEvent(new Event("input"));
    $("cash-received").value = "";
    renderCart();
    loadProducts($("product-search").value);
    setMessage("Thanh toán thành công.", true);
  } catch (err) {
    setMessage(err.message);
  } finally {
    btn.disabled = false;
  }
});
function closeReceipt() {
  $("receipt-modal").hidden = true;
}
$("close-receipt").addEventListener("click", closeReceipt);
$("new-sale").addEventListener("click", closeReceipt);
$("receipt-modal").addEventListener("click", (e) => {
  if (e.target === $("receipt-modal")) closeReceipt();
});
loadProducts();
