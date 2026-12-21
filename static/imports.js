(() => {
    'use strict';
    const $ = (id) => document.getElementById(id);
    const escape = (value) => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    const money = (value) => Number(value).toLocaleString('vi-VN', {maximumFractionDigits: 2});
    const vietnamesePhone = (value) => {
        const phone = value.replace(/[\s().-]/g, '');
        return /^(?:0[35789]\d{8}|\+84[35789]\d{8})$/.test(phone);
    };
    const today = () => new Date().toLocaleDateString('en-CA');
    const suppliersPage = location.pathname === '/admin/suppliers';
    const reportPage = location.pathname === '/admin/imports/report';
    let suppliers = [];
    let products = [];
    let cart = [];
    let detailId = null;
    let productSearchVersion = 0;

    let errorSequence = 0;

    function fieldError(field, message) {
        let errorId = field.dataset.errorId;
        if (!errorId) {
            errorId = 'import-field-error-' + (++errorSequence);
            field.dataset.errorId = errorId;
            const error = document.createElement('small');
            error.id = errorId;
            error.className = 'field-error';
            error.setAttribute('aria-live', 'polite');
            field.insertAdjacentElement('afterend', error);
            const describedBy = field.getAttribute('aria-describedby') || '';
            field.setAttribute('aria-describedby', (describedBy + ' ' + errorId).trim());
        }
        $(errorId).textContent = message;
        $(errorId).hidden = !message;
        field.setAttribute('aria-invalid', message ? 'true' : 'false');
    }

    function validateField(field) {
        const value = field.value.trim();
        let message = '';
        if (field.required && !value) {
            message = field.name === 'so_dien_thoai' ? 'Vui lòng nhập số điện thoại.'
                : field.name === 'email' ? 'Vui lòng nhập email.'
                : 'Vui lòng nhập hoặc chọn thông tin này.';
        } else if (field.validity.badInput) {
            message = 'Vui lòng nhập một số hợp lệ.';
        } else if (value) {
            if (field.name === 'so_dien_thoai' && !vietnamesePhone(value)) {
                message = 'Số điện thoại không hợp lệ. Nhập số di động Việt Nam 10 chữ số hoặc dạng +84.';
            } else if (field.name === 'email' && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) {
                message = 'Email không hợp lệ.';
            } else if (field.maxLength > 0 && value.length > field.maxLength) {
                message = 'Chỉ nhập tối đa ' + field.maxLength + ' ký tự.';
            } else if (field.type === 'number') {
                const number = Number(value);
                if (!Number.isFinite(number)) message = 'Vui lòng nhập một số hợp lệ.';
                else if (field.dataset.field === 'so_luong' && !Number.isInteger(number)) {
                    message = 'Số lượng phải là số nguyên lớn hơn 0.';
                } else if (field.min !== '' && number < Number(field.min)) {
                    message = field.dataset.field === 'so_luong'
                        ? 'Số lượng phải lớn hơn 0.' : 'Đơn giá không được âm.';
                } else if (field.max !== '' && number > Number(field.max)) {
                    message = 'Giá trị tối đa là ' + money(field.max) + '.';
                } else if (field.validity.stepMismatch) {
                    message = field.dataset.field === 'don_gia_nhap'
                        ? 'Đơn giá có tối đa 2 chữ số thập phân.' : 'Số lượng phải là số nguyên.';
                }
            } else if (field.validity.typeMismatch) {
                message = 'Thông tin chưa đúng định dạng.';
            }
        }
        fieldError(field, message);
        return !message;
    }

    function validateForm(form) {
        let firstInvalid = null;
        for (const field of form.querySelectorAll('input:not([type="hidden"]), select, textarea')) {
            if (!validateField(field) && !firstInvalid) firstInvalid = field;
        }
        if (form.id === 'receipt-filter' && $('from-date').value && $('to-date').value
                && $('from-date').value > $('to-date').value) {
            fieldError($('to-date'), 'Ngày kết thúc phải bằng hoặc sau ngày bắt đầu.');
            firstInvalid = firstInvalid || $('to-date');
        }
        if (firstInvalid) firstInvalid.focus();
        return !firstInvalid;
    }

    function clearValidation(form) {
        form.querySelectorAll('.field-error').forEach(error => {error.textContent = ''; error.hidden = true;});
        form.querySelectorAll('[aria-invalid]').forEach(field => field.removeAttribute('aria-invalid'));
    }

    for (const form of [$('supplier-form'), $('purchase-form'), $('receipt-filter')]) {
        form.noValidate = true;
        form.addEventListener('focusout', event => {
            if (event.target.matches('input:not([type="hidden"]), select, textarea')) validateField(event.target);
        });
        form.addEventListener('input', event => {
            if (event.target.getAttribute('aria-invalid') === 'true') validateField(event.target);
        });
        form.addEventListener('change', event => {
            if (event.target.matches('select, input[type="date"]')) validateField(event.target);
        });
    }

    async function api(path, options = {}) {
        const response = await fetch('/admin/api/' + path, {
            ...options, headers: {'Content-Type': 'application/json', ...options.headers}
        });
        const data = await response.json();
        if (!response.ok) {
            let message = data.detail || 'Không thực hiện được thao tác.';
            if (Array.isArray(message)) message = message.map(item => `${item.loc.slice(1).join('.')}: ${item.msg}`).join('\n');
            if (response.status === 401) message = 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.';
            throw new Error(message);
        }
        return data;
    }
    function feedback(message, error = false) {
        $('feedback').textContent = message;
        $('feedback').className = error ? 'error' : '';
        $('feedback').hidden = false;
    }
    async function action(button, task, dialog = null) {
        if (button.disabled) return;
        button.disabled = true;
        if (dialog) dialog.querySelector('.form-error').textContent = '';
        try { await task(); }
        catch (error) {
            if (dialog?.open) dialog.querySelector('.form-error').textContent = error.message;
            else feedback(error.message, true);
        } finally { button.disabled = false; }
    }
    function status(value) {
        const confirmed = value === 'da_xac_nhan';
        return `<span class="status ${confirmed ? 'confirmed' : ''}">${confirmed ? 'Đã xác nhận' : 'Nháp'}</span>`;
    }
    function setDates() {
        $('from-date').value = '2000-01-01';
        $('to-date').value = today();
    }
    async function loadSuppliers() {
        suppliers = await api('suppliers');
        const selected = $('filter-supplier').value;
        $('filter-supplier').innerHTML = '<option value="">Tất cả</option>' + suppliers.map(s => `<option value="${s.ma_ncc}">${escape(s.ten_ncc)}</option>`).join('');
        $('filter-supplier').value = selected;
    }
    async function renderSuppliers() {
        const rows = await api('suppliers?' + new URLSearchParams({keyword: $('supplier-keyword').value}));
        $('supplier-rows').innerHTML = rows.map(s => `<tr><td>${s.ma_ncc}</td><td><strong>${escape(s.ten_ncc)}</strong></td><td>${escape(s.so_dien_thoai)}</td><td>${escape(s.email)}</td><td>${escape(s.dia_chi)}</td><td><span class="status ${s.trang_thai === 'hoat_dong' ? 'confirmed' : 'inactive'}">${s.trang_thai === 'hoat_dong' ? 'Hoạt động' : 'Ngừng hoạt động'}</span></td><td><button data-edit="${s.ma_ncc}">Sửa</button><button data-delete="${s.ma_ncc}">Xóa</button></td></tr>`).join('') || '<tr><td colspan="7" class="empty">Không tìm thấy nhà cung cấp.</td></tr>';
    }
    function query() {
        const q = new URLSearchParams({tu_ngay: $('from-date').value, den_ngay: $('to-date').value});
        if ($('filter-supplier').value) q.set('ma_ncc', $('filter-supplier').value);
        if (!reportPage) {
            if ($('filter-status').value) q.set('trang_thai', $('filter-status').value);
            q.set('keyword', $('receipt-keyword').value);
        }
        return q;
    }
    async function renderReceipts() {
        let receipts;
        if (reportPage) {
            const summary = await api('imports/summary?' + query());
            receipts = summary.phieu_nhap;
            $('report-count').textContent = summary.so_phieu_nhap;
            $('report-total').textContent = money(summary.tong_tien_nhap);
        } else receipts = await api('imports?' + query());
        $('receipt-rows').innerHTML = receipts.map(r => `<tr><td>#${r.ma_phieu_nhap}</td><td>${escape(r.ngay_nhap)}</td><td>${escape(r.ten_ncc)}</td><td>${escape(r.ho_ten)}</td><td>${money(r.tong_tien)}</td><td>${status(r.trang_thai)}</td><td><button data-detail="${r.ma_phieu_nhap}">Xem chi tiết</button></td></tr>`).join('') || '<tr><td colspan="7" class="empty">Không có phiếu nhập trong khoảng thời gian này.</td></tr>';
    }
    function openSupplier(id) {
        const form = $('supplier-form');
        form.reset();
        clearValidation(form);
        form.querySelector('.form-error').textContent = '';
        form.elements.ma_ncc.value = '';
        if (id) {
            const supplier = suppliers.find(s => s.ma_ncc === id);
            for (const [key, value] of Object.entries(supplier)) {
                if (form.elements.namedItem(key)) form.elements.namedItem(key).value = value ?? '';
            }
        }
        $('supplier-title').textContent = id ? 'Sửa nhà cung cấp' : 'Thêm nhà cung cấp';
        $('supplier-dialog').showModal();
    }
    function cartTotal() { return cart.reduce((total, line) => total + line.so_luong * Number(line.don_gia_nhap || 0), 0); }
    function renderCart() {
        $('cart-rows').innerHTML = cart.map(line => `<tr data-product="${line.ma_sp}"><td>${escape(line.ten_sp)}<br><small>${escape(line.don_vi_tinh)}</small></td><td>${line.so_luong_ton}</td><td><input aria-label="Số lượng ${escape(line.ten_sp)}" type="number" data-field="so_luong" min="1" max="1000000" step="1" required value="${line.so_luong}"></td><td>${line.gia_nhap_gan_nhat == null ? '<span class="no-last-price">Chưa có phiếu đã xác nhận</span>' : `<output aria-label="Giá nhập gần nhất của ${escape(line.ten_sp)}">${money(line.gia_nhap_gan_nhat)} VND</output>`}</td><td><input aria-label="Giá nhập mới ${escape(line.ten_sp)}" type="number" data-field="don_gia_nhap" min="0" max="10000000000" step="0.01" required value="${escape(line.don_gia_nhap)}"></td><td><label>NSX<input type="date" data-field="ngay_san_xuat" value="${escape(line.ngay_san_xuat||'')}"></label><label>HSD<input type="date" data-field="han_su_dung" ${line.yeu_cau_hsd ? 'required' : ''} value="${escape(line.han_su_dung||'')}"></label></td><td class="line-total">${money(line.so_luong * Number(line.don_gia_nhap || 0))}</td><td><button type="button" data-remove="${line.ma_sp}">Xóa</button></td></tr>`).join('') || '<tr><td colspan="8" class="empty">Tìm và chọn sản phẩm để thêm vào phiếu.</td></tr>';
        $('cart-total').textContent = money(cartTotal()) + ' VND';
    }
    async function searchProducts() {
        const version = ++productSearchVersion;
        const result = await api('imports/products?' + new URLSearchParams({keyword: $('product-keyword').value}));
        if (version !== productSearchVersion) return;
        products = result;
        $('product-results').innerHTML = products.map(p => `<button type="button" data-add="${p.ma_sp}">+ ${escape(p.ten_sp)} · tồn ${p.so_luong_ton}</button>`).join('') || '<p>Không tìm thấy sản phẩm đang kinh doanh.</p>';
    }
    async function openPurchase() {
        $('purchase-form').reset();
        clearValidation($('purchase-form'));
        $('purchase-form').querySelector('.form-error').textContent = '';
        await loadSuppliers();
        $('purchase-supplier').innerHTML = '<option value="">Chọn nhà cung cấp</option>' + suppliers.filter(s => s.trang_thai === 'hoat_dong').map(s => `<option value="${s.ma_ncc}">${escape(s.ten_ncc)}</option>`).join('');
        $('purchase-date').value = today();
        cart = [];
        renderCart();
        $('purchase-dialog').showModal();
        await searchProducts();
    }
    async function showDetail(id) {
        const receipt = await api('imports/' + id);
        detailId = id;
        $('detail-title').textContent = 'Phiếu nhập #' + id;
        $('print-detail').href = '/admin/imports/' + id + '/print';
        $('pdf-detail').href = '/admin/imports/' + id + '/pdf';
        $('receipt-detail').innerHTML = `<dl class="receipt-meta"><dt>Nhà cung cấp</dt><dd>${escape(receipt.ten_ncc)}</dd><dt>Ngày nhập</dt><dd>${escape(receipt.ngay_nhap)}</dd><dt>Người lập</dt><dd>${escape(receipt.ho_ten)}</dd><dt>Trạng thái</dt><dd>${status(receipt.trang_thai)}</dd><dt>Ghi chú</dt><dd>${escape(receipt.ghi_chu || '—')}</dd></dl><div class="import-table"><table><thead><tr><th>Sản phẩm</th><th>Số lượng</th><th>Đơn giá (VND)</th><th>Thành tiền (VND)</th></tr></thead><tbody>${receipt.san_pham.map(line => `<tr><td>${escape(line.ten_sp)}<br>NSX: ${escape(line.ngay_san_xuat||'Chưa ghi')}<br>HSD: ${escape(line.han_su_dung||'Chưa ghi')}</td><td>${line.so_luong} ${escape(line.don_vi_tinh)}</td><td>${money(line.don_gia_nhap)}</td><td>${money(line.thanh_tien)}</td></tr>`).join('')}</tbody></table></div><p class="purchase-total">Tổng tiền <strong>${money(receipt.tong_tien)} VND</strong></p>`;
        $('confirm-detail').hidden = receipt.trang_thai !== 'nhap';
        $('detail-dialog').querySelector('.form-error').textContent = '';
        if (!$('detail-dialog').open) $('detail-dialog').showModal();
    }
    document.querySelectorAll('[data-close]').forEach(button => button.addEventListener('click', () => {
        const dialog = $(button.dataset.close);
        if (!dialog.querySelector('button:disabled')) dialog.close();
    }));
    document.querySelectorAll('dialog').forEach(dialog => dialog.addEventListener('cancel', event => {
        if (dialog.querySelector('button:disabled')) event.preventDefault();
    }));
    $('primary-action').addEventListener('click', event => action(event.currentTarget, async () => {
        if (suppliersPage) openSupplier(); else await openPurchase();
    }));
    $('supplier-search').addEventListener('submit', event => {event.preventDefault(); action(event.submitter, renderSuppliers);});
    $('clear-supplier-search').addEventListener('click', event => action(event.currentTarget, async () => {$('supplier-keyword').value = ''; await renderSuppliers();}));
    $('supplier-form').addEventListener('submit', event => {
        event.preventDefault();
        if (!validateForm(event.target)) return;
        action(event.submitter, async () => {
            const data = Object.fromEntries(new FormData(event.target));
            const id = data.ma_ncc;
            delete data.ma_ncc;
            await api('suppliers' + (id ? '/' + id : ''), {method: id ? 'PUT' : 'POST', body: JSON.stringify(data)});
            $('supplier-dialog').close();
            await loadSuppliers();
            await renderSuppliers();
            feedback('Đã lưu nhà cung cấp.');
        }, $('supplier-dialog'));
    });
    $('supplier-rows').addEventListener('click', event => {
        const button = event.target.closest('button');
        if (!button) return;
        if (button.dataset.edit) openSupplier(Number(button.dataset.edit));
        if (button.dataset.delete && confirm('Xóa nhà cung cấp này? Nhà cung cấp đã có phiếu nhập cần chuyển ngừng hoạt động.')) {
            action(button, async () => {
                await api('suppliers/' + button.dataset.delete, {method: 'DELETE'});
                await loadSuppliers(); await renderSuppliers(); feedback('Đã xóa nhà cung cấp.');
            });
        }
    });
    $('receipt-filter').addEventListener('submit', event => {
        event.preventDefault();
        if (validateForm(event.target)) action(event.submitter, renderReceipts);
    });
    $('clear-receipt-filter').addEventListener('click', event => action(event.currentTarget, async () => {
        clearValidation($('receipt-filter'));
        setDates(); $('filter-supplier').value = ''; $('filter-status').value = ''; $('receipt-keyword').value = ''; await renderReceipts();
    }));
    $('product-search').addEventListener('click', event => action(event.currentTarget, searchProducts, $('purchase-dialog')));
    $('product-keyword').addEventListener('keydown', event => {
        if (event.key === 'Enter') {event.preventDefault(); $('product-search').click();}
    });
    $('product-results').addEventListener('click', event => {
        const button = event.target.closest('[data-add]');
        if (!button) return;
        const product = products.find(p => p.ma_sp === Number(button.dataset.add));
        const line = cart.find(p => p.ma_sp === product.ma_sp);
        if (line) line.so_luong += 1;
        else cart.push({...product, so_luong: 1, don_gia_nhap: product.gia_nhap_gan_nhat == null ? '' : String(product.gia_nhap_gan_nhat)});
        renderCart();
    });
    $('cart-rows').addEventListener('input', event => {
        if (!event.target.dataset.field) return;
        const row = event.target.closest('[data-product]');
        const line = cart.find(p => p.ma_sp === Number(row.dataset.product));
        line[event.target.dataset.field] = event.target.dataset.field === 'so_luong' ? Number(event.target.value) : event.target.value;
        row.querySelector('.line-total').textContent = money(line.so_luong * Number(line.don_gia_nhap || 0));
        $('cart-total').textContent = money(cartTotal()) + ' VND';
    });
    $('cart-rows').addEventListener('click', event => {
        const button = event.target.closest('[data-remove]');
        if (button) {cart = cart.filter(p => p.ma_sp !== Number(button.dataset.remove)); renderCart();}
    });
    $('purchase-form').addEventListener('submit', event => {
        event.preventDefault();
        if (!validateForm(event.target)) return;
        action(event.submitter, async () => {
            if (!cart.length) throw new Error('Thêm ít nhất một sản phẩm vào phiếu.');
            const result = await api('imports', {method: 'POST', body: JSON.stringify({
                ma_ncc: Number($('purchase-supplier').value), ngay_nhap: $('purchase-date').value,
                ghi_chu: $('purchase-note').value,
                san_pham: cart.map(line => ({ma_sp: line.ma_sp, so_luong: line.so_luong, don_gia_nhap: line.don_gia_nhap,han_su_dung:line.han_su_dung||null, ngay_san_xuat:line.ngay_san_xuat||null}))
            })});
            $('purchase-dialog').close();
            if (!suppliersPage) await renderReceipts();
            feedback('Đã lưu phiếu nháp #' + result.ma_phieu_nhap + '. Mở chi tiết để xác nhận nhập kho.');
            await showDetail(result.ma_phieu_nhap);
        }, $('purchase-dialog'));
    });
    $('receipt-rows').addEventListener('click', event => {
        const button = event.target.closest('[data-detail]');
        if (button) action(button, () => showDetail(Number(button.dataset.detail)));
    });
    $('confirm-detail').addEventListener('click', event => {
        if (!confirm('Xác nhận phiếu và cộng số lượng nhập vào kho?')) return;
        action(event.currentTarget, async () => {
            const result = await api('imports/' + detailId + '/confirm', {method: 'POST'});
            await showDetail(detailId);
            await renderReceipts();
            feedback(result.message);
        }, $('detail-dialog'));
    });
    async function initialize() {
        document.querySelectorAll('.import-tabs a').forEach(link => {
            if (link.pathname === location.pathname) link.setAttribute('aria-current', 'page');
        });
        $('supplier-section').hidden = !suppliersPage;
        $('receipt-section').hidden = suppliersPage;
        $('page-title').textContent = suppliersPage ? 'Nhà cung cấp' : reportPage ? 'Báo cáo nhập hàng' : 'Phiếu nhập';
        $('page-description').textContent = suppliersPage ? 'Quản lý thông tin đối tác cung cấp hàng hóa.' : reportPage ? 'Tổng hợp các phiếu nhập đã xác nhận theo thời gian.' : 'Lập phiếu và xác nhận hàng về kho.';
        $('primary-action').textContent = suppliersPage ? 'Thêm nhà cung cấp' : 'Lập phiếu nhập';
        $('primary-action').hidden = reportPage;
        $('status-label').hidden = reportPage;
        $('keyword-label').hidden = reportPage;
        $('report-summary').hidden = !reportPage;
        setDates();
        await loadSuppliers();
        if (suppliersPage) await renderSuppliers(); else await renderReceipts();
    }
    initialize().catch(error => feedback(error.message, true));
})();
