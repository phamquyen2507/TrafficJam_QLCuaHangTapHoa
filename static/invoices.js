
(() => {
  'use strict';

  function init() {
    const filter = document.querySelector('.invoice-filter');
    let table = document.querySelector('.sales-panel:not(.invoice-filter) table')
      || document.querySelector('table');
    if (!table) {
      const panels = [...document.querySelectorAll('.sales-panel')];
      const panel = panels.find(p => p.textContent.includes('Danh sách hóa đơn')) || document.querySelector('.admin-content') || document.body;
      const fallback = document.createElement('table');
      fallback.className = 'sales-cart-table';
      fallback.innerHTML = '<thead><tr><th>Mã đơn</th><th>Ngày bán</th><th>Nhân viên</th><th>Khách hàng</th><th>Thanh toán</th><th>Phương thức</th><th>Trạng thái</th></tr></thead><tbody></tbody>';
      panel.append(fallback);
      table = fallback;
      console.warn('[TSA] Không tìm thấy bảng cũ; đã tạo bảng hóa đơn để hiển thị.');
    }

    console.info('[TSA] invoices.js đã chạy, đang tải danh sách...');
    const tbody = table.tBodies[0] || table.createTBody();
    const search = document.getElementById('invoice-search')
      || filter?.querySelector('input:not([type="date"])');
    const dateInputs = Array.from(filter?.querySelectorAll('input[type="date"]') || []);
    const fromDate = document.getElementById('invoice-from')
      || document.getElementById('invoice-from-date')
      || dateInputs[0];
    const toDate = document.getElementById('invoice-to')
      || document.getElementById('invoice-to-date')
      || dateInputs[1];
    const filterBtn = document.getElementById('invoice-filter-btn')
      || document.getElementById('invoice-filter-button')
      || filter?.querySelector('button[type="submit"], button');
    const count = document.getElementById('invoice-count');
    const modal = document.getElementById('invoice-modal');
    let currentRequest = 0;

    const money = value => new Intl.NumberFormat('vi-VN').format(Number(value || 0)) + ' đ';
    const dateText = value => {
      if (!value) return '—';
      const raw = String(value);
      const match = raw.match(/^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}:\d{2}))?/);
      return match ? `${match[3]}/${match[2]}/${match[1]}${match[4] ? ' ' + match[4] : ''}` : raw;
    };
    const paymentText = value => ({tien_mat: 'Tiền mặt', chuyen_khoan: 'Chuyển khoản', the: 'Thẻ'})[value] || value || '—';
    const statusText = value => ({da_thanh_toan: 'Đã thanh toán', thanh_cong: 'Thành công', cho_thanh_toan: 'Chờ thanh toán', da_huy: 'Đã hủy', that_bai: 'Thất bại'})[value] || value || '—';
    const make = (tag, text, className) => {
      const el = document.createElement(tag);
      if (text !== undefined && text !== null) el.textContent = String(text);
      if (className) el.className = className;
      return el;
    };
    const rowMessage = message => {
      tbody.replaceChildren();
      const tr = make('tr');
      const td = make('td', message, 'sales-empty');
      td.colSpan = Math.max(7, table.tHead?.rows?.[0]?.cells?.length || 7);
      tr.append(td);
      tbody.append(tr);
    };
    async function getJson(url) {
      const response = await fetch(url, {credentials: 'same-origin', cache: 'no-store'});
      let data;
      try { data = await response.json(); }
      catch { throw new Error(`Máy chủ phản hồi không hợp lệ (HTTP ${response.status}).`); }
      if (!response.ok) {
        const detail = typeof data?.detail === 'string' ? data.detail : `HTTP ${response.status}`;
        throw new Error(detail);
      }
      return data;
    }

    function showInvoice(invoice) {
      if (!modal) {
        alert('Chi tiết hóa đơn: ' + JSON.stringify(invoice, null, 2));
        return;
      }
      const panel = modal.querySelector('.invoice-detail-box, .receipt-box') || modal;
      let details = document.getElementById('tsa-invoice-details');
      if (!details) {
        details = make('div');
        details.id = 'tsa-invoice-details';
        details.style.marginTop = '16px';
        panel.append(details);
      }
      details.replaceChildren();
      const source = invoice?.don_hang || invoice?.hoa_don || invoice;
      const id = source?.ma_don_hang ?? source?.ma_hd ?? '—';
      details.append(make('h3', `Chi tiết hóa đơn #${id}`));
      const fields = [
        ['Ngày bán', dateText(source?.ngay_dat || source?.ngay_ban)],
        ['Nhân viên', source?.ten_nv || source?.ho_ten_nv || '—'],
        ['Khách hàng', source?.ten_kh || 'Khách lẻ'],
        ['Phương thức', paymentText(source?.phuong_thuc)],
        ['Trạng thái', statusText(source?.trang_thai)],
        ['Tổng tiền', money(source?.tong_tien ?? source?.tong_thanh_toan)]
      ];
      for (const [label, value] of fields) {
        const p = make('p');
        p.append(make('strong', label + ': '), document.createTextNode(String(value)));
        details.append(p);
      }
      const items = source?.chi_tiet || source?.san_pham || source?.items
        || invoice?.chi_tiet || invoice?.san_pham || invoice?.items || [];
      if (Array.isArray(items) && items.length) {
        details.append(make('h4', 'Sản phẩm'));
        const list = make('ul');
        for (const line of items) {
          list.append(make('li', `${line.tang?'[Tặng 0đ] ':''}${line.ten_sp || line.ten_san_pham || ('Mã SP ' + (line.ma_sp ?? '?'))} × ${line.so_luong ?? 0} — ${money(line.thanh_tien ?? (Number(line.so_luong || 0) * Number(line.don_gia_ban ?? line.don_gia ?? line.gia_ban ?? 0)))}`));
        }
        details.append(list);
      }
      modal.hidden = false;
      const close = modal.querySelector('#close-invoice, #close-invoice-modal, .receipt-close, [data-close], button[aria-label="Đóng"]');
      if (close && !close.dataset.tsaCloseReady) {
        close.dataset.tsaCloseReady = '1';
        close.addEventListener('click', () => {modal.hidden = true;});
      }
      if (!modal.dataset.tsaBackdropReady) {
        modal.dataset.tsaBackdropReady = '1';
        modal.addEventListener('click', e => {if (e.target === modal) modal.hidden = true;});
      }
    }

    async function detail(id) {
      try {
        const invoice = await getJson(`/admin/api/invoices/${encodeURIComponent(id)}`);
        showInvoice(invoice);
      } catch (err) {
        alert('Không xem được chi tiết hóa đơn: ' + err.message);
      }
    }

    function render(invoices) {
      tbody.replaceChildren();
      if (count) count.textContent = `${invoices.length} hóa đơn`;
      if (!invoices.length) {
        rowMessage('Chưa có hóa đơn phù hợp với điều kiện tìm kiếm.');
        return;
      }
      for (const inv of invoices) {
        const tr = make('tr');
        const codeCell = make('td');
        const detailButton = make('button', `#${inv.ma_don_hang}`, 'sales-secondary');
        detailButton.type = 'button';
        detailButton.title = 'Xem chi tiết hóa đơn';
        detailButton.addEventListener('click', () => detail(inv.ma_don_hang));
        codeCell.append(detailButton);
        tr.append(codeCell);
        for (const value of [
          dateText(inv.ngay_dat),
          inv.ten_nv || '—',
          inv.ten_kh || 'Khách lẻ',
          money(inv.tong_tien),
          paymentText(inv.phuong_thuc),
          statusText(inv.trang_thai_thanh_toan || inv.trang_thai)
        ]) tr.append(make('td', value));
        tbody.append(tr);
      }
    }

    async function load() {
      const request = ++currentRequest;
      if (fromDate?.value && toDate?.value && fromDate.value > toDate.value) {
        rowMessage('Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.');
        return;
      }
      rowMessage('Đang tải hóa đơn...');
      const params = new URLSearchParams();
      if (search?.value?.trim()) params.set('keyword', search.value.trim());
      if (fromDate?.value) params.set('tu_ngay', fromDate.value);
      if (toDate?.value) params.set('den_ngay', toDate.value);
      try {
        const data = await getJson('/admin/api/invoices' + (params.size ? '?' + params : ''));
        if (request !== currentRequest) return;
        const items = Array.isArray(data) ? data : data?.items || data?.hoa_don || data?.invoices;
        if (!Array.isArray(items)) throw new Error('API không trả về danh sách hóa đơn.');
        render(items);
      } catch (err) {
        if (request !== currentRequest) return;
        rowMessage('Không tải được hóa đơn: ' + err.message);
        console.error('Lỗi tải danh sách hóa đơn:', err);
      }
    }

    if (filter?.tagName === 'FORM') {
      filter.addEventListener('submit', e => {e.preventDefault(); load();});
    } else if (filterBtn) {
      filterBtn.addEventListener('click', e => {e.preventDefault(); load();});
    }
    search?.addEventListener('keydown', e => {if (e.key === 'Enter') {e.preventDefault(); load();}});
    fromDate?.addEventListener('change', load);
    toDate?.addEventListener('change', load);
    load();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
