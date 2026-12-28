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

  // 오시는 길: 주소 복사
  var cpy = document.querySelector('.cpy');
  if (cpy) cpy.addEventListener('click', function () {
    var t = cpy.getAttribute('data-copy'), done = function () { cpy.textContent = '복사했습니다'; setTimeout(function () { cpy.textContent = '주소 복사'; }, 2000); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t).then(done, fallback); else fallback();
    function fallback() { var a = document.createElement('textarea'); a.value = t; a.setAttribute('readonly', ''); a.style.position = 'fixed'; a.style.opacity = '0'; document.body.appendChild(a); a.select(); try { document.execCommand('copy'); done(); } catch (e) {} document.body.removeChild(a); }
  });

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

/* 스크롤 효과. 스크롤을 붙잡거나 늦추지 않고, 스크롤 위치에 따라 모양만 바꾼다(transform·opacity만 사용).
   '동작 줄이기' 설정이거나 오래된 브라우저면 아무것도 하지 않아 글이 그대로 보인다. */
(function () {
  var mq = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)');
  if (!('IntersectionObserver' in window) || !window.requestAnimationFrame || (mq && mq.matches)) return;
  var root = document.documentElement, vh = window.innerHeight, vw = window.innerWidth;
  root.classList.add('fx');

  // 1) 떠오르기
  var groups = ['#practice .shead', '#practice .grid > *', '.about > div:last-child > *',
    '.c4 > *', '#column .shead', '.home-column-grid > *', '.home-column-cta',
    '#youtube .shead', '.yt-grid > *', '.faq > h2', '.faq details', '.loc > *'];
  var items = [];
  groups.forEach(function (sel) {
    var i = 0;
    document.querySelectorAll(sel).forEach(function (el) {
      if (el.getBoundingClientRect().top < vh) return;           // 처음 화면에 보이는 것은 건드리지 않음
      el.classList.add('rv'); el.style.setProperty('--d', Math.min(i++, 5) * 0.09 + 's'); items.push(el);
    });
  });
  var io = new IntersectionObserver(function (es) {
    es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } });
  }, { rootMargin: '0px 0px -8% 0px', threshold: 0.1 });
  items.forEach(function (el) { io.observe(el); });
  window.addEventListener('beforeprint', function () { items.forEach(function (el) { el.classList.add('in'); }); });

  // 3) 멈춘 채 하나씩 켜지는 칸
  var way = document.querySelector('.way'), box = way && way.querySelector('.waybox');
  var cols = way ? way.querySelectorAll('.col') : [], rule = way && way.querySelector('.rule');
  var pinned = false, travel = 0;
  function setupPin() {
    if (!way) return;
    way.classList.remove('fx-pin'); way.style.height = '';
    var mbar = document.querySelector('.mbar'), bottomBar = mbar && getComputedStyle(mbar).display !== 'none' ? mbar.offsetHeight : 0;
    var top = vw <= 760 ? 72 : 96, room = vh - top - bottomBar - 16;
    pinned = box.offsetHeight <= room;                           // 칸이 화면보다 크면 멈추지 않고 차례로만 켠다
    way.classList.add('fx-step');
    if (pinned) {
      travel = Math.round(vh * 0.9);                             // 멈춰 있는 동안 내릴 거리
      way.classList.add('fx-pin');
      way.style.setProperty('--pin-top', Math.max(top, Math.round((vh - bottomBar - box.offsetHeight) / 2)) + 'px');
      way.style.height = (box.offsetHeight + travel) + 'px';
    }
  }
  setupPin();
  if (location.hash) { var t = document.getElementById(location.hash.slice(1)); if (t) t.scrollIntoView(); }

  // 2)·4) 첫 화면과 소개 사진
  var topbox = document.querySelector('.topbox'), media = document.querySelector('[data-hero]'),
      text = document.querySelector('.hero-text'), photo = document.querySelector('.about .ph img'),
      ph = photo && photo.parentNode;
  if (photo) photo.style.transform = 'scale(1.12)';
  var ticking = false;
  function frame() {
    ticking = false;
    var y = window.scrollY;
    if (topbox && y < vh * 1.2) {
      var p = Math.min(1, y / (vh * 0.8));
      topbox.style.transform = 'scale(' + (1 - p * 0.07).toFixed(4) + ')';
      topbox.style.borderRadius = (vw <= 760 ? 18 : 28) + p * 16 + 'px';
      if (media) media.style.transform = 'scale(' + (1 + p * 0.12).toFixed(4) + ')';
      if (text) { text.style.transform = 'translate3d(0,' + (-p * 40).toFixed(1) + 'px,0)'; text.style.opacity = (1 - p * 0.9).toFixed(3); }
    }
    if (way && cols.length) {
      var r = way.getBoundingClientRect(), prog;
      if (pinned) prog = Math.min(1, Math.max(0, (parseFloat(way.style.getPropertyValue('--pin-top')) - r.top) / travel));
      else prog = Math.min(1, Math.max(0, (vh * 0.75 - r.top) / (r.height)));
      if (rule) rule.style.setProperty('--p', Math.min(1, prog * 1.4).toFixed(3));
      for (var i = 0; i < cols.length; i++) cols[i].classList.toggle('on', prog > (i + 0.4) / (cols.length + 0.6));
    }
    if (ph) {
      var b = ph.getBoundingClientRect();
      if (b.bottom > 0 && b.top < vh) {
        var q = (b.top + b.height / 2 - vh / 2) / vh;             // 화면 가운데에서 0
        photo.style.transform = 'translate3d(0,' + (q * 60).toFixed(1) + 'px,0) scale(1.12)';
      }
    }
  }
  // 머리글: 조금 내려가면 얇게(기준을 두 개 두어 경계에서 깜빡이지 않게)
  var nav = document.getElementById('main-nav');
  function navState() { if (!nav) return; var y = window.scrollY; if (y > 60) nav.classList.add('sc'); else if (y < 20) nav.classList.remove('sc'); }
  window.addEventListener('scroll', navState, { passive: true }); navState();
  function req() { if (!ticking) { ticking = true; requestAnimationFrame(frame); } }
  window.addEventListener('scroll', req, { passive: true });
  window.addEventListener('resize', function () {
    // 폰 주소 막대가 접힐 때(높이만 조금 바뀜)는 다시 재지 않아 화면이 튀지 않게 한다
    if (window.innerWidth === vw && Math.abs(window.innerHeight - vh) < 160) return;
    vw = window.innerWidth; vh = window.innerHeight; setupPin(); req();
  });
  frame();
})();
