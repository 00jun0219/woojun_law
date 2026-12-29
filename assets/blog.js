/* =====================================================================
   blog.js — 전 페이지 공용 스크립트 (홈·소개·업무분야·칼럼·개인정보)
   nav 스크롤·reveal·모바일메뉴·상담 모달·Formspree 제출.
   body 끝에서 로드되어 DOM 준비 후 실행.
   함수는 인라인 onclick에서 호출되므로 전역 스코프 유지.
   ===================================================================== */

(function () {
  const nav = document.getElementById('main-nav');
  if (nav) {
    window.addEventListener('scroll', () => {
      nav.classList.toggle('scrolled', window.scrollY > 40);
    });
  }

  const reveals = document.querySelectorAll('.reveal');
  if (reveals.length) {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach(e => { if (e.isIntersecting) e.target.classList.add('visible'); });
    }, { threshold: 0.1, rootMargin: '0px 0px -8% 0px' });
    reveals.forEach(el => observer.observe(el));
  }

  const hamburger = document.getElementById('hamburger');
  if (hamburger) hamburger.setAttribute('aria-expanded', 'false');

  // 폼 결과 안내 영역 (alert 대신) — 스크린리더가 읽도록 role=status
  const form = document.getElementById('contactForm');
  if (form) {
    const status = document.createElement('p');
    status.className = 'form-status';
    status.setAttribute('role', 'status');
    form.appendChild(status);
  }

  document.addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });
})();

function setMobile(open) {
  document.getElementById('mobile-menu').classList.toggle('open', open);
  const hamburger = document.getElementById('hamburger');
  if (hamburger) hamburger.setAttribute('aria-expanded', String(open));
}
function toggleMobile() { setMobile(!document.getElementById('mobile-menu').classList.contains('open')); }
function closeMobile() { setMobile(false); }

let modalOpener = null;
function openModal() {
  modalOpener = document.activeElement;
  document.getElementById('modal-overlay').classList.add('active');
  document.body.style.overflow = 'hidden';
  const first = document.getElementById('name');
  if (first) setTimeout(() => first.focus(), 50);
}
function closeModal() {
  const overlay = document.getElementById('modal-overlay');
  if (!overlay || !overlay.classList.contains('active')) return;
  overlay.classList.remove('active');
  document.body.style.overflow = '';
  const status = overlay.querySelector('.form-status');
  if (status) { status.textContent = ''; status.className = 'form-status'; }
  if (modalOpener && modalOpener.focus) modalOpener.focus();
}
function handleOverlayClick(e) { if (e.target === e.currentTarget) closeModal(); }

async function handleSubmit(e) {
  e.preventDefault();
  const form = e.target;
  const submitBtn = form.querySelector('.form-submit');
  const status = form.querySelector('.form-status');
  const originalText = submitBtn.textContent;
  submitBtn.textContent = '전송 중...';
  submitBtn.disabled = true;
  status.textContent = '';
  status.className = 'form-status';
  try {
    const response = await fetch(form.action, {
      method: 'POST',
      body: new FormData(form),
      headers: { 'Accept': 'application/json' }
    });
    if (!response.ok) throw new Error(response.status);
    form.reset();
    status.className = 'form-status ok';
    status.textContent = '상담 신청이 접수되었습니다. 빠른 시일 내로 연락드리겠습니다.';
  } catch (err) {
    status.className = 'form-status err';
    status.textContent = '전송에 실패했습니다. 잠시 후 다시 시도하시거나 전화(0507-1379-6089)로 연락해 주세요.';
  } finally {
    submitBtn.textContent = originalText;
    submitBtn.disabled = false;
  }
}

/* 칼럼 목록: 분야 단추 + 찾기 (진행적 향상 — JS가 없으면 도구를 숨기고 전체 카드를 그대로 보여 준다) */
(function () {
  const grid = document.getElementById('post-grid');
  const q = document.getElementById('hub-q');
  if (!grid || !q) return;
  const chips = [...document.querySelectorAll('.filter-chip')];
  const count = document.getElementById('hub-count');
  const clear = document.getElementById('hub-clear');
  const empty = document.getElementById('hub-empty');
  const btn = empty.querySelector('button');
  const norm = s => s.toLowerCase().replace(/[\s·‘’“”'"―,.?!~]/g, '');
  const cards = [...grid.querySelectorAll('.post-card')].map(el => ({
    el,
    groups: [el.dataset.field, ['사례', '수행업무'].includes(el.dataset.category) ? '사례' : ''],
    text: norm(['.post-card-title', '.post-card-excerpt', '.cat-badge'].map(c => el.querySelector(c).textContent).join(' '))
  }));
  let field = '';

  function apply() {
    const words = q.value.trim().split(/\s+/).map(norm).filter(Boolean);
    const hit = c => words.every(w => c.text.includes(w));
    const inField = c => !field || c.groups.includes(field);
    let n = 0, elsewhere = 0;
    cards.forEach(c => {
      const ok = hit(c) && inField(c);
      c.el.style.display = ok ? '' : 'none';
      if (ok) n++; else if (hit(c)) elsewhere++;
    });
    chips.forEach(c => {
      const on = c.dataset.filter === field;
      c.classList.toggle('active', on);
      c.setAttribute('aria-pressed', String(on));
    });
    const word = q.value.trim();
    clear.hidden = !word;
    count.textContent = !n ? '' : (field ? field + ' ' : '') + (word ? '‘' + word + '’ ' : field ? '' : '전체 ') + n + '편';
    count.hidden = !n;
    empty.hidden = n > 0;
    if (!n) {
      empty.querySelector('.hub-empty-title').textContent = (field ? field + ' 분야에 ' : '') + '‘' + word + '’ 관련 칼럼이 없습니다.';
      empty.querySelector('.hub-empty-help').textContent = elsewhere ? '다른 분야에는 ' + elsewhere + '편 있습니다.' : '더 짧은 낱말로 찾아보세요.';
      btn.textContent = elsewhere ? '모든 분야에서 보기' : '전체 칼럼 보기';
      btn.onclick = () => { field = ''; if (!elsewhere) q.value = ''; apply(); q.focus(); };
    }
  }

  chips.forEach(c => c.addEventListener('click', () => { field = c.dataset.filter; apply(); }));
  q.addEventListener('input', apply);
  clear.addEventListener('click', () => { q.value = ''; apply(); q.focus(); });
  apply();   // 뒤로 가기로 돌아왔을 때 브라우저가 되살린 검색어도 반영
})();

/* 칼럼 글 목차: 넓은 화면에서는 글 왼쪽에 펼쳐 두고, 읽는 소제목을 진하게. 좁은 화면에서는 접어 둔다 */
(function () {
  const box = document.querySelector('.post-toc details');
  if (!box) return;
  const wide = window.matchMedia('(min-width: 1240px)');
  const fit = () => { box.open = wide.matches; };
  fit();
  wide.addEventListener('change', fit);
  const links = [...box.querySelectorAll('a')];
  const heads = links.map(a => document.getElementById(a.hash.slice(1)));
  let wait = false;
  function mark() {
    wait = false;
    let now = -1;
    heads.forEach((h, i) => { if (h.getBoundingClientRect().top < 140) now = i; });
    links.forEach((a, i) => { if (i === now) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); });
  }
  window.addEventListener('scroll', () => { if (!wait) { wait = true; requestAnimationFrame(mark); } }, { passive: true });
  mark();
})();
