# 하위 페이지 <head>·빠른 상담 버튼을 2026-12 리뉴얼 셸에 맞춘다 (여러 번 돌려도 같은 결과).
#   python tools/sync-shell.py            # about·services·privacy·column/** 전부
#   python tools/sync-shell.py column/<slug>/index.html   # 한 파일만
# 바꾸는 것: 옛 GANGWONSTATE 글꼴 preload·Google Fonts 링크 → 저장소 글꼴(/assets/fonts/fonts.css), color-scheme light only, Pretendard 링크 제거,
#            theme-color #2D665C → #F7F5F0, 떠 있는 전화 버튼 tel → 대표전화 070-4162-6859,
#            '상담 신청'(온라인 양식) 버튼 → '상담 예약'(네이버 예약 링크),
#            바닥글 → 홈과 같은 내용(대표전화·직통, 광고책임변호사, 링크 순서·카카오톡).
#            CSS·JS 주소 끝 버전(?v=해시, tools/stamp-assets.py).
# 본문·주소·검색 태그·JSON-LD는 건드리지 않는다.
import glob, importlib.util, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_sp = importlib.util.spec_from_file_location("stamp_assets", os.path.join(ROOT, "tools", "stamp-assets.py"))
SA = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(SA)   # CSS·JS 주소에 ?v=해시
FONTS = '<link rel="stylesheet" href="/assets/fonts/fonts.css" />'   # 글꼴은 저장소에서 직접(assets/fonts)
GFONTS = re.compile(r'<link rel="preconnect" href="https://fonts\.googleapis\.com" />\s*<link rel="preconnect" href="https://fonts\.gstatic\.com" crossorigin />\s*'
                    r'<link rel="stylesheet" href="https://fonts\.googleapis\.com/css2[^>]*/>')
CS = '<meta name="color-scheme" content="light only" />'          # 휴대폰 브라우저의 강제 어두운 화면 끄기

def fix(s):
    s = re.sub(r'<link rel="preload" href="\.?/fonts/GANGWONSTATE-SemiBold\.woff2"[^>]*/>', FONTS, s, count=1)
    s = re.sub(r'\n[ \t]*<link rel="stylesheet" href="https://cdn\.jsdelivr\.net/gh/orioncactus/pretendard[^>]*/>', '', s)
    s = GFONTS.sub(FONTS, s, count=1)
    MOB = '<link rel="stylesheet" href="/assets/fonts/mobile.css" media="(max-width: 760px)" />'   # 모바일 글꼴(Pretendard·고운돋움)
    if 'href="/assets/fonts/mobile.css' not in s:     # 버전(?v=)이 붙어 있어도 이미 있는 것으로 본다
        s = re.sub(r'<link rel="stylesheet" href="/assets/fonts/fonts\.css(?:\?v=[0-9a-f]*)?" />', lambda m: m[0] + '\n  ' + MOB, s, count=1)
    s = s.replace('<meta name="theme-color" content="#2D665C" />', '<meta name="theme-color" content="#F7F5F0" />')
    if CS not in s:
        if '<meta name="theme-color" content="#F7F5F0" />' in s:
            s = s.replace('<meta name="theme-color" content="#F7F5F0" />', '<meta name="theme-color" content="#F7F5F0" />\n  ' + CS, 1)
        else:
            s = re.sub(r'(<meta name="viewport"[^>]*/>)', lambda m: m.group(1) + '\n  ' + CS, s, count=1)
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
    # 바닥글: 홈(index.html)과 같은 내용
    s = re.sub(r'(<div class="footer-info">)\s*서울 송파구 법원로 92, 6층 608호\(문정동, 파트너스1\)<br>\s*사업자등록번호: 336-72-00599<br>\s*© 2026 변호사 최우준\. All rights reserved\.\s*(</div>)',
               lambda m: (m.group(1) + '\n          서울 송파구 법원로 92, 6층 608호(문정동, 파트너스1)<br>'
                          '\n          대표전화 <a href="tel:070-4162-6859">070-4162-6859</a> · 직통 <a href="tel:0507-1379-6089">0507-1379-6089</a><br>'
                          '\n          사업자등록번호 336-72-00599 · 광고책임변호사 최우준<br>'
                          '\n          © 2026 변호사 최우준\n        ' + m.group(2)), s)
    s = re.sub(r'<div class="footer-links">\s*<a href="/">홈</a>.*?</div>',
               lambda m: ('<div class="footer-links">\n        <a href="/">홈</a>\n        <a href="/about.html">변호사 소개</a>'
                          '\n        <a href="/services.html">업무분야</a>\n        <a href="/column/">칼럼</a>'
                          '\n        <a href="/privacy.html">개인정보처리방침</a>'
                          '\n        <a href="https://open.kakao.com/o/spojnq1i" target="_blank" rel="noopener">카카오톡</a>'
                          '\n        <a href="https://www.youtube.com/@%EB%B3%84%EA%B1%B8%EB%8B%A4%ED%95%98%EB%8A%94%EC%B5%9C%EB%B3%80" target="_blank" rel="noopener">유튜브</a>\n      </div>'), s, count=1, flags=re.S)
    return SA.stamp(s, ROOT)   # 마지막에 CSS·JS 버전을 현재 파일 내용에 맞춘다

files = sys.argv[1:] or (["about.html", "services.html", "privacy.html"]
                         + sorted(glob.glob("practice/*/index.html", root_dir=ROOT))
                         + sorted(glob.glob("column/**/index.html", recursive=True, root_dir=ROOT)))
changed = 0
for f in files:
    p = os.path.join(ROOT, f)
    s = open(p, encoding="utf-8").read()
    t = fix(s)
    if t != s:
        open(p, "w", encoding="utf-8").write(t); changed += 1; print("fixed:", f)
print(f"{changed} / {len(files)} changed")
