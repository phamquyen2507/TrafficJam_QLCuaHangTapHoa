(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const fmt = (n) =>
    new Intl.NumberFormat("vi-VN").format(Number(n || 0)) + " đ";
  const esc = (s) =>
    String(s ?? "").replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[c],
    );
  const cart = new Map();
  let products = [];
  const storageKey = "tsa-cart-v1";
  try {
    const saved = JSON.parse(sessionStorage.getItem(storageKey) || "[]");
    if (Array.isArray(saved))
      for (const r of saved) {
        if (
          Number.isSafeInteger(r.id) &&
          r.id > 0 &&
          Number.isSafeInteger(r.sl) &&
          r.sl > 0 &&
          Number.isFinite(r.gia) &&
          r.gia >= 0 &&
          Number.isFinite(r.stock) &&
          r.stock >= 0
        )
          cart.set(r.id, r);
      }
  } catch (_) {}
  function persistCart() {
    try {
      sessionStorage.setItem(storageKey, JSON.stringify([...cart.values()]));
    } catch (_) {}
    document.dispatchEvent(new Event("tsa:cart-updated"));
  }
  let requestSequence = 0;
  async function req(url, options = {}) {
    const res = await fetch(url, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        "X-Requested-With": "XMLHttpRequest",
        ...(options.headers || {}),
      },
    });
    const data = await res
      .json()
      .catch(() => ({ detail: "Không đọc được kết quả." }));
    if (!res.ok) {
      let msg =
        typeof data.detail === "string" ? data.detail : "Có lỗi xảy ra.";
      if (Array.isArray(data.detail))
        msg = data.detail
          .map((e) => `${e.loc?.at(-1) || "Thông tin"}: ${e.msg}`)
          .join("; ");
      throw Error(msg);
    }
    return data;
  }
  let page = 1,
    totalPages = 1;
  function catalogError(message) {
    const node = $("catalog-error");
    node.textContent = message;
    node.hidden = !message;
  }
  function promoLabel(k) {
    if (k.loai_giam.includes("_tang_"))
      return "Mua " + k.loai_giam[0] + " tặng 1";
    const type = String(k.loai_giam || "").toLowerCase();
    return ["phan_tram", "phần trăm", "phan tram"].includes(type)
      ? "Giảm " + Number(k.gia_tri_giam) + "%"
      : "Giảm " + fmt(k.gia_tri_giam) + " trên nhóm hàng áp dụng";
  }
  function card(p) {
    const promo = (p.khuyen_mai || [])
      .map(
        (k) =>
          `<p class="shop-promo"><strong>${esc(promoLabel(k))}</strong><br>Mã KM: ${esc(k.ma_km)} · ${esc(k.ten_km)}</p>`,
      )
      .join("");
    const img = p.anh_dai_dien
      ? `<img class="shop-product-image" data-product-image referrerpolicy="no-referrer" src="${esc(p.anh_dai_dien)}" alt="${esc(p.ten_sp)}" loading="lazy">`
      : `<div class="shop-product-placeholder">Chưa có ảnh</div>`;
    return `<article class="product"><a class="product-image-link" href="/khach/san-pham/${p.ma_sp}">${img}</a>${p.anh_dai_dien?.startsWith("https://") ? '<small class="image-reference">Ảnh tham khảo</small>' : ""}<p class="product-category-name">${esc(p.ten_danh_muc)}</p><h3><a class="product-title-link" href="/khach/san-pham/${p.ma_sp}">${esc(p.ten_sp)}</a></h3><p>${esc(p.quy_cach_dong_goi || p.don_vi_tinh || "")}</p><p class="${p.so_luong_ton > 0 ? "stock-available" : "stock-unavailable"}">${p.so_luong_ton > 0 ? "Còn hàng" : "Hết hàng"}</p><div class="price">${fmt(p.gia_ban)}</div>${p.so_danh_gia ? `<p class="detail-rating">★ ${Number(p.diem_trung_binh).toFixed(1)}/5 · ${p.so_danh_gia} đánh giá</p>` : ""}${promo}<a href="/khach/san-pham/${p.ma_sp}">Xem chi tiết</a><button type="button" data-add="${p.ma_sp}" ${p.so_luong_ton < 1 ? "disabled" : ""}>${p.so_luong_ton < 1 ? "Hết hàng" : "Thêm vào giỏ"}</button></article>`;
  }
  function updatePagination() {
    $("customer-page-info").textContent = "Trang " + page + "/" + totalPages;
    $("customer-prev").disabled = page <= 1;
    $("customer-next").disabled = page >= totalPages;
  }
  async function loadProducts() {
    const sequence = ++requestSequence;
    const min = $("customer-price-min"),
      max = $("customer-price-max");
    if (
      !min.validity.valid ||
      !max.validity.valid ||
      (min.value && max.value && Number(min.value) > Number(max.value))
    ) {
      catalogError(
        "Khoảng giá không hợp lệ. Giá từ phải nhỏ hơn hoặc bằng giá đến và không được âm.",
      );
      return;
    }
    catalogError("");
    $("customer-prev").disabled = true;
    $("customer-next").disabled = true;
    try {
      const params = new URLSearchParams({
        keyword: $("customer-search").value,
        sort: $("customer-sort").value,
        page: String(page),
        page_size: "20",
      });
      if ($("customer-category").value)
        params.set("ma_danh_muc", $("customer-category").value);
      if (min.value !== "") params.set("gia_min", min.value);
      if (max.value !== "") params.set("gia_max", max.value);
      const result = await req("/khach/api/danh-sach?" + params);
      if (sequence !== requestSequence) return;
      products = result.items;
      page = result.page;
      totalPages = result.total_pages;
      const first = result.total ? (page - 1) * result.page_size + 1 : 0;
      $("product-count").textContent = result.total
        ? first +
          "–" +
          (first + products.length - 1) +
          " / " +
          result.total +
          " sản phẩm"
        : "0 sản phẩm";
      $("customer-products").innerHTML = products.length
        ? products.map(card).join("")
        : "<p>Không có sản phẩm phù hợp. Hãy thử xóa bộ lọc.</p>";
      updatePagination();
    } catch (e) {
      if (sequence === requestSequence) {
        catalogError(e.message);
        updatePagination();
      }
    }
  }
  function cartNotice(message, error = false) {
    const node = $("cart-update-note");
    node.textContent = message;
    node.hidden = !message;
    node.classList.toggle("alert", error);
    node.classList.toggle("success", !error);
  }
  function render() {
    persistCart();
    const rows = [...cart.values()];
    $("cart-count").textContent = rows.reduce((n, r) => n + r.sl, 0);
    $("customer-cart").innerHTML = rows.length
      ? rows
          .map(
            (r) =>
              `<div class="cart-line"><div><strong>${esc(r.ten)}</strong><small>${fmt(r.gia)} × ${r.sl}</small></div><div class="cart-actions"><button type="button" data-minus="${r.id}" aria-label="Giảm">−</button>${r.sl}<button type="button" data-plus="${r.id}" aria-label="Tăng">+</button></div></div>`,
          )
          .join("")
      : '<p class="muted">Chưa có sản phẩm.</p>';
    const total = rows.reduce((n, r) => n + r.sl * r.gia, 0);
    $("cart-total").textContent = fmt(total);
    $("cart-discount").textContent = fmt(0);
    $("cart-payable").textContent = fmt(total);
  }
  $("customer-products").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-add]");
    if (!btn) return;
    const p = products.find((x) => x.ma_sp === Number(btn.dataset.add));
    if (!p) return;
    const old = cart.get(p.ma_sp);
    if (old) {
      if (old.sl >= p.so_luong_ton)
        return cartNotice("Không đủ tồn kho.", true);
      old.sl++;
      old.gia = Number(p.gia_ban);
      old.stock = p.so_luong_ton;
      old.ten = p.ten_sp;
    } else
      cart.set(p.ma_sp, {
        id: p.ma_sp,
        ten: p.ten_sp,
        gia: Number(p.gia_ban),
        sl: 1,
        stock: p.so_luong_ton,
      });
    render();
    cartNotice("Đã thêm sản phẩm vào giỏ hàng.");
  });
  $("customer-cart").addEventListener("click", (e) => {
    const plus = e.target.closest("[data-plus]"),
      minus = e.target.closest("[data-minus]");
    if (plus) {
      const p = cart.get(Number(plus.dataset.plus));
      if (p.sl >= p.stock) return cartNotice("Không đủ tồn kho.", true);
      p.sl++;
    } else if (minus) {
      const id = Number(minus.dataset.minus),
        p = cart.get(id);
      p.sl--;
      if (p.sl < 1) cart.delete(id);
    } else return;
    render();
    cartNotice("Đã cập nhật giỏ hàng.");
  });
  let searchTimer;
  function resetPage() {
    clearTimeout(searchTimer);
    page = 1;
    loadProducts();
  }
  $("catalog-filters").addEventListener("submit", (e) => {
    e.preventDefault();
    resetPage();
  });
  $("customer-category").addEventListener("change", resetPage);
  $("customer-sort").addEventListener("change", resetPage);
  $("customer-search").addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(resetPage, 220);
  });
  $("customer-clear-filters").addEventListener("click", () => {
    [
      "customer-search",
      "customer-category",
      "customer-price-min",
      "customer-price-max",
    ].forEach((id) => ($(id).value = ""));
    $("customer-sort").value = "default";
    resetPage();
  });
  $("customer-prev").addEventListener("click", () => {
    if (page > 1) {
      page--;
      loadProducts();
    }
  });
  $("customer-next").addEventListener("click", () => {
    if (page < totalPages) {
      page++;
      loadProducts();
    }
  });
  // Giỏ lưu theo phiên trình duyệt; đối chiếu lại dữ liệu khi quay lại trang.
  async function reconcileSavedCart() {
    if (!cart.size) return;
    try {
      const current = new Map(
        (await req("/khach/api/san-pham")).map((p) => [p.ma_sp, p]),
      );
      let changed = false;
      for (const [id, r] of cart) {
        const p = current.get(id);
        if (!p || p.so_luong_ton < 1) {
          cart.delete(id);
          changed = true;
          continue;
        }
        const qty = Math.min(r.sl, p.so_luong_ton);
        if (qty !== r.sl || Number(p.gia_ban) !== r.gia) changed = true;
        r.sl = qty;
        r.gia = Number(p.gia_ban);
        r.stock = p.so_luong_ton;
        r.ten = p.ten_sp;
      }
      render();
      if (changed)
        cartNotice("Giỏ hàng đã được cập nhật theo giá và tồn kho mới nhất.");
    } catch (_) {}
  }
  // Đọc sản phẩm từ CSDL ngay khi trang tải; không phụ thuộc form thanh toán.
  render();
  reconcileSavedCart();
  loadProducts();
  if ($("place-order")) {
    function syncFulfillment() {
      const pickup = $("order-fulfillment").value === "nhan_tai_cua_hang";
      $("order-address-wrap").hidden = pickup;
      $("receiver-address").required = !pickup;
      $("pickup-info").hidden = !pickup;
      $("shipping-note").hidden = pickup;
      $("place-order").textContent = pickup
        ? "Đặt hàng – Đến cửa hàng nhận"
        : "Đặt hàng giao tận nơi";
      const payOption = $("order-payment").querySelector('option[value="cod"]');
      payOption.textContent = pickup
        ? "Thanh toán khi đến nhận hàng"
        : "Thanh toán khi nhận hàng (COD)";
      const byTransfer = $("order-payment").value === "chuyen_khoan";
      const paymentNote = $("payment-note");
      if (paymentNote)
        paymentNote.textContent = byTransfer
          ? "Chuyển khoản thủ công: nhân viên phải xác minh đã nhận tiền; hệ thống không tự kiểm tra ngân hàng."
          : pickup
            ? "Chỉ thanh toán khi đến cửa hàng nhận. Nhân viên ghi nhận tiền sau khi giao hàng tại quầy."
            : "COD: thanh toán khi nhận hàng. Nhân viên ghi nhận tiền sau khi giao hàng thành công.";
    }
    $("order-fulfillment").addEventListener("change", syncFulfillment);
    $("order-payment").addEventListener("change", syncFulfillment);
    syncFulfillment();
    req("/khach/api/ho-so")
      .then((profile) => {
        $("receiver-name").value = profile.ho_ten || "";
        $("receiver-phone").value = profile.so_dien_thoai || "";
        $("receiver-address").value = profile.dia_chi || "";
      })
      .catch(() => {});
    $("preview-order").addEventListener("click", async () => {
      const error = $("order-error");
      error.hidden = true;
      if (!cart.size) {
        error.hidden = false;
        error.textContent = "Giỏ hàng trống.";
        return;
      }
      try {
        const result = await req("/khach/api/gio-hang/tinh-tien", {
          method: "POST",
          body: JSON.stringify({
            items: [...cart.values()].map((r) => ({
              ma_sp: r.id,
              so_luong: r.sl,
            })),
            voucher: $("wallet").value || null,
            ma_km: $("promotion-number").value
              ? Number($("promotion-number").value)
              : null,
          }),
        });
        if ($("promotion-number").value && !result.khuyen_mai?.hop_le)
          throw Error(result.khuyen_mai?.ly_do || "Khuyến mãi không hợp lệ.");
        $("gifts").textContent =
          result.items
            .filter((i) => i.tang)
            .map((i) => "Tặng " + i.so_luong + " × " + i.ten_sp + " (0đ)")
            .join(" · ") +
          " " +
          result.canh_bao;
        $("cart-discount").textContent = fmt(result.tien_giam);
        $("cart-payable").textContent = fmt(result.tong_thanh_toan);
      } catch (e) {
        error.hidden = false;
        error.textContent = e.message;
      }
    });
    $("place-order").addEventListener("click", async () => {
      const error = $("order-error"),
        success = $("order-success");
      error.hidden = true;
      success.hidden = true;
      if (!cart.size) {
        error.textContent = "Giỏ hàng đang trống.";
        error.hidden = false;
        return;
      }
      const payload = {
        items: [...cart.values()].map((r) => ({ ma_sp: r.id, so_luong: r.sl })),
        ten_nguoi_nhan: $("receiver-name").value,
        so_dien_thoai: $("receiver-phone").value,
        dia_chi:
          $("order-fulfillment").value === "nhan_tai_cua_hang"
            ? ""
            : $("receiver-address").value,
        hinh_thuc_nhan: $("order-fulfillment").value,
        phuong_thuc: $("order-payment").value,
        voucher: $("wallet").value || null,
        ma_km: $("promotion-number").value
          ? Number($("promotion-number").value)
          : null,
      };
      const btn = $("place-order");
      btn.disabled = true;
      try {
        const bill = await req("/khach/api/gio-hang/tinh-tien", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        if (
          (payload.voucher || payload.ma_km) &&
          !confirm(
            [
              bill.canh_bao,
              ...bill.items
                .filter((i) => i.tang)
                .map((i) => "Tặng " + i.so_luong + " × " + i.ten_sp + " (0đ)"),
              "Đặt đơn " + fmt(bill.tong_thanh_toan) + "?",
            ]
              .filter(Boolean)
              .join("\n"),
          )
        )
          return;
        const data = await req("/khach/api/dat-hang", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        success.innerHTML = `Đã tạo đơn <b>#${data.ma_don_hang}</b> (${fmt(data.tong_thanh_toan)}). <a href="/khach/don-hang">Xem trạng thái đơn</a>.`;
        success.hidden = false;
        if (payload.voucher) $("wallet").selectedOptions[0].remove();
        $("wallet").value = "";
        $("gifts").textContent = "";
        cart.clear();
        render();
        await loadProducts();
      } catch (e) {
        error.textContent = e.message;
        error.hidden = false;
      } finally {
        btn.disabled = false;
      }
    });
  }
})();
