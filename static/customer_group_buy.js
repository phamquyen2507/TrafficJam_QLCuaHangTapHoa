(()=>{
"use strict";
const $=id=>document.getElementById(id),root=$('group-root'),msg=$('group-message');
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=n=>new Intl.NumberFormat('vi-VN').format(Number(n||0))+' đ';
const when=d=>d?new Date(d).toLocaleString('vi-VN',{timeZone:'Asia/Ho_Chi_Minh'}):'—';
const img=p=>'<img data-product-image loading="lazy" alt="" src="'+esc(p.anh||'/static/img/product-default.png')+'">';
const statuses={dang_mo:'Đang mở',dat_dieu_kien:'Đủ người',het_han:'Hết hạn',da_huy:'Đã hủy',nhom_cu:'Nhóm cũ'};
let campaigns=[],ordinary=[],groups=[],selected=new Set(),filter='all',busy=false;
async function api(url,body){
 const r=await fetch(url,{method:body===undefined?'GET':'POST',headers:body===undefined?{}:{'Content-Type':'application/json','X-Requested-With':'XMLHttpRequest','X-CSRF-Token':root.dataset.token},body:body===undefined?undefined:JSON.stringify(body)});
 const d=await r.json();if(!r.ok)throw Error(typeof d.detail==='string'?d.detail:'Dữ liệu không hợp lệ.');return d;
}
const ct=()=>campaigns.find(c=>c.id===Number($('group-campaign').value));
const pool=()=>ct()?.products||ordinary;
const chosen=()=>pool().filter(p=>selected.has(p.ma_sp));
function campaignCards(){
 $('campaign-list').innerHTML=campaigns.length?campaigns.map(c=>`<article class="gb-campaign"><div class="gb-campaign-top"><h3>${esc(c.ten)}</h3><span class="gb-discount">-${c.giam_pct}%</span></div>${c.mo_ta?'<p>'+esc(c.mo_ta)+'</p>':''}<div class="gb-thumbs">${c.products.slice(0,4).map(img).join('')}</div><p>${c.products.length} sản phẩm · Từ ${c.min_people} người</p><p>Đến ${esc(when(c.end_at))}</p><button data-campaign="${c.id}" type="button">Chọn ưu đãi</button></article>`).join(''):'<div class="gb-empty">Chưa có chương trình riêng. Bạn vẫn có thể tạo nhóm mua chung thường, giảm 5%.</div>';
 const old=$('group-campaign').value;
 $('group-campaign').innerHTML='<option value="">Mua chung thường – giảm 5%</option>'+campaigns.map(c=>`<option value="${c.id}">${esc(c.ten)} – giảm ${c.giam_pct}%</option>`).join('');
 $('group-campaign').value=campaigns.some(c=>String(c.id)===old)?old:'';
}
function price(){
 const items=chosen(),size=Number($('group-size').value),min=ct()?.min_people||2;
 $('group-size').min=min;
 const people=Number($('group-size').value);
 const can=items.length&&items.every(p=>p.ton>=people)&&Number.isInteger(people)&&people>=min&&people<=10;
 const base=items.reduce((t,p)=>t+p.gia_ban,0),cost=items.reduce((t,p)=>t+p.gia_nhom,0);
 $('group-price').innerHTML=items.length?`<p>${items.length} sản phẩm/người · Giá nhóm giảm ${ct()?.giam_pct||5}%</p><strong>${fmt(cost)} / người</strong><p>Giá thường: <s>${fmt(base)}</s></p><p class="gb-saving">Tiết kiệm ${fmt(base-cost)} / người</p>${can?'':'<p>Không đủ tồn kho cho số người đã chọn.</p>'}`:'Chọn sản phẩm để xem giá nhóm.';
 $('group-submit').disabled=!can||busy;
}
function renderProducts(){
 const q=$('group-search').value.toLocaleLowerCase('vi').trim();
 const rows=pool().filter(p=>p.ten_sp.toLocaleLowerCase('vi').includes(q));
 $('group-product-grid').innerHTML=rows.length?rows.map(p=>`<button type="button" class="gb-product" data-pid="${p.ma_sp}" aria-pressed="${selected.has(p.ma_sp)}" ${p.ton<2?'disabled':''}>${img(p)}<strong>${esc(p.ten_sp)}</strong><b>${fmt(p.gia_nhom)}</b><small>Giá thường ${fmt(p.gia_ban)}</small><small>Có thể bán: ${p.ton}</small></button>`).join(''):'<p>Không tìm thấy sản phẩm phù hợp.</p>';
 $('group-product-count').textContent=ct()?'Đã chọn '+selected.size+' sản phẩm (1 đơn vị mỗi loại/người).':'Chọn 1 sản phẩm cho nhóm thường.';
 price();
}
function card(g){
 const items=g.items||[],cost=g.gia_nhom;
 const title=g.campaign?.ten||g.ten_sp;
 return `<article class="gb-group"><div class="gb-group-top"><h3>${esc(title)}</h3><span class="gb-state" data-state="${esc(g.trang_thai)}">${esc(statuses[g.trang_thai]||g.trang_thai)}</span></div>
 ${items.length?`<ul class="gb-lines">${items.map(p=>`<li>${img(p)}<span>${esc(p.ten_sp)} × 1</span></li>`).join('')}</ul><strong class="gb-amount">${fmt(cost)}</strong> / người<p>Giảm ${Number(g.giam_gia_pct)}% · ${g.so_thanh_vien}/${g.so_thanh_vien_toi_thieu} thành viên</p><progress max="${g.so_thanh_vien_toi_thieu}" value="${g.so_thanh_vien}" aria-label="Tiến độ thành viên"></progress><p class="muted">Hạn: ${esc(when(g.han_tham_gia))}</p>`:'<p>Nhóm cũ chưa có giá chốt.</p>'}
 ${g.da_tham_gia?`<p class="gb-code">Mã mời: <b>${esc(g.ma_moi)}</b> <button type="button" class="gb-secondary" data-copy="${esc(g.ma_moi)}">Sao chép</button></p>`:''}
 <div class="gb-actions">${g.trang_thai==='dang_mo'&&!g.da_tham_gia?`<button type="button" data-join="${esc(g.ma_moi)}" data-price="${Number(cost)}">Tham gia nhóm</button>`:''}
 ${g.trang_thai==='dang_mo'&&g.da_tham_gia?`<button type="button" class="gb-secondary" data-leave="${esc(g.ma_moi)}">${g.la_chu_nhom?'Hủy nhóm':'Rời nhóm'}</button>`:''}
 ${g.ma_don_hang?`<a href="/khach/don-hang">Xem đơn #${Number(g.ma_don_hang)}</a>`:''}</div></article>`;
}
function renderGroups(){const rows=groups.filter(g=>filter==='all'||(filter==='mine'&&g.da_tham_gia)||(filter==='open'&&g.trang_thai==='dang_mo'));$('group-list').innerHTML=rows.length?rows.map(card).join(''):'<div class="gb-empty">Chưa có nhóm phù hợp.</div>';}
async function refresh(){try{
 [ordinary,campaigns,groups]=await Promise.all([api('/khach/api/mua-chung/san-pham'),api('/khach/api/mua-chung/chuong-trinh'),api('/khach/api/mua-chung')]);
 campaignCards();const allowed=new Set(pool().map(p=>p.ma_sp));selected=new Set([...selected].filter(x=>allowed.has(x)));renderProducts();renderGroups();
}catch(e){msg.textContent=e.message;}}
async function loadNotifications(){try{
 const rows=await api('/khach/api/thong-bao');const count=rows.filter(n=>!n.da_doc).length;
 $('gb-unread').textContent=count;$('gb-unread').hidden=!count;
 $('gb-notifications').innerHTML=rows.length?rows.map(n=>`<article class="gb-group"><div class="gb-group-top"><h3>${esc(n.tieu_de)}</h3><span class="gb-state">${n.da_doc?'Đã đọc':'Mới'}</span></div><p>${esc(n.noi_dung)}</p><small>${esc(when(n.tao_luc.replace(' ','T')+'Z'))}</small><div class="gb-actions">${n.ma_don_hang?'<a href="/khach/don-hang">Xem đơn hàng</a>':''}${n.da_doc?'':'<button type="button" data-read="'+Number(n.ma_tb)+'" class="gb-secondary">Đánh dấu đã đọc</button>'}</div></article>`).join(''):'<div class="gb-empty">Bạn chưa có thông báo.</div>';
}catch(e){$('gb-notifications').textContent=e.message;}}
function switchCampaign(id){$('group-campaign').value=id;selected.clear();$('group-size').value=ct()?.min_people||2;renderProducts();}
$('group-campaign').addEventListener('change',()=>switchCampaign($('group-campaign').value));
$('group-search').addEventListener('input',renderProducts);$('group-size').addEventListener('input',price);
$('group-product-grid').addEventListener('click',e=>{const b=e.target.closest('[data-pid]');if(!b)return;const id=Number(b.dataset.pid);if(selected.has(id))selected.delete(id);else{if(!ct())selected.clear();if(selected.size>=20){msg.textContent='Chọn tối đa 20 sản phẩm.';return;}selected.add(id);}renderProducts();});
$('create-group').addEventListener('submit',async e=>{e.preventDefault();if(busy)return;busy=true;price();try{
 const items=chosen();const r=await api('/khach/api/mua-chung',{ma_sp:items[0]?.ma_sp,product_ids:items.map(p=>p.ma_sp),campaign_id:ct()?.id||null,so_thanh_vien:Number($('group-size').value),so_gio:Number($('group-hours').value),gia_xac_nhan:items.reduce((t,p)=>t+p.gia_nhom,0),dong_y:$('group-consent').checked});
 msg.textContent='Đã tạo nhóm! Mã mời: '+r.ma_moi;$('group-consent').checked=false;filter='mine';document.querySelectorAll('[data-filter]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.filter==='mine')));await refresh();await loadNotifications();$('gb-groups').scrollIntoView({block:'start'});
}catch(x){msg.textContent=x.message;}finally{busy=false;price();}});
$('join-group').addEventListener('submit',async e=>{e.preventDefault();try{const r=await api('/khach/api/mua-chung?ma_moi='+encodeURIComponent($('invite-code').value));$('invite-preview').innerHTML=r.length?card(r[0]):'<p>Không tìm thấy nhóm đang mở.</p>';}catch(x){msg.textContent=x.message;}});
root.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;const d=b.dataset;
 if(d.campaign){switchCampaign(d.campaign);$('gb-create').scrollIntoView();return;}
 if(d.filter){filter=d.filter;document.querySelectorAll('[data-filter]').forEach(x=>x.setAttribute('aria-pressed',String(x===b)));renderGroups();return;}
 if(d.copy){try{await navigator.clipboard.writeText(d.copy);b.textContent='Đã sao chép';}catch{msg.textContent='Mã mời: '+d.copy;}return;}
 if(!d.join&&!d.leave&&!d.read)return;b.disabled=true;
 try{if(d.join){if(!confirm('Đồng ý đặt giỏ hàng '+fmt(d.price)+' khi đủ người?'))return;const r=await api('/khach/api/mua-chung/tham-gia',{ma_moi:d.join,gia_xac_nhan:Number(d.price),dong_y:true});msg.textContent=r.ma_don_hang?'Đã đủ người, đơn đã được tạo.':'Đã tham gia nhóm.';$('invite-preview').innerHTML='';}
 else if(d.leave){if(!confirm('Xác nhận hủy hoặc rời nhóm?'))return;await api('/khach/api/mua-chung/roi-nhom',{ma_moi:d.leave});msg.textContent='Đã cập nhật nhóm.';}
 else await api('/khach/api/thong-bao/'+Number(d.read)+'/da-doc',{});
 await refresh();await loadNotifications();
 }catch(x){msg.textContent=x.message;}finally{b.disabled=false;}
});
$('reload-groups').addEventListener('click',()=>{refresh();loadNotifications();});$('reload-notifications').addEventListener('click',loadNotifications);refresh();loadNotifications();
})();
