(() => {
  const $ = (id) => document.getElementById(id),
    money = (n) => n.toLocaleString("vi-VN");
  const esc = (s) =>
    String(s)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;");
  const form = document.querySelector('form[action="/khach/dang-ky"]');
  if (form) {
    const check = () => {
      const f = form.elements;
      const valid = {
        ho_ten:
          f.ho_ten.value.trim().length >= 2 && /\p{L}/u.test(f.ho_ten.value),
        so_dien_thoai: /^(0|\+84)[35789]\d{8}$/.test(
          f.so_dien_thoai.value.replace(/[\s().-]/g, ""),
        ),
        email: /^[^\s@]+@[^\s@.]+(\.[^\s@.]+)+$/.test(f.email.value.trim()),
        dia_chi: f.dia_chi.value.trim().length >= 5,
        mat_khau: f.mat_khau.value.trim().length >= 8,
        nhap_lai: f.mat_khau.value === f.nhap_lai.value,
      };
      for (const [name, ok] of Object.entries(valid))
        f[name].setCustomValidity(
          ok
            ? ""
            : {
                dia_chi: "Nhập địa chỉ từ 5 ký tự.",
                nhap_lai: "Mật khẩu không khớp.",
                so_dien_thoai: "Nhập số di động Việt Nam.",
              }[name] || "Kiểm tra lại trường này.",
        );
    };
    form.addEventListener("input", check);
    form.addEventListener("submit", (e) => {
      check();
      if (!form.reportValidity()) e.preventDefault();
    });
  }
  if (!$("consent")) return;
  const label = (v) =>
    v.loai_giam === "tien_co_dinh"
      ? money(v.gia_tri_giam) + "đ"
      : v.loai_giam === "phan_tram"
        ? v.gia_tri_giam + "%"
        : "100% một món";
  const terms = (v) =>
    label(v) +
    (v.don_toi_thieu_vnd
      ? " · Đơn từ " + money(v.don_toi_thieu_vnd) + "đ"
      : "") +
    (v.giam_toi_da_vnd ? " · Tối đa " + money(v.giam_toi_da_vnd) + "đ" : "") +
    (v.ap_dung_cung_khuyen_mai_dot ? " · Kèm quà" : " · Không kèm quà");
  async function api(action = "", data) {
    const res = await fetch(
      "/khach/api/thanh-vien" + action,
      data
        ? {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-Requested-With": "XMLHttpRequest",
            },
            body: JSON.stringify(data),
          }
        : {},
    );
    const obj = await res.json();
    if (!res.ok) throw Error(obj.detail);
    return obj;
  }
  async function render() {
    const s = await api();
    $("consent").innerHTML = s.dong_y
      ? "Đã đồng ý chính sách bảo mật."
      : '<p>Để đặt hàng, vui lòng đọc <a target="_blank" rel="noopener" href="/static/quyen_rieng_tu_khach_hang.html">chính sách bảo mật và quyền riêng tư</a>.</p><button type="button" data-act="dong-y">Tôi đồng ý</button>';
    if ($("place-order")) {
      $("place-order").disabled = !s.dong_y;
      $("wallet").length = 1;
      for (const v of s.vi.filter((v) => v.trang_thai === "chua_dung"))
        $("wallet").add(
          new Option(terms(v) + " · " + v.han + " · " + v.ma, v.ma),
        );
      return;
    }
    if (!s.dong_y || !s.tham_gia) {
      $("benefits").innerHTML = s.dong_y ? '<p>Tham gia tích điểm để đổi voucher và chơi mini game.</p><button data-act="tham-gia" type="button">Tôi đồng ý tham gia tích điểm</button>' : '<p>Vui lòng đồng ý chính sách quyền riêng tư trước.</p>';
      return;
    }
    const n = s.diem_con_lai,
      m = s.config.moc_diem_quy_doi;
    $("benefits").innerHTML = `
 <div class="member-grid">
 <article><small>HẠNG THẺ</small><h3>${esc(s.hang)}</h3>Đã chi ${money(s.tong)}đ<p>${s.thieu ? "Còn " + money(s.thieu) + "đ để lên hạng" : "Bạn đã đạt hạng cao nhất."}</p></article>
 <article><small>SỐ DƯ</small><h3>${money(n)} điểm = ${money(n)}đ</h3><progress value="${Math.min(n, m)}" max="${m}"></progress><a href="#exchange">Đổi voucher</a></article>
 <article><small>ĐIỂM DANH HẰNG NGÀY · CHUỖI ${s.streak} NGÀY</small><h3>+${s.award} điểm = ${s.award}đ</h3><progress value="${s.streak ? ((s.streak - 1) % 30) + 1 : 0}" max="30"></progress>${s.streak && s.streak % 30 === 0 ? "Lần điểm danh liên tiếp tiếp theo được tăng 10 điểm" : "Còn " + (30 - (s.streak % 30)) + " ngày để hoàn thành chu kỳ +10 điểm"}<p><button data-act="diem-danh" ${s.done ? "disabled" : ""}>${s.done ? "Đã điểm danh" : "Điểm danh"}</button></p></article>
 </div>
 <h3 id="exchange">Đổi voucher · 10.000 điểm = 10.000đ</h3>
 <div class="member-grid">${s.mau.map((v) => `<article><b>${esc(v.ten)}</b><p>${terms(v)}</p><p>${v.so_ngay} ngày · Còn ${v.ton} · Tối đa ${v.gioi_han} mã/khách</p><button data-act="doi" data-id="${v.id}" data-version="${s.lich_su[0]?.id || 0}" ${v.ton && n >= v.diem_can_doi ? "" : "disabled"}>Đổi ${money(v.diem_can_doi)} điểm</button></article>`).join("")}</div>
 <h3>Ví voucher của tôi (${s.vi.length})</h3><div class="tsa-wallet-grid">${s.vi.map(v=>`<article class="tsa-voucher ${v.trang_thai==='chua_dung'?'':'tsa-voucher-inactive'}"><div class="tsa-voucher-top"><strong>${esc(label(v))}</strong><span>${esc(({chua_dung:'Chưa dùng',da_dung:'Đã dùng',het_han:'Hết hạn'})[v.trang_thai]||v.trang_thai)}</span></div><b class="tsa-voucher-code">${esc(v.ma)}</b><dl><dt>Nguồn</dt><dd>${v.nguon_phat==='doi_diem'?'Đổi điểm':'Rút thẻ'}</dd><dt>Đơn tối thiểu</dt><dd>${v.don_toi_thieu_vnd?money(v.don_toi_thieu_vnd)+'đ':'Không yêu cầu'}</dd><dt>Giảm tối đa</dt><dd>${v.giam_toi_da_vnd?money(v.giam_toi_da_vnd)+'đ':'Không quy định'}</dd><dt>Điều kiện</dt><dd>${v.ap_dung_cung_khuyen_mai_dot?'Kèm quà':'Không kèm quà'}</dd><dt>Hạn sử dụng</dt><dd>${esc(v.han)}</dd></dl></article>`).join('') || '<p>Bạn chưa có voucher.</p>'}</div>
 <details><summary>Lịch sử điểm</summary>${s.lich_su.map((l) => `<p>${esc(l.luc)} UTC · ${esc(l.nguon)} · ${money(l.cong - l.tru)} điểm</p>`).join("")}</details>
`;
  }
  document.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-act]");
    if (!b) return;
    const out = $("reward-message") || $("consent");
    b.disabled = true;
    try {
      const result = await api("/" + b.dataset.act, {
        dong_y: true,
        id: Number(b.dataset.id),
        version: Number(b.dataset.version),
      });
      await render();
      if ($("reward-message")) {
        out.textContent = result.message;
        out.scrollIntoView({ block: "center" });
      }
    } catch (err) {
      if (out === $("consent")) {
        out.prepend(document.createTextNode(err.message + " "));
      } else out.textContent = err.message;
      b.disabled = false;
    }
  });
  render().catch((e) => ($("consent").textContent = e.message));
})();
