#!/usr/bin/env python3
# 칼럼 예약 발행: 변호사가 본문 전체를 보고 확인한 원고만, 정한 날짜(한국 시간)에 하루 한 편씩 올린다.
#
# 이 저장소는 공개다. 확인 전 원고는 어느 브랜치에도 올리지 않는다(저장소 밖 폴더에 둔다).
# 확인된 원고만 column-queue 브랜치에 둔다. 그 브랜치는 사이트로 배포되지 않는다. 사용 순서는 그 브랜치의 README.
#
#   show    <원고폴더>                         공개될 글 전체와 확인번호, 광고 표현 점검 결과를 보여 준다
#   approve <원고폴더> --queue Q --code 번호    변호사가 본 그 글이 맞을 때만 확인 기록을 남기고 대기열에 넣는다
#           [--ad-ok 표현 ...]                  점검에 걸린 표현을 변호사가 그대로 두기로 했을 때
#   status  --queue Q                          대기열 목록과 각 원고의 상태
#   ci                                         GitHub Actions 전용: 고르기, 올리기, 재배포 요청, 반영 확인, 색인 알림
#
# 원고폴더 = <slug>/meta.json + <slug>/body.html (+ 판결문 캡처가 있으면 <slug>/capture.png) (글만. 화면은 올리는 날의 기존 칼럼 디자인을 그대로 쓴다)
# 확인 기록 = <slug>/approval.json: meta와 body(캡처가 있으면 그림까지) 전체의 SHA-256. 글자 하나, 날짜 하나만 바뀌어도 확인이 풀린다.
import argparse, contextlib, datetime, hashlib, html, importlib.util, io, json, os, re, shutil, subprocess, sys, tarfile, tempfile, time
import urllib.error, urllib.request
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://chung-mu.com"
TEMPLATE = "column/payment-order/index.html"   # 새 칼럼은 이 페이지의 디자인을 그대로 가져온다
LOG = "tools/published-columns.log"            # "YYYY-MM-DD slug" 한 줄씩. 여기 있는 글은 다시 올리지 않는다
QUEUE_BRANCH = "column-queue"
STALE_DAYS = 14                                # 예정일에서 이만큼 넘게 밀리면 올리지 않고 다시 확인받는다
KST = datetime.timezone(datetime.timedelta(hours=9))
SECTIONS = ("형사", "민사", "부동산", "가사·상속", "엔터테인먼트·IP")
TEXT = ("title", "crumb", "desc", "og", "tw", "keywords", "hub", "home", "llms", "disc", "cta_h", "cta_p")
KEYS = set(TEXT) | {"date", "section", "faq", "related"}
OPTIONAL = {"category", "capture"}               # 없으면 칼럼, 그림 없음. capture는 그림 설명(alt)이고 파일은 capture.png
CATEGORIES = {"칼럼": "cat-column", "사례": "cat-case", "수행업무": "cat-case"}
CAPTURE, CAPTURE_MAX = "capture.png", 1_000_000
# 변호사업무광고규정에서 문제 되기 쉬운 표현. 걸리면 변호사가 문맥을 보고 정한다(예: '같은 항 전문'은 괜찮음).
AD_TERMS = ("전문", "최고", "유일", "최상", "1위", "승소율", "성공률", "석방률", "100%", "100퍼센트",
            "무조건", "보장", "전관")
BLOCK, INLINE = {"h2", "p", "ul", "ol", "li", "blockquote", "strong", "br", "a", "table", "tr", "th", "td"}, {"strong", "br", "a"}


class Problem(Exception):
    """이 원고를 올리면 안 되는 이유."""


def rd(*p):
    with io.open(os.path.join(*p), encoding="utf-8") as f: return f.read()


def wr(s, *p):
    with io.open(os.path.join(*p), "w", encoding="utf-8", newline="\n") as f: f.write(s)


def now(): return datetime.datetime.now(KST)


# ───────── 원고 읽기와 점검 ─────────
class Checker(HTMLParser):
    """허용한 태그만, 짝이 맞게. 글자만 모은 것이 self.out"""
    def __init__(self, allowed):
        super().__init__(convert_charrefs=True)
        self.allowed, self.stack, self.out, self.links = allowed, [], [], []

    def handle_starttag(self, tag, attrs):
        if tag not in self.allowed: raise Problem(f"본문에 쓸 수 없는 태그 <{tag}>")
        if tag == "a":
            if [k for k, _ in attrs] != ["href"] or not re.fullmatch(r'(/|https://)[^\s"<>]*', attrs[0][1] or ""):
                raise Problem("링크는 / 또는 https:// 주소만 쓸 수 있음")
            self.links.append(attrs[0][1])
        elif attrs: raise Problem(f"<{tag}>에 속성을 넣을 수 없음")
        if tag == "br": self.out.append("\n"); return
        self.stack.append(tag)
        self.out.append({"h2": "\n\n## ", "p": "\n\n", "blockquote": "\n\n> ", "li": "\n- ", "table": "\n", "tr": "\n|", "th": " ", "td": " "}.get(tag, ""))

    def handle_endtag(self, tag):
        if tag == "br" or not self.stack or self.stack.pop() != tag: raise Problem(f"태그 짝이 맞지 않음: </{tag}>")
        if tag in ("th", "td"): self.out.append(" |")

    def handle_data(self, d): self.out.append(re.sub(r"\s+", " ", d) if d.strip() or "\n" not in d else "")
    def handle_comment(self, d): raise Problem("본문에 주석을 넣을 수 없음")
    def handle_decl(self, d): raise Problem("본문에 쓸 수 없는 선언")
    unknown_decl = handle_pi = handle_decl


def check_html(s, allowed):
    c = Checker(allowed); c.feed(s); c.close()
    if c.stack: raise Problem(f"닫히지 않은 태그: {c.stack}")
    return re.sub(r"\n{3,}", "\n\n", "".join(c.out)).strip(), c.links


def png_ok(b):
    """PNG이고, 촬영 정보나 글자 메모 같은 덧붙은 정보가 없는지."""
    if b[:8] != b"\x89PNG\r\n\x1a\n" or len(b) > CAPTURE_MAX: return False
    i, kinds = 8, set()
    while i + 8 <= len(b): kinds.add(b[i + 4:i + 8]); i += 12 + int.from_bytes(b[i:i + 4], "big")
    return i == len(b) and kinds <= {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"sRGB", b"gAMA", b"pHYs", b"caBX"}   # caBX: 콘텐츠 출처 표시(C2PA)


def load(folder):
    folder = os.path.abspath(folder)
    slug = os.path.basename(folder)
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug): raise Problem(f"주소로 쓸 수 없는 폴더 이름: {slug}")
    try:
        m, body = json.loads(rd(folder, "meta.json")), rd(folder, "body.html").strip()
    except (OSError, ValueError) as e: raise Problem(f"원고를 읽을 수 없음: {e}")
    if not isinstance(m, dict) or set(m) - OPTIONAL != KEYS: raise Problem(f"meta.json 항목이 맞지 않음: {sorted((set(m) - OPTIONAL) ^ KEYS)}")
    for k in TEXT + (("capture",) if "capture" in m else ()):
        if k == "disc" and m[k] == "": continue                # 빈 칸이면 글 끝의 ※ 안내를 넣지 않는다
        if not isinstance(m[k], str) or not m[k].strip() or re.search(r'[<>"\\\r\n]', m[k]):
            raise Problem(f"{k}: 비어 있거나 쓸 수 없는 글자가 있음(곧은 따옴표, 꺾쇠, 역슬래시, 줄바꿈)")
    try: datetime.datetime.strptime(m["date"], "%Y-%m-%d"); assert len(m["date"]) == 10
    except (TypeError, ValueError, AssertionError): raise Problem("date는 YYYY-MM-DD")
    if m.get("category", "칼럼") not in CATEGORIES: raise Problem(f"category는 {tuple(CATEGORIES)} 중 하나")
    pic = os.path.join(folder, CAPTURE)
    if ("capture" in m) != os.path.exists(pic): raise Problem("capture 설명과 capture.png는 둘 다 있거나 둘 다 없어야 함")
    if m["section"] not in SECTIONS: raise Problem(f"section은 {SECTIONS} 중 하나")
    for k in ("faq", "related"):
        if not isinstance(m[k], list) or not all(isinstance(x, list) and len(x) == 2 and all(isinstance(y, str) and y.strip() for y in x) for x in m[k]):
            raise Problem(f"{k}는 두 칸짜리 목록")
    text, links = check_html(body, BLOCK)
    if len(text) < 300: raise Problem("본문이 너무 짧음")
    for q, a in m["faq"]:
        if re.search(r'[<>"\\\r\n]', q): raise Problem("FAQ 질문에 쓸 수 없는 글자")
        links += check_html(a, INLINE)[1]
    for h, t in m["related"]:
        if not re.fullmatch(r'/[^\s"<>]*', h) or re.search(r'[<>"\\\r\n]', t): raise Problem(f"관련 글 링크가 잘못됨: {h}")
        links.append(h)
    canon = [slug, m, body.replace("\r\n", "\n")]
    if "capture" in m:
        with open(pic, "rb") as f: b = f.read()
        if not png_ok(b): raise Problem("capture.png는 1MB 이하이고 덧붙은 정보가 없는 PNG여야 함")
        canon.append(hashlib.sha256(b).hexdigest())
    canon = json.dumps(canon, ensure_ascii=False, sort_keys=True)
    d = {"slug": slug, "folder": folder, "m": m, "body": body, "text": text, "links": links, "sha": hashlib.sha256(canon.encode()).hexdigest()}
    if "법률사무소 청하" in public_text(d): raise Problem("예전 사무소 이름이 들어 있음")
    return d


def public_text(d):
    """독자에게(또는 검색엔진에) 보이는 글 전부. 변호사가 확인하는 것도 이 글이다."""
    m = d["m"]
    faq = "\n\n".join(f"Q. {q}\n{check_html(a, INLINE)[0]}" for q, a in m["faq"])
    links = "\n".join(f"- {t} ({h})" for h, t in m["related"])
    wd = "월화수목금토일"[datetime.date.fromisoformat(m["date"]).weekday()]
    kind = "".join(f"\n[분류] {m[k]}" for k in ("category",) if k in m)
    pic = f"[맨 앞 그림] {CAPTURE}: {m['capture']}\n\n" if "capture" in m else ""
    faq = f"## 자주 묻는 질문\n\n{faq}\n\n" if m["faq"] else ""
    disc = f"※ {DISC.format(m['disc'])}\n\n" if m["disc"] else ""
    return (f"[올라갈 날짜] {m['date']} ({wd}) 오전\n[분야] {m['section']}{kind}\n[제목] {m['title']}\n\n{pic}{d['text']}\n\n{faq}{disc}"
            f"[맨 아래 안내] {m['cta_h']}\n{m['cta_p']}\n\n[관련 글]\n{links}\n\n"
            f"[목록 요약] {m['hub']}\n[홈 요약] {m['home']}\n[검색 결과 설명] {m['desc']}\n[공유할 때 설명] {m['og']}\n[트위터 설명] {m['tw']}\n"
            f"[검색어] {m['keywords']}\n[페이지 위치 표시] {m['crumb']}\n[AI 검색용 요약] {m['llms']}\n[본문 속 링크] {', '.join(d['links'])}")


DISC = "이 글은 일반적인 정보 제공을 위한 것으로, 개별 사안에 대한 법률 자문이 아닙니다. {} 실제 문제가 있다면 변호사와 상담하시기 바랍니다."


def ad_hits(d):
    t = re.sub(r"\s+", " ", public_text(d))
    return {w: [t[max(0, i.start() - 18):i.end() + 18] for i in re.finditer(re.escape(w), t)] for w in AD_TERMS if w in t}


def approval_state(folder, d):
    """확인됨이면 None, 아니면 이유."""
    p = os.path.join(folder, "approval.json")
    if not os.path.exists(p): return "변호사 확인 기록이 없음"
    try: a = json.loads(rd(p)); sha, date, ok = a["sha256"], a["date"], a["ad_ok"]
    except (ValueError, KeyError, TypeError): return "확인 기록을 읽을 수 없음"
    if sha != d["sha"] or date != d["m"]["date"]: return "확인한 뒤 글이나 날짜가 바뀜(다시 확인 필요)"
    left = [w for w in ad_hits(d) if w not in ok]
    return f"확인하지 않은 광고 표현이 있음: {', '.join(left)}" if left else None


# ───────── 페이지 만들기 ─────────
def render(root, d, date):
    """기존 칼럼 페이지를 틀로 삼아 글만 바꾼다. 틀에서 바꿀 자리를 하나라도 못 찾으면 멈춘다."""
    m, s = d["m"], rd(root, TEMPLATE)
    old_title = re.search(r'<h1 class="article-title">(.*?)</h1>', s, re.S)
    y, mo, dd = (int(x) for x in date.split("-"))
    url, e = f"{SITE}/column/{d['slug']}/", lambda x: html.escape(x, quote=True)

    def sub(pat, rep):
        nonlocal s
        s, n = re.subn(pat, lambda _: rep(_) if callable(rep) else rep, s, count=1, flags=re.S)
        if n != 1: raise Problem(f"칼럼 디자인이 바뀌어 넣을 자리를 못 찾음: {pat[:60]}")

    sub(r"<title>.*?</title>", f"<title>{e(m['title'])} | 변호사 최우준</title>")
    for attr, val in (('name="description"', m["desc"]), ('name="keywords"', m["keywords"] + ", 변호사 최우준"),
                      ('property="og:title"', m["title"]), ('property="og:description"', m["og"]), ('property="og:url"', url),
                      ('property="article:published_time"', date), ('name="twitter:title"', m["title"]), ('name="twitter:description"', m["tw"])):
        sub(rf'<meta {attr} content="[^"]*"', f'<meta {attr} content="{e(val)}"')
    cat = m.get("category", "칼럼")
    if cat != "칼럼":
        sub(r'<meta property="article:section" content="[^"]*"', f'<meta property="article:section" content="{cat}"')
        sub(r'<span class="cat-badge cat-column">칼럼</span>', f'<span class="cat-badge {CATEGORIES[cat]}">{cat}</span>')
    image = f"{SITE}/choi-woojun-lawyer.jpg"
    if "capture" in m:
        image = f"{url}{CAPTURE}"
        for attr in ('property="og:image"', 'name="twitter:image"'): sub(rf'<meta {attr} content="[^"]*"', f'<meta {attr} content="{image}"')
    sub(r'<link rel="canonical" href="[^"]*"', f'<link rel="canonical" href="{url}"')
    s = re.sub(r'\n\s*<meta property="article:modified_time" content="[^"]*" />', "", s)   # 틀 글의 수정일은 새 글에 가져오지 않음
    sub(r'(<nav class="breadcrumb"(?:(?!</nav>).)*<span>)[^<]*(</span>\s*</nav>)', lambda g: g[1] + e(m["crumb"]) + g[2])
    sub(r'<time datetime="[^"]*">[^<]*</time>', f'<time datetime="{date}">{y}년 {mo}월 {dd}일</time>')
    sub(r'<h1 class="article-title">.*?</h1>', f'<h1 class="article-title">{e(m["title"])}</h1>')
    faq = "\n".join(f"        <p><strong>Q. {e(q)}</strong><br>{a}</p>" for q, a in m["faq"])
    pic = f'        <p><img src="/column/{d["slug"]}/{CAPTURE}" alt="{e(m["capture"])}" width="1200" height="1200" /></p>\n\n' if "capture" in m else ""
    disc = '        <p style="margin-top:2.5rem; font-size:0.86rem; color:var(--warm-gray-light);">※ ' + DISC.format(e(m["disc"])) + "</p>\n" if m["disc"] else ""
    body = (pic + "        " + d["body"] + "\n\n" + (f"        <h2>자주 묻는 질문</h2>\n{faq}\n\n" if faq else "")
            + disc)
    sub(r'(<div class="post-body">\n).*?(      </div>\s*<!-- CTA -->)', lambda g: g[1] + body + g[2])
    sub(r'(<div class="post-cta">\s*)<h3>.*?</h3>(\s*)<p>.*?</p>', lambda g: f"{g[1]}<h3>{e(m['cta_h'])}</h3>{g[2]}<p>{e(m['cta_p'])}</p>")
    rel = "\n".join(f'          <a href="{h}">{e(t)}</a>' for h, t in m["related"])
    sub(r'(<div class="post-related-links">\n).*?(\n        </div>)', lambda g: g[1] + rel + g[2])
    crumbs = [("홈", f"{SITE}/"), ("칼럼", f"{SITE}/column/"), (m["crumb"], url)]
    graph = [
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate(crumbs, 1)]},
        {"@type": "BlogPosting", "@id": url + "#article", "headline": m["title"], "description": m["desc"], "inLanguage": "ko-KR",
         "datePublished": date, "dateModified": date, "image": image, "url": url, "mainEntityOfPage": url,
         "articleSection": m["section"], "keywords": m["keywords"],
         "author": {"@id": f"{SITE}/#choiwoojun"}, "publisher": {"@id": f"{SITE}/#attorney"}}]
    if m["faq"]:
        graph.append({"@type": "FAQPage", "@id": url + "#faq", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": check_html(a, INLINE)[0]}} for q, a in m["faq"]]})
    ld = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, indent=2).replace("</", "<\\/").replace("\n", "\n  ")
    sub(r'<script type="application/ld\+json">.*?</script>', f'<script type="application/ld+json">\n  {ld}\n  </script>')
    if old_title is None or old_title[1] in s: raise Problem("틀로 쓴 칼럼의 제목이 남아 있음")
    return s


def register(root, d, date):
    """페이지를 쓰고 목록, 홈, 사이트맵, 피드(add-column.py)와 llms.txt, 발행 기록을 갱신한다."""
    m, slug = d["m"], d["slug"]
    page = render(root, d, date)
    sp = importlib.util.spec_from_file_location("stamp_assets", os.path.join(root, "tools", "stamp-assets.py"))
    sa = importlib.util.module_from_spec(sp); sp.loader.exec_module(sa)
    page = sa.stamp(page, root)      # 새 글도 지금 CSS·JS 버전(?v=해시)으로
    sa.run(root)                     # CSS를 고치고 버전을 안 바꾼 페이지가 있으면 함께 맞춘다
    os.makedirs(os.path.join(root, "column", slug))
    wr(page, root, "column", slug, "index.html")
    if "capture" in m: shutil.copyfile(os.path.join(d["folder"], CAPTURE), os.path.join(root, "column", slug, CAPTURE))
    spec = importlib.util.spec_from_file_location("add_column", os.path.join(root, "tools", "add-column.py"))
    ac = importlib.util.module_from_spec(spec); spec.loader.exec_module(ac)
    wr(ac.with_toc(page), root, "column", slug, "index.html")      # 소제목으로 목차를 만든다(글 내용은 그대로)
    ac.add(slug, m["title"], m["hub"], m["home"], date, m.get("category", "칼럼"))      # 끝에 스스로 점검(--check)까지 한다
    s, mark = rd(root, "llms.txt"), f"목록: {SITE}/column/\n"
    if s.count(mark) != 1: raise Problem("llms.txt에서 칼럼 목록 자리를 못 찾음")
    wr(s.replace(mark, f"{mark}- [{m.get('category', '칼럼')}] {m['title']} {m['llms']} ― {SITE}/column/{slug}/\n"), root, "llms.txt")
    for f in ("index.html", "column/index.html", "sitemap.xml", "feed.xml", "llms.txt"):
        if f"/column/{slug}/" not in rd(root, f): raise Problem(f"{f}에 새 칼럼이 들어가지 않음")
    with io.open(os.path.join(root, LOG), "a", encoding="utf-8", newline="\n") as f: f.write(f"{date} {slug}\n")


def published(root):
    p = os.path.join(root, LOG)
    return [tuple(x.split()) for x in rd(p).splitlines() if x.strip()] if os.path.exists(p) else []


# ───────── 무엇을 올릴지 고르기 ─────────
def enabled(queue):
    try: return json.loads(rd(queue, "settings.json"))["enabled"] is True
    except (OSError, ValueError, KeyError, TypeError): return False


def scan(root, queue, today):
    """(올릴 수 있는 글: 예정일 순, [(slug, 예정일, 상태, 문제인지)])"""
    done, ready, rows = {s for _, s in published(root)}, [], []
    for slug in sorted(x for x in os.listdir(queue) if os.path.isdir(os.path.join(queue, x)) and not x.startswith(".")):
        folder = os.path.join(queue, slug)
        if slug in done or os.path.exists(os.path.join(root, "column", slug)):
            rows.append((slug, "", "이미 올라감", False)); continue
        try: d = load(folder); why = approval_state(folder, d)
        except Problem as e: rows.append((slug, "", str(e), True)); continue
        date = d["m"]["date"]; late = (datetime.date.fromisoformat(today) - datetime.date.fromisoformat(date)).days
        if why: rows.append((slug, date, why, True))
        elif late > STALE_DAYS: rows.append((slug, date, f"예정일에서 {late}일 지남(내용을 다시 확인해야 올림)", True))
        elif late >= 0: rows.append((slug, date, "오늘 올릴 차례" if not late else f"{late}일 밀림", False)); ready.append(d)
        else: rows.append((slug, date, "확인됨, 날짜 기다리는 중", False))
    return sorted(ready, key=lambda d: (d["m"]["date"], d["slug"])), rows


def pick(root, queue, today):
    ready, rows = scan(root, queue, today)
    if not enabled(queue): return None, rows, "예약 발행이 꺼져 있음"
    if any(day == today for day, _ in published(root)): return None, rows, "오늘은 이미 한 편 올림"
    return (ready[0], rows, "") if ready else (None, rows, "오늘 올릴 글 없음")


# ───────── GitHub Actions ─────────
def git(root, *a, check=True):
    r = subprocess.run(["git", "-C", root, *a], capture_output=True, text=True)
    if check and r.returncode: raise RuntimeError(f"git {a[0]} 실패: {r.stderr.strip()[-400:]}")
    return r


def commit_one(root, today):
    """최신 main에서 새로 만들고 민다. 그 사이 다른 커밋이 들어왔으면 버리고 처음부터 다시 한다."""
    for i in range(5):
        git(root, "fetch", "-q", "origin", "+refs/heads/main:refs/remotes/origin/main", f"+refs/heads/{QUEUE_BRANCH}:refs/remotes/origin/{QUEUE_BRANCH}")
        git(root, "reset", "-q", "--hard", "origin/main"); git(root, "clean", "-fdq")
        with tempfile.TemporaryDirectory() as q:
            tar = subprocess.run(["git", "-C", root, "archive", f"origin/{QUEUE_BRANCH}"], capture_output=True, check=True).stdout
            with tarfile.open(fileobj=io.BytesIO(tar)) as t: t.extractall(q, filter="data")
            d, rows, why = pick(root, q, today)
            if not d: return None, rows, why
            try: register(root, d, today)
            except BaseException: git(root, "reset", "-q", "--hard", "origin/main"); git(root, "clean", "-fdq"); raise
        git(root, "add", "-A", "--", f"column/{d['slug']}", "column/index.html", "index.html", "sitemap.xml", "feed.xml", "llms.txt", LOG)
        git(root, "-c", "user.name=github-actions[bot]", "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
            "commit", "-q", "-m", f"칼럼 예약 발행: {d['m']['title']} ({today})")
        r = git(root, "push", "origin", "HEAD:refs/heads/main", check=False)
        if r.returncode == 0: return d["slug"], rows, ""
        print(f"다른 커밋이 먼저 들어와 다시 시도({i + 1}/5)"); time.sleep(2 * i)
    raise RuntimeError("main에 다섯 번 밀지 못함: " + r.stderr.strip()[-300:])


def live(slug):
    try:
        with urllib.request.urlopen(f"{SITE}/column/{slug}/?v={int(time.time())}", timeout=20) as r: return r.status == 200
    except (urllib.error.URLError, OSError): return False


def request_build():
    # Actions 기본 토큰으로 올린 커밋은 GitHub Pages 재배포를 일으키지 않는다. 그래서 직접 요청한다(pages: write 필요).
    subprocess.run(["gh", "api", "-X", "POST", f"repos/{os.environ['GITHUB_REPOSITORY']}/pages/builds"], check=True)


def go_live(root, today, new):
    """새 글, 또는 사흘 안에 올렸는데 아직 안 보이는 글이 실제로 보일 때까지 확인하고 색인 알림을 보낸다."""
    since = (datetime.date.fromisoformat(today) - datetime.timedelta(days=3)).isoformat()
    want = [s for day, s in published(root) if day >= since and os.path.exists(os.path.join(root, "column", s)) and (s == new or not live(s))]
    if not want: return
    left = list(want)
    for tick in range(40):                    # 15초씩 최대 10분, 5분이 지나면 한 번 더 요청
        if tick in (0, 20): request_build()
        time.sleep(15)
        left = [s for s in left if not live(s)]
        if not left: break
    if left: raise RuntimeError(f"올렸지만 사이트에 아직 안 보임: {', '.join(left)} (다음 실행에서 다시 요청함)")
    for i in range(3):
        if subprocess.run([sys.executable, os.path.join(root, "tools", "add-column.py"), "--ping", *want]).returncode == 0: return
        time.sleep(10)
    print("::warning::색인 알림을 보내지 못함(글은 정상으로 올라감)")


def ci():
    if os.environ.get("GITHUB_ACTIONS") != "true": sys.exit("ci는 GitHub Actions에서만 쓴다(작업 폴더를 초기화하기 때문)")
    t = now(); today = t.date().isoformat()
    slug, rows, why = commit_one(ROOT, today)
    manual = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
    print(f"올림: {slug}" if slug else why)
    if manual and not slug: request_build(); print("재배포 요청이 되는지 확인함(사이트 내용은 그대로)")   # 켜기 전 점검용
    go_live(ROOT, today, slug)
    bad = [r for r in rows if r[3]]
    # 같은 문제로 하루 세 번 알림이 가지 않게, 오전 실행과 직접 실행에서만 실패로 표시한다
    loud = manual or t.hour < 12
    for r in bad: print(f"::{'error' if loud else 'warning'}::{r[0]} {r[1]}: {r[2]}")
    if bad and loud: sys.exit(1)


# ───────── 원고를 다루는 명령 ─────────
def trial(d):
    """실제 저장소는 건드리지 않고 임시 사본에서 끝까지 만들어 본다."""
    if os.path.exists(os.path.join(ROOT, "column", d["slug"])) or d["slug"] in {s for _, s in published(ROOT)}:
        raise Problem("이미 올라간 칼럼과 주소가 같음")
    with tempfile.TemporaryDirectory() as t:
        shutil.copytree(ROOT, os.path.join(t, "r"), ignore=shutil.ignore_patterns(".git", "*.mp4", "*.jpg", "*.woff2"))
        try:
            with contextlib.redirect_stdout(io.StringIO()): register(os.path.join(t, "r"), d, d["m"]["date"])
        except (AssertionError, ValueError) as e: raise Problem(f"시험으로 만들어 보니 실패함: {e}")


def show(folder):
    d = load(folder); trial(d)
    print(public_text(d) + "\n\n" + "─" * 20)
    print(f"확인번호: {d['sha'][:8]}")
    for w, ctx in ad_hits(d).items(): print(f"광고 표현 점검 '{w}': " + " / ".join(f"…{c}…" for c in ctx))
    m = d["m"]
    if len(m["title"]) > 47: print(f"참고: 제목 {len(m['title'])}자(검색 결과에서 잘릴 수 있음)")
    if len(m["desc"]) > 160: print(f"참고: 검색 결과 설명 {len(m['desc'])}자(160자 넘음)")
    for h in d["links"]:
        p = h.split("#")[0].split("?")[0]
        target = os.path.join(ROOT, p.lstrip("/"), "index.html") if p.endswith("/") else os.path.join(ROOT, p.lstrip("/"))
        if p.startswith("/") and not os.path.exists(target): print(f"주의: 아직 없는 페이지로 가는 링크 {h}")


def approve(folder, queue, code, ad_ok):
    d = load(folder); trial(d)
    if code != d["sha"][:8]: raise Problem("확인번호가 다름: 변호사가 본 글과 지금 원고가 다르니 다시 보여 드릴 것")
    left = [w for w in ad_hits(d) if w not in ad_ok]
    if left: raise Problem(f"광고 표현 {', '.join(left)}: 고치거나, 변호사가 그대로 두기로 하면 --ad-ok로 적을 것")
    if not os.path.exists(os.path.join(queue, "settings.json")): raise Problem(f"{QUEUE_BRANCH} 브랜치를 받은 폴더가 아님")
    for x in os.listdir(queue):
        if x != d["slug"] and os.path.exists(os.path.join(queue, x, "meta.json")) and json.loads(rd(queue, x, "meta.json")).get("date") == d["m"]["date"]:
            raise Problem(f"같은 날짜에 이미 {x}가 있음(하루 한 편)")
    dst = os.path.join(queue, d["slug"]); os.makedirs(dst, exist_ok=True)
    if os.path.abspath(folder) != os.path.abspath(dst):
        for f in ("meta.json", "body.html") + ((CAPTURE,) if "capture" in d["m"] else ()): shutil.copyfile(os.path.join(folder, f), os.path.join(dst, f))
        if "capture" not in d["m"] and os.path.exists(os.path.join(dst, CAPTURE)): os.remove(os.path.join(dst, CAPTURE))
    wr(json.dumps({"sha256": d["sha"], "date": d["m"]["date"], "approved_at": now().isoformat(timespec="minutes"), "ad_ok": sorted(ad_ok)},
                  ensure_ascii=False, indent=2) + "\n", dst, "approval.json")
    print(f"예약함: {d['m']['date']} {d['m']['title']}")


def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("show"); p.add_argument("folder")
    p = sp.add_parser("approve"); p.add_argument("folder"); p.add_argument("--queue", required=True); p.add_argument("--code", required=True); p.add_argument("--ad-ok", nargs="*", default=[])
    p = sp.add_parser("status"); p.add_argument("--queue", required=True)
    sp.add_parser("ci")
    a = ap.parse_args()
    try:
        if a.cmd == "show": show(a.folder)
        elif a.cmd == "approve": approve(a.folder, a.queue, a.code, a.ad_ok)
        elif a.cmd == "ci": ci()
        else:
            print("예약 발행:", "켜짐" if enabled(a.queue) else "꺼짐")
            for r in sorted(scan(ROOT, a.queue, now().date().isoformat())[1], key=lambda r: (r[1], r[0])): print(f"{r[1] or '-':10}  {r[0]}  {r[2]}")
    except (Problem, RuntimeError) as e:
        print(f"::error::{e}" if a.cmd == "ci" else f"멈춤: {e}"); sys.exit(1)


if __name__ == "__main__": main()
