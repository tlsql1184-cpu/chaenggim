"""Playwright E2E: 실제로 만든 정적 사이트를 휴대폰(390×844, 320×568)과 데스크톱에서 조작해
떠보기 카드 → 두 갈래 후보 → 카드 PNG · .ics · 공유 → 빈 결과/오류 상태까지 확인한다.

    python3 -m unittest tests.test_e2e -v

Playwright(Chromium)가 없는 환경(GitHub Actions 기본 설정 등)에서는 건너뛴다.
"""
import functools
import http.server
import json
import os
import re
import shutil
import socketserver
import sys
import tempfile
import threading
import unittest
from pathlib import Path

os.environ.setdefault(
    "LD_LIBRARY_PATH",
    "/workspace/.lo/root/usr/lib/x86_64-linux-gnu:/workspace/.cache/apt/sysroot/usr/lib/x86_64-linux-gnu",
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

try:
    from playwright.sync_api import sync_playwright
except Exception:  # pragma: no cover - optional in CI
    sync_playwright = None


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@unittest.skipUnless(sync_playwright is not None, "Playwright 미설치 — E2E 건너뜀")
class E2ETest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = None
        site = ROOT / "site"
        if not (site / "index.html").exists():
            import build_site
            cls.tmp = Path(tempfile.mkdtemp(prefix="chaenggim-e2e-"))
            ds = json.loads((ROOT / "data" / "fixture" / "dataset.json").read_text(encoding="utf-8"))
            build_site.Builder(ds, cls.tmp, __import__("datetime").date(2027, 1, 1)).build()
            site = cls.tmp
        cls.site_dir = site
        handler = functools.partial(Quiet, directory=str(site))
        cls.httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
        cls.httpd.daemon_threads = True
        cls.port = cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.port}/"
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(args=["--no-sandbox"])
        cls.dataset = cls._dataset()

    @classmethod
    def _dataset(cls):
        html = (Path(cls.site_dir) / "index.html").read_text(encoding="utf-8")
        m = re.search(r'<script id="dataset" type="application/json">(.*?)</script>', html, re.S)
        return json.loads(m.group(1).replace("<\\/", "</"))

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()
        if cls.tmp:
            shutil.rmtree(cls.tmp, ignore_errors=True)

    def ctx(self, w=390, h=844, mobile=True, **kw):
        c = self.browser.new_context(viewport={"width": w, "height": h}, locale="ko-KR",
                                     timezone_id="Asia/Seoul", accept_downloads=True,
                                     is_mobile=mobile, has_touch=mobile, **kw)
        self.addCleanup(c.close)
        return c

    def first_q(self):
        return next(iter(self.dataset["questions"]))

    # ---- layout -------------------------------------------------------
    def test_mobile_home_renders_without_overflow(self):
        page = self.ctx().new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(self.base, wait_until="networkidle")
        self.assertIn("어머니 생신 D-21", page.locator("h1").inner_text())
        self.assertTrue(page.locator("#plan .dday").is_visible())
        self.assertTrue(page.locator('[data-step="pick"]').is_visible())
        overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        self.assertLessEqual(overflow, 1, f"390px 가로 넘침 {overflow}px")
        self.assertEqual(errs, [])

    def test_first_screen_hint_cta_above_fold_and_opens_hint(self):
        for w, h in ((390, 844), (320, 568)):
            page = self.ctx(w, h).new_page()
            page.goto(self.base, wait_until="networkidle")
            page.wait_for_timeout(200)
            h1 = page.locator("h1").inner_text()
            self.assertEqual(h1.count("\n"), 1, repr(h1))
            self.assertIn("어머니 생신 D-21", h1)
            cta = page.locator("#hero-hint")
            self.assertTrue(cta.is_visible())
            self.assertEqual(cta.inner_text().strip(), "브랜드 이름 없이 3초 만에 취향 떠보기")
            bb = cta.bounding_box()
            self.assertIsNotNone(bb)
            self.assertLessEqual(bb["y"] + bb["height"], h, f"{w}x{h} 첫 화면 아래로 CTA가 밀림: {bb}")
            self.assertGreaterEqual(round(bb["height"]), 44, f"CTA 높이 {bb['height']}")
            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth - window.innerWidth"), 1)
            page.close()
        page = self.ctx().new_page()
        page.goto(self.base, wait_until="networkidle")
        page.locator("#hero-hint").click()
        page.wait_for_load_state("networkidle")
        self.assertIn("/hint/", page.url)
        self.assertEqual(page.locator(".hint-opt").count(), 3)

    def test_320_no_overflow_and_touch_targets(self):
        page = self.ctx(320, 568).new_page()
        page.goto(self.base, wait_until="networkidle")
        page.wait_for_timeout(300)
        overflow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        self.assertLessEqual(overflow, 1, f"320px 가로 넘침 {overflow}px")
        for sel in ("#hint-open", ".track-btn", "#cand-search", "[data-choose]", "#ics-btn"):
            boxes = page.locator(sel).all()
            self.assertTrue(boxes, sel)
            for i in range(min(len(boxes), 3)):
                bb = boxes[i].bounding_box()
                self.assertIsNotNone(bb, sel)
                self.assertGreaterEqual(round(bb["height"]), 44, f"{sel}[{i}] 높이 {bb['height']}")

    def test_desktop_and_info_pages(self):
        page = self.ctx(1280, 900, mobile=False).new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.goto(self.base + "q/" + self.first_q() + "/", wait_until="networkidle")
        for word in ("두 갈래로 보기", "지난 주와 비교", "4주 흐름"):
            self.assertIn(word, page.locator("main").inner_text(), word)
        page.goto(self.base + "analysis/", wait_until="networkidle")
        self.assertGreaterEqual(page.locator(".data-table tbody tr").count(), 20)
        page.goto(self.base, wait_until="networkidle")
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth - window.innerWidth"), 1)
        self.assertEqual(errs, [])

    # ---- two tracks / search / empty state ----------------------------
    def test_two_track_switch_and_search_empty_state(self):
        page = self.ctx().new_page()
        page.goto(self.base, wait_until="networkidle")
        before = page.locator("#cand-area").inner_text()
        page.locator('[data-track="hidden"]').click()
        page.wait_for_timeout(150)
        after = page.locator("#cand-area").inner_text()
        self.assertNotEqual(before, after)
        self.assertIn("히든픽", after + page.locator(".track-row").inner_text())
        page.fill("#cand-search", "zzzz없는이름")
        page.wait_for_timeout(150)
        empty = page.locator("#cand-area .empty-state")
        self.assertTrue(empty.is_visible())
        self.assertIn("없어요", empty.inner_text())
        page.locator("[data-reset-cand]").click()
        page.wait_for_timeout(150)
        self.assertEqual(page.input_value("#cand-search"), "")
        self.assertGreater(page.locator("#cand-area .pick").count(), 0)

    def test_hidden_track_fallback_note_when_no_top1_single(self):
        page = self.ctx().new_page()
        q = self.dataset.get("questions", {})
        slug = next((s for s, x in q.items() if x["insight"].get("hidden_picks") == 0 and x["insight"].get("single_surface", 0) > 0), None)
        if not slug:
            self.skipTest("fallback 사례 질문 없음")
        page.goto(self.base + "?rel=parents&q=" + slug, wait_until="networkidle")
        page.locator('[data-track="hidden"]').click()
        page.wait_for_timeout(150)
        self.assertIn("대신했어요", page.locator("#cand-area").inner_text())

    # ---- blind hint workflow ------------------------------------------
    def test_hint_flow_round_trip(self):
        ctx = self.ctx()
        ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=self.base.rstrip("/"))
        page = ctx.new_page()
        page.goto(self.base, wait_until="networkidle")
        page.locator("#hint-open").click()
        self.assertTrue(page.locator("#blind-panel").is_visible())
        hint_url = page.locator("[data-copy-url]").get_attribute("data-copy-url")
        self.assertIn("hint/?rel=parents", hint_url)

        friend = ctx.new_page()
        friend.goto(hint_url, wait_until="networkidle")
        opts = friend.locator(".hint-opt")
        self.assertEqual(opts.count(), 3)
        visible = friend.locator("#hint-card").inner_text()
        for b in list(self.dataset["brands"].values())[:20]:
            self.assertNotIn(b["name"], visible)
        opts.nth(1).click()
        self.assertTrue(friend.locator("#hint-result").is_visible())
        back = friend.locator("#hint-return").input_value()
        self.assertIn("hint=", back)
        self.assertIn("picked=1", back)
        chosen_q = re.search(r"hint=([^&]+)", back).group(1)

        friend.locator("#hint-copy").click()
        friend.wait_for_function("document.getElementById('hint-copy-status').textContent.length > 0", timeout=5000)
        self.assertIn("복사", friend.locator("#hint-copy-status").inner_text())

        giver = ctx.new_page()
        giver.goto(back, wait_until="networkidle")
        self.assertTrue(giver.locator(".hint-banner").is_visible())
        self.assertIn("떠보기 답이 도착했어요", giver.locator(".hint-banner").inner_text())
        self.assertEqual(giver.locator(".dir-chip.is-on").get_attribute("data-pick-q"), chosen_q)
        giver.locator("[data-clear-hint]").click()
        self.assertEqual(giver.locator(".hint-banner").count(), 0)

    # ---- core actions --------------------------------------------------
    def test_choose_persist_card_ics_share(self):
        ctx = self.ctx()
        ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=self.base.rstrip("/"))
        page = ctx.new_page()
        page.goto(self.base, wait_until="networkidle")
        page.locator("[data-choose]").first.click()
        page.wait_for_timeout(200)
        self.assertTrue(page.locator(".chosen-box").first.is_visible())
        chosen = page.locator("[data-choose][aria-pressed='true']").first.get_attribute("data-choose")

        page.reload(wait_until="networkidle")
        page.wait_for_timeout(200)
        self.assertEqual(page.locator("[data-choose][aria-pressed='true']").first.get_attribute("data-choose"), chosen)

        with page.expect_download() as dl:
            page.locator("#ics-btn").click()
        ics = Path(dl.value.path())
        text = ics.read_text(encoding="utf-8")
        self.assertEqual(text.count("BEGIN:VEVENT"), 5)
        self.assertIn("출처: GenRank.com", text)
        self.assertTrue(dl.value.suggested_filename.endswith(".ics"))

        with page.expect_download() as dl2:
            page.locator("#card-save").click()
        self.assertTrue(dl2.value.suggested_filename.endswith(".png"))
        self.assertIn("저장", page.locator("#card-status").inner_text())

        page.locator("#share-btn").click()
        page.wait_for_timeout(150)
        self.assertIn("복사", page.locator("#savestate").inner_text())

    # ---- error / empty states -----------------------------------------
    def test_past_far_and_bad_params(self):
        page = self.ctx().new_page()
        page.goto(self.base + "?rel=parents&date=2020-01-01", wait_until="networkidle")
        self.assertIn("지났어요", page.locator('[data-step="day"]').inner_text())
        self.assertTrue(page.locator("[data-nextyear]").is_visible())
        old = page.input_value("#date")
        page.locator("[data-nextyear]").click()
        page.wait_for_timeout(150)
        self.assertNotEqual(page.input_value("#date"), old)

        page.goto(self.base + "?rel=parents&date=2099-01-01", wait_until="networkidle")
        self.assertIn("1년 넘게", page.locator("#plan").inner_text())

        page.goto(self.base + "?rel=없는관계&date=not-a-date&hint=no-such-question", wait_until="networkidle")
        self.assertTrue(page.locator("#plan .dday").is_visible())
        self.assertTrue(page.locator('input[name="rel"][value="parents"]').is_checked())

    def test_offline_banner(self):
        ctx = self.ctx()
        page = ctx.new_page()
        page.goto(self.base, wait_until="networkidle")
        self.assertFalse(page.locator("#net-banner").is_visible())
        ctx.set_offline(True)
        page.wait_for_timeout(400)
        self.assertTrue(page.locator("#net-banner").is_visible())
        ctx.set_offline(False)
        page.wait_for_timeout(400)
        self.assertFalse(page.locator("#net-banner").is_visible())

    def test_storage_blocked_banner(self):
        ctx = self.ctx()
        ctx.add_init_script("Storage.prototype.setItem = function(){ throw new Error('blocked'); };")
        page = ctx.new_page()
        page.goto(self.base, wait_until="networkidle")
        self.assertTrue(page.locator("#store-banner").is_visible())
        page.locator("[data-choose]").first.click()
        page.wait_for_timeout(150)
        self.assertIn("이번 화면에서만", page.locator("#savestate").inner_text())

    def test_broken_dataset_shows_error_banner(self):
        ctx = self.ctx()
        html = (Path(self.site_dir) / "index.html").read_text(encoding="utf-8")
        broken = re.sub(r'(<script id="dataset" type="application/json">).*?(</script>)', r"\1{broken\2", html, count=1, flags=re.S)

        def handler(route):
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=broken)

        ctx.route(self.base + "?*", handler)
        page = ctx.new_page()
        page.goto(self.base + "?rel=parents", wait_until="networkidle")
        self.assertTrue(page.locator("#data-error").is_visible())
        # the server-rendered content is still there
        self.assertIn("이번 주 AI가 선물 질문에서 부른 이름", page.locator("main").inner_text())

    def test_hint_page_without_params_and_unknown_relation(self):
        page = self.ctx().new_page()
        page.goto(self.base + "hint/", wait_until="networkidle")
        self.assertGreaterEqual(page.locator(".hint-opt").count(), 1)
        page.goto(self.base + "hint/?rel=없는관계", wait_until="networkidle")
        self.assertGreaterEqual(page.locator(".hint-opt").count(), 1)


if __name__ == "__main__":
    unittest.main()
