(() => {
  const root = document.getElementById("reward-admin"),
    msg = document.getElementById("save-msg");
  const esc = (v) =>
    String(v ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll('"', "&quot;");
  async function api(path, data, method = "POST") {
    const res = await fetch(
      "/admin/api/" + path,
      data
        ? {
            method,
            body: JSON.stringify(data),
            headers: {
              "Content-Type": "application/json",
              "X-Requested-With": "XMLHttpRequest",
            },
          }
        : {},
    );
    const json = await res.json();
    if (!res.ok) throw Error(json.detail);
    return json;
  }
  const field = (k, title, v, type = "number") =>
    `<label>${title}<input required name="${k}" type="${type}" ${type === "number" ? 'min="0" step="1"' : ""} value="${esc(v)}"></label>`;
  const select = (k, title, v, opts) =>
    `<label>${title}<select name="${k}">${Object.entries(opts)
      .map(
        ([a, b]) =>
          `<option value="${a}" ${String(v) === a ? "selected" : ""}>${b}</option>`,
      )
      .join("")}</select></label>`;
  const panel = (name, body, open = false) =>
    `<details ${open ? "open" : ""}><summary>${name}</summary>${body}</details>`;
  const form = (path, body, method = "POST") =>
    `<form data-path="${path}" data-method="${method}">${body}<button>Lưu thay đổi</button></form>`;
  const yn = { 0: "Không", 1: "Có" };
  const conditions = (x, i = "") =>
    field(
      "don_toi_thieu_vnd" + i,
      "Đơn tối thiểu (đ)",
      x.don_toi_thieu_vnd || 0,
    ) +
    field(
      "giam_toi_da_vnd" + i,
      "Trần giảm (0 = không giới hạn)",
      x.giam_toi_da_vnd || 0,
    );
  async function load() {
    const [s, campaigns, products] = await Promise.all(
      ["rewards", "promotions", "promotions/products"].map((p) => api(p)),
    );
    function campaign(x) {
      const active = x.ma_km;
      return panel(
        active
          ? "#" +
              active +
              " · " +
              esc(x.ten_km) +
              (x.bat ? " · Đã bật" : " · Đã tắt")
          : "+ Tạo đợt tặng hàng",
        form(
          "promotions" + (active ? "/" + active : ""),
          `
 <div class="fields">${field("ten_km", "Tên chương trình", x.ten_km, "text")}${select("thang_dot", "Tháng", x.thang_dot, { 1: "Tháng 1", 6: "Tháng 6", 12: "Tháng 12" })}
 ${field("ngay_bat_dau", "Từ ngày", x.ngay_bat_dau, "date")}${field("ngay_ket_thuc", "Đến ngày", x.ngay_ket_thuc, "date")}
 ${select("loai_giam", "Quà tặng", x.loai_giam, { "1_tang_1": "Mua 1 tặng 1", "2_tang_1": "Mua 2 tặng 1" })}${select("bat", "Bật đợt", x.bat ?? 1, yn)}</div>
 Tồn từ 3 lần mức cảnh báo hoặc còn hạn trong 30 ngày. Khi lưu, chỉ giữ sản phẩm đã chọn và còn đủ điều kiện.
 <div class="choices">${products.map((p) => `<label><input type="checkbox" name="san_pham" value="${p.ma_sp}" ${x.san_pham?.includes(p.ma_sp) ? "checked" : ""}>${esc(p.ten_sp)} · Tồn ${p.so_luong_ton} ${p.han ? " · HSD " + p.han : ""}</label>`).join("") || "Chưa có sản phẩm phù hợp."}</div>`,
          active ? "PUT" : "POST",
        ) +
          (active && x.bat
            ? `<button data-stop="${active}">Tắt đợt</button>`
            : ""),
      );
    }
    function voucher(v) {
      return panel(
        v.id ? esc(v.ten) + " · Còn " + v.ton : "+ Thêm gói đổi điểm",
        form(
          "rewards/mau",
          `<div class="fields">${v.id ? field("id", "", v.id, "hidden") : ""}
 ${field("ten", "Tên gói", v.ten, "text")}${field("diem_can_doi", "Điểm cần đổi", v.diem_can_doi || 10000)}
 ${select("loai_giam", "Hình thức", v.loai_giam, { tien_co_dinh: "Tiền cố định", phan_tram: "Phần trăm", giam_100_1_mon: "100% một món" })}
 ${field("gia_tri_giam", "Giá trị (đ hoặc %)", v.gia_tri_giam || 10000)}${conditions(v)}
 ${field("so_ngay", "Số ngày hiệu lực", v.so_ngay || 30)}${field("ton", "Số mã còn lại", v.ton ?? 100)}
 ${field("gioi_han", "Giới hạn mỗi khách", v.gioi_han || 1)}${select("ap_dung_cung_khuyen_mai_dot", "Dùng kèm hàng tặng", v.ap_dung_cung_khuyen_mai_dot, yn)}${select("bat", "Cho phép đổi", v.bat ?? 1, yn)}</div>`,
        ),
      );
    }
    root.innerHTML =
      panel(
        "Đợt tặng hàng",
        campaign({}) + campaigns.map(campaign).join(""),
        true,
      ) +
      panel("Gói voucher", voucher({}) + s.mau.map(voucher).join("")) +
      panel(
        "Điểm danh và quy đổi",
        form(
          "rewards/diem",
          '<div class="fields">' +
            field("b", "Điểm cơ bản", s.diem.b) +
            field("toi_thieu", "Đổi tối thiểu", s.diem.toi_thieu) +
            field("moc_diem_quy_doi", "Mốc điểm cố định", 10000) +
            field("gia_tri_quy_doi_vnd", "Giá trị cố định (đ)", 10000) +
            "</div>",
        ),
      ) +
      panel(
        "Ngưỡng hạng thành viên",
        form(
          "rewards/hang",
          s.hang
            .map(
              (r, i) =>
                `<b>${esc(r.ten_hang)}</b><div class="fields">${field("lo" + i, "Từ (đ)", r.nguong_tu_vnd)}${i === 3 ? "Không giới hạn" : field("hi" + i, "Đến hết (đ)", r.nguong_den_vnd)}</div>`,
            )
            .join(""),
        ),
      ) +
      panel(
        "Bộ xăm và câu chúc",
        ["Tài lộc", "Bình an", "Niềm vui"]
          .map((name, j) =>
            panel(
              name,
              form(
                "rewards/que",
                field("bo", "", j + 1, "hidden") +
                  s.que
                    .filter((q) => q.ma_bo_xam === j + 1)
                    .map(
                      (q, i) =>
                        `<p>${q.bac} · ${q.ty_le}% · ${q.gia_tri_giam}${i > 2 ? " điểm" : i === 0 ? "% một món" : "%"}</p><div class="fields">${field("wish" + i, "Câu chúc", q.cau_chuc, "text")}${i < 3 ? conditions(q, i) : ""}</div>`,
                    )
                    .join(""),
              ),
            ),
          )
          .join(""),
      ) +
      panel(
        "Giao dịch điểm gần nhất",
        s.log
          .map(
            (l) =>
              `<p>#${l.ma_kh} · ${esc(l.luc)} UTC · ${esc(l.nguon)} · ${l.cong - l.tru} điểm</p>`,
          )
          .join(""),
      ) +
      panel(
        "Lượt xin xăm gần nhất",
        s.rut
          .map(
            (l) =>
              `<p>#${l.ma_kh} · ${esc(l.ngay_rut)} · Bộ ${l.ma_bo_xam} · ${esc(l.thuong).split(" · ")[0]}</p>`,
          )
          .join(""),
      );
  }
  root.addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = e.target,
      d = new FormData(f),
      x = {};
    for (const [k, v] of d)
      x[k] =
        [
          "ten",
          "ten_km",
          "loai_giam",
          "ngay_bat_dau",
          "ngay_ket_thuc",
        ].includes(k) || k.startsWith("wish")
          ? v
          : Number(v);
    const path = f.dataset.path;
    if (path.startsWith("promotions"))
      x.san_pham = d.getAll("san_pham").map(Number);
    if (path === "rewards/hang")
      x.hang = [0, 1, 2, 3].map((i) => [x["lo" + i], x["hi" + i] ?? null]);
    if (path === "rewards/que")
      x.que = [3, 7, 10, 20, 60].map((ty_le, i) => ({
        ty_le,
        cau_chuc: x["wish" + i],
        don_toi_thieu_vnd: x["don_toi_thieu_vnd" + i] || 0,
        giam_toi_da_vnd: x["giam_toi_da_vnd" + i] || 0,
      }));
    try {
      if (x.loai_giam === "tien_co_dinh" && x.diem_can_doi !== x.gia_tri_giam)
        throw Error("Gói tiền phải đúng 1 điểm = 1đ.");
      e.submitter.disabled = true;
      await api(path, x, f.dataset.method);
      await load();
      msg.textContent = "Đã lưu thay đổi.";
    } catch (err) {
      msg.textContent = err.message;
      e.submitter.disabled = false;
    }
    msg.scrollIntoView({ block: "center" });
  });
  root.onclick = async (e) => {
    if (e.target.dataset.stop)
      try {
        await api("promotions/" + e.target.dataset.stop + "/stop", {});
        await load();
      } catch (err) {
        msg.textContent = err.message;
      }
  };
  load().catch((e) => (msg.textContent = e.message));
})();
