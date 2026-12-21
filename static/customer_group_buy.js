(()=>{
const $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=n=>new Intl.NumberFormat('vi-VN').format(Number(n||0))+' đ';
const msg=$('group-message'), sel=$('group-product');
let products=[];
const cost=g=>Number(g.gia_chot)-Math.round(Number(g.gia_chot)*Number(g.giam_gia_pct)/100);
const statuses={dang_mo:'Đang mở',dat_dieu_kien:'Đủ người',het_han:'Hết hạn',da_huy:'Đã hủy',nhom_cu:'Nhóm cũ'};
async function api(url,body){
 const r=await fetch(url,{method:body?'POST':'GET',headers:body?{'Content-Type':'application/json','X-Requested-With':'XMLHttpRequest','X-CSRF-Token':$('group-root').dataset.token}:{},body:body?JSON.stringify(body):undefined});
 const d=await r.json();if(!r.ok)throw Error(typeof d.detail==='string'?d.detail:'Dữ liệu không hợp lệ.');return d;
}
function price(){const p=products.find(x=>x.ma_sp===Number(sel.value));$('group-price').textContent=p?'Giá thường '+fmt(p.gia_ban)+' · Giá nhóm '+fmt(p.gia_nhom)+' · Còn '+p.ton:'Chọn sản phẩm để xem giá.';if(p){$('group-size').max=Math.min(10,p.ton);if(Number($('group-size').value)>Number($('group-size').max))$('group-size').value=$('group-size').max;}}
function card(g){const time=g.gia_chot===null?'—':new Date(g.han_tham_gia).toLocaleString('vi-VN',{timeZone:'Asia/Ho_Chi_Minh'});
return `<article class="order-item"><div class="order-top"><strong>${esc(g.ten_sp)}</strong><span class="status">${esc(statuses[g.trang_thai]||g.trang_thai)}</span></div>
${g.gia_chot===null?'<p>Nhóm từ phiên bản trước, chưa có cam kết giá. Vui lòng tạo nhóm mới.</p>':`<p><b>${fmt(cost(g))}</b> / người · giảm ${Number(g.giam_gia_pct)}%</p><progress class="group-progress" max="${Number(g.so_thanh_vien_toi_thieu)}" value="${Number(g.so_thanh_vien)}" aria-label="Tiến độ nhóm"></progress><p>${g.so_thanh_vien}/${g.so_thanh_vien_toi_thieu} người · Hạn ${esc(time)}</p>`}
${g.da_tham_gia?'<p>Bạn đã tham gia · Mã mời: <b>'+esc(g.ma_moi)+'</b></p>':''}
<div class="group-actions">${g.trang_thai==='dang_mo'&&!g.da_tham_gia?`<button data-join="${esc(g.ma_moi)}" data-price="${cost(g)}" type="button">Tham gia</button>`:''}
${g.trang_thai==='dang_mo'&&g.da_tham_gia?`<button data-leave="${esc(g.ma_moi)}" type="button">${g.la_chu_nhom?'Hủy nhóm':'Rời nhóm'}</button>`:''}
${g.ma_don_hang?`<a href="/khach/don-hang">Xem đơn #${Number(g.ma_don_hang)}</a>`:''}</div></article>`;}
async function refresh(){try{products=await api('/khach/api/mua-chung/san-pham');const keep=sel.value;sel.innerHTML='<option value="">Chọn sản phẩm có hàng</option>'+products.map(p=>`<option value="${p.ma_sp}">${esc(p.ten_sp)} · ${fmt(p.gia_nhom)}</option>`).join('');sel.value=keep;price();const rows=await api('/khach/api/mua-chung');$('group-list').innerHTML=rows.length?rows.map(card).join(''):'<p>Chưa có nhóm. Hãy tạo nhóm đầu tiên.</p>';}catch(e){msg.textContent=e.message;}}
async function join(code,p){if(!confirm('Đồng ý đặt 1 sản phẩm giá '+fmt(p)+' khi đủ người, thanh toán và nhận tại cửa hàng?'))return;try{const r=await api('/khach/api/mua-chung/tham-gia',{ma_moi:code,gia_xac_nhan:p,dong_y:true});msg.textContent=r.ma_don_hang?'Đã đủ người, đơn hàng đã được tạo.':'Đã tham gia nhóm.';$('invite-preview').innerHTML='';await refresh();}catch(e){msg.textContent=e.message;}}
async function actions(e){const b=e.target.closest('button');if(!b)return;b.disabled=true;try{if(b.dataset.join)await join(b.dataset.join,Number(b.dataset.price));else if(b.dataset.leave&&confirm('Xác nhận hủy hoặc rời nhóm?')){await api('/khach/api/mua-chung/roi-nhom',{ma_moi:b.dataset.leave});msg.textContent='Đã cập nhật nhóm.';await refresh();}}catch(x){msg.textContent=x.message;}finally{b.disabled=false;}}
$('group-list').addEventListener('click',actions);$('invite-preview').addEventListener('click',actions);
sel.addEventListener('change',price);
$('create-group').addEventListener('submit',async e=>{e.preventDefault();const p=products.find(x=>x.ma_sp===Number(sel.value));if(!p)return;const b=e.submitter;b.disabled=true;try{const r=await api('/khach/api/mua-chung',{ma_sp:p.ma_sp,so_thanh_vien:Number($('group-size').value),so_gio:Number($('group-hours').value),gia_xac_nhan:p.gia_nhom,dong_y:$('group-consent').checked});msg.textContent='Đã tạo nhóm. Mã mời: '+r.ma_moi;$('group-consent').checked=false;await refresh();}catch(x){msg.textContent=x.message;}finally{b.disabled=false;}});
$('join-group').addEventListener('submit',async e=>{e.preventDefault();try{const r=await api('/khach/api/mua-chung?ma_moi='+encodeURIComponent($('invite-code').value));$('invite-preview').innerHTML=r.length?card(r[0]):'<p>Không tìm thấy nhóm đang mở.</p>';}catch(x){msg.textContent=x.message;}});
$('reload-groups').addEventListener('click',refresh);refresh();
})();
