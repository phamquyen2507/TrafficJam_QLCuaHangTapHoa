(()=>{
const fmt=n=>new Intl.NumberFormat('vi-VN').format(Number(n||0))+' đ';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const label={cho_xac_nhan:'Chờ xác nhận',da_xac_nhan:'Đã xác nhận',dang_giao:'Đang giao',da_giao:'Đã giao',san_sang_nhan:'Sẵn sàng đến nhận',da_nhan:'Đã nhận tại cửa hàng',da_huy:'Đã hủy'};
const itemRow=i=>`<div class="tsa-order-row"><a href="/khach/san-pham/${Number(i.ma_sp)}#danh-gia">${esc(i.ten_sp)}${i.tang?' <small class="tsa-gift">Quà tặng · 0đ</small>':''}</a><span class="tsa-unit-price">${i.tang?fmt(0):i.don_gia_ban!=null&&Number.isFinite(Number(i.don_gia_ban))?fmt(i.don_gia_ban):'—'}</span><strong>× ${esc(i.so_luong)}</strong></div>`;
async function load(){
 const target=document.getElementById('my-orders');
 try{
 const resp=await fetch('/khach/api/don-hang');const data=await resp.json();if(!resp.ok)throw Error(data.detail||'Có lỗi.');
 target.innerHTML=data.length?data.map(o=>`<article class="order-item"><div class="order-top"><strong>Đơn #${o.ma_don_hang}</strong><span class="status ${esc(o.trang_thai)}">${esc(label[o.trang_thai]||o.trang_thai)}</span></div><p class="muted">Đặt: ${esc(o.ngay_dat)}</p><div class="tsa-order-total"><span>Tổng tiền đơn hàng</span><strong>${fmt(o.tong_tien)}</strong>${o.so_tien_giam_voucher?'<small>Đã giảm voucher '+fmt(o.so_tien_giam_voucher)+'</small>':''}</div><div class="tsa-order-list tsa-order-compact"><div class="tsa-order-row tsa-order-head"><span>Tên sản phẩm</span><span>Đơn giá (×1)</span><span>Số lượng</span></div>${o.items.slice(0,3).map(itemRow).join('')}${o.items.length>3?`<details class="tsa-order-more"><summary><span class="more-open">Xem chi tiết (+${o.items.length-3} sản phẩm)</span><span class="more-close">Thu gọn</span></summary><div>${o.items.slice(3).map(itemRow).join('')}</div></details>`:''}</div><p><strong>${o.hinh_thuc_nhan==='nhan_tai_cua_hang'?'Nhận tại cửa hàng':'Giao tận nơi'}</strong>${o.hinh_thuc_nhan==='nhan_tai_cua_hang'?(o.trang_thai==='da_nhan'?' · Đã đến nhận':' · '+(o.trang_thai==='san_sang_nhan'?'Có thể đến cửa hàng nhận':'Đợi trạng thái Sẵn sàng đến nhận')):' · '+esc(o.dia_chi_giao||'Chưa có địa chỉ')}</p><p>Thanh toán: ${o.trang_thai==='da_huy'?'Đã hủy':o.trang_thai_thanh_toan==='thanh_cong'?'Đã xác nhận nhận tiền':'Chưa xác nhận nhận tiền'} (${o.phuong_thuc==='cod'?(o.hinh_thuc_nhan==='nhan_tai_cua_hang'?'Thanh toán khi đến nhận':'COD'):'Chuyển khoản'})</p>${o.trang_thai==='da_huy'&&o.ly_do_huy?'<p>Lý do hủy: '+esc(o.ly_do_huy)+'</p>':''}${o.ma_nhom_mua?'<p>Mua chung</p>':''}${o.trang_thai==='cho_xac_nhan'&&o.trang_thai_thanh_toan==='cho_xac_nhan'?'<button data-cancel="'+Number(o.ma_don_hang)+'" type="button">Hủy đơn</button>':''}</article>`).join(''):'<p class="muted">Bạn chưa có đơn hàng online nào.</p>';
 }catch(e){target.textContent=e.message;}
}
document.getElementById('my-orders').addEventListener('click',async e=>{
 const b=e.target.closest('[data-cancel]');if(!b)return;
 const reason=prompt('Nhập lý do hủy đơn (tối đa 300 ký tự):','Khách hàng hủy đơn');
 if(reason===null)return;
 if(!reason.trim()||reason.trim().length>300){document.getElementById('order-message').textContent='Nhập lý do hủy từ 1 đến 300 ký tự.';return;}
 if(!confirm('Bạn muốn hủy đơn này?'))return;
 b.disabled=true;const msg=document.getElementById('order-message');
 try{const r=await fetch('/khach/api/don-hang/'+Number(b.dataset.cancel)+'/huy',{method:'POST',headers:{'Content-Type':'application/json','X-Requested-With':'XMLHttpRequest','X-CSRF-Token':document.getElementById('my-orders').dataset.token},body:JSON.stringify({ly_do:reason.trim()})});const d=await r.json();if(!r.ok)throw Error(d.detail||'Không hủy được đơn.');msg.textContent='Đã hủy đơn.';await load();}catch(x){msg.textContent=x.message;b.disabled=false;}
});
document.getElementById('refresh-orders').addEventListener('click',load);load();
})();
