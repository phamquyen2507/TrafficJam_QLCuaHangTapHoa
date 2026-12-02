(() => {
  const search = document.getElementById('customer-search');
  const select = document.getElementById('customer-select');
  const status = document.getElementById('customer-result');
  let timer;
  let requestNumber = 0;

  search.addEventListener('input', () => {
    const current = ++requestNumber;
    const keyword = search.value.trim();
    clearTimeout(timer);
    select.replaceChildren(new Option('Khách lẻ', ''));
    status.textContent = '';
    if (keyword.length < 2) return;
    timer = setTimeout(async () => {
      try {
        const response = await fetch('/admin/api/sales/customers', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({keyword}),
          cache: 'no-store'
        });
        if (!response.ok) throw new Error('Chưa tra được khách hàng. Hãy kiểm tra phiên và quyền truy cập.');
        const customers = await response.json();
        if (current !== requestNumber) return;
        for (const customer of customers) {
          const phone = customer.duoi_dien_thoai ? ' · •••• ' + customer.duoi_dien_thoai : '';
          select.add(new Option(customer.ho_ten + phone, customer.ma_kh));
        }
        status.textContent = customers.length ? ' Hãy chọn đúng hồ sơ hoặc giữ Khách lẻ.' : ' Chưa tìm thấy khách hàng.';
      } catch (error) {
        if (current === requestNumber) status.textContent = error.message;
      }
    }, 250);
  });
})();
