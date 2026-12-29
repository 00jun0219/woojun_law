# 모든 페이지 하단의 사업자 정보와 약관·방침 링크를 한 곳에서 관리한다 (여러 번 돌려도 같은 결과).
#   python tools/business-info.py                       # 저장소의 모든 .html 하단을 아래 내용으로 맞춘다
#   python tools/business-info.py --check               # 다른 페이지가 있거나 [게시일]이 남아 있으면 1로 끝남
#   python tools/business-info.py --posted 2026-12-30   # 이용약관·개인정보처리방침의 [게시일]을 공개하는 날로 채운다
# 통신판매업신고번호가 나오면 MAIL_ORDER_NO만 채우고 한 번 돌린다. 비어 있으면 화면에 나오지 않는다.
# 예약 칼럼은 칼럼 틀(column/payment-order)을 그대로 쓰므로 하단도 같이 들어간다. sync-shell.py도 이 파일을 불러 쓴다.
import datetime, glob, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIL_ORDER_NO = ""                       # 예: "제2027-서울송파-0000호"
NAME, OWNER, BIZ_NO = "법률사무소 청무", "최우준", "336-72-00599"
ADDRESS = "서울특별시 송파구 법원로 92, 6층 608호 우측 세 번째 방(문정동, 파트너스1)"
TEL, DIRECT, EMAIL = "070-4162-6859", "0507-1379-6089", "00jun0219@gmail.com"
# 공정거래위원회 '통신판매 사업자정보 조회'(www.ftc.go.kr). 주소 끝은 사업자등록번호 숫자 10자리
FTC = "https://www.ftc.go.kr/bizCommPop.do?wrkr_no=" + BIZ_NO.replace("-", "")
DATED = ("terms.html", "privacy.html")
HOLD = "[게시일]"


def lines():
    tel = lambda n: f'<a href="tel:{n}">{n}</a>'
    rows = [[f"상호 {NAME}", f"대표 {OWNER}"],
            [f"사업자등록번호 {BIZ_NO}"] + ([f"통신판매업신고번호 {MAIL_ORDER_NO}"] if MAIL_ORDER_NO else []),
            ["주소 " + re.sub(r"(우측.*?방)(\(.*\))$", r'<span class="nw">\1</span><span class="nw">\2</span>', ADDRESS)],
            [f"대표전화 {tel(TEL)}", f"직통 {tel(DIRECT)}"],
            [f'이메일 <a href="mailto:{EMAIL}">{EMAIL}</a>'],
            [f"광고책임변호사 {OWNER}"],
            [f"© 2026 변호사 {OWNER}"]]
    # 좁은 화면에서는 가운뎃점 자리에서만 줄이 바뀌게 항목마다 묶는다
    return [" · ".join(f'<span class="nw">{x}</span>' for x in r) if len(r) > 1 else r[0] for r in rows]


def legal(pad):
    return (f'{pad}<div class="ft-legal"><a href="/terms.html">이용약관</a><a href="/privacy.html">개인정보처리방침</a>'
            f'<a href="{FTC}" target="_blank" rel="noopener">사업자정보확인</a></div>')


def apply(s):
    """하위 페이지(<footer>)와 홈(<footer class="ft">)의 하단을 맞춘다. 하단이 없는 문서는 그대로 돌려준다."""
    a = s.find("<footer")
    if a < 0: return s
    b = s.index("</footer>", a); f = s[a:b]
    OLD = r'(?:\s*<div class="ft-legal">.*?</div>)?'
    if 'class="footer-info"' in f:
        body = "<br>\n".join("          " + x for x in lines())
        f, n = re.subn(r'<div class="footer-info">.*?</div>' + OLD,
                       lambda _: f'<div class="footer-info">\n{body}\n        </div>\n' + legal("        "), f, count=1, flags=re.S)
    else:
        body = "\n".join(f"        <p>{x}</p>" for x in lines())
        f, n = re.subn(r'(<div class="ftin">\s*<div>\s*<p class="logo">.*?</p>).*?(\n\s*</div>\s*<div class="ftl">)',
                       lambda m: f"{m[1]}\n{body}\n{legal('        ')}{m[2]}", f, count=1, flags=re.S)
    if n != 1: raise SystemExit("하단 모양이 바뀌어 넣을 자리를 못 찾음")
    # 방침 링크는 위의 약관·방침 줄로 옮겼으므로 메뉴 쪽에서는 뺀다
    i = max(f.find('class="footer-links"'), f.find('class="ftl"'))
    if i < 0: raise SystemExit("하단 메뉴를 못 찾음")
    f = f[:i] + re.sub(r'\n?[ \t]*<a href="/privacy\.html">개인정보처리방침</a>', "", f[i:])
    return s[:a] + f + s[b:]


def pages(root=ROOT):
    return sorted(p for p in glob.glob("**/*.html", recursive=True, root_dir=root) if not p.startswith(("_", "node_modules/", ".")))


def rd(p):
    with open(os.path.join(ROOT, p), encoding="utf-8", newline="") as f: return f.read()


def wr(p, s):
    with open(os.path.join(ROOT, p), "w", encoding="utf-8", newline="") as f: f.write(s)


def main(argv):
    if argv[:1] == ["--posted"]:
        d = datetime.date.fromisoformat(argv[1])
        for p in DATED:
            s = rd(p); print(f"{p}: {s.count(HOLD)}곳"); wr(p, s.replace(HOLD, f"{d.year}년 {d.month}월 {d.day}일"))
        return 0
    check, bad = argv == ["--check"], []
    for p in pages():
        s = rd(p); t = apply(s)
        if "<footer" not in s: bad.append(f"하단 없음: {p}")
        elif t != s:
            bad.append(p)
            if not check: wr(p, t)
    for p in bad: print(("다름: " if check else "맞춤: ") + p)
    left = [p for p in DATED if HOLD in rd(p)]
    if left: print(f"{HOLD}을 아직 채우지 않음: {', '.join(left)} (공개하는 날 --posted로 채울 것)")
    print(f"{len(bad)} / {len(pages())}")
    return 1 if check and (bad or left) else 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
