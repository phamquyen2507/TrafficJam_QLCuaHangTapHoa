(() => {
  'use strict';
  const $=id=>document.getElementById(id);
  const root=document.querySelector('.wh');
  const all=(s,parent=root)=>Array.from(parent.querySelectorAll(s));
  const panels=all('[data-panel]'), filter=$('lot-filter'), search=$('lot-search');
  const lots=all('#lot-table tbody tr'), dialog=$('batch-dialog'), form=$('batch-form');
  const body=$('wh-body'), save=$('wh-save');
  const clean=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/đ/g,'d').trim();
  const node=(tag,text,cls)=>{
    const el=document.createElement(tag);
    if(text!=null)el.textContent=text;
    if(cls)el.className=cls;
    return el;
  };
  function button(text,fn,cls){
    const b=node('button',text,cls);b.type='button';b.onclick=fn;return b;
  }
  const refresh=new Map();
  for(const panel of panels){
    const table=panel.querySelector('table');
    if(!table)continue;
    const isLot=panel.dataset.panel==='lots';
    const rows=all('tbody tr',table).filter(r=>r.cells.length>1);
    const titles=all('th',table).map(th=>th.textContent);
    for(const r of rows){
      Array.from(r.cells).forEach((td,i)=>td.dataset.label=titles[i]);
      const d=r.dataset;
      r.key=clean(isLot?[d.product,'#'+d.id,'lô '+d.id,d.receipt?'phiếu nhập #'+d.receipt:'tồn cũ'].join(' '):Array.from(r.cells,c=>c.textContent).join(' '));
    }
    const query=panel.querySelector('input[type=search]'), select=panel.querySelector('select');
    const empty=node('div',null,'wh-empty'),pager=node('div',null,'wh-pager');
    const line=node('span');line.role='status';
    let page=0;
    const prev=button('← Trước',()=>{page--;render();topOfTable()});
    const next=button('Sau →',()=>{page++;render();topOfTable()});
    function topOfTable(){panel.scrollIntoView({block:'start'})}
    pager.append(line,prev,next);
    table.parentElement.after(empty,pager);
    function render(reset=false){
      if(reset)page=0;
      const term=clean(query?.value||''),state=select?.value||'';
      const found=rows.filter(r=>{
        if(!r.key.includes(term))return false;
        if(isLot)return state==='lots'||state===r.dataset.status||(state==='waiting'&&+r.dataset.held>0);
        return !state || (state==='done'?!['cho_huy','nhap'].includes(r.dataset.state):state===r.dataset.state);
      });
      const start=page*10,visible=new Set(found.slice(start,start+10));
      rows.forEach(r=>r.hidden=!visible.has(r));
      table.parentElement.hidden=!found.length;
      pager.hidden=!found.length;
      prev.hidden=next.hidden=found.length<=10;prev.disabled=!start;next.disabled=start+10>=found.length;
      line.textContent=(start+1)+'–'+Math.min(start+10,found.length)+' / '+found.length+(isLot?' lô hàng':' bản ghi');
      empty.hidden=!!found.length;
      empty.replaceChildren();
      if(!found.length){
        empty.append(node('strong',!rows.length?(table.tBodies[0].textContent.trim()||'Chưa có lô hàng.'):'Không có kết quả phù hợp.'));
        if(rows.length && query)empty.append(button('Xóa bộ lọc',()=>{query.value='';select && (select.selectedIndex=0);if(isLot)go('lots');else render(true)}));
        if(!rows.length && ['counts','disposal'].includes(panel.dataset.panel))empty.append(node('p','Dùng nút phía trên để chọn lô và tạo phiếu đầu tiên.'));
      }
    }
    if(query)query.oninput=()=>render(true);
    if(select && !isLot)select.onchange=()=>render(true);
    refresh.set(panel,()=>render(true));
  }
  function go(key){
    if(location.hash.slice(1)!==key)history.pushState(null,'','#'+key);
    display();
  }
  function display(){
    const hash=location.hash.slice(1);
    const key=hash==='pending'?'disposal':panels.some(p=>p.dataset.panel===hash)?hash:'lots';
    for(const panel of panels){
      panel.hidden=panel.dataset.panel!==key;
      if(panel.hidden)continue;
      if(key==='lots'){
        filter.value=Array.from(filter.options).some(o=>o.value===hash)?hash:'lots';
      }else if(key==='disposal'){
        panel.querySelector('select').value=hash==='pending'?'cho_huy':'';
        panel.querySelector('input').value='';
      }
      refresh.get(panel)?.();
    }
    all('nav a,.wh-cards a').forEach(a=>{
      const active=a.hash==='#'+(a.closest('nav')?key:hash||'lots');
      if(active)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');
    });
  }
  all('a[href^="#"]').forEach(a=>a.onclick=e=>{
    if(e.ctrlKey||e.metaKey||e.shiftKey)return;
    e.preventDefault();search.value='';go(a.hash.slice(1));
    if(a.closest('td'))root.scrollIntoView();
    message.hidden=true;
  });
  filter.onchange=()=>go(filter.value);
  window.addEventListener('hashchange',display);display();
  const message=$('batch-message');
  function notify(text){
    message.textContent=text;message.hidden=false;
    if(message.getBoundingClientRect().top<80)message.scrollIntoView({block:'center'});
  }
  const noticeKey='tsa-batch-notice';
  const menu=document.querySelector('.sidebar-menu'),active=menu?.querySelector('.active');
  if(menu && active && innerWidth<=730)menu.scrollLeft=active.offsetLeft-12;
  try{const notice=sessionStorage.getItem(noticeKey);sessionStorage.removeItem(noticeKey);if(notice)notify(notice)}catch{}
  async function post(path,data,target,notice){
    const response=await fetch('/admin/api/kho-lo/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-Requested-With':'XMLHttpRequest'},body:data===undefined?undefined:JSON.stringify(data)});
    const result=await response.json().catch(()=>null);
    if(!response.ok || !result)throw Error(typeof result?.detail==='string'?result.detail:'Chưa thể lưu. Kiểm tra dữ liệu và phiên đăng nhập.');
    const id=result.ma_phieu||result.ma_huy;
    try{sessionStorage.setItem(noticeKey,notice.replace('{id}',id))}catch{}
    history.replaceState(null,'','#'+target);location.reload();
  }
  let submit,busy=false;
  function open(title,label,fn){
    $('batch-dialog-title').textContent=title;
    body.replaceChildren();$('dialog-error').textContent='';
    save.hidden=!fn;save.textContent=label||'';save.disabled=false;
    save.className='primary';submit=fn;
    if(!dialog.open)dialog.showModal();
  }
  const close=()=>{if(!busy)dialog.close()};
  $('batch-close').onclick=$('wh-cancel').onclick=close;
  dialog.oncancel=e=>{if(busy)e.preventDefault()};
  form.onsubmit=async e=>{
    e.preventDefault();if(!submit||busy)return;
    busy=save.disabled=true;const label=save.textContent;
    save.textContent='Đang lưu…';$('dialog-error').textContent='';
    try{await submit()}catch(err){
      $('dialog-error').textContent=err.message;busy=save.disabled=false;save.textContent=label;
    }
  };
  function field(label,tag='input',type){
    const wrap=node('label',label), el=node(tag);
    if(type)el.type=type;
    wrap.append(el);body.append(wrap);return el;
  }
  const note=text=>body.append(node('p',text,'wh-note'));
  function summary(d){
    const box=node('div',null,'wh-summary');
    box.append(node('strong',d.product),node('p','Lô #'+d.id+' · Tồn kho '+d.stock+' '+d.unit+' · Chờ hủy '+d.held));
    body.append(box);
  }
  function edit(d,mode){
    const count=mode==='kiem-kho',max=count?1000000:Math.min(1000000,d.stock-d.held);
    open(count?'Kiểm kho':'Báo hủy hàng',count?'Lưu phiếu nháp':'Lập phiếu hủy',()=>{
      if(count && Number(q.value)!==Number(d.stock) && !reason.value.trim())throw Error('Nhập lý do chênh lệch trước khi lưu.');
      return post(mode,{ma_lo:+d.id,so_luong:Number(q.value),ly_do:reason.value.trim()},count?'counts':'pending',
        count?'Đã lập phiếu kiểm #{id}. Kiểm tra số liệu rồi xác nhận để cập nhật tồn.':'Đã lập phiếu hủy #{id}. Hàng đã được giữ lại, chưa trừ tồn.');
    });
    summary(d);
    const q=field(count?'Số lượng đếm thực tế ('+d.unit+')':'Số lượng cần hủy (tối đa '+max+')','input','number');
    q.required=true;q.min=count?0:1;q.max=max;q.step=1;q.placeholder='Nhập số lượng';
    const delta=node('div',null,'wh-delta');delta.role='status';body.append(delta);
    const reason=field(count?'Lý do nếu có chênh lệch':'Lý do hủy',count?'input':'select');
    if(count){
      reason.maxLength=255;reason.placeholder='Ví dụ: Đếm lại phát hiện thiếu hàng';
      q.oninput=()=>{
        const diff=Number(q.value)-Number(d.stock);
        delta.textContent=!q.value||!q.validity.valid?'':diff===0?'Khớp với hệ thống':(diff>0?'Thừa ':'Thiếu ')+Math.abs(diff)+' '+d.unit+' so với hệ thống';
        reason.required=!!q.value && diff!==0;
      };
      note('Lưu nháp chưa thay đổi tồn kho. Mở Phiếu kiểm kho để xác nhận sau khi kiểm tra.');
    }else{
      reason.required=true;reason.add(new Option('Chọn lý do',''));
      if(d.status==='expired')reason.add(new Option('Hết hạn','Hết hạn'));
      for(const s of ['Hư hỏng','Hao hụt'])reason.add(new Option(s,s));
      note('Số lượng báo hủy sẽ bị khóa bán ngay. Tồn kho chỉ giảm khi bạn xác nhận hủy.');
    }
    q.focus();
  }
  function verify(d){
    open('Xác minh hạn sử dụng','Lưu ngày trên nhãn',()=>{
      if(made.value && made.value>expiry.value)throw Error('Ngày sản xuất phải trước hoặc bằng hạn sử dụng.');
      return post(d.id+'/xac-minh-hsd',{han_su_dung:expiry.value,ngay_san_xuat:made.value||null},'lots','Đã cập nhật hạn sử dụng lô #'+d.id+'.');
    });
    summary(d);note('Chỉ lưu khi toàn bộ lô có cùng hạn trên nhãn thực tế. Sau khi lưu, không thể sửa ngày tại đây.');
    const expiry=field('Hạn sử dụng (bắt buộc)','input','date'),made=field('Ngày sản xuất (nếu có)','input','date');
    expiry.required=true;expiry.focus();
  }
  function detail(d){
    open('Chi tiết lô #'+d.id);summary(d);
    note((d.receipt?'Phiếu nhập #'+d.receipt:'Tồn cũ, chưa có phiếu nhập gốc')+' · Ngày sản xuất '+d.made+' · Hạn sử dụng '+d.exp);
    if(+d.held)body.append(button('Xem phiếu chờ hủy',()=>{close();go('pending')}));
    else body.append(button('Kiểm kho',()=>edit(d,'kiem-kho')));
    if(d.verify==='1')body.append(button('Xác minh hạn sử dụng',()=>verify(d)));
    if(+d.stock>+d.held)body.append(button('Báo hủy hàng',()=>edit(d,'huy'),'red'));
  }
  function pick(mode){
    const count=mode==='kiem-kho';
    open(count?'Chọn lô để kiểm kho':'Chọn lô cần báo hủy');
    const input=field('Tìm theo tên sản phẩm hoặc mã lô','input','search');
    input.placeholder='Nhập tên hoặc mã lô';
    const list=node('div',null,'wh-list');body.append(list);
    input.oninput=()=>{
      list.replaceChildren();
      for(const r of lots){
        const d=r.dataset;
        if(!r.key.includes(clean(input.value))||(count?+d.held>0:+d.stock<=+d.held))continue;
        const b=button('#'+d.id+' · '+d.product,()=>edit(d,mode));
        b.append(node('small',(count?'Tồn kho ':'Có thể báo hủy ')+(d.stock-d.held)+' '+d.unit+' · Hạn dùng '+d.exp));
        list.append(b);
      }
      if(!list.children.length)list.append(node('p',count?'Không có lô phù hợp. Lô chờ hủy cần xử lý phiếu hủy trước.':'Không tìm thấy lô còn hàng để báo hủy.'));
    };
    input.oninput();input.focus();
  }
  root.addEventListener('click',e=>{
    const b=e.target.closest('button');if(!b||busy)return;
    const d=b.dataset,row=b.closest('tr')?.dataset;
    if(d.pick)pick(d.pick);
    if(d.action==='detail')detail(row);
    if(d.action==='verify')verify(row);
    if(d.action==='kiem-kho')edit(row,d.action);
    if(d.lookup){search.value=d.lookup;go('lots')}
    if(d.confirm){
      const cancel=d.confirm.startsWith('huy/');
      open(cancel?'Xác nhận hủy hàng':'Xác nhận kiểm kho',cancel?'Xác nhận hủy':'Xác nhận số liệu',
        ()=>post(d.confirm,undefined,cancel?'disposal':'counts',cancel?'Đã hủy hàng và cập nhật tồn kho.':'Đã xác nhận phiếu kiểm kho.'));
      body.append(node('strong',row.info));note(row.effect);
      note('Thao tác này cập nhật tồn kho ngay và không thể xác nhận lại.');
      $('wh-cancel').focus();
    }
    if(d.open==='legacy'){
      open('Tạo lô tồn cũ','Tạo lô',()=>post('san-pham/'+sp.value+'/ton-cu',undefined,'lots','Đã tạo lô tồn cũ.'));
      note('Gộp số lượng hiện có của sản phẩm vào một lô để kiểm đếm. Không nhập thêm hàng.');
      const sp=field('Sản phẩm chưa có lô','select');sp.required=true;
      sp.add(new Option('Chọn sản phẩm',''));sp.append($('legacy-options').content.cloneNode(true));
    }
  });
  const pack=$('pack-form');
  if(pack){
    const sel=$('pack-product'),f=pack.elements;
    sel.onchange=()=>{
      const opt=sel.selectedOptions[0];if(!opt){pack.querySelector('button').disabled=true;return}
      f.don_vi_tinh.value=opt.dataset.unit;f.quy_cach_dong_goi.value=opt.dataset.pack;f.yeu_cau_hsd.checked=opt.dataset.exp==='1';
    };
    sel.onchange();
    pack.onsubmit=e=>{
      e.preventDefault();
      const values={don_vi_tinh:f.don_vi_tinh.value.trim(),quy_cach_dong_goi:f.quy_cach_dong_goi.value.trim(),yeu_cau_hsd:f.yeu_cau_hsd.checked};
      open('Lưu quy cách sản phẩm','Lưu thay đổi',()=>post('san-pham/'+sel.value+'/quy-cach',values,'pack','Đã lưu cấu hình sản phẩm.'));
      body.append(node('strong',sel.selectedOptions[0].text));
      note(values.don_vi_tinh+' · '+values.quy_cach_dong_goi+' · '+(values.yeu_cau_hsd?'Bắt buộc':'Không bắt buộc')+' hạn sử dụng');
    };
  }
})();
