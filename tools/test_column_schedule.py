# 예약 발행 시험: python3 tools/test_column_schedule.py
# 저장소를 임시 폴더에 복제하고 가짜 원격(bare)으로 밀어 보므로 실제 main, 사이트, 색인 알림은 건드리지 않는다.
import contextlib, datetime, importlib.util, io, json, os, re, shutil, subprocess, tempfile, unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = "".join(f"<p>시험용 문단입니다. 임대차가 끝나면 보증금을 돌려받을 수 있는지 살펴봅니다. {i}번째 설명을 이어 갑니다.</p>\n" for i in range(12))


def sh(*a, cwd=None): return subprocess.run(a, cwd=cwd, check=True, capture_output=True, text=True).stdout


def quiet(f, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()) as o: r = f(*a, **k)
    return r, o.getvalue()


class T(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.t, True)
        src, self.origin, self.root, self.q = (os.path.join(self.t, x) for x in ("src", "origin.git", "root", "q"))
        shutil.copytree(HERE, src, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.mp4", "*.jpg", "*.woff2"))
        cfg = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
        sh("git", "init", "-q", "-b", "main", src); sh("git", "add", "-A", cwd=src); sh("git", *cfg, "commit", "-qm", "base", cwd=src)
        sh("git", "clone", "-q", "--bare", src, self.origin); sh("git", "clone", "-q", self.origin, self.root); sh("git", "clone", "-q", self.origin, self.q)
        for d in (self.root, self.q):
            for k, v in (("user.name", "t"), ("user.email", "t@example.com"), ("commit.gpgsign", "false")): sh("git", "config", k, v, cwd=d)
        sh("git", "checkout", "-q", "--orphan", "column-queue", cwd=self.q); sh("git", "rm", "-rfq", ".", cwd=self.q)
        spec = importlib.util.spec_from_file_location("cs", os.path.join(self.root, "tools", "column-schedule.py"))
        self.cs = importlib.util.module_from_spec(spec); spec.loader.exec_module(self.cs)
        self.set(True)

    def set(self, on): self.cs.wr(json.dumps({"enabled": on}), self.q, "settings.json"); self.pushq()
    def pushq(self): sh("git", "add", "-A", cwd=self.q); sh("git", "commit", "-qm", "q", "--allow-empty", cwd=self.q); sh("git", "push", "-q", "origin", "column-queue", cwd=self.q)

    def draft(self, slug, date, body=P, **kw):
        d = os.path.join(self.t, "drafts", slug); os.makedirs(d, exist_ok=True)
        m = dict(date=date, title=f"시험 칼럼 {slug} ― 부제목", crumb="시험", section="민사", desc="설명", og="설명", tw="설명", keywords="시험",
                 hub="목록 요약", home="홈 요약", llms="(시험)", disc="사안마다 다릅니다.", cta_h="안내", cta_p="안내 문장",
                 faq=[["질문인가요?", "답입니다."]], related=[["/services.html", "업무 분야"]]) | kw
        self.cs.wr(json.dumps(m, ensure_ascii=False), d, "meta.json"); self.cs.wr(body, d, "body.html"); return d

    def ok(self, d, **k): quiet(self.cs.approve, d, self.q, self.cs.load(d)["sha"][:8], k.get("ad_ok", [])); self.pushq()
    def run_ci(self, day): return quiet(self.cs.commit_one, self.root, day)[0]
    def main_files(self): return sh("git", "ls-tree", "-r", "--name-only", "main", cwd=self.origin)
    def main_show(self, p): return sh("git", "show", f"main:{p}", cwd=self.origin)

    def test_approved_goes_up_once_everywhere(self):
        self.ok(self.draft("test-a", "2027-01-05"))
        self.assertIsNone(self.run_ci("2027-01-04")[0])                      # 하루 전에는 안 올라감
        self.assertEqual(self.run_ci("2027-01-05")[0], "test-a")
        for f in ("index.html", "column/index.html", "sitemap.xml", "feed.xml", "llms.txt"): self.assertIn("/column/test-a/", self.main_show(f), f)
        page = self.main_show("column/test-a/index.html")
        self.assertIn('<time datetime="2027-01-05">2027년 1월 5일</time>', page); self.assertNotIn("지급명령", re.sub(r"<title>.*?</title>", "", page))
        for css in ("site.css", "blog.css", "fonts/mobile.css"):                # CSS 주소에 현재 내용 기준 버전이 붙음
            self.assertRegex(page, rf'href="/assets/{re.escape(css)}\?v=[0-9a-f]{{8}}"')
        foot = page[page.index("<footer"):page.index("</footer>")]                # 하단 사업자 정보와 약관·방침 링크(tools/business-info.py)
        for x in ("사업자등록번호 336-72-00599", 'href="/terms.html"', 'href="/privacy.html"', "ftc.go.kr/bizCommPop.do?wrkr_no=3367200599"): self.assertEqual(foot.count(x), 1, x)
        for day in ("2027-01-05", "2027-01-06"): self.assertIsNone(self.run_ci(day)[0])   # 두 번 올라가지 않음
        # 변호사가 사이트에서 내린 글은 대기열에 남아 있어도 되살아나지 않는다
        sh("git", "pull", "-q", cwd=self.root); shutil.rmtree(os.path.join(self.root, "column", "test-a"))
        sh("git", "commit", "-qam", "remove", cwd=self.root); sh("git", "push", "-q", "origin", "HEAD:main", cwd=self.root)
        self.assertIsNone(self.run_ci("2027-01-07")[0])

    def test_unapproved_never(self):
        d = self.draft("test-b", "2027-01-05"); shutil.copytree(d, os.path.join(self.q, "test-b")); self.pushq()
        slug, rows, _ = self.run_ci("2027-01-08")
        self.assertIsNone(slug); self.assertIn("확인 기록이 없음", rows[0][2]); self.assertTrue(rows[0][3]); self.assertNotIn("test-b", self.main_files())

    def test_changed_after_approval(self):
        for i, change in enumerate(("body", "date", "faq")):
            s = f"test-c{i}"; self.ok(self.draft(s, f"2027-01-0{i + 1}")); f = os.path.join(self.q, s)
            if change == "body": self.cs.wr(self.cs.rd(f, "body.html").replace("3번째", "세번째"), f, "body.html")
            else:
                m = json.loads(self.cs.rd(f, "meta.json")); m[change] = "2027-01-04" if change == "date" else [["질문인가요?", "다른 답입니다."]]
                self.cs.wr(json.dumps(m, ensure_ascii=False), f, "meta.json")
        self.pushq(); slug, rows, _ = self.run_ci("2027-01-05")
        self.assertIsNone(slug); self.assertTrue(all("바뀜" in r[2] for r in rows), rows)
        with self.assertRaises(self.cs.Problem): self.cs.approve(self.draft("test-c9", "2027-01-09"), self.q, "00000000", [])   # 보여 준 글과 다름

    def test_backlog_one_a_day_oldest_first_and_bad_one_does_not_block(self):
        shutil.copytree(self.draft("test-d0", "2027-01-01"), os.path.join(self.q, "test-d0"))
        for s, day in (("test-d2", "2027-01-03"), ("test-d1", "2027-01-02"), ("test-d3", "2027-01-05")): self.ok(self.draft(s, day))
        got = [self.run_ci(d)[0] for d in ("2027-01-05", "2027-01-05", "2027-01-06", "2027-01-07", "2027-01-08")]
        self.assertEqual(got, ["test-d1", None, "test-d2", "test-d3", None])
        self.assertIn('datetime="2027-01-05"', self.main_show("column/test-d1/index.html"))      # 표시되는 날짜는 실제로 올린 날

    def test_too_late_needs_new_approval(self):
        self.ok(self.draft("test-e", "2027-01-05")); slug, rows, _ = self.run_ci("2027-01-20")
        self.assertIsNone(slug); self.assertIn("15일 지남", rows[0][2]); self.assertEqual(self.run_ci("2027-01-19")[0], "test-e")

    def test_off_switch(self):
        self.ok(self.draft("test-f", "2027-01-05")); self.set(False)
        self.assertEqual(self.run_ci("2027-01-05")[2], "예약 발행이 꺼져 있음"); self.assertNotIn("test-f", self.main_files())
        os.remove(os.path.join(self.q, "settings.json")); self.pushq(); self.assertIsNone(self.run_ci("2027-01-05")[0])

    def test_other_bot_pushes_first(self):
        self.ok(self.draft("test-g", "2027-01-05")); other = os.path.join(self.t, "other"); sh("git", "clone", "-q", self.origin, other)
        real, hit = self.cs.git, []
        def racing(root, *a, **k):
            if a[0] == "push" and not hit:                                    # 우리가 밀기 직전에 다른 봇이 홈을 고쳐 먼저 민다
                hit.append(1); p = os.path.join(other, "index.html"); self.cs.wr(self.cs.rd(p).replace("</body>", "<!-- yt -->\n</body>"), p)
                sh("git", "-c", "user.name=y", "-c", "user.email=y@example.com", "-c", "commit.gpgsign=false", "commit", "-qam", "yt", cwd=other); sh("git", "push", "-q", "origin", "main", cwd=other)
            return real(root, *a, **k)
        self.cs.git = racing
        self.assertEqual(self.run_ci("2027-01-05")[0], "test-g")
        home = self.main_show("index.html"); self.assertIn("<!-- yt -->", home); self.assertEqual(home.count('href="/column/test-g/"'), 1)

    def test_broken_template_changes_nothing(self):
        self.ok(self.draft("test-h", "2027-01-05")); before = sh("git", "rev-parse", "main", cwd=self.origin)
        w = os.path.join(self.root, self.cs.TEMPLATE); self.cs.wr(self.cs.rd(w).replace('class="post-body"', 'class="x"'), w)
        sh("git", "commit", "-qam", "redesign", cwd=self.root); sh("git", "push", "-q", "origin", "HEAD:main", cwd=self.root); before = sh("git", "rev-parse", "main", cwd=self.origin)
        with self.assertRaises(self.cs.Problem): self.run_ci("2027-01-05")
        self.assertEqual(before, sh("git", "rev-parse", "main", cwd=self.origin)); self.assertEqual(sh("git", "status", "--porcelain", cwd=self.root), "")

    def test_ad_terms_and_bad_html(self):
        d = self.draft("test-i", "2027-01-05", P + "<p>이혼 전문 변호사가 돕습니다.</p>")
        with self.assertRaisesRegex(self.cs.Problem, "전문"): self.ok(d)
        self.ok(d, ad_ok=["전문"]); self.assertEqual(self.run_ci("2027-01-05")[0], "test-i")
        for bad in ("<script>x</script>", "<p onclick='x'>가</p>", '<a href="javascript:x">가</a>', "<p>가", "<!-- 가 -->"):
            with self.assertRaises(self.cs.Problem, msg=bad): self.cs.load(self.draft("test-j", "2027-01-05", P + bad))
        with self.assertRaises(self.cs.Problem): self.cs.load(self.draft("test-j", "2027-01-05", title='따옴표 " 제목'))

    def test_field_badge_and_toc(self):
        self.ok(self.draft("test-t", "2027-01-05", P + "".join(f"<h2>소제목 {i} ― 덧붙임</h2>\n{P}" for i in range(4)), faq=[]))
        self.ok(self.draft("test-u", "2027-01-06", P, faq=[]))
        self.assertEqual(self.run_ci("2027-01-05")[0], "test-t"); page = self.main_show("column/test-t/index.html")
        self.assertEqual(re.findall(r'<li><a href="#(\w+)">([^<]+)</a></li>', page), [(f"s{i + 1}", f"소제목 {i}") for i in range(4)])
        self.assertEqual(re.findall(r'<h2 id="(\w+)">', page), ["s1", "s2", "s3", "s4"])
        sec = re.search(r'"articleSection": "([^"]+)"', page)[1]
        self.assertIn(f'href="/column/test-t/" data-category="칼럼" data-field="{sec.replace("엔터테인먼트", "엔터")}"', self.main_show("column/index.html"))
        self.assertEqual(self.run_ci("2027-01-06")[0], "test-u"); page = self.main_show("column/test-u/index.html")
        self.assertNotIn("post-toc", page); self.assertNotIn("<h2 id=", page)      # 소제목이 적으면 없고, 틀 글의 목차도 남지 않는다

    def test_case_category_capture_and_no_disclaimer(self):
        import struct, zlib
        def chunk(k, b): return struct.pack(">I", len(b)) + k + b + struct.pack(">I", zlib.crc32(k + b))
        def png(*extra): return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)) + b"".join(extra) + chunk(b"IDAT", zlib.compress(b"\0\0")) + chunk(b"IEND", b"")
        def put(d, b):
            with open(os.path.join(d, "capture.png"), "wb") as f: f.write(b)
        t = "<table>\n<tr><th>항목</th><th>결과</th></tr>\n<tr><td>위자료</td><td>일부 인정</td></tr>\n</table>"
        d = self.draft("test-n", "2027-01-05", P + t, category="사례", capture="판결문 캡처", disc="", faq=[])
        with self.assertRaisesRegex(self.cs.Problem, "capture"): self.cs.load(d)                  # 그림이 없음
        put(d, png(chunk(b"tEXt", b"Author\0x")))
        with self.assertRaisesRegex(self.cs.Problem, "덧붙은 정보"): self.cs.load(d)
        put(d, png()); self.assertIn("| 위자료 | 일부 인정 |", self.cs.public_text(self.cs.load(d))); self.ok(d)
        self.ok(self.draft("test-o", "2027-01-07", category="수행업무"))
        chip = lambda c: f'data-filter="{c}"'
        self.assertNotIn(chip("사례"), self.main_show("column/index.html"))
        self.assertEqual(self.run_ci("2027-01-05")[0], "test-n")
        page, hub = self.main_show("column/test-n/index.html"), self.main_show("column/index.html")
        self.assertIn('<span class="cat-badge cat-case">사례</span>', page); self.assertIn('<img src="/column/test-n/capture.png" alt="판결문 캡처"', page)
        self.assertIn('property="og:image" content="https://chung-mu.com/column/test-n/capture.png"', page)
        self.assertNotIn("법률 자문이 아닙니다", page); self.assertNotIn("자주 묻는 질문", page)
        self.assertIn('href="/column/test-n/" data-category="사례"', hub); self.assertEqual(hub.count(chip("사례")), 1); self.assertIn("column/test-n/capture.png", self.main_files())
        self.assertNotIn("capture.png", self.main_show("index.html")); self.assertIn("- [사례] 시험 칼럼 test-n", self.main_show("llms.txt"))
        self.assertEqual(self.run_ci("2027-01-07")[0], "test-o"); hub = self.main_show("column/index.html")
        self.assertEqual(hub.count(chip("사례")), 1); self.assertNotIn(chip("수행업무"), hub); self.assertIn("법률 자문이 아닙니다", self.main_show("column/test-o/index.html"))
        # 확인한 뒤 그림만 바뀌어도 확인이 풀린다
        d = self.draft("test-p", "2027-01-08", category="사례", capture="판결문 캡처"); put(d, png()); self.ok(d)
        put(os.path.join(self.q, "test-p"), png(chunk(b"sRGB", b"\0"))); self.pushq(); slug, rows, _ = self.run_ci("2027-01-08")
        self.assertIsNone(slug); self.assertIn("바뀜", [r for r in rows if r[0] == "test-p"][0][2])

    def test_go_live_retries_then_reports(self):
        self.ok(self.draft("test-k", "2027-01-05")); self.run_ci("2027-01-05"); builds, state = [], {"up": False}
        self.cs.request_build = lambda: builds.append(1); self.cs.time.sleep, real = (lambda s: None), self.cs.time.sleep
        self.addCleanup(setattr, self.cs.time, "sleep", real); self.cs.live = lambda s: state["up"]
        with self.assertRaisesRegex(RuntimeError, "안 보임"): self.cs.go_live(self.root, "2027-01-05", "test-k")
        self.assertEqual(len(builds), 2)
        with self.assertRaises(RuntimeError): self.cs.go_live(self.root, "2027-01-06", None)      # 다음 실행이 이어서 다시 요청
        state["up"] = True; self.cs.go_live(self.root, "2027-01-06", None); self.assertEqual(len(builds), 4)   # 이미 보이면 아무것도 안 함

    def test_ci_reports_problems_and_manual_run_has_no_bypass(self):
        shutil.copytree(self.draft("test-l", "2027-01-01"), os.path.join(self.q, "test-l")); self.ok(self.draft("test-m", "2027-01-05"))
        env = {"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "schedule"}; self.addCleanup(lambda: [os.environ.pop(k, None) for k in env])
        calls = []; self.cs.request_build = lambda: calls.append(1); self.cs.go_live = lambda *a: calls.append(a[2])
        at = lambda h, d: datetime.datetime(2027, 1, d, h, 7, tzinfo=self.cs.KST)
        def go(h, d, ev):
            os.environ.update(env, GITHUB_EVENT_NAME=ev); self.cs.now = lambda: at(h, d); o = io.StringIO()
            with contextlib.redirect_stdout(o):
                try: self.cs.ci(); return 0, o.getvalue()
                except SystemExit as e: return e.code, o.getvalue()
        code, out = go(9, 5, "schedule"); self.assertEqual(code, 1); self.assertIn("::error::test-l", out); self.assertIn("test-m", self.main_files())   # 멀쩡한 글은 올라가고 문제는 알림
        code, out = go(17, 5, "schedule"); self.assertEqual(code, 0); self.assertIn("::warning::test-l", out)
        code, out = go(20, 6, "workflow_dispatch"); self.assertEqual(code, 1); self.assertNotIn("test-l", self.main_files())                             # 직접 실행도 확인 안 된 글은 못 올림
        self.assertEqual(calls, ["test-m", None, 1, None])

    def test_korean_date(self):
        utc = datetime.datetime(2027, 1, 4, 15, 30, tzinfo=datetime.timezone.utc)
        self.assertEqual(utc.astimezone(self.cs.KST).date().isoformat(), "2027-01-05")


if __name__ == "__main__": unittest.main(warnings="ignore")
