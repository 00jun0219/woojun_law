# 이미 올린 칼럼의 내용을 실제로 고쳤을 때만 돌린다. 고치지 않은 글에는 쓰지 말 것.
#   python tools/touch-column.py <slug>              # 오늘(한국 시간) 날짜로
#   python tools/touch-column.py <slug> 2027-01-15   # 날짜를 정해서
# 바꾸는 것: 그 칼럼의 구조화 데이터 dateModified, article:modified_time(없으면 published_time 바로 아래에 추가),
#           sitemap.xml에서 그 칼럼 주소의 lastmod. 발행일(datePublished, 화면의 날짜, 피드)은 건드리지 않는다.
import datetime, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def touch(slug, date, root=ROOT):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date): raise SystemExit("날짜는 YYYY-MM-DD")
    p = os.path.join(root, "column", slug, "index.html")
    if not os.path.exists(p): raise SystemExit(f"칼럼이 없음: {slug}")
    s = open(p, encoding="utf-8").read()
    pub = re.search(r'"datePublished": "([\d-]+)"', s)
    if not pub: raise SystemExit("구조화 데이터에서 datePublished를 못 찾음")
    if date < pub[1]: raise SystemExit("수정일이 발행일보다 앞섬")
    s, n = re.subn(r'"dateModified": "[\d-]+"', f'"dateModified": "{date}"', s, count=1)
    if n != 1: raise SystemExit("구조화 데이터에서 dateModified를 못 찾음")
    if 'property="article:modified_time"' in s:
        s = re.sub(r'(<meta property="article:modified_time" content=")[^"]*', rf"\g<1>{date}", s, count=1)
    else:
        s, n = re.subn(r'(<meta property="article:published_time" content="[^"]*" />)',
                       lambda m: m[1] + f'\n  <meta property="article:modified_time" content="{date}" />', s, count=1)
        if n != 1: raise SystemExit("article:published_time 자리를 못 찾음")
    open(p, "w", encoding="utf-8").write(s)
    sm = os.path.join(root, "sitemap.xml"); t = open(sm, encoding="utf-8").read()
    url = re.escape(f"https://chung-mu.com/column/{slug}/")
    t, n = re.subn(rf"(<loc>{url}</loc>\s*<lastmod>)[\d-]+", rf"\g<1>{date}", t, count=1)
    if n != 1: raise SystemExit("sitemap.xml에서 이 칼럼을 못 찾음")
    open(sm, "w", encoding="utf-8").write(t)
    print(f"{slug}: dateModified·article:modified_time·sitemap lastmod → {date}")

if __name__ == "__main__":
    if len(sys.argv) < 2: raise SystemExit(__doc__ or "사용법: python tools/touch-column.py <slug> [YYYY-MM-DD]")
    kst = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date().isoformat()
    touch(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else kst)
