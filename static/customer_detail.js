(() => {
 const main = document.getElementById('detail-main-image');
 document.querySelectorAll('.detail-thumb').forEach(button => button.addEventListener('click', () => {
   main.src = button.dataset.image; main.alt = button.dataset.alt;
   document.querySelectorAll('.detail-thumb').forEach(b => b.setAttribute('aria-pressed', String(b===button)));
 }));
 const form = document.getElementById('detail-cart');
 if(!form) return;
 const note = document.getElementById('detail-cart-note');
 function notify(msg, error=false) {
   note.textContent=msg;note.hidden=false;note.className=error?'alert':'success';
 }
 form.addEventListener('submit', event => {
   event.preventDefault();
   const id=Number(form.dataset.id), stock=Number(form.dataset.stock), qty=Number(document.getElementById('detail-qty').value);
   try {
     const saved=JSON.parse(sessionStorage.getItem('tsa-cart-v1')||'[]');
     const rows=Array.isArray(saved)?saved.filter(r=>r && Number.isSafeInteger(r.id)&&Number.isSafeInteger(r.sl)&&r.sl>0):[];
     const prior=rows.find(r=>r.id===id);
     if(!Number.isSafeInteger(qty)||qty<1||qty+(prior?.sl||0)>stock) return notify('Số lượng vượt quá tồn kho.',true);
     const line={id, ten:form.dataset.name, gia:Number(form.dataset.price),stock,sl:qty+(prior?.sl||0)};
     sessionStorage.setItem('tsa-cart-v1', JSON.stringify([...rows.filter(r=>r.id!==id),line]));
     document.dispatchEvent(new Event('tsa:cart-updated'));
     notify('Đã thêm sản phẩm vào giỏ hàng.');
   } catch (_) {notify('Không thể lưu giỏ hàng. Vui lòng thử lại.',true);}
 });
})();
