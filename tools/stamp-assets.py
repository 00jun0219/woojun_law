# 모든 HTML의 CSS·JS 주소 끝에 내용 기준 버전(?v=해시 8자리)을 붙인다 (여러 번 돌려도 같은 결과).
#   python tools/stamp-assets.py          # 저장소의 모든 .html
#   python tools/stamp-assets.py --check  # 바꿀 것이 남아 있으면 1로 끝남
# 파일 내용이 바뀌면 해시도 바뀌어, 휴대폰·브라우저가 옛 CSS·JS를 캐시에서 꺼내 쓰지 않는다.
# sync-shell.py와 예약 발행(column-schedule.py)이 이 스크립트를 불러 쓴다. CSS·JS를 고친 뒤에는 꼭 한 번 돌릴 것.
import glob, hashlib, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF = re.compile(r'(?P<a>(?:href|src)=")(?P<p>/assets/[^"?#]+\.(?:css|js))(?:\?v=[0-9a-f]*)?(?P<z>")')
_cache = {}

def ver(path, root=ROOT):
    f = os.path.join(root, path.lstrip("/"))
    k = (f, os.path.getmtime(f))
    if k not in _cache:
        _cache[k] = hashlib.sha256(open(f, "rb").read()).hexdigest()[:8]
    return _cache[k]

def stamp(s, root=ROOT):
    def rep(m):
        if not os.path.exists(os.path.join(root, m["p"].lstrip("/"))): return m[0]
        return f'{m["a"]}{m["p"]}?v={ver(m["p"], root)}{m["z"]}'
    return REF.sub(rep, s)

def pages(root=ROOT):
    return sorted(p for p in glob.glob("**/*.html", recursive=True, root_dir=root)
                  if not p.startswith(("_", "node_modules/", ".")))

def run(root=ROOT, check=False):
    changed = []
    for f in pages(root):
        p = os.path.join(root, f)
        s = open(p, encoding="utf-8").read(); t = stamp(s, root)
        if t != s:
            changed.append(f)
            if not check: open(p, "w", encoding="utf-8").write(t)
    return changed

if __name__ == "__main__":
    chk = "--check" in sys.argv
    ch = run(check=chk)
    for f in ch: print(("stale: " if chk else "stamped: ") + f)
    print(f"{len(ch)} / {len(pages())} {'stale' if chk else 'changed'}")
    sys.exit(1 if chk and ch else 0)
