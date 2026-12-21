(() => {
    function renderStageSvg(deckId) {
      if (deckId === 'chua') {
        // Chùa An Lạc: Bình minh Ngọc bích & Hoàng kim
        return (
          '<svg viewBox="0 0 1200 600" preserveAspectRatio="xMidYMid slice" class="w-full h-full">' +
            '<defs>' +
              '<linearGradient id="chuaSky" x1="0" y1="0" x2="0" y2="1">' +
                '<stop offset="0%" stop-color="#FCE7CF"/>' +
                '<stop offset="52%" stop-color="#F6C993"/>' +
                '<stop offset="100%" stop-color="#E8A87C"/>' +
              '</linearGradient>' +
              '<radialGradient id="chuaSun" cx="50%" cy="40%" r="36%">' +
                '<stop offset="0%" stop-color="#FFFDF2" stop-opacity="0.95"/>' +
                '<stop offset="45%" stop-color="#FFE09C" stop-opacity="0.45"/>' +
                '<stop offset="100%" stop-color="#F6C993" stop-opacity="0"/>' +
              '</radialGradient>' +
              '<linearGradient id="chuaFloor" x1="0" y1="0" x2="0" y2="1">' +
                '<stop offset="0%" stop-color="#8C725D"/>' +
                '<stop offset="100%" stop-color="#4A3628"/>' +
              '</linearGradient>' +
              '<linearGradient id="jadeRoof" x1="0" y1="0" x2="0" y2="1">' +
                '<stop offset="0%" stop-color="#267A6C"/>' +
                '<stop offset="100%" stop-color="#144A42"/>' +
              '</linearGradient>' +
            '</defs>' +
            '<rect width="1200" height="600" fill="url(#chuaSky)"/>' +
            '<ellipse cx="600" cy="235" rx="380" ry="220" fill="url(#chuaSun)"/>' +
            '<circle cx="600" cy="220" r="78" fill="#FFF7DF" opacity="0.88"/>' +
            // Mây bình minh
            '<path d="M120 135 Q165 110 220 128 Q260 112 295 135 Z" fill="#FFF6E8" opacity="0.55"/>' +
            '<path d="M890 155 Q935 128 990 148 Q1035 132 1080 155 Z" fill="#FFF6E8" opacity="0.5"/>' +
            // Núi xa nhiều lớp
            '<path d="M0 390 Q170 250 370 330 Q580 230 820 325 Q1020 255 1200 355 L1200 470 L0 470 Z" fill="#6D9186" opacity="0.55"/>' +
            '<path d="M0 420 Q230 315 470 375 Q710 295 960 368 Q1100 330 1200 385 L1200 480 L0 480 Z" fill="#3D685E" opacity="0.72"/>' +
            // Thân chánh điện vàng nghệ & cột son
            '<rect x="275" y="295" width="650" height="175" fill="#DFB167"/>' +
            '<rect x="295" y="305" width="610" height="165" fill="#CFA055" opacity="0.55"/>' +
            '<rect x="495" y="330" width="210" height="140" rx="8" fill="#5D2418"/>' +
            '<path d="M510 470 L510 355 Q600 318 690 355 L690 470 Z" fill="#46180F" stroke="#EBB746" stroke-width="4"/>' +
            // Cột son hai bên
            '<rect x="310" y="295" width="24" height="175" fill="#8C241C"/>' +
            '<rect x="415" y="295" width="22" height="175" fill="#8C241C"/>' +
            '<rect x="763" y="295" width="22" height="175" fill="#8C241C"/>' +
            '<rect x="866" y="295" width="24" height="175" fill="#8C241C"/>' +
            // Đai ngang mái vàng
            '<rect x="255" y="286" width="690" height="14" rx="4" fill="#7C1E17" stroke="#EBB746" stroke-width="2"/>' +
            // Mái lưu ly ngọc bích tầng dưới
            '<path d="M190 292 Q290 268 355 210 L845 210 Q910 268 1010 292 Q915 298 600 298 Q285 298 190 292 Z" fill="url(#jadeRoof)" stroke="#113D36" stroke-width="2"/>' +
            '<path d="M190 292 Q290 268 355 210 L845 210 Q910 268 1010 292" fill="none" stroke="#EBB746" stroke-width="5"/>' +
            // Mái lưu ly ngọc bích tầng trên
            '<path d="M315 205 Q410 175 460 128 L740 128 Q790 175 885 205 Z" fill="url(#jadeRoof)" stroke="#113D36" stroke-width="2"/>' +
            '<path d="M315 205 Q410 175 460 128 L740 128 Q790 175 885 205" fill="none" stroke="#EBB746" stroke-width="5"/>' +
            '<circle cx="600" cy="116" r="14" fill="#EBB746" stroke="#8C241C" stroke-width="3"/>' +
            // Nền sân đá
            '<rect x="0" y="458" width="1200" height="142" fill="url(#chuaFloor)"/>' +
            '<line x1="0" y1="458" x2="1200" y2="458" stroke="#EBB746" stroke-width="3" opacity="0.5"/>' +
            // Hồ sen hai góc
            '<ellipse cx="145" cy="542" rx="145" ry="42" fill="#2A6F68" opacity="0.9"/>' +
            '<ellipse cx="1055" cy="542" rx="145" ry="42" fill="#2A6F68" opacity="0.9"/>' +
            '<ellipse cx="98" cy="536" rx="28" ry="10" fill="#3D8A5A"/>' +
            '<ellipse cx="182" cy="552" rx="24" ry="8" fill="#2E744B"/>' +
            '<ellipse cx="1030" cy="550" rx="26" ry="9" fill="#3D8A5A"/>' +
            '<ellipse cx="1105" cy="534" rx="24" ry="8" fill="#2E744B"/>' +
            // Búp sen hồng phớt
            '<path d="M128 534 Q138 510 148 534 Q158 512 166 534 Q147 546 128 534 Z" fill="#F4A5B5"/>' +
            '<path d="M1050 532 Q1060 508 1070 532 Q1080 510 1088 532 Q1069 544 1050 532 Z" fill="#F4A5B5"/>' +
            // Lư hương đồng & khói hương mềm
            '<g opacity="0.9">' +
              '<rect x="556" y="454" width="88" height="10" rx="4" fill="#6E4E24"/>' +
              '<path d="M565 454 C560 426 640 426 635 454 Z" fill="#B68A40" stroke="#5A3C16" stroke-width="2"/>' +
              '<circle cx="585" cy="408" r="10" fill="#FFF8E7" class="incense-smoke"/>' +
              '<circle cx="602" cy="402" r="13" fill="#FFF8E7" class="incense-smoke incense-delay-1"/>' +
              '<circle cx="618" cy="410" r="9" fill="#FFF8E7" class="incense-smoke incense-delay-2"/>' +
              '<circle cx="598" cy="395" r="11" fill="#FFF8E7" class="incense-smoke incense-delay-3"/>' +
            '</g>' +
            // Hạt nắng vàng lấp lánh
            '<circle cx="290" cy="210" r="3" fill="#FFF3C4" class="sparkle"/>' +
            '<circle cx="880" cy="190" r="3.5" fill="#FFF3C4" class="sparkle" style="animation-delay:1.1s"/>' +
            '<circle cx="430" cy="150" r="2.5" fill="#FFF3C4" class="sparkle" style="animation-delay:2.1s"/>' +
            '<circle cx="770" cy="245" r="3" fill="#FFF3C4" class="sparkle" style="animation-delay:0.7s"/>' +
          '</svg>'
        );
      }

      if (deckId === 'mieu') {
        // Miếu Tài Lộc: Đêm Đèn lồng Đỏ thắm & Vàng Hoàng kim
        return (
          '<svg viewBox="0 0 1200 600" preserveAspectRatio="xMidYMid slice" class="w-full h-full">' +
            '<defs>' +
              '<linearGradient id="mieuSky" x1="0" y1="0" x2="0" y2="1">' +
                '<stop offset="0%" stop-color="#2D1018"/>' +
                '<stop offset="55%" stop-color="#591A22"/>' +
                '<stop offset="100%" stop-color="#9E3824"/>' +
              '</linearGradient>' +
              '<radialGradient id="lanternGlow" cx="50%" cy="50%" r="50%">' +
                '<stop offset="0%" stop-color="#FFD166" stop-opacity="0.72"/>' +
                '<stop offset="55%" stop-color="#DC2626" stop-opacity="0.28"/>' +
                '<stop offset="100%" stop-color="#591A22" stop-opacity="0"/>' +
              '</radialGradient>' +
              '<linearGradient id="mieuFloor" x1="0" y1="0" x2="0" y2="1">' +
                '<stop offset="0%" stop-color="#3A1D1B"/>' +
                '<stop offset="100%" stop-color="#1E0E0D"/>' +
              '</linearGradient>' +
            '</defs>' +
            '<rect width="1200" height="600" fill="url(#mieuSky)"/>' +
            // Trăng rằm vàng dịu & sao
            '<circle cx="965" cy="115" r="46" fill="#FFE6A3" opacity="0.9"/>' +
            '<circle cx="965" cy="115" r="95" fill="#FFD166" opacity="0.16"/>' +
            '<circle cx="145" cy="90" r="2.2" fill="#FFF3C4" class="sparkle"/>' +
            '<circle cx="310" cy="70" r="2.5" fill="#FFF3C4" class="sparkle" style="animation-delay:0.8s"/>' +
            '<circle cx="480" cy="88" r="2" fill="#FFF3C4" class="sparkle" style="animation-delay:1.8s"/>' +
            '<circle cx="745" cy="78" r="2.5" fill="#FFF3C4" class="sparkle" style="animation-delay:1.3s"/>' +
            '<circle cx="1095" cy="165" r="2" fill="#FFF3C4" class="sparkle" style="animation-delay:0.4s"/>' +
            // Hào quang đèn lồng hai bên
            '<circle cx="240" cy="300" r="145" fill="url(#lanternGlow)"/>' +
            '<circle cx="960" cy="300" r="145" fill="url(#lanternGlow)"/>' +
            '<circle cx="385" cy="320" r="110" fill="url(#lanternGlow)"/>' +
            '<circle cx="815" cy="320" r="110" fill="url(#lanternGlow)"/>' +
            // Tường miếu & cửa son thếp vàng
            '<rect x="260" y="255" width="680" height="215" fill="#63151B"/>' +
            '<rect x="480" y="310" width="240" height="160" rx="6" fill="#3B0D11" stroke="#EBB746" stroke-width="4"/>' +
            // Hoành phi vàng
            '<rect x="470" y="264" width="260" height="36" rx="6" fill="#8C181C" stroke="#EBB746" stroke-width="3"/>' +
            '<text x="600" y="289" font-family="Noto Serif, serif" font-size="18" font-weight="700" fill="#FFE8A3" text-anchor="middle" letter-spacing="4">TÀI LỘC</text>' +
            // Cột son thếp vàng
            '<rect x="292" y="255" width="28" height="215" fill="#9E1B1E" stroke="#EBB746" stroke-width="2"/>' +
            '<rect x="408" y="255" width="24" height="215" fill="#9E1B1E" stroke="#EBB746" stroke-width="1.5"/>' +
            '<rect x="768" y="255" width="24" height="215" fill="#9E1B1E" stroke="#EBB746" stroke-width="1.5"/>' +
            '<rect x="880" y="255" width="28" height="215" fill="#9E1B1E" stroke="#EBB746" stroke-width="2"/>' +
            // Mái ngói âm dương đen ánh xanh & sống mái vàng
            '<path d="M155 256 Q265 220 355 155 L845 155 Q935 220 1045 256 Q900 264 600 264 Q300 264 155 256 Z" fill="#252C36" stroke="#151920" stroke-width="2"/>' +
            '<path d="M155 256 Q265 220 355 155 L845 155 Q935 220 1045 256" fill="none" stroke="#EBB746" stroke-width="6"/>' +
            '<path d="M150 256 Q132 232 146 218" fill="none" stroke="#EBB746" stroke-width="5" stroke-linecap="round"/>' +
            '<path d="M1050 256 Q1068 232 1054 218" fill="none" stroke="#EBB746" stroke-width="5" stroke-linecap="round"/>' +
            '<circle cx="600" cy="144" r="16" fill="#EBB746" stroke="#8C181C" stroke-width="3"/>' +
            // Đèn lồng đung đưa
            '<g style="transform-origin:240px 258px" class="sway-slow">' +
              '<line x1="240" y1="258" x2="240" y2="282" stroke="#EBB746" stroke-width="2.5"/>' +
              '<ellipse cx="240" cy="316" rx="28" ry="34" fill="#DC2626" stroke="#FFD166" stroke-width="2.5"/>' +
              '<rect x="225" y="280" width="30" height="8" rx="2" fill="#EBB746"/>' +
              '<rect x="225" y="346" width="30" height="8" rx="2" fill="#EBB746"/>' +
              '<line x1="240" y1="354" x2="240" y2="386" stroke="#FFD166" stroke-width="3"/>' +
            '</g>' +
            '<g style="transform-origin:960px 258px; animation-delay:0.8s" class="sway-slow">' +
              '<line x1="960" y1="258" x2="960" y2="282" stroke="#EBB746" stroke-width="2.5"/>' +
              '<ellipse cx="960" cy="316" rx="28" ry="34" fill="#DC2626" stroke="#FFD166" stroke-width="2.5"/>' +
              '<rect x="945" y="280" width="30" height="8" rx="2" fill="#EBB746"/>' +
              '<rect x="945" y="346" width="30" height="8" rx="2" fill="#EBB746"/>' +
              '<line x1="960" y1="354" x2="960" y2="386" stroke="#FFD166" stroke-width="3"/>' +
            '</g>' +
            '<g style="transform-origin:385px 258px; animation-delay:1.4s" class="sway-slow">' +
              '<line x1="385" y1="258" x2="385" y2="292" stroke="#EBB746" stroke-width="2"/>' +
              '<ellipse cx="385" cy="320" rx="20" ry="25" fill="#B91C1C" stroke="#FFD166" stroke-width="2"/>' +
              '<line x1="385" y1="345" x2="385" y2="368" stroke="#FFD166" stroke-width="2.5"/>' +
            '</g>' +
            '<g style="transform-origin:815px 258px; animation-delay:0.5s" class="sway-slow">' +
              '<line x1="815" y1="258" x2="815" y2="292" stroke="#EBB746" stroke-width="2"/>' +
              '<ellipse cx="815" cy="320" rx="20" ry="25" fill="#B91C1C" stroke="#FFD166" stroke-width="2"/>' +
              '<line x1="815" y1="345" x2="815" y2="368" stroke="#FFD166" stroke-width="2.5"/>' +
            '</g>' +
            // Nền đá tối phản chiếu ánh đèn vàng
            '<rect x="0" y="468" width="1200" height="132" fill="url(#mieuFloor)"/>' +
            '<ellipse cx="600" cy="495" rx="340" ry="24" fill="#FFD166" opacity="0.1"/>' +
            // Khói hương
            '<circle cx="585" cy="410" r="10" fill="#FFE6A3" class="incense-smoke"/>' +
            '<circle cx="605" cy="402" r="14" fill="#FFE6A3" class="incense-smoke incense-delay-1"/>' +
            '<circle cx="622" cy="412" r="9" fill="#FFE6A3" class="incense-smoke incense-delay-2"/>' +
          '</svg>'
        );
      }

      // Đình Quê Xưa: Chiều Hoàng hôn Hổ phách & Xanh Rêu
      return (
        '<svg viewBox="0 0 1200 600" preserveAspectRatio="xMidYMid slice" class="w-full h-full">' +
          '<defs>' +
            '<linearGradient id="dinhSky" x1="0" y1="0" x2="0" y2="1">' +
              '<stop offset="0%" stop-color="#F4D9A6"/>' +
              '<stop offset="56%" stop-color="#E2A560"/>' +
              '<stop offset="100%" stop-color="#C47644"/>' +
            '</linearGradient>' +
            '<linearGradient id="dinhFloor" x1="0" y1="0" x2="0" y2="1">' +
              '<stop offset="0%" stop-color="#9A5339"/>' +
              '<stop offset="100%" stop-color="#58291A"/>' +
            '</linearGradient>' +
            '<linearGradient id="dinhRoof" x1="0" y1="0" x2="0" y2="1">' +
              '<stop offset="0%" stop-color="#8C412A"/>' +
              '<stop offset="100%" stop-color="#5B2618"/>' +
            '</linearGradient>' +
          '</defs>' +
          '<rect width="1200" height="600" fill="url(#dinhSky)"/>' +
          // Mặt trời hoàng hôn
          '<circle cx="600" cy="240" r="92" fill="#FFEBB5" opacity="0.72"/>' +
          '<circle cx="600" cy="240" r="145" fill="#FFE49E" opacity="0.22"/>' +
          // Tán cây đa & lũy tre xanh rêu hai bên
          '<ellipse cx="95" cy="240" rx="170" ry="155" fill="#264D32"/>' +
          '<ellipse cx="165" cy="310" rx="125" ry="110" fill="#3E7045"/>' +
          '<ellipse cx="1105" cy="235" rx="165" ry="150" fill="#264D32"/>' +
          '<ellipse cx="1025" cy="308" rx="125" ry="110" fill="#3E7045"/>' +
          // Tường vôi kem & cột gỗ lim
          '<rect x="245" y="295" width="710" height="175" fill="#DED1B6"/>' +
          '<rect x="495" y="330" width="210" height="140" fill="#4E2A1A" rx="4"/>' +
          '<rect x="280" y="295" width="26" height="175" fill="#5C3420"/>' +
          '<rect x="395" y="295" width="24" height="175" fill="#5C3420"/>' +
          '<rect x="781" y="295" width="24" height="175" fill="#5C3420"/>' +
          '<rect x="894" y="295" width="26" height="175" fill="#5C3420"/>' +
          // Mái đình ngói đất nung cong vút
          '<path d="M120 302 Q255 255 340 165 L860 165 Q945 255 1080 302 Q900 312 600 312 Q300 312 120 302 Z" fill="url(#dinhRoof)" stroke="#471D12" stroke-width="2.5"/>' +
          '<path d="M120 302 Q255 255 340 165 L860 165 Q945 255 1080 302" fill="none" stroke="#D4A24C" stroke-width="5"/>' +
          '<path d="M116 302 Q96 272 114 256" fill="none" stroke="#D4A24C" stroke-width="5" stroke-linecap="round"/>' +
          '<path d="M1084 302 Q1104 272 1086 256" fill="none" stroke="#D4A24C" stroke-width="5" stroke-linecap="round"/>' +
          // Dây cờ hội ngũ sắc hai bên mái
          '<g opacity="0.92">' +
            '<path d="M0 165 Q190 230 340 165" fill="none" stroke="#471D12" stroke-width="2"/>' +
            '<polygon points="40,180 68,188 48,225" fill="#DC2626"/>' +
            '<polygon points="95,194 123,198 106,236" fill="#F59E0B"/>' +
            '<polygon points="150,200 178,200 164,240" fill="#16A34A"/>' +
            '<polygon points="205,198 232,193 222,233" fill="#2563EB"/>' +
            '<polygon points="260,188 286,180 280,220" fill="#9E1B1E"/>' +
            '<path d="M860 165 Q1010 230 1200 165" fill="none" stroke="#471D12" stroke-width="2"/>' +
            '<polygon points="914,180 940,188 920,220" fill="#9E1B1E"/>' +
            '<polygon points="968,193 995,198 978,233" fill="#2563EB"/>' +
            '<polygon points="1022,200 1050,200 1036,240" fill="#16A34A"/>' +
            '<polygon points="1077,198 1105,194 1094,236" fill="#F59E0B"/>' +
            '<polygon points="1132,188 1160,180 1152,225" fill="#DC2626"/>' +
          '</g>' +
          // Sân gạch Bát Tràng & bậc thềm
          '<rect x="0" y="468" width="1200" height="132" fill="url(#dinhFloor)"/>' +
          '<rect x="440" y="458" width="320" height="14" rx="3" fill="#B69D82"/>' +
          '<rect x="415" y="472" width="370" height="12" rx="3" fill="#A08569"/>' +
          // Khói hương & hạt vàng
          '<circle cx="588" cy="410" r="10" fill="#FFF7DF" class="incense-smoke"/>' +
          '<circle cx="606" cy="402" r="13" fill="#FFF7DF" class="incense-smoke incense-delay-1"/>' +
          '<circle cx="618" cy="410" r="9" fill="#FFF7DF" class="incense-smoke incense-delay-2"/>' +
          '<circle cx="340" cy="240" r="3" fill="#FFEBB5" class="sparkle"/>' +
          '<circle cx="855" cy="235" r="3" fill="#FFEBB5" class="sparkle" style="animation-delay:1.2s"/>' +
        '</svg>'
      );
    }

  const el = id => document.getElementById(id);
  const draw = el('draw-card'), cup = el('cup'), sound = el('sound');
  const result = el('draw-result'), modal = el('fortune');
  const choices = [...document.querySelectorAll('.xx [data-scene]')];
  let deck, audio;
  function select(button) {
    deck = Number(button.dataset.deck);
    choices.forEach(b => b.setAttribute('aria-pressed',String(b===button)));
    el('scene').innerHTML = renderStageSvg(button.dataset.scene);
    el('place').textContent = button.textContent;
  }
  choices.forEach(b => b.onclick = () => select(b));
  select(choices[0]);
  function ring(freq) {
    if (!audio || sound.getAttribute('aria-pressed') !== 'true') return;
    const osc = audio.createOscillator(), gain = audio.createGain(), t = audio.currentTime;
    osc.frequency.value = freq;
    gain.gain.setValueAtTime(.075,t);
    gain.gain.exponentialRampToValueAtTime(.0001,t+.7);
    osc.connect(gain).connect(audio.destination);
    osc.start(); osc.stop(t+.72);
  }
  sound.onclick = async () => {
    try {
      audio ??= new AudioContext();
      await audio.resume();
      const on = sound.getAttribute('aria-pressed') !== 'true';
      sound.setAttribute('aria-pressed',String(on));
      sound.textContent = on ? 'Âm thanh bật' : 'Âm thanh tắt';
      ring(660);
    } catch { sound.textContent = 'Không hỗ trợ âm thanh'; sound.disabled = true; }
  };
  draw.onclick = cup.onclick = async () => {
    if (draw.disabled) return;
    draw.disabled = cup.disabled = true;
    choices.forEach(b => b.disabled = true);
    cup.classList.add('shaking-cup');
    result.textContent = 'Đang xin xăm…';
    try {
      ring(440);
      const [res] = await Promise.all([
        fetch('/khach/api/thanh-vien/rut-the',{
          method:'POST',headers:{'Content-Type':'application/json','X-Requested-With':'XMLHttpRequest'},
          body:JSON.stringify({deck, day:draw.dataset.day,used:Number(draw.dataset.used)}),
          signal:AbortSignal.timeout(15000)
        }),
        new Promise(done => setTimeout(done,900))
      ]);
      const data = await res.json();
      if (!res.ok || !data.message) throw Error(data.detail || 'Chưa xác nhận được lượt.');
      const left = Number(el('remaining').textContent)-1;
      el('remaining').textContent = left;
      draw.dataset.used = Number(draw.dataset.used)+1;
      draw.disabled = cup.disabled = !left;
      if (!left) draw.textContent = 'Hết lượt hôm nay';
      result.textContent = left ? 'Bạn còn một lượt xin xăm.' : 'Hẹn bạn ngày mai! Phần thưởng đã lưu vào tài khoản.';
      el('never-drawn')?.remove();
      const line = document.createElement('p');
      line.textContent = draw.dataset.day+' · '+data.message;
      el('draw-history').prepend(line);
      const [prize,...wish] = data.message.split('. ');
      el('fortune-title').textContent = el('place').textContent;
      modal.querySelector('h2').textContent = prize;
      el('wish').textContent = wish.join('. ');
      modal.showModal();
      ring(880);
    } catch (e) {
      result.textContent = (e.name==='Error' ? e.message : 'Chưa xác nhận được kết quả.')+' ';
      const link = document.createElement('a');
      link.href = '/khach/mini-game'; link.textContent = 'Tải lại để kiểm tra lượt';
      result.append(link);
    } finally {
      cup.classList.remove('shaking-cup');
      choices.forEach(b => b.disabled = false);
    }
  };
})();
