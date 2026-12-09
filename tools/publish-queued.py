# 예약 칼럼 발행: _queue/ORDER 맨 위 slug를 column/으로 옮기고 날짜를 채운 뒤 add-column.py로 등록한다.
# 하루 1편, 시각은 무작위 — .github/workflows/publish-column.yml 이 KST 09~21시 매시 실행하고,
# 이 스크립트가 남은 시간대 수로 나눈 확률로 발행 여부를 정한다(마지막 시간대는 반드시 발행).
#
# 사용: python tools/publish-queued.py [--force]   (--force: 시간 게이트·대기 없이 바로 1편)
# 대기열: _queue/<slug>/index.html(날짜 자리에 __PUBDATE__ / __PUBDATE_KO__) + meta.json {title, hub, home}
#        _queue/ORDER(발행 순서, 한 줄에 slug 하나) · _queue/published.log(발행 기록, "YYYY-MM-DD slug")
# _로 시작하는 폴더는 GitHub Pages(Jekyll)가 배포하지 않으므로 대기 중인 글은 사이트에 노출되지 않는다.
import datetime, importlib.util, io, json, os, random, shutil, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Q = os.path.join(ROOT, "_queue")
START, END = 9, 21  # KST 발행 시간대(시)


def main(force):
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9)))
    today = now.date().isoformat()
    log = os.path.join(Q, "published.log")
    done = io.open(log, encoding="utf-8").read() if os.path.exists(log) else ""
    order = [x.strip() for x in io.open(os.path.join(Q, "ORDER"), encoding="utf-8") if x.strip()]
    if not order:
        return print("대기열 비어 있음")
    if any(line.startswith(today) for line in done.splitlines()):
        return print("오늘 이미 발행함")
    if not force:
        if not START <= now.hour <= END:
            return print("발행 시간대 아님", now.hour)
        if random.random() >= 1 / (END - now.hour + 1):
            return print("이번 시간대는 건너뜀", now.hour)
        time.sleep(random.randint(0, 1800))  # 분 단위도 흩는다

    slug = order[0]
    src, dst = os.path.join(Q, slug), os.path.join(ROOT, "column", slug)
    assert not os.path.exists(dst), f"column/{slug} 이미 있음"
    meta = json.load(io.open(os.path.join(src, "meta.json"), encoding="utf-8"))
    page = io.open(os.path.join(src, "index.html"), encoding="utf-8").read()
    d = datetime.date.fromisoformat(today)
    page = page.replace("__PUBDATE_KO__", f"{d.year}년 {d.month}월 {d.day}일").replace("__PUBDATE__", today)
    assert "__PUBDATE" not in page
    os.makedirs(dst)
    io.open(os.path.join(dst, "index.html"), "w", encoding="utf-8", newline="\n").write(page)
    shutil.rmtree(src)

    spec = importlib.util.spec_from_file_location("add_column", os.path.join(ROOT, "tools", "add-column.py"))
    ac = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ac)
    ac.add(slug, meta["title"], meta["hub"], meta["home"], today)

    io.open(os.path.join(Q, "ORDER"), "w", encoding="utf-8", newline="\n").write("".join(x + "\n" for x in order[1:]))
    io.open(log, "a", encoding="utf-8", newline="\n").write(f"{today} {slug}\n")
    if os.environ.get("GITHUB_OUTPUT"):
        io.open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8").write(f"slug={slug}\n")
    print("published:", slug)


if __name__ == "__main__":
    main("--force" in sys.argv)
