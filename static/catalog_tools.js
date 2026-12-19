(() => {
  'use strict';
  const $=id=>document.getElementById(id);
  const rows=[...document.querySelectorAll('#quality-rows tr')];
  const products=new Map(rows.map(r=>[Number(r.dataset.id),r]));
  const state=(id,message,error=false)=>{const n=$(id);n.textContent=message;n.className='tools-status '+(error?'error':'success');};
  const list=(id,lines)=>{$(id).replaceChildren(...lines.map(t=>{const li=document.createElement('li');li.textContent=t;return li;}));};
  async function req(url, options) {
    const r=await fetch(url,{...options,headers:{'X-Requested-With':'XMLHttpRequest'}});
    if(!r.ok){const data=await r.json().catch(()=>({}));throw Error(typeof data.detail==='string'?data.detail:'Yêu cầu không thành công.');}
    return r.json();
  }
  let previewFile=null;
  $('catalog-csv').addEventListener('change',()=>{previewFile=null;$('csv-apply').disabled=true;list('csv-changes',[]);});
  async function csvImport(apply){
    const f=$('catalog-csv').files[0];
    if(!f||apply&&f!==previewFile)return;
    $('csv-preview').disabled=true;$('csv-apply').disabled=true;
    try {
      const data=new FormData();data.append('file',f);data.append('apply',String(apply));
      const out=await req('/admin/api/catalog-tools/import',{method:'POST',body:data});
      list('csv-changes',out.changes.map(c=>'SP'+c.ma_sp+' · '+c.ten_sp+' — '+c.fields.join(', ')));
      state('csv-message',apply?'Đã lưu '+out.total+' sản phẩm. Tải lại trang để xem đối soát mới.':'Dự kiến thay đổi '+out.total+' sản phẩm; chưa ghi dữ liệu.');
      if(!apply && out.total){previewFile=f;$('csv-apply').disabled=false;}
      else previewFile=null;
    }catch(e){state('csv-message',e.message,true);previewFile=null;}
    finally{$('csv-preview').disabled=false;}
  }
  $('csv-preview').addEventListener('click',()=>csvImport(false));
  $('csv-apply').addEventListener('click',()=>csvImport(true));
  let sourceFile=null,sourceCount=0;
  function syncSource(){ $('source-apply').disabled=!(sourceFile&&sourceCount&&$('source-confirm').checked); }
  $('source-csv').addEventListener('change',()=>{sourceFile=null;sourceCount=0;syncSource();list('source-results',[]);});
  $('source-confirm').addEventListener('change',syncSource);
  async function sourceImport(apply){
    const f=$('source-csv').files[0];
    if(!f||apply&&(f!==sourceFile||!$('source-confirm').checked))return;
    $('source-preview').disabled=$('source-apply').disabled=true;
    try{
      const data=new FormData();data.append('file',f);data.append('apply',String(apply));data.append('confirmed',String($('source-confirm').checked));
      const out=await req('/admin/api/catalog-tools/image-sources',{method:'POST',body:data});
      const nodes=out.changes.map(c=>{const li=document.createElement('li');li.textContent='SP'+c.ma_sp+' · '+c.ten_sp+' · ';const link=document.createElement('a');link.href=c.nguon_trang;link.target='_blank';link.rel='noopener noreferrer';link.textContent=c.nguon;li.append(link);return li;});
      $('source-results').replaceChildren(...nodes);
      state('source-message',(apply?'Đã nhập ':'Dự kiến nhập ')+out.total+' liên kết ảnh, bỏ qua '+out.skipped+' dòng.'+(apply?' Tải lại trang để cập nhật danh sách.':' Chưa ghi dữ liệu.'));
      sourceFile=apply?null:f;sourceCount=apply?0:out.total;
    }catch(e){sourceFile=null;sourceCount=0;state('source-message',e.message,true);}
    finally{$('source-preview').disabled=false;syncSource();}
  }
  $('source-preview').addEventListener('click',()=>sourceImport(false));
  $('source-apply').addEventListener('click',()=>sourceImport(true));
  let jobs=[];
  $('bulk-files').addEventListener('change',()=>{jobs=[];$('bulk-upload').disabled=true;list('bulk-results',[]);});
  $('bulk-preview').addEventListener('click',()=>{
    jobs=[];const groups=new Map();const messages=[];
    for(const f of $('bulk-files').files){
      const match=/^(?:SP)?(\d+)(?:[_-](\d+))?\.(?:jpe?g|png|webp)$/i.exec(f.name);
      const id=match?Number(match[1]):0;
      if(!products.has(id)||f.size<=0||f.size>5*1024*1024){messages.push('Bỏ qua '+f.name+' — mã/tệp không hợp lệ');continue;}
      if(!groups.has(id))groups.set(id,[]);
      groups.get(id).push({file:f,position:Number(match[2]||1)});
    }
    for(const [id,files] of groups){
      const r=products.get(id), existing=Number(r.dataset.images);
      if(existing+files.length>5||new Set(files.map(x=>x.position)).size!==files.length){
        messages.push('Bỏ qua SP'+id+' — vượt 5 ảnh hoặc trùng số thứ tự');continue;
      }
      files.sort((a,b)=>a.position-b.position);
      jobs.push({id,files:files.map(x=>x.file)});
      messages.push('SP'+id+' · '+r.dataset.name+' — '+files.length+' ảnh');
    }
    list('bulk-results',messages);state('bulk-message',jobs.length+' sản phẩm hợp lệ; chưa tải ảnh.');
    $('bulk-upload').disabled=!jobs.length;
  });
  $('bulk-upload').addEventListener('click',async()=>{
    $('bulk-files').disabled=$('bulk-preview').disabled=$('bulk-upload').disabled=true;
    const messages=[];let done=0;
    for(const job of jobs){
      try{
        const body=new FormData();job.files.forEach(f=>body.append('files',f));
        const result=await req('/admin/api/products/'+job.id+'/images',{method:'POST',body});
        products.get(job.id).dataset.images=String(result.length);
        messages.push('SP'+job.id+' — đã tải '+job.files.length+' ảnh');done++;
      }catch(e){messages.push('SP'+job.id+' — lỗi: '+e.message);}
      list('bulk-results',messages);
      state('bulk-message','Đã xử lý '+messages.length+'/'+jobs.length+' nhóm ảnh.');
    }
    state('bulk-message','Thành công '+done+'/'+jobs.length+' sản phẩm. Tải lại trang để xem số ảnh mới.',done!==jobs.length);
    jobs=[];$('bulk-files').value='';$('bulk-files').disabled=$('bulk-preview').disabled=false;
  });
  const normalize=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/đ/g,'d');
  function filter(){const term=normalize($('quality-search').value.trim());for(const r of rows)r.hidden=(!!term&&!normalize('SP'+r.dataset.id+' SP'+r.dataset.id.padStart(3,'0')+' '+r.dataset.name).includes(term))||($('quality-missing').checked&&r.dataset.missing!=='1');}
  $('quality-search').addEventListener('input',filter);$('quality-missing').addEventListener('change',filter);
})();
