
(() => {
  'use strict';
  function init() {
    const counter = document.getElementById('pos-workflow');
    const online = document.getElementById('online-workflow');
    const tabs = [...document.querySelectorAll('[data-pos-tab]')];
    if (!counter || !online || tabs.length !== 2) return;
    function show(name) {
      const onlineSelected = name === 'online';
      counter.hidden = onlineSelected;
      online.hidden = !onlineSelected;
     
      counter.style.display = onlineSelected ? 'none' : '';
      online.style.display = onlineSelected ? '' : 'none';
      tabs.forEach(b => {
        const active = b.dataset.posTab === name;
        b.classList.toggle('pos-tab-active', active);
        b.setAttribute('aria-selected', String(active));
      });
    }
    tabs.forEach(b => b.addEventListener('click', () => show(b.dataset.posTab)));
    show('counter');
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
