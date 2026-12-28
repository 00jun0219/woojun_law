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

/* 스크롤 효과: 아래로 내려가면 글·카드·사진이 차분하게 떠오르고, 첫 화면은 조금 늦게 밀려 올라간다.
   첫 화면에 이미 보이는 요소는 건드리지 않아 처음 뜨는 속도와 배치에 영향이 없다. */
(function () {
  if (!('IntersectionObserver' in window)) return;
  if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  var groups = ['#practice .shead', '#practice .grid > *', '.about .ph', '.about > div:last-child > *',
    '.wayin .hd2', '.wayin .col', '.c4 > *', '#column .shead', '.home-column-grid > *', '.home-column-cta',
    '#youtube .shead', '.yt-grid > *', '.faq > h2', '.faq details', '.loc > *'];
  var vh = window.innerHeight, items = [];
  groups.forEach(function (sel) {
    var i = 0;
    document.querySelectorAll(sel).forEach(function (el) {
      if (el.getBoundingClientRect().top < vh) return;          // 이미 화면에 보이는 것은 그대로
      if (el.matches('.ph')) el.classList.add('rv-img'); else el.classList.add('rv');
      el.style.setProperty('--d', Math.min(i++, 5) * 0.08 + 's');  // 같은 줄의 카드는 조금씩 차례로
      items.push(el);
    });
  });
  var io = new IntersectionObserver(function (es) {
    es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
  }, { rootMargin: '0px 0px -8% 0px', threshold: 0.12 });
  items.forEach(function (el) { io.observe(el); });
  // 인쇄하거나 주소의 #으로 바로 내려온 경우에도 글이 숨지 않게
  window.addEventListener('beforeprint', function () { items.forEach(function (el) { el.classList.add('in'); }); });

  var text = document.querySelector('.hero-text'), media = document.querySelector('[data-hero]');
  if (!text || !media) return;
  var ticking = false;
  function move() {
    ticking = false;
    var y = Math.min(window.scrollY, vh);
    text.style.transform = 'translate3d(0,' + (y * 0.14).toFixed(1) + 'px,0)';
    text.style.opacity = Math.max(0, 1 - y / (vh * 0.75)).toFixed(3);
    media.style.transform = 'scale(' + (1 + y / vh * 0.06).toFixed(4) + ')';
  }
  window.addEventListener('scroll', function () { if (!ticking) { ticking = true; requestAnimationFrame(move); } }, { passive: true });
})();
