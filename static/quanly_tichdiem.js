(() => {
'use strict';
const $ = id => document.getElementById(id);
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt = n => new Intl.NumberFormat('vi-VN').format(Number(n || 0));
async function api(path, options={}) {
  const res=await fetch('/admin/api/'+path, {credentials:'same-origin',...options,
     headers:{'Content-Type':'application/json','X-Requested-With':'XMLHttpRequest',...options.headers}});
  const data=await res.json().catch(()=>({detail:'Máy chủ không trả dữ liệu JSON.'}));
  if(!res.ok){const msg=Array.isArray(data.detail)?data.detail.map(e=>e.msg).join('; '):data.detail;throw new Error(msg||'Không thực hiện được yêu cầu.');}
  return data;
}
function msg(id, content, bad=false){const el=$(id);el.textContent=content;el.classList.toggle('error',bad);el.hidden=false;}
function clearMsg(id){$(id).hidden=true;}
document.querySelectorAll('[data-close]').forEach(b=>b.addEventListener('click',()=>$(b.dataset.close).close()));
const withLock=async(button,task,onError)=>{if(button.disabled)return;button.disabled=true;try{await task();}catch(err){onError(err.message);}finally{button.disabled=false;}};

if($('tsa-customers')) {
let customers=[], current=null;
async function load(){const q=$('find-customer').value.trim();customers=await api('customers?'+new URLSearchParams({keyword:q}));
 $('customer-rows').innerHTML=customers.map(c=>`<tr><td>#${c.ma_kh}</td><td><strong>${esc(c.ho_ten)}</strong></td><td>${esc(c.so_dien_thoai||'—')}</td><td>${esc(c.dia_chi||'—')}</td><td><span class="tsa-pill ${c.tham_gia_tich_diem?'':'off'}">${c.tham_gia_tich_diem?'Đang tích điểm':'Khách thường'}</span></td><td><button data-edit="${c.ma_kh}">Sửa</button> <button data-points="${c.ma_kh}">Tích điểm</button> <button data-delete="${c.ma_kh}">Xóa</button></td></tr>`).join('')||'<tr><td colspan="6">Chưa có khách hàng.</td></tr>';}
function openForm(id){clearMsg('customer-message');$('customer-form').reset();$('customer-form-error').textContent='';const c=customers.find(x=>x.ma_kh===id);$('customer-id').value=c?.ma_kh||'';$('customer-name').value=c?.ho_ten||'';$('customer-phone').value=c?.so_dien_thoai||'';$('customer-address').value=c?.dia_chi||'';$('customer-opt-in').hidden=!!c;$('customer-title').textContent=c?'Sửa khách hàng':'Thêm khách hàng';$('customer-dialog').showModal();}
$('add-customer').onclick=()=>openForm(null);
$('customer-form').addEventListener('submit',e=>{e.preventDefault();withLock(e.submitter,async()=>{
 const id=$('customer-id').value;const data={ho_ten:$('customer-name').value,so_dien_thoai:$('customer-phone').value,dia_chi:$('customer-address').value,tham_gia_tich_diem:!id&&$('customer-join').checked,dong_y:!id&&$('customer-consent').checked};
 if(data.tham_gia_tich_diem&&!data.dong_y)throw new Error('Cần khách đồng ý trước khi tham gia tích điểm.');
 await api('customers'+(id?'/'+id:''),{method:id?'PUT':'POST',body:JSON.stringify(data)});$('customer-dialog').close();await load();msg('customer-message','Đã lưu thông tin khách hàng.');
 },s=>$('customer-form-error').textContent=s);});
async function loyalty(id){current=id;const s=await api('customers/'+id+'/loyalty');
 $('loyalty-details').innerHTML=`<p><b>${esc(s.ho_ten)}</b> · mã #${s.ma_kh}</p><p>Trạng thái: <b>${s.tham_gia?'Đang tham gia':'Chưa tham gia'}</b></p><p class="tsa-tree" aria-hidden="true">${!s.tham_gia?'🌱':s.diem_cay>=10?'🌳':s.diem_cay>=5?'🌿':'🌱'}</p><p>${esc(s.giai_doan)} · <span class="tsa-stat">${fmt(s.diem_cay)}/10</span> điểm của cây hiện tại</p><p>Đã tích lũy: <b>${fmt(s.diem_tich_luy)}</b> điểm · Còn: <b>${fmt(s.diem_con_lai)}</b> điểm</p><p>Đã trao: <b>${fmt(s.qua_da_doi)}</b> cuốn sổ tay</p>`;
 $('loyalty-join').hidden=s.tham_gia;$('loyalty-stop').hidden=!s.tham_gia;$('loyalty-redeem').hidden=!s.tham_gia||s.diem_con_lai<10;$('loyalty-error').textContent='';$('loyalty-dialog').showModal();}
$('customer-rows').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;
 if(b.dataset.edit)openForm(Number(b.dataset.edit));
 if(b.dataset.points)withLock(b,()=>loyalty(Number(b.dataset.points)),s=>msg('customer-message',s,true));
 if(b.dataset.delete&&confirm('Chỉ xóa khách chưa có hóa đơn/lịch sử đổi quà. Tiếp tục?'))withLock(b,async()=>{await api('customers/'+b.dataset.delete,{method:'DELETE'});await load();msg('customer-message','Đã xóa khách hàng.');},s=>msg('customer-message',s,true));});
$('loyalty-join').onclick=e=>{if(!confirm('Khách đã đồng ý tham gia tích điểm từ hóa đơn về sau?'))return;withLock(e.currentTarget,async()=>{await api('customers/'+current+'/join',{method:'POST',body:JSON.stringify({dong_y:true})});await loyalty(current);await load();},s=>$('loyalty-error').textContent=s);};
$('loyalty-stop').onclick=e=>{if(!confirm('Ngừng tích điểm? Điểm chưa đổi hiện tại không được bảo lưu nếu tham gia lại.'))return;withLock(e.currentTarget,async()=>{await api('customers/'+current+'/stop',{method:'POST',body:'{}'});await loyalty(current);await load();},s=>$('loyalty-error').textContent=s);};
$('loyalty-redeem').onclick=e=>{if(!confirm('Đã trao 1 cuốn sổ tay và muốn trừ 10 điểm của khách?'))return;withLock(e.currentTarget,async()=>{await api('customers/'+current+'/redeem',{method:'POST',body:'{}'});await loyalty(current);msg('customer-message','Đã trao một cuốn sổ tay và trừ 10 điểm.');},s=>$('loyalty-error').textContent=s);};
$('search-customer').onclick=()=>load().catch(e=>msg('customer-message',e.message,true));$('find-customer').onkeydown=e=>{if(e.key==='Enter')load().catch(err=>msg('customer-message',err.message,true));};$('clear-customer').onclick=()=>{$('find-customer').value='';load();};
load().catch(e=>msg('customer-message',e.message,true));
}

if($('tsa-promotions')) {
let campaigns=[], products=[];
async function load(){campaigns=await api('promotions');$('promotion-rows').innerHTML=campaigns.map(p=>`<tr><td>#${p.ma_km}</td><td><strong>${esc(p.ten_km)}</strong></td><td>${p.loai_giam==='phan_tram'?fmt(p.gia_tri_giam)+'%':fmt(p.gia_tri_giam)+' đ'}</td><td>${esc(p.ngay_bat_dau)} – ${esc(p.ngay_ket_thuc)}</td><td>${p.san_pham.length} sản phẩm</td><td><button data-edit="${p.ma_km}">Sửa</button> <button data-stop="${p.ma_km}">Ngừng áp dụng</button></td></tr>`).join('')||'<tr><td colspan="6">Chưa có chương trình khuyến mãi.</td></tr>';}
async function openForm(id){$('promotion-form').reset();$('promotion-form-error').textContent='';const p=campaigns.find(x=>x.ma_km===id);
$('promotion-id').value=p?.ma_km||'';$('promotion-name').value=p?.ten_km||'';$('promotion-kind').value=p?.loai_giam||'phan_tram';$('promotion-value').value=p?.gia_tri_giam||'';$('promotion-start').value=p?.ngay_bat_dau||new Date().toLocaleDateString('en-CA');$('promotion-end').value=p?.ngay_ket_thuc||new Date().toLocaleDateString('en-CA');
if(!products.length)products=await api('promotions/products');$('promotion-product-list').innerHTML=products.map(s=>`<label><input type="checkbox" value="${s.ma_sp}" ${p?.san_pham.includes(s.ma_sp)?'checked':''}> ${esc(s.ten_sp)} (#${s.ma_sp})</label>`).join('');$('promotion-title').textContent=p?'Sửa khuyến mãi':'Tạo khuyến mãi';$('promotion-dialog').showModal();}
$('add-promotion').onclick=e=>withLock(e.currentTarget,()=>openForm(null),s=>msg('promotion-message',s,true));
$('promotion-form').addEventListener('submit',e=>{e.preventDefault();withLock(e.submitter,async()=>{const id=$('promotion-id').value;
const data={ten_km:$('promotion-name').value,loai_giam:$('promotion-kind').value,gia_tri_giam:Number($('promotion-value').value),ngay_bat_dau:$('promotion-start').value,ngay_ket_thuc:$('promotion-end').value,san_pham:[...$('promotion-product-list').querySelectorAll('input:checked')].map(x=>Number(x.value))};
if(!data.san_pham.length)throw new Error('Chọn ít nhất một sản phẩm.');await api('promotions'+(id?'/'+id:''),{method:id?'PUT':'POST',body:JSON.stringify(data)});$('promotion-dialog').close();await load();msg('promotion-message','Đã lưu chương trình khuyến mãi.');
},s=>$('promotion-form-error').textContent=s);});
$('promotion-rows').onclick=e=>{const b=e.target.closest('button');if(!b)return;
if(b.dataset.edit)withLock(b,()=>openForm(Number(b.dataset.edit)),s=>msg('promotion-message',s,true));
if(b.dataset.stop&&confirm('Ngừng áp dụng khuyến mãi này? Thời hạn kết thúc sẽ được điều chỉnh về quá khứ.'))withLock(b,async()=>{await api('promotions/'+b.dataset.stop+'/stop',{method:'POST',body:'{}'});await load();msg('promotion-message','Đã kết thúc chương trình.');},s=>msg('promotion-message',s,true));};
load().catch(e=>msg('promotion-message',e.message,true));
}
})();
