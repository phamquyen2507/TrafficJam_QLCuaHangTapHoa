(() => {
'use strict';
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money=n=>new Intl.NumberFormat('vi-VN').format(Number(n||0))+' đ';
const names={cho_xac_nhan:'Chờ xác nhận',da_xac_nhan:'Đã xác nhận',dang_giao:'Đang giao',da_giao:'Đã giao',san_sang_nhan:'Sẵn sàng đến nhận',da_nhan:'Đã nhận tại cửa hàng',da_huy:'Đã hủy'};
let orders=[];
async function api(url,options={}){
 const res=await fetch(url,{...options,headers:{'Content-Type':'application/json','X-Requested-With':'XMLHttpRequest',...(options.headers||{})}});
 const json=await res.json().catch(()=>({detail:'Không đọc được phản hồi.'}));
 if(!res.ok)throw Error(typeof json.detail==='string'?json.detail:'Có lỗi xảy ra.');return json;
}
function actions(o){
 const paid=o.trang_thai_thanh_toan==='thanh_cong';
 const pickup=o.hinh_thuc_nhan==='nhan_tai_cua_hang';
 if(o.trang_thai==='cho_xac_nhan')return [['xac_nhan','Xác nhận đơn'],['huy','Từ chối đơn']];
 if(o.trang_thai==='da_xac_nhan'){
  const a=[];
  if(o.phuong_thuc==='chuyen_khoan'&&!paid)a.push(['da_nhan_tien','Xác nhận đã nhận chuyển khoản']);
  if(pickup)a.push(['san_sang_nhan','Đã chuẩn bị xong – Sẵn sàng nhận']);
  else if(o.phuong_thuc==='cod'||paid)a.push(['dang_giao','Bắt đầu giao hàng']);
  a.push(['huy',pickup?'Hủy đơn chưa nhận':'Hủy đơn (chưa giao)']);return a;
 }
 if(o.trang_thai==='san_sang_nhan'){
  const a=[];
  if(o.phuong_thuc==='chuyen_khoan'&&!paid)a.push(['da_nhan_tien','Xác nhận đã nhận chuyển khoản']);
  if(o.phuong_thuc==='cod'||paid)a.push(['da_nhan',o.phuong_thuc==='cod'?'Đã trao hàng và đã thu tiền tại quầy':'Đã trao hàng cho khách']);
  a.push(['huy','Hủy đơn chưa nhận']);return a;
 }
 if(o.trang_thai==='dang_giao'){
  const a=[];
  if(o.phuong_thuc==='chuyen_khoan'&&!paid)a.push(['da_nhan_tien','Xác nhận đã nhận chuyển khoản']);
  if(o.phuong_thuc==='cod'||paid)a.push(['da_giao',o.phuong_thuc==='cod'?'Xác nhận đã giao và đã thu COD':'Xác nhận đã giao']);return a;
 }
 return [];
}
function render(){
 const container=$('online-order-results');
 container.innerHTML=orders.length?orders.map(o=>{
 const buttons=actions(o).map(([action,title])=>`<button type="button" class="sales-secondary" data-action="${action}" data-id="${o.ma_don_hang}">${esc(title)}</button>`).join('');
 return `<article class="online-order-card"><div class="online-order-head"><b>Đơn #${o.ma_don_hang}</b><strong>${esc(names[o.trang_thai]||o.trang_thai)}</strong></div>
 <p><b>${esc(o.ten_nguoi_nhan)}</b> · ${esc(o.so_dien_thoai_giao)}</p>
 <p><b>Hình thức:</b> ${o.hinh_thuc_nhan==='nhan_tai_cua_hang'?'Đến cửa hàng nhận':'Giao tận nơi'}${o.hinh_thuc_nhan==='nhan_tai_cua_hang'?'':' · Địa chỉ: '+esc(o.dia_chi_giao||'')}</p>
 <p>Sản phẩm: ${o.items.map(i=>(i.tang?'[Tặng 0đ] ':'')+esc(i.ten_sp)+' × '+i.so_luong).join(' · ')}</p>
 <p><b>Tổng: ${money(o.tong_tien)}</b> · ${o.phuong_thuc==='cod'?(o.hinh_thuc_nhan==='nhan_tai_cua_hang'?'Thanh toán khi đến nhận':'COD'):'Chuyển khoản'} · ${o.trang_thai_thanh_toan==='thanh_cong'?'Đã nhận tiền':'Chưa xác nhận tiền'}</p>
 <div class="online-order-actions">${buttons}</div></article>`;
 }).join(''):'<p class="sales-empty">Chưa có đơn hàng online.</p>';
 $('online-order-count').textContent=orders.filter(o=>!['da_huy','da_giao','da_nhan'].includes(o.trang_thai)).length+' đơn đang xử lý';
}
async function load(){
 try{orders=await api('/admin/api/online-orders');render();$('online-order-message').textContent='';}
 catch(e){$('online-order-message').textContent=e.message;}
}
$('online-order-results').addEventListener('click',async e=>{
 const button=e.target.closest('[data-action]');if(!button)return;
 const id=Number(button.dataset.id),action=button.dataset.action;
 const prompts={xac_nhan:'Xác nhận đơn và trừ tồn kho đúng một lần?',huy:'Hủy đơn này? Nếu đã xác nhận và chưa giao, hệ thống sẽ hoàn lại kho.',dang_giao:'Xác nhận đơn bắt đầu giao hàng?',da_giao:'Xác nhận ĐÃ GIAO hàng? Với COD, chỉ xác nhận sau khi đã THU ĐỦ TIỀN.',san_sang_nhan:'Xác nhận hàng đã chuẩn bị xong, khách có thể đến nhận?',da_nhan:'Xác nhận đã TRAO HÀNG cho khách tại cửa hàng? Nếu chọn trả khi nhận, phải THU ĐỦ TIỀN trước.',da_nhan_tien:'Bạn đã kiểm tra và THỰC SỰ NHẬN ĐƯỢC khoản chuyển tiền này chưa?'};
 if(!confirm(prompts[action]))return;
 button.disabled=true;
 try{await api(`/admin/api/online-orders/${id}/action`,{method:'POST',body:JSON.stringify({hanh_dong:action})});await load();}
 catch(err){$('online-order-message').textContent=err.message;button.disabled=false;}
});
$('online-order-refresh').addEventListener('click',load);
document.querySelectorAll('[data-pos-tab]').forEach(btn=>btn.addEventListener('click',()=>{
 const online=btn.dataset.posTab==='online';$('pos-workflow').hidden=online;$('online-workflow').hidden=!online;
 document.querySelectorAll('[data-pos-tab]').forEach(b=>b.classList.toggle('pos-tab-active',b===btn));
 if(online)load();
}));
load();
})();
