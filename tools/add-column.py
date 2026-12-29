# 새 칼럼을 허브(column/index.html)·홈 최근칼럼(index.html)·사이트맵(sitemap.xml)에 등록한다.
# 칼럼 페이지(column/<slug>/index.html)는 먼저 만들어 둘 것. 이 스크립트는 등록만 한다.
#
# 사용: python tools/add-column.py <slug> "<제목>" "<허브 요약(2~3문장)>" "<홈 요약(1~2문장)>" [YYYY-MM-DD]
# 검증: 실행 후 `python tools/add-column.py --check` 로 JSON-LD 파싱·첫 항목 확인.
# 썸네일: 등록 후 커버 이미지를 추가했으면 `python tools/add-column.py --thumbs` 로 홈 카드 썸네일 재동기화.
# 피드: 등록 시 feed.xml(RSS)을 칼럼 JSON-LD에서 통째로 재생성한다. 수동 재생성은 `--feed`.
# 목록 분류·검색: `--hub` 가 칼럼 JSON-LD의 articleSection(분야)으로 카드 배지와 분류 단추를 다시 맞춘다. 등록 때도 자동으로 돈다.
# 글 목차: `--toc` 가 모든 칼럼의 소제목으로 목차를 다시 만든다(여러 번 돌려도 같은 결과).
# 색인 알림: push·라이브 반영 **후** `python tools/add-column.py --ping <slug> [...]` (IndexNow → 네이버·Bing).
#           slug 없이 `--ping`이면 사이트맵 전체 URL을 보낸다.
import html, io, json, re, sys, datetime, os, glob, urllib.request
from email.utils import format_datetime
from xml.sax.saxutils import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HUB, HOME, SITEMAP, FEED = "column/index.html", "index.html", "sitemap.xml", "feed.xml"
NL = chr(10)
INDEXNOW_KEY = "2cd5b9db8eee988f3732f3bcefff2f53"  # 루트 <key>.txt 와 같아야 한다


def read(p): return io.open(os.path.join(ROOT, p), encoding="utf-8").read()
def write(p, s): io.open(os.path.join(ROOT, p), "w", encoding="utf-8", newline="\n").write(s)


def jsonld(s):
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', s, re.S)
    return json.loads(m.group(1))


# 홈 카드 썸네일: 칼럼 og:image가 자기 폴더의 이미지(커버)면 그 사진, 아니면 분야색 패널
THUMB_TONE = {"형사": "criminal", "민사": "civil", "부동산": "realestate", "가사·상속": "family", "엔터테인먼트·IP": "ip"}


def thumb(slug):
    page = read(f"column/{slug}/index.html")
    m = re.search(r'<meta property="og:image" content="https://chung-mu\.com(/column/' + re.escape(slug) + r'/[^"]+)"', page)
    if m and not m.group(1).endswith("/capture.png"):      # 판결문 캡처는 글 안에서만 보이고 홈에는 분야 이름을 쓴다
        return f'        <div class="hc-thumb"><img src="{m.group(1)}" alt="" loading="lazy" /></div>\n'
    post = next((x for x in jsonld(page)["@graph"] if x["@type"] in ("BlogPosting", "NewsArticle")), {})
    sec = post.get("articleSection", "칼럼")
    return f'        <div class="hc-thumb hc-thumb-{THUMB_TONE.get(sec, "etc")}"><span>{sec}</span></div>\n'


def sync_thumbs():
    s = read(HOME)
    s = re.sub(r'        <div class="hc-thumb[^\n]*\n', '', s)
    s = re.sub(r'(      <a class="hc-card[^"]*" href="/column/([^/"]+)/">\n)', lambda m: m.group(1) + thumb(m.group(2)), s)
    write(HOME, s)
    print("home thumbs =", s.count('<div class="hc-thumb'))


def feed():
    posts = []
    for f in glob.glob(os.path.join(ROOT, "column", "*", "index.html")):
        p = next(x for x in jsonld(io.open(f, encoding="utf-8").read())["@graph"] if x["@type"] in ("BlogPosting", "NewsArticle"))
        posts.append(p)
    posts.sort(key=lambda p: (p["datePublished"], p["url"]), reverse=True)
    rfc = lambda d: format_datetime(datetime.datetime.fromisoformat(d[:10] + "T09:00:00+09:00"))
    head = ['<?xml version="1.0" encoding="UTF-8"?>', '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">', "  <channel>",
            "    <title>칼럼 | 변호사 최우준 · 법률사무소 청무</title>", "    <link>https://chung-mu.com/column/</link>",
            '    <atom:link href="https://chung-mu.com/feed.xml" rel="self" type="application/rss+xml" />',
            "    <description>변호사 최우준(법률사무소 청무)의 법률 칼럼</description>", "    <language>ko</language>",
            f"    <lastBuildDate>{rfc(posts[0]['datePublished'])}</lastBuildDate>"]
    items = [line for p in posts for line in (
        "    <item>", f"      <title>{escape(p['headline'])}</title>", f"      <link>{p['url']}</link>",
        f"      <guid>{p['url']}</guid>", f"      <pubDate>{rfc(p['datePublished'])}</pubDate>",
        f"      <category>{escape(p.get('articleSection', '칼럼'))}</category>",
        f"      <description>{escape(p.get('description', ''))}</description>", "    </item>")]
    write(FEED, NL.join(head + items + ["  </channel>", "</rss>", ""]))
    print("feed items =", len(posts))


def ping(slugs):
    urls = [f"https://chung-mu.com/column/{x}/" for x in slugs] or re.findall(r"<loc>([^<]+)</loc>", read(SITEMAP))
    body = json.dumps({"host": "chung-mu.com", "key": INDEXNOW_KEY, "keyLocation": f"https://chung-mu.com/{INDEXNOW_KEY}.txt",
                       "urlList": urls}).encode()
    req = urllib.request.Request("https://api.indexnow.org/indexnow", body, {"Content-Type": "application/json; charset=utf-8"})
    with urllib.request.urlopen(req, timeout=20) as r:  # 200/202 = 접수. 4xx는 HTTPError로 올라온다
        print("IndexNow", r.status, "/", len(urls), "urls")


def check():
    d = jsonld(read(HUB))
    bc = next(x for x in d["@graph"] if x["@type"] == "BreadcrumbList")["itemListElement"]
    il = next(x for x in d["@graph"] if x["@type"] == "CollectionPage")["mainEntity"]["itemListElement"]
    assert [x["position"] for x in bc] == [1, 2], bc
    assert [x["position"] for x in il] == list(range(1, len(il) + 1)), "ItemList 번호 불연속"
    print("breadcrumb ok / ItemList", len(il), "items, #1 =", il[0]["url"])
    cards = len(re.findall(r'<a class="post-card', read(HUB)))
    assert cards == len(il), f"허브 카드 {cards} != ItemList {len(il)}"
    print("hub cards =", cards)
    home = read(HOME)
    print("home cards =", len(re.findall(r'<a class="hc-card', home)), "/ thumbs =", home.count('<div class="hc-thumb'))
    print("sitemap urls =", read(SITEMAP).count("<url>"))
    n = read(FEED).count("<item>")
    assert n == len(il), f"피드 {n} != ItemList {len(il)} (--feed 로 재생성)"
    print("feed items =", n)


# ───────── 목록 분류 단추와 글 목차 ─────────
# (JSON-LD articleSection, 단추·배지에 보이는 이름). 글이 한 편도 없는 분야는 단추를 만들지 않는다.
FIELDS = (("민사", "민사"), ("부동산", "부동산"), ("형사", "형사"), ("엔터테인먼트·IP", "엔터·IP"),
          ("가사·상속", "가사·상속"), ("의료·노동", "의료·노동"))      # 순서는 업무분야 페이지와 같게
CASES = ("사례", "수행업무")          # 이 형식의 글이 올라오면 '사례' 단추가 생긴다
TOC_MIN = 4                          # 소제목이 이보다 적으면 목차를 넣지 않는다


def section(slug):
    p = next((x for x in jsonld(read(f"column/{slug}/index.html"))["@graph"] if x["@type"] in ("BlogPosting", "NewsArticle")), {})
    return p.get("articleSection", "")


def sync_hub(s):
    """목록 HTML을 받아 카드 배지(분야)와 분류 단추를 다시 맞춘 HTML을 돌려준다."""
    label, seen = dict(FIELDS), set()

    def card(m):
        slug, kind = m["slug"], html.unescape(m["kind"])
        field = label.get(section(slug), "")
        seen.add(field)
        if kind in CASES: seen.add("사례")
        k, badge = html.escape(kind), field or kind
        extra = f'\n          <span class="post-card-kind">{k}</span>' if field and kind != "칼럼" else ""
        return (f'      <a class="post-card reveal" href="/column/{slug}/" data-category="{k}" data-field="{field}">\n'
                f'        <div class="post-card-top">\n          <span class="cat-badge cat-column">{html.escape(badge)}</span>{extra}\n')

    s = re.sub(r'      <a class="post-card reveal" href="/column/(?P<slug>[^/"]+)/" data-category="(?P<kind>[^"]*)"[^>]*>\n'
               r'        <div class="post-card-top">\n          <span class="cat-badge [^\n]*\n(?:          <span class="post-card-kind">[^\n]*\n)?', card, s)
    names = ["전체"] + [n for _, n in FIELDS if n in seen] + (["사례"] if "사례" in seen else [])
    chips = "".join(f'        <button type="button" class="filter-chip{" active" if i == 0 else ""}" data-filter="{"" if i == 0 else n}" '
                    f'aria-pressed="{"true" if i == 0 else "false"}">{n}</button>\n' for i, n in enumerate(names))
    s, n = re.subn(r'(<div class="filter-bar"[^>]*>\n).*?(      </div>)', lambda m: m[1] + chips + m[2], s, count=1, flags=re.S)
    assert n == 1, "분류 단추 자리를 못 찾음"
    return s


def with_toc(s):
    """칼럼 HTML을 받아 소제목(h2)에 id를 붙이고 목차를 (다시) 넣은 HTML을 돌려준다."""
    s = re.sub(r'      <nav class="post-toc".*?</nav>\n\n', "", s, flags=re.S)
    a = s.index('<div class="post-body">'); b = s.index("<!-- CTA -->", a)
    body = re.sub(r'<h2 id="(?:s\d+|faq)">', "<h2>", s[a:b])
    heads = re.findall(r"<h2>(.*?)</h2>", body, re.S)
    if len(heads) >= TOC_MIN:
        ids = ["faq" if h == "자주 묻는 질문" else f"s{i}" for i, h in enumerate(heads, 1)]
        it = iter(ids)
        body = re.sub(r"<h2>", lambda _: f'<h2 id="{next(it)}">', body)
        rows = "".join(f'          <li><a href="#{i}">{re.sub(r"<[^>]+>", "", h).split(" ― ")[0].strip()}</a></li>\n' for i, h in zip(ids, heads))
        toc = (f'      <nav class="post-toc" aria-label="이 글의 목차">\n        <details>\n          <summary>목차</summary>\n'
               f'          <ul>\n{rows}          </ul>\n        </details>\n      </nav>\n\n')
        s = s[:a].rstrip(" ") + toc + "      " + body + s[b:]
    else:
        s = s[:a] + body + s[b:]
    return s


def sync_toc():
    n = 0
    for f in sorted(glob.glob(os.path.join(ROOT, "column", "*", "index.html"))):
        p = os.path.relpath(f, ROOT); t = with_toc(read(p)); write(p, t); n += 'class="post-toc"' in t
    print("toc pages =", n)


CATEGORIES = ("칼럼", "사례", "수행업무")


def add(slug, title, excerpt, excerpt_short, date, category="칼럼"):
    url = f"https://chung-mu.com/column/{slug}/"
    dot = date.replace("-", ".")
    assert os.path.exists(os.path.join(ROOT, "column", slug, "index.html")), "칼럼 페이지가 없음"
    assert "/assets/analytics.js" in read(f"column/{slug}/index.html"), "<head>에 GA4 analytics.js 누락"

    assert category in CATEGORIES, category
    # 1) 허브: 카드 + ItemList (반드시 "@type": "ItemList" 뒤의 itemListElement에만 삽입)
    s = read(HUB)
    assert url not in s, "이미 등록됨"
    card = (f'      <a class="post-card reveal" href="/column/{slug}/" data-category="{category}">\n'
            f'        <div class="post-card-top">\n          <span class="cat-badge cat-column">{category}</span>\n'
            f'          <span class="post-card-date">{dot}</span>\n        </div>\n'
            f'        <div class="post-card-title">{title}</div>\n'
            f'        <div class="post-card-excerpt">{excerpt}</div>\n'
            f'        <div class="post-card-more">자세히 보기 →</div>\n      </a>\n')
    s = s.replace("      <!-- POSTS: 최신순 -->\n", "      <!-- POSTS: 최신순 -->\n" + card, 1)
    s = sync_hub(s)      # 배지에 분야를 넣고, 새 분야나 첫 사례가 올라오면 분류 단추도 생긴다
    a = s.index('"@type": "ItemList"')
    b = s.index('"itemListElement": [\n', a) + len('"itemListElement": [\n')
    c = s.index("\n          ]", b)
    n = [1]
    def renum(m): n[0] += 1; return f'"position": {n[0]}'
    block = re.sub(r'"position": \d+', renum, s[b:c])
    item = (f'            {{\n              "@type": "ListItem",\n              "position": 1,\n'
            f'              "url": "{url}",\n              "name": "{title}"\n            }},\n')
    s = s[:b] + item + block + s[c:]
    write(HUB, s)

    # 2) 홈: 최근 칼럼 4장 — 맨 앞 삽입, 마지막 제거, reveal-delay 재부여
    s = read(HOME)
    st = s.index('<div class="home-column-grid">'); en = s.index('<div class="home-column-cta reveal">')
    # 홈 카드: 줄표(―) 뒤 부제는 hc-sub로 감싼다 (모바일에서는 숨김, 칼럼 페이지 제목은 그대로)
    head, sep, sub = title.partition(" ― ")
    home_title = head + (f'<span class="hc-sub"> ― {sub}</span>' if sep else "")
    cards = re.findall(r'      <a class="hc-card[^\n]*\n(?:.*?\n)*?      </a>\n', s[st:en])
    new = (f'      <a class="hc-card reveal" href="/column/{slug}/">\n' + thumb(slug) + '        <div class="hc-card-top">\n'
           f'          <span class="hc-badge">{category}</span>\n          <span class="hc-date">{dot}</span>\n        </div>\n'
           f'        <div class="hc-title">{home_title}</div>\n        <div class="hc-excerpt">{excerpt_short}</div>\n'
           f'        <div class="hc-more">자세히 보기 →</div>\n      </a>\n')
    kept = [new] + cards[:3]
    out = [re.sub(r'class="hc-card reveal[^"]*"', 'class="hc-card reveal"' if i == 0 else f'class="hc-card reveal reveal-delay-{i}"', c, count=1)
           for i, c in enumerate(kept)]
    s = s[:st] + '<div class="home-column-grid">\n' + "".join(out) + "    </div>\n" + s[en:]
    write(HOME, s)

    # 3) 사이트맵: 첫 칼럼 항목 앞에 삽입 + 허브 lastmod 갱신
    s = read(SITEMAP)
    entry = (f"  <url>\n    <loc>{url}</loc>\n    <lastmod>{date}</lastmod>\n"
             f"    <changefreq>monthly</changefreq>\n    <priority>0.6</priority>\n  </url>\n")
    first = s.index("  <url>\n    <loc>https://chung-mu.com/column/")
    hub_end = s.index("</url>", first) + len("</url>\n")  # 첫 항목은 허브(/column/) → 그 다음에 삽입
    s = s[:hub_end] + entry + s[hub_end:]
    s = re.sub(r'(<loc>https://chung-mu.com/column/</loc>\s*<lastmod>)[\d-]+', r'\g<1>' + date, s)
    write(SITEMAP, s)
    feed()
    print("registered:", slug)
    check()


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        check()
    elif sys.argv[1:] == ["--thumbs"]:
        sync_thumbs()
    elif sys.argv[1:] == ["--hub"]:
        write(HUB, sync_hub(read(HUB))); check()
    elif sys.argv[1:] == ["--toc"]:
        sync_toc()
    elif sys.argv[1:] == ["--feed"]:
        feed()
    elif sys.argv[1:2] == ["--ping"]:
        ping(sys.argv[2:])
    elif len(sys.argv) >= 5:
        add(*sys.argv[1:5], sys.argv[5] if len(sys.argv) > 5 else datetime.date.today().isoformat())
    else:
        print(__doc__ or open(__file__, encoding="utf-8").read().split("import")[0])
