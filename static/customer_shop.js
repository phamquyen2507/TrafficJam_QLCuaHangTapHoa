(() => {
'use strict';
const $=id=>document.getElementById(id);
const fmt=n=>new Intl.NumberFormat('vi-VN').format(Number(n||0))+' đ';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const cart=new Map();let products=[];
async function req(url,options={}){
 const res=await fetch(url,{...options,headers:{'Content-Type':'application/json','X-Requested-With':'XMLHttpRequest',...(options.headers||{})}});
 const data=await res.json().catch(()=>({detail:'Không đọc được kết quả.'}));
 if(!res.ok){
  let msg=typeof data.detail==='string'?data.detail:'Có lỗi xảy ra.';
  if(Array.isArray(data.detail)) msg=data.detail.map(e=>`${e.loc?.at(-1)||'Thông tin'}: ${e.msg}`).join('; ');
  throw Error(msg);
 }
 return data;
}
async function loadProducts(){
 try{
  products=await req('/khach/api/san-pham?keyword='+encodeURIComponent($('customer-search').value));
  $('product-count').textContent=products.length+' sản phẩm';
  $('customer-products').innerHTML=products.length?products.map(p=>`<article class="product"><h3>${esc(p.ten_sp)}</h3><p>Đơn vị: ${esc(p.don_vi_tinh||'')}</p><p class="${p.so_luong_ton>0?'stock-available':'stock-unavailable'}">${p.so_luong_ton>0?'Còn: '+p.so_luong_ton:'Hết hàng'}</p><div class="price">${fmt(p.gia_ban)}</div><button type="button" data-add="${p.ma_sp}" ${p.so_luong_ton<1?'disabled':''}>${p.so_luong_ton<1?'Hết hàng':'Thêm vào giỏ'}</button></article>`).join(''):'<p>Không có sản phẩm phù hợp.</p>';
 }catch(e){$('customer-products').textContent=e.message;}
}
function render(){
 const rows=[...cart.values()];$('cart-count').textContent=rows.reduce((n,r)=>n+r.sl,0);
 $('customer-cart').innerHTML=rows.length?rows.map(r=>`<div class="cart-line"><div><strong>${esc(r.ten)}</strong><small>${fmt(r.gia)} × ${r.sl}</small></div><div class="cart-actions"><button type="button" data-minus="${r.id}" aria-label="Giảm">−</button>${r.sl}<button type="button" data-plus="${r.id}" aria-label="Tăng">+</button></div></div>`).join(''):'<p class="muted">Chưa có sản phẩm.</p>';
 const total=rows.reduce((n,r)=>n+r.sl*r.gia,0);
 $('cart-total').textContent=fmt(total);
 $('cart-discount').textContent=fmt(0);
 $('cart-payable').textContent=fmt(total);
}
$('customer-products').addEventListener('click',e=>{
 const btn=e.target.closest('[data-add]');if(!btn)return;
 const p=products.find(x=>x.ma_sp===Number(btn.dataset.add));if(!p)return;
 const old=cart.get(p.ma_sp);if(old){if(old.sl>=p.so_luong_ton)return alert('Không đủ tồn kho.');old.sl++;}
 else cart.set(p.ma_sp,{id:p.ma_sp,ten:p.ten_sp,gia:Number(p.gia_ban),sl:1,stock:p.so_luong_ton});
 render();
});
$('customer-cart').addEventListener('click',e=>{
 const plus=e.target.closest('[data-plus]'),minus=e.target.closest('[data-minus]');
 if(plus){const p=cart.get(Number(plus.dataset.plus));if(p.sl>=p.stock)return alert('Không đủ tồn kho.');p.sl++;}
 else if(minus){const id=Number(minus.dataset.minus),p=cart.get(id);p.sl--;if(p.sl<1)cart.delete(id);}else return;
 render();
});
$('customer-search-btn').addEventListener('click',loadProducts);
// Hiển thị toàn bộ sản phẩm ngay khi mở trang. Khi gõ từ khóa, tự lọc mà không cần bấm Tìm.
let searchTimer;
$('customer-search').addEventListener('input', () => {
 clearTimeout(searchTimer);
 searchTimer = setTimeout(loadProducts, 220);
});
$('customer-search').addEventListener('keydown', e => {
 if(e.key === 'Enter') { e.preventDefault(); clearTimeout(searchTimer); loadProducts(); }
});
// Đọc sản phẩm từ CSDL ngay khi trang tải; không phụ thuộc form thanh toán.
render();
loadProducts();
if($('place-order')){
 function syncFulfillment(){
  const pickup=$('order-fulfillment').value==='nhan_tai_cua_hang';
  $('order-address-wrap').hidden=pickup;
  $('receiver-address').required=!pickup;
  $('pickup-info').hidden=!pickup;
  $('shipping-note').hidden=pickup;
  $('place-order').textContent=pickup?'Đặt hàng – Đến cửa hàng nhận':'Đặt hàng giao tận nơi';
  const payOption=$('order-payment').querySelector('option[value="cod"]');
  payOption.textContent=pickup?'Thanh toán khi đến nhận hàng':'Thanh toán khi nhận hàng (COD)';
  const byTransfer=$('order-payment').value==='chuyen_khoan';
  const paymentNote = $('payment-note');
  if(paymentNote) paymentNote.textContent=byTransfer
    ? 'Chuyển khoản thủ công: nhân viên phải xác minh đã nhận tiền; hệ thống không tự kiểm tra ngân hàng.'
    : pickup
    ? 'Chỉ thanh toán khi đến cửa hàng nhận. Nhân viên ghi nhận tiền sau khi giao hàng tại quầy.'
    : 'COD: thanh toán khi nhận hàng. Nhân viên ghi nhận tiền sau khi giao hàng thành công.';
 }
 $('order-fulfillment').addEventListener('change',syncFulfillment);
 $('order-payment').addEventListener('change',syncFulfillment);
 syncFulfillment();
 req('/khach/api/ho-so').then(profile=>{
  $('receiver-name').value=profile.ho_ten||'';
  $('receiver-phone').value=profile.so_dien_thoai||'';
  $('receiver-address').value=profile.dia_chi||'';
 }).catch(()=>{});
 $('preview-order').addEventListener('click',async()=>{
  const error=$('order-error');error.hidden=true;
  if(!cart.size){error.hidden=false;error.textContent='Giỏ hàng trống.';return;}
  try{
   const result=await req('/khach/api/gio-hang/tinh-tien',{method:'POST',body:JSON.stringify({items:[...cart.values()].map(r=>({ma_sp:r.id,so_luong:r.sl})),ma_km:$('promotion-number').value?Number($('promotion-number').value):null})});
   if($('promotion-number').value && !result.khuyen_mai?.hop_le)throw Error(result.khuyen_mai?.thong_bao||'Khuyến mãi không hợp lệ.');
   $('cart-discount').textContent=fmt(result.tien_giam);$('cart-payable').textContent=fmt(result.tong_thanh_toan);
  }catch(e){error.hidden=false;error.textContent=e.message;}
 });
 $('place-order').addEventListener('click',async()=>{
  const error=$('order-error'),success=$('order-success');error.hidden=true;success.hidden=true;
  if(!cart.size){error.textContent='Giỏ hàng đang trống.';error.hidden=false;return;}
  const payload={items:[...cart.values()].map(r=>({ma_sp:r.id,so_luong:r.sl})),
    ten_nguoi_nhan:$('receiver-name').value,so_dien_thoai:$('receiver-phone').value,
    dia_chi:$('order-fulfillment').value==='nhan_tai_cua_hang'?'':$('receiver-address').value,
    hinh_thuc_nhan:$('order-fulfillment').value, phuong_thuc:$('order-payment').value,
    ma_km:$('promotion-number').value?Number($('promotion-number').value):null};
  const btn=$('place-order');btn.disabled=true;
  try{
   const data=await req('/khach/api/dat-hang',{method:'POST',body:JSON.stringify(payload)});
   success.innerHTML=`Đã tạo đơn <b>#${data.ma_don_hang}</b> (${fmt(data.tong_thanh_toan)}). <a href="/khach/don-hang">Xem trạng thái đơn</a>.`;
   success.hidden=false;cart.clear();render();await loadProducts();
  }catch(e){error.textContent=e.message;error.hidden=false;}finally{btn.disabled=false;}
 });
}
})();
