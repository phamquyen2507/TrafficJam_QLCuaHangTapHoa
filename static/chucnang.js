(()=>{
'use strict';
const $=id=>document.getElementById(id);
const money=n=>Math.round(n).toLocaleString('vi-VN')+' đ';
function node(tag,cls,text){
  const el=document.createElement(tag);
  if(cls) el.className=cls;
  if(text!==undefined) el.textContent=text;
  return el;
}
function action(label,fn){
  const b=node('button','link',label);
  b.type='button';b.onclick=fn;return b;
}
if($('planner')){
  const form=$('planner'), amount=$('amount'),people=$('people');
  function dirty(){
    updatePrices();
    $('pending').hidden=false;$('results').hidden=true;
  }
  function format(){
    const raw=amount.value.replace(/\./g,'').trim();
    const valid=/^\d{1,12}$/.test(raw)&&Number(raw)>0;
    amount.setCustomValidity(valid?'':'Nhập số tiền dương bằng chữ số, tối đa 12 chữ số.');
    if(valid){
      amount.value=Number(raw).toLocaleString('vi-VN');
      form.elements.budget.value=raw;
    }
    document.querySelectorAll('[data-money]').forEach(b=>b.setAttribute('aria-pressed',valid&&Number(b.dataset.money)===Number(raw)));
  }
  amount.oninput=format;format();
  form.addEventListener('input',dirty);
  for(const b of form.querySelectorAll('[data-money]'))b.onclick=()=>{amount.value=b.dataset.money;format();dirty()};
  for(const b of form.querySelectorAll('[data-step]'))b.onclick=()=>{people.value=Math.min(100,Math.max(1,Number(people.value)+Number(b.dataset.step)));dirty()};
  const need=$('need'),search=$('needsearch'),tabs=[...$('families').children];
  const tiles=[...$('needs').children];
  const normalize=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/đ/g,'d').trim();
  const names=new Map(tabs.map(b=>[b.dataset.group,b.textContent]));
  const current=()=>tiles.find(x=>x.dataset.kind===need.value);
  let prices=JSON.parse($('prices').textContent),lastPeople=people.value,refresh;
  const fits=key=>prices[key]!==undefined && prices[key]<=Number(form.elements.budget.value);
  function updatePrices(){
    if(lastPeople!==people.value){
      lastPeople=people.value;
      clearTimeout(refresh);
      prices={};
      const count=people.value;
      if(people.validity.valid && count){
        $('availability').textContent='Đang tính lại theo số người…';
        refresh=setTimeout(async()=>{
          try{
            const res=await fetch('/khach/goi-y/gia?people='+encodeURIComponent(count),{cache:'no-store'});
            if(!res.ok)throw Error();
            const data=await res.json();
            if(count!==people.value)return;
            prices=data;renderNeeds();
          }catch{if(count===people.value)$('availability').textContent='Bấm Tìm giỏ phù hợp để cập nhật.'}
        },180);
      }
      return;
    }
    renderNeeds();
  }
  function renderNeeds(){
    const total=tiles.filter(b=>fits(b.dataset.kind)).length;
    $('availability').textContent=total?'Có '+total+' nhu cầu đủ hàng trong ngân sách cho '+people.value+' người.':
      prices['tat-ca']?'Giỏ rẻ nhất cho '+people.value+' người từ '+money(prices['tat-ca'])+'.':'Chưa có giỏ đủ hàng cho số người này.';
    tabs.forEach(b=>b.hidden=b.dataset.group!=='tat-ca'&&!fits(b.dataset.group));
    $('families').classList.toggle('compact',tabs.filter(b=>!b.hidden).length<13);
    if(!fits(need.value) && need.value!=='tat-ca'){
      need.value='tat-ca';
      $('availability').textContent+=' Đã chuyển về Tất cả vì lựa chọn trước chưa đủ hàng hoặc vượt ngân sách.';
    }
    const group=current()?.dataset.parent||need.value;
    const term=normalize(search.value);
    tabs.forEach(b=>b.setAttribute('aria-pressed',b.dataset.group===group));
    let matches=0;
    tiles.forEach(b=>{
      const family=b.dataset.parent;
      const match=term ? normalize(names.get(family)+' '+b.textContent).includes(term) : family===group;
      b.hidden=!match||!fits(b.dataset.kind);
      b.setAttribute('aria-pressed',b.dataset.kind===need.value);
      if(!b.hidden)matches++;
    });
    $('needs').hidden=!matches;
    $('matchnote').textContent=!term?'':matches?'Chọn một ô bên trên để áp dụng.':'Chưa có giỏ phù hợp với từ khóa và ngân sách này.';
  }
  function apply(value){
    need.value=value;search.value='';dirty();renderNeeds();
  }
  tabs.forEach(b=>b.onclick=()=>apply(b.dataset.group));
  tiles.forEach(b=>b.onclick=()=>apply(b.dataset.kind));
  search.oninput=e=>{e.stopPropagation();renderNeeds()};
  form.addEventListener('submit',e=>{
    const term=normalize(search.value);
    if(!term)return;
    const matches=tiles.filter(b=>!b.hidden);
    const chosen=matches.find(b=>normalize(b.textContent)===term)||
      tabs.find(b=>!b.hidden&&normalize(b.textContent)===term)||(matches.length===1?matches[0]:null);
    if(chosen)apply(chosen.dataset.kind||chosen.dataset.group);
    else{e.preventDefault();(matches[0]||search).focus()}
  });
  renderNeeds();
  window.addEventListener('pageshow',renderNeeds);
  if(!$('ideas'))return;
  const {offers,extras,budget,people:count}=JSON.parse($('ideas').textContent);
  const cards=[...document.querySelectorAll('.idea')];
  const baskets=offers.map(o=>o.lines.slice());
  let active=0,busy=false;
  function select(i){
    active=i;
    cards.forEach((b,j)=>b.setAttribute('aria-pressed',j===i));
    $('more').open=false;draw();
    cards[i].scrollIntoView({block:'nearest',inline:'nearest'});
    if(matchMedia('(max-width:800px)').matches)$('receipt').scrollIntoView({block:'start'});
  }
  cards.forEach((btn,i)=>btn.onclick=()=>select(i));
  $('shuffle').onclick=()=>select((active+1+Math.floor(Math.random()*(cards.length-1)))%cards.length);
  $('reset').onclick=()=>{baskets[active]=offers[active].lines.slice();draw()};
  function picture(x){
    const wrap=node('span','thumb');
    const fallback=()=>{
      const name=x.name.toLowerCase();
      const family=['lop','thi','thucong','vp','ve','hoso','goihang','hopnhom'].includes(offers[active].pool)?'✎':
        ['chuyen','lau','giat','rua','baoquan','tam','phoi','bepmoi','do_chung'].includes(offers[active].pool)?'⌂':
        ['rang','toc','dulich','canhan','be','binh','caorau','sachtay','khan','dobaby','vesinhbe'].includes(offers[active].pool)?'♡':'';
      if(family){wrap.textContent=family;return}
      const type=/^(sữa tươi|sữa tiệt)/.test(name)?'milk':/^(mì|cháo)/.test(name)?'cup':/^(nước|trà|soda|dầu)/.test(name)?'bottle':'pack';
      const icon=node('i','product '+type);
      icon.setAttribute('aria-hidden','true');
      wrap.append(icon);
    };
    fallback();
    if(x.image && /^(https:\/\/|\/(?!\/))/.test(x.image)){
      const img=node('img');img.alt='';img.referrerPolicy='no-referrer';
      img.onload=()=>wrap.replaceChildren(img);
      img.src=x.image;
    }
    return wrap;
  }
  function draw(){
    const o=offers[active], lines=baskets[active];
    const sum=lines.reduce((s,x)=>s+x.cost,0),left=budget-sum;
    $('choice').textContent=o.title;$('tip').textContent=o.tip;
    $('message').textContent='';$('lines').replaceChildren();
    lines.forEach((x,i)=>{
      const row=node('div','qrow'),col=node('div');
      const link=node('a','',x.name);link.href='/khach/san-pham/'+x.id;
      col.append(link,node('div','fine',x.need==='Mua thêm'?'Mua thêm · '+money(x.price):(/^\d/.test(x.need)?'Cần ':'')+x.need+' · '+x.qty+' × '+money(x.price)));
      const side=node('div','side');side.append(node('b','',money(x.cost)));
      if(i>=o.options.length)side.append(action('Bỏ',()=>{lines.splice(i,1);draw()}));
      else{
        const opts=o.options[i].filter(y=>!lines.some((z,j)=>j!==i&&z.id===y.id));
        if(opts.length>1){
          const choices=node('select','swap');
          choices.setAttribute('aria-label','Đổi '+x.name);
          choices.append(new Option('Đổi món','',true,true));
          for(const y of opts.filter(y=>y.id!==x.id)){
            const diff=y.cost-x.cost;
            const item=new Option(y.name+' × '+y.qty+' · '+(diff>0?'+':'')+money(diff)+(diff>left?' (vượt ngân sách)':''),y.id);
            item.disabled=diff>left;choices.append(item);
          }
          choices.onchange=()=>{
            const next=opts.find(y=>y.id===Number(choices.value));
            if(next&&next.cost<=left+x.cost){lines[i]=next;draw();$('message').textContent='Đã đổi sang '+next.name+'.'}
          };
          side.append(choices);
        }
      }
      row.append(picture(x),col,side);$('lines').append(row);
    });
    $('sum').textContent=money(sum);$('left').textContent='Còn '+money(left);
    $('average').textContent=o.common?'Một bộ dùng chung':'≈ '+money(sum/count)+' / người';
    $('meter').value=sum;$('percent').textContent=Math.floor(100*sum/budget)+'% ngân sách';
    if($('add'))$('add').textContent='Thêm cả giỏ · '+money(sum);
    const choices=extras[o.pool].filter(x=>x.cost<=left&&!(o.common&&o.options.some(group=>group.some(y=>y.id===x.id)))&&!lines.some(l=>l.id===x.id));
    const panel=$('options');panel.replaceChildren();
    if(!choices.length){panel.textContent='Chưa có món khác vừa số dư. Bạn có thể giữ lại phần tiền này.';return}
    // Tìm một hoặc hai sản phẩm khác nhau có tổng gần số dư nhất.
    let best=[choices.at(-1)],score=best[0].cost;
    for(let l=0,r=choices.length-1;l<r;){
      const cost=choices[l].cost+choices[r].cost;
      if(cost>left){r--;continue}
      if(cost>score){best=[choices[l],choices[r]];score=cost}
      l++;
    }
    panel.append(node('strong','','Gợi ý vừa túi tiền'),node('p','fine',best.map(x=>x.name).join(' + ')+' · Còn '+money(left-score)),
      action('Thêm '+best.length+' món · '+money(score),()=>{lines.push(...best);draw()}));
    const pick=node('select');pick.setAttribute('aria-label','Chọn một món mua thêm');
    pick.append(new Option('Hoặc tự chọn một món…',''));
    choices.forEach(x=>pick.append(new Option(x.name+' · '+money(x.cost),x.id)));
    pick.onchange=()=>{const x=choices.find(x=>x.id===Number(pick.value));if(x){lines.push(x);draw()}};
    panel.append(pick);
  }
  draw();
  if($('add'))$('add').onclick=async()=>{
    if(busy)return;
    const snapshot=baskets[active].slice();
    busy=true;$('results').inert=true;form.inert=true;
    try{
      const res=await fetch('/khach/api/san-pham',{cache:'no-store'});
      if(!res.ok)throw Error();
      const products=await res.json(),key='tsa-cart-v1';
      const rows=new Map(JSON.parse(sessionStorage.getItem(key)||'[]').map(r=>[r.id,r]));
      for(const x of snapshot){
        const p=products.find(y=>y.ma_sp===x.id),sl=(rows.get(x.id)?.sl||0)+x.qty;
        if(!p||!Number.isSafeInteger(sl)||p.so_luong_ton<sl||Number(p.gia_ban)!==x.price){
          $('message').textContent=x.name+' đã đổi giá hoặc không đủ cho cả giỏ. Chưa thêm món nào. Hãy kiểm tra giỏ cũ và tìm lại.';return;
        }
        rows.set(x.id,{id:x.id,ten:p.ten_sp,sl,gia:x.price,stock:p.so_luong_ton});
      }
      sessionStorage.setItem(key,JSON.stringify([...rows.values()]));
      location.assign('/khach/san-pham#gio-hang');
    }catch{$('message').textContent='Chưa thể thêm giỏ. Kiểm tra kết nối và quyền lưu dữ liệu.'}
    finally{busy=false;$('results').inert=false;form.inert=false}
  };
  return;
}
const story=$('story');
if(!story)return;
const slides=[...story.querySelectorAll('.qslide')],steps=[...$('track').children];
let index=0,timer,playing=false,startX=0,startY=0;
const audio=$('soundtrack'),music=$('music');
audio.volume=.55;
let elapsed=0,started=0,finished=false;
function syncMusic(){
  if(!playing || audio.muted){audio.pause();return}
  const target=index*6+elapsed/1000;
  if(Math.abs(audio.currentTime-target)>.2)audio.currentTime=target;
  if(audio.paused)audio.play().catch(err=>{
    if(err.name==='AbortError')return;
    music.textContent='Nhạc lỗi';
    music.title='Không phát được nhạc, bấm để thử lại';
    audio.muted=true;
    music.setAttribute('aria-pressed','false');
  });
}
music.onclick=()=>{
  audio.muted=!audio.muted;
  music.textContent=audio.muted?'♫ Nhạc tắt':'♫ Nhạc bật';
  music.title=audio.muted?'Bật nhạc khi tự phát':'Tắt nhạc khi tự phát';
  music.setAttribute('aria-pressed',String(!audio.muted));
  if(audio.muted)audio.pause();
  else if(playing){elapsed+=performance.now()-started;started=performance.now();syncMusic()}
};
function stopStory(){
  if(!playing)return;
  elapsed=Math.min(5999,elapsed+performance.now()-started);
  playing=false;show(index,true);
}
function show(n,resume=false){
  if(!resume){elapsed=0;finished=false}
  clearTimeout(timer);
  index=Math.max(0,Math.min(n,slides.length-1));
  story.dataset.index=index;
  story.querySelectorAll('.art g').forEach((g,i)=>g.style.display=i===index?'block':'none');
  slides.forEach((s,i)=>{s.hidden=i!==index;steps[i].classList.toggle('seen',i<=index)});
  $('qpos').textContent=(index+1)+' / '+slides.length;
  $('qprev').disabled=index===0;
  const last=index===slides.length-1;
  $('qnext').textContent=last?'↻ Xem lại':'→';
  $('qnext').setAttribute('aria-label',last?'Xem lại':'Trang tiếp');
  syncMusic();
  $('pause').textContent=playing?'Ⅱ Tạm dừng':'▷ Tự phát';
  if(playing){
    started=performance.now();
    timer=setTimeout(()=>{
      if(!last)return show(index+1);
      playing=false;finished=true;elapsed=0;show(index,true);
    },6000-elapsed);
  }
}
$('qprev').onclick=()=>show(index-1);
$('qnext').onclick=()=>show((index+1)%slides.length);
$('pause').onclick=()=>{if(playing)return stopStory();playing=true;show(finished?0:index,!finished)};
document.addEventListener('visibilitychange',()=>{if(document.hidden)stopStory()});
window.addEventListener('pagehide',stopStory);
story.onkeydown=e=>{if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();show(index+(e.key==='ArrowLeft'?-1:1))}};
story.ontouchstart=e=>{startX=e.touches[0].clientX;startY=e.touches[0].clientY};
story.ontouchend=e=>{const dx=e.changedTouches[0].clientX-startX;if(Math.abs(dx)>Math.max(55,Math.abs(e.changedTouches[0].clientY-startY)))show(index-Math.sign(dx))};
$('expand').onclick=async()=>{
  try{
    if(document.fullscreenElement)await document.exitFullscreen();
    else if(story.requestFullscreen)await story.requestFullscreen();
    else story.classList.toggle('fullscreen');
  }catch{story.classList.toggle('fullscreen')}
  $('expand').textContent=story.matches(':fullscreen,.fullscreen')?'Thu nhỏ':'Toàn màn hình';
};
story.onfullscreenchange=()=>{$('expand').textContent=document.fullscreenElement?'Thu nhỏ':'Toàn màn hình'};
show(0);
const c=$('qpic'),ctx=c.getContext('2d'),checks=[...document.querySelectorAll('[data-share]')];
function paint(){
  const cream='#fff3d9',gold='#ffbe62',wine='#811527';
  const g=ctx.createLinearGradient(0,0,1080,1920);
  g.addColorStop(0,'#b42620');g.addColorStop(1,'#571027');
  ctx.fillStyle=g;ctx.fillRect(0,0,1080,1920);
  function label(text,y,size,color=cream){
    ctx.fillStyle=color;ctx.textAlign='center';ctx.font='bold '+size+'px Arial, sans-serif';ctx.fillText(text,540,y,955);
  }
  function star(x,y,outer,inner,n,color){
    ctx.beginPath();
    for(let i=0;i<2*n;i++){
      const a=Math.PI*(i/n-.5),r=i%2?inner:outer;
      ctx.lineTo(x+Math.cos(a)*r,y+Math.sin(a)*r);
    }
    ctx.closePath();ctx.fillStyle=color;ctx.fill();
  }
  ctx.fillStyle=gold;
  for(let i=0;i<20;i++){
    ctx.beginPath();ctx.arc(i*58,0,17,0,Math.PI*2);ctx.fill();ctx.beginPath();ctx.arc(i*58,1920,17,0,Math.PI*2);ctx.fill();
  }
  label('TẠP HÓA TSA',155,42);
  label('TSA Wrapped',320,133);label(c.dataset.period,409,54,gold);
  for(const [x,y,r] of [[138,602,65],[890,907,75],[226,982,32],[868,526,35]])star(x,y,r,r*.25,4,cream);
  star(540,760,263,226,18,gold);star(540,760,189,189,90,wine);star(540,760,145,64,5,cream);
  label('DANH HIỆU CỦA TÔI',1120,44,gold);label(c.dataset.badge,1265,100);
  ctx.strokeStyle=gold;ctx.setLineDash([14,14]);ctx.lineWidth=4;ctx.beginPath();ctx.moveTo(80,1360);ctx.lineTo(1000,1360);ctx.stroke();
  const info=checks.filter(x=>x.checked).map(x=>x.dataset.share);
  if(!info.length)info.push('Mỗi giỏ hàng, một câu chuyện.');
  info.forEach((text,i)=>label(text.slice(0,42)+(text.length>42?'…':''),1560+(i-(info.length-1)/2)*102,52));
  label('T S A    ✦    W R A P P E D',1830,38,gold);
  $('qsave').href=c.toDataURL('image/png');
}
checks.forEach(x=>{x.checked=false;x.onchange=paint});paint();
window.addEventListener('pageshow',e=>{if(e.persisted)location.replace('/khach/wrapped')});
})();
