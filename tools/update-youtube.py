# 홈(index.html) 유튜브 칸에 '별걸다하는 최변' 최근 영상 4개를 넣는다.
# GitHub Actions(.github/workflows/youtube-latest.yml)가 하루 한 번 실행한다. 손으로 돌려도 된다.
#   python tools/update-youtube.py            # 채널 페이지에서 채널 ID를 찾아 RSS를 읽음
#   YT_CHANNEL_ID=UCxxxx python tools/update-youtube.py   # 채널 ID를 직접 지정
#   python tools/update-youtube.py --rss feed.xml          # 받아 둔 RSS 파일로 시험
# YOUTUBE:START / YOUTUBE:END 표시 사이만 바꾼다. 바뀐 게 없으면 파일을 건드리지 않는다.
import html, os, re, sys, urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.path.join(ROOT, "index.html")
HANDLE_URL = "https://www.youtube.com/@%EB%B3%84%EA%B1%B8%EB%8B%A4%ED%95%98%EB%8A%94%EC%B5%9C%EB%B3%80"
COUNT = 4
UA = {"User-Agent": "Mozilla/5.0 (chung-mu.com youtube updater)", "Accept-Language": "ko-KR,ko;q=0.9"}
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "media": "http://search.yahoo.com/mrss/"}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read().decode("utf-8", "replace")

def channel_id():
    cid = os.environ.get("YT_CHANNEL_ID", "").strip()
    if cid:
        return cid
    page = get(HANDLE_URL)
    m = (re.search(r'feeds/videos\.xml\?channel_id=(UC[\w-]{22})', page)
         or re.search(r'"externalId":"(UC[\w-]{22})"', page)
         or re.search(r'<meta itemprop="identifier" content="(UC[\w-]{22})"', page))
    if not m:
        sys.exit("채널 ID를 찾지 못했습니다. YT_CHANNEL_ID로 지정해 주세요.")
    return m.group(1)

def videos(feed):
    root = ET.fromstring(feed)
    out = []
    for e in root.findall("a:entry", NS)[:COUNT]:
        vid = e.findtext("yt:videoId", "", NS)
        title = e.findtext("a:title", "", NS).strip()
        title = re.sub(r"(\s+#\S+)+$", "", title)   # 제목 끝 해시태그(#shorts 등)는 뺀다
        pub = e.findtext("a:published", "", NS)[:10]
        if vid and title:
            out.append((vid, title, pub))
    return out

def card(vid, title, pub):
    y, m, d = (int(x) for x in pub.split("-"))
    t = html.escape(title, quote=True)
    return (f'      <a class="yt" href="https://www.youtube.com/watch?v={vid}" target="_blank" rel="noopener">'
            f'<span class="th" aria-hidden="true"><img src="https://i.ytimg.com/vi/{vid}/hqdefault.jpg" alt="{t}" width="480" height="360" loading="lazy" /></span>'   # alt는 검색용, 화면 읽기는 바로 옆 제목만 읽게(aria-hidden)
            f'<span class="tt">{t}</span><span class="dt">{y}년 {m}월 {d}일</span></a>\n')

def main():
    if "--rss" in sys.argv:
        feed = open(sys.argv[sys.argv.index("--rss") + 1], encoding="utf-8").read()
    else:
        feed = get(f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id()}")
    vs = videos(feed)
    if not vs:
        sys.exit("영상을 찾지 못했습니다. 홈은 그대로 둡니다.")
    s = open(HOME, encoding="utf-8").read()
    a, b = s.index("<!-- YOUTUBE:START"), s.index("<!-- YOUTUBE:END -->")
    a = s.index("\n", a) + 1
    block = '    <div class="yt-grid">\n' + "".join(card(*v) for v in vs) + "    </div>\n    "
    new = s[:a] + block + s[b:]
    if new != s:
        open(HOME, "w", encoding="utf-8").write(new)
        print("updated:", ", ".join(v[0] for v in vs))
    else:
        print("no change")

if __name__ == "__main__":
    main()
