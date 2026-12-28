/* 홈 전용: 모바일 메뉴, 첫 화면 영상 */
(function () {
  var btn = document.querySelector('.burger'), menu = document.getElementById('mobile-menu');
  if (btn && menu) {
    btn.addEventListener('click', function () {
      var open = menu.classList.toggle('open');
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      btn.setAttribute('aria-label', open ? '메뉴 닫기' : '메뉴 열기');
    });
    menu.addEventListener('click', function (e) {
      if (e.target.closest('a')) { menu.classList.remove('open'); btn.setAttribute('aria-expanded', 'false'); }
    });
  }

  // 첫 화면 영상: 정지 화면을 먼저 보여 주고, 움직임 줄이기·데이터 절약이면 영상을 붙이지 않는다.
  var box = document.querySelector('[data-hero]');
  if (!box) return;
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var conn = navigator.connection || {};
  var slow = conn.saveData || /(^|-)2g$/.test(conn.effectiveType || '');
  if (reduce || slow) return;
  var mobile = window.matchMedia('(max-width: 760px)').matches;
  var v = document.createElement('video');
  v.muted = true; v.defaultMuted = true; v.loop = true; v.autoplay = true; v.playsInline = true;
  v.setAttribute('muted', ''); v.setAttribute('playsinline', ''); v.setAttribute('aria-hidden', 'true');
  v.preload = 'auto';
  v.poster = mobile ? '/assets/home/hero-m.jpg' : '/assets/home/hero-pc.jpg';
  v.src = mobile ? '/assets/home/hero-m.mp4' : '/assets/home/hero-pc.mp4';
  v.style.opacity = '0'; v.style.transition = 'opacity .4s';
  v.addEventListener('playing', function () { v.style.opacity = '1'; }, { once: true });
  box.appendChild(v);
  var p = v.play(); if (p && p.catch) p.catch(function () { v.remove(); });
})();
