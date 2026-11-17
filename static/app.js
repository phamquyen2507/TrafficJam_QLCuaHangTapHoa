// JavaScript demo giao diện: chỉ hoạt động trên trình duyệt, chưa có backend/CSDL.
const cards = Array.from(document.querySelectorAll('.product-card'));
const filters = Array.from(document.querySelectorAll('[data-filter]'));
const searchInput = document.getElementById('search-input');
const cart = [];
let activeFilter = 'all';
let toastTimer;

function normalizeVietnamese(text) {
  return text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/g, 'd').toLowerCase();
}
function showToast(message) {
  const toast = document.getElementById('toast');
  toast.textContent = message;
  toast.classList.add('visible');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove('visible'), 2500);
}
function updateProducts() {
  const query = normalizeVietnamese(searchInput.value.trim());
  let visible = 0;
  for (const card of cards) {
    const categoryMatch = activeFilter === 'all' || card.dataset.category.split(' ').includes(activeFilter);
    const searchMatch = normalizeVietnamese(card.dataset.name).includes(query);
    card.hidden = !(categoryMatch && searchMatch);
    if (!card.hidden) visible++;
  }
  document.getElementById('empty-state').hidden = visible > 0;
}
function selectFilter(value) {
  activeFilter = value;
  for (const button of filters) button.classList.toggle('active', button.dataset.filter === value);
  updateProducts();
}
filters.forEach(button => button.addEventListener('click', () => selectFilter(button.dataset.filter)));
searchInput.addEventListener('input', updateProducts);
document.querySelector('[data-filter-link="sale"]').addEventListener('click', () => selectFilter('sale'));
document.getElementById('view-all').addEventListener('click', () => { searchInput.value=''; selectFilter('all'); });
document.getElementById('my-orders').addEventListener('click', (event) => {
  event.preventDefault();
  showToast('Chức năng Đơn của tôi sẽ được nhóm phát triển ở bước sau.');
});
const formatVND = value => new Intl.NumberFormat('vi-VN').format(value) + ' đ';
function renderCart() {
  document.getElementById('cart-count').textContent = cart.length;
  const items = document.getElementById('cart-items');
  items.replaceChildren();
  if (!cart.length) {
    const p = document.createElement('p');
    p.textContent = 'Giỏ hàng đang trống.';
    p.style.color = '#888';
    items.append(p);
  } else {
    cart.forEach(item => {
      const row = document.createElement('div'); row.className='cart-row';
      const name = document.createElement('span'); name.textContent=item.name;
      const price = document.createElement('strong'); price.textContent=formatVND(item.price);
      row.append(name, price); items.append(row);
    });
  }
  document.getElementById('cart-total').textContent = formatVND(cart.reduce((sum, item) => sum + item.price, 0));
}
document.querySelectorAll('.add-btn').forEach(button => button.addEventListener('click', () => {
  cart.push({name:button.dataset.name,price:Number(button.dataset.price)});
  renderCart();
  showToast('Đã thêm sản phẩm vào giỏ hàng (demo).');
}));
const dialog = document.getElementById('cart-dialog');
document.getElementById('cart-button').addEventListener('click', () => { renderCart(); dialog.showModal(); });
document.getElementById('close-dialog').addEventListener('click', () => dialog.close());
dialog.addEventListener('click', event => { if (event.target === dialog) dialog.close(); });
document.getElementById('checkout-btn').addEventListener('click', () => showToast('Thanh toán sẽ được tích hợp trong phân hệ bán hàng/đặt hàng.'));
