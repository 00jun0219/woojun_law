# 하위 페이지 <head>·빠른 상담 버튼을 2026-12 리뉴얼 셸에 맞춘다 (여러 번 돌려도 같은 결과).
#   python tools/sync-shell.py            # about·services·privacy·column/** 전부
#   python tools/sync-shell.py column/<slug>/index.html   # 한 파일만
# 바꾸는 것: 옛 GANGWONSTATE 글꼴 preload → Google Fonts 링크, Pretendard 링크 제거,
#            theme-color #2D665C → #F7F5F0, 떠 있는 전화 버튼 tel → 대표전화 070-4162-6859,
#            '상담 신청'(온라인 양식) 버튼 → '상담 예약'(네이버 예약 링크).
# 본문·주소·검색 태그·JSON-LD는 건드리지 않는다.
import glob, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com" />\n'
         '  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />\n'
         '  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700'
         '&family=Noto+Serif+KR:wght@500;600;700&family=Song+Myung&display=swap" />')

def fix(s):
    s = re.sub(r'<link rel="preload" href="\.?/fonts/GANGWONSTATE-SemiBold\.woff2"[^>]*/>', FONTS, s, count=1)
    s = re.sub(r'\n[ \t]*<link rel="stylesheet" href="https://cdn\.jsdelivr\.net/gh/orioncactus/pretendard[^>]*/>', '', s)
    s = s.replace('<meta name="theme-color" content="#2D665C" />', '<meta name="theme-color" content="#F7F5F0" />')
    s = s.replace('href="tel:0507-1379-6089" class="float-btn float-call"', 'href="tel:070-4162-6859" class="float-btn float-call"')
    # 상담 신청(온라인 양식) → 상담 예약(네이버). 양식 마크업과 blog.js 코드는 남겨 둔다(되돌리기 쉽게).
    N = 'https://map.naver.com/p/entry/place/2096614068'
    CAL = ('<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" '
           'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="2"/>'
           '<path d="M16 3v4M8 3v4M3 11h18"/></svg>')
    s = s.replace('<a href="#" class="nav-cta" onclick="openModal(); return false;">상담 신청</a>',
                  f'<a href="{N}" class="nav-cta" target="_blank" rel="noopener">상담 예약</a>')
    s = s.replace('<a href="#" class="nav-cta" onclick="openModal(); closeMobile(); return false;">상담 신청</a>',
                  f'<a href="{N}" class="nav-cta" target="_blank" rel="noopener" onclick="closeMobile();">상담 예약</a>')
    s = re.sub(r'<a href="#" class="float-btn float-consult" aria-label="상담 신청" onclick="openModal\(\); return false;"><svg.*?</svg><span>상담 신청</span></a>',
               lambda m: f'<a href="{N}" class="float-btn float-consult" aria-label="상담 예약" target="_blank" rel="noopener">{CAL}<span>상담 예약</span></a>', s)
    s = s.replace('<a href="#" class="btn-primary" onclick="openModal(); return false;">상담 신청 →</a>',
                  f'<a href="{N}" class="btn-primary" target="_blank" rel="noopener">상담 예약 →</a>')
    s = s.replace('<a href="#" class="btn-white reveal reveal-delay-1" onclick="openModal(); return false;">온라인 상담 신청</a>',
                  f'<a href="{N}" class="btn-white reveal reveal-delay-1" target="_blank" rel="noopener">네이버로 상담 예약</a>')
    return s

files = sys.argv[1:] or (["about.html", "services.html", "privacy.html"]
                         + sorted(glob.glob("column/**/index.html", recursive=True, root_dir=ROOT)))
changed = 0
for f in files:
    p = os.path.join(ROOT, f)
    s = open(p, encoding="utf-8").read()
    t = fix(s)
    if t != s:
        open(p, "w", encoding="utf-8").write(t); changed += 1; print("fixed:", f)
print(f"{changed} / {len(files)} changed")
