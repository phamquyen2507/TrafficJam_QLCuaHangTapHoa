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
      "/khach/api/thanh-vien" + action + (!action && $("member")?.classList.contains("member-account") ? "?view=account" : ""),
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
  // The calendar is a presentation of the existing check-in records, not an
  // independent reward mechanism. Store only the viewed month in memory.
  let calendarMonth = null, calendarState = null;
  const dateKey = (d) => d.toISOString().slice(0, 10);
  const utcDate = (y, m, d = 1) => new Date(Date.UTC(y, m, d));
  const vnDate = (d) => d.toLocaleDateString("vi-VN", {
    weekday: "long", day: "2-digit", month: "2-digit", year: "numeric", timeZone: "UTC"
  });
  function showCalendar() {
    const box = $("account-calendar");
    if (!box || !calendarState) return;
    const s = calendarState, view = s.account_display;
    const today = new Date(view.today + "T00:00:00Z");
    if (!calendarMonth) calendarMonth = utcDate(today.getUTCFullYear(), today.getUTCMonth());
    const year = calendarMonth.getUTCFullYear(), month = calendarMonth.getUTCMonth();
    const offset = calendarMonth.getUTCDay();
    const days = utcDate(year, month + 1, 0).getUTCDate();
    const count = Math.ceil((offset + days) / 7) * 7;
    const history = new Map(view.checkins.map(r => [r.ngay_diem_danh, r.diem]));
    const cells = Array.from({length:count}, (_, i) => {
      const d = utcDate(year, month, i - offset + 1), key = dateKey(d);
      const other = d.getUTCMonth() !== month, checked = history.has(key);
      const current = key === view.today, double = d.getUTCDate() === d.getUTCMonth() + 1;
      const missed = key < view.today && !checked && !other;
      const status = checked ? "Đã điểm danh +" + money(history.get(key)) + " điểm"
        : current ? "Hôm nay, chưa điểm danh" : missed ? "Chưa điểm danh" : "";
      const label = [vnDate(d), status, double ? "Ngày đôi: 2 lượt mini game" : ""].filter(Boolean).join(" · ");
      return `<li class="${other?"calendar-other ":""}${missed?"calendar-missed ":""}${double&&!other?"calendar-double ":""}${checked?"calendar-checked ":""}${current?"calendar-today":""}" title="${esc(label)}" aria-label="${esc(label)}"${current?' aria-current="date"':''}><span class="calendar-day-number">${d.getUTCDate()}<i class="day-dot" aria-hidden="true"></i></span></li>`;
    }).join("");
    const sameMonth = year === today.getUTCFullYear() && month === today.getUTCMonth();
    box.innerHTML = `
      <div class="calendar-nav">
        <button type="button" data-calendar="-1" aria-label="Tháng trước">‹</button>
        <h3 aria-live="polite">Tháng ${month+1}, ${year}</h3>
        <button type="button" data-calendar="1" aria-label="Tháng sau">›</button>
      </div>
      <ul class="calendar-week" aria-hidden="true">${["CN","T2","T3","T4","T5","T6","T7"].map(d=>`<li>${d}</li>`).join("")}</ul>
      <ul class="calendar-days" aria-label="Lịch điểm danh tháng ${month+1} năm ${year}">${cells}</ul>
      <div class="calendar-footer">
        <div class="calendar-footer-line"><span>${vnDate(today)}</span><strong>${s.done?"Đã nhận":"Hôm nay"}: +${money(s.award)} điểm</strong>${sameMonth?"":'<button type="button" data-calendar="today">Về hôm nay</button>'}</div>
        <div class="calendar-legend">
          <span><i></i>Hôm nay</span><span><i class="legend-done"></i>Đã điểm danh</span>
          <span><i class="legend-double"></i>Ngày đôi (2 lượt mini game)</span><span><i class="legend-missed"></i>Chưa điểm danh</span>
        </div>
      </div>`;
  }
  function dashboard(s) {
    const view = s.account_display;
    if (!view) return null;
    calendarState = s;
    const next = view.next_rank, start = view.rank_start;
    const progress = next && start !== null
      ? Math.round(Math.max(0,Math.min(1,(s.tong-start)/Math.max(1,next.nguong_tu_vnd-start)))*100)
      : 100;
    const cycle = s.config.chu_ky, step = s.config.buoc, streak = s.streak;
    const cycleDone = streak ? ((streak-1)%cycle)+1 : 0;
    const target = s.config.b + step * Math.ceil(Math.max(1,streak)/cycle);
    return `<div class="account-dashboard">
      <article class="rank-card" aria-labelledby="rank-heading">
        <div class="rank-heading"><div><span class="rank-tag">★ HẠNG THÀNH VIÊN</span><h2 id="rank-heading">Hạng ${esc(s.hang)}</h2></div>
          <div class="rank-symbol" aria-hidden="true"><svg viewBox="0 0 32 36" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="16" cy="13" r="10"/><path d="m10 21-2 12 8-5 8 5-2-12"/></svg></div>
        </div>
        <div class="rank-balances">
          <div><span>Chi tiêu thực trả</span><strong>${money(s.tong)}đ</strong></div>
          <div class="rank-points"><span>Điểm tích lũy hiện có</span><strong>${money(s.diem_con_lai)} điểm</strong><small>(= ${money(s.diem_con_lai)}đ)</small></div>
        </div>
        <div class="progress-caption"><span>${next?"Tiến độ lên Hạng "+esc(next.ten_hang):"Hạng thành viên cao nhất"}</span><strong>${progress}%</strong></div>
        <div class="progress-track" role="progressbar" aria-label="Tiến độ hạng thành viên" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${progress}"><span style="width:${progress}%"></span></div>
        <p class="rank-note">${next?"Còn <b>"+money(s.thieu)+"đ</b> chi tiêu thực trả để lên Hạng "+esc(next.ten_hang)+".":"Bạn đã đạt hạng cao nhất."}</p>
        <div class="rank-actions"><a href="#exchange">Đổi voucher →</a></div>
      </article>
      <article class="checkin-card" aria-labelledby="checkin-heading">
        <div class="checkin-header">
          <div><span class="checkin-tag" id="checkin-heading">ĐIỂM DANH HẰNG NGÀY</span><p class="streak-line"><strong class="streak-count">${streak}</strong> ngày liên tiếp</p></div>
          <div class="today-award"><span>${s.done?"Đã nhận hôm nay":"Mức điểm hôm nay"}</span><strong>+${money(s.award)} điểm</strong><small>(= ${money(s.award)}đ)</small></div>
        </div>
        <div class="calendar-box" id="account-calendar"></div>
        <div class="checkin-progress">
          <div class="progress-caption"><span>Tiến độ tới mốc +${money(target)} điểm/ngày (${cycle} ngày liên tiếp)</span><strong>${cycleDone}/${cycle} ngày</strong></div>
          <div class="progress-track" role="progressbar" aria-label="Tiến độ chuỗi điểm danh" aria-valuemin="0" aria-valuemax="${cycle}" aria-valuenow="${cycleDone}"><span style="width:${cycleDone/cycle*100}%"></span></div>
          <p>${cycleDone===cycle?"Lần điểm danh liên tiếp tiếp theo được tăng "+money(step)+" điểm.":"Còn "+(cycle-cycleDone)+" ngày để hoàn thành chu kỳ +"+money(step)+" điểm."}</p>
        </div>
        <button class="checkin-button" type="button" data-act="diem-danh" ${s.done?"disabled":""}>${s.done?"✓ Đã điểm danh hôm nay":"Điểm danh ngay · +"+money(s.award)+" điểm"}</button>
      </article>
    </div>`;
  }
  document.addEventListener("click", e => {
    const button = e.target.closest("#account-calendar [data-calendar]");
    if (!button || !calendarState) return;
    const action = button.dataset.calendar;
    if (action === "today") calendarMonth = null;
    else calendarMonth = utcDate(calendarMonth.getUTCFullYear(), calendarMonth.getUTCMonth()+Number(action));
    showCalendar();
    const focus = document.querySelector(`#account-calendar [data-calendar="${action==="today"?"1":action}"]`);
    if (focus) focus.focus({preventScroll:true});
  });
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
    const oldDashboard = `
 <div class="member-grid">
 <article><small>HẠNG THẺ</small><h3>${esc(s.hang)}</h3>Đã chi ${money(s.tong)}đ<p>${s.thieu ? "Còn " + money(s.thieu) + "đ để lên hạng" : "Bạn đã đạt hạng cao nhất."}</p></article>
 <article><small>SỐ DƯ</small><h3>${money(n)} điểm = ${money(n)}đ</h3><progress value="${Math.min(n, m)}" max="${m}"></progress><a href="#exchange">Đổi voucher</a></article>
 <article><small>ĐIỂM DANH HẰNG NGÀY · CHUỖI ${s.streak} NGÀY</small><h3>+${s.award} điểm = ${s.award}đ</h3><progress value="${s.streak ? ((s.streak - 1) % 30) + 1 : 0}" max="30"></progress>${s.streak && s.streak % 30 === 0 ? "Lần điểm danh liên tiếp tiếp theo được tăng 10 điểm" : "Còn " + (30 - (s.streak % 30)) + " ngày để hoàn thành chu kỳ +10 điểm"}<p><button data-act="diem-danh" ${s.done ? "disabled" : ""}>${s.done ? "Đã điểm danh" : "Điểm danh"}</button></p></article>
 </div>`;
    $("benefits").innerHTML = (dashboard(s) || oldDashboard) + `
 <h3 id="exchange">Đổi voucher · 10.000 điểm = 10.000đ</h3>
 <div class="member-grid">${s.mau.map((v) => `<article><b>${esc(v.ten)}</b><p>${terms(v)}</p><p>${v.so_ngay} ngày · Còn ${v.ton} · Tối đa ${v.gioi_han} mã/khách</p><button data-act="doi" data-id="${v.id}" data-version="${s.lich_su[0]?.id || 0}" ${v.ton && n >= v.diem_can_doi ? "" : "disabled"}>Đổi ${money(v.diem_can_doi)} điểm</button></article>`).join("")}</div>
 <h3>Ví voucher của tôi (${s.vi.length})</h3><div class="tsa-wallet-grid">${s.vi.map(v=>`<article class="tsa-voucher ${v.trang_thai==='chua_dung'?'':'tsa-voucher-inactive'}"><div class="tsa-voucher-top"><strong>${esc(label(v))}</strong><span>${esc(({chua_dung:'Chưa dùng',da_dung:'Đã dùng',het_han:'Hết hạn'})[v.trang_thai]||v.trang_thai)}</span></div><b class="tsa-voucher-code">${esc(v.ma)}</b><dl><dt>Nguồn</dt><dd>${v.nguon_phat==='doi_diem'?'Đổi điểm':'Rút thẻ'}</dd><dt>Đơn tối thiểu</dt><dd>${v.don_toi_thieu_vnd?money(v.don_toi_thieu_vnd)+'đ':'Không yêu cầu'}</dd><dt>Giảm tối đa</dt><dd>${v.giam_toi_da_vnd?money(v.giam_toi_da_vnd)+'đ':'Không quy định'}</dd><dt>Điều kiện</dt><dd>${v.ap_dung_cung_khuyen_mai_dot?'Kèm quà':'Không kèm quà'}</dd><dt>Hạn sử dụng</dt><dd>${esc(v.han)}</dd></dl></article>`).join('') || '<p>Bạn chưa có voucher.</p>'}</div>
 <details><summary>Lịch sử điểm</summary>${s.lich_su.map((l) => `<p>${esc(l.luc)} UTC · ${esc(l.nguon)} · ${money(l.cong - l.tru)} điểm</p>`).join("")}</details>
`;
    showCalendar();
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
