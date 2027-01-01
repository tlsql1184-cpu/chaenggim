#!/usr/bin/env python3
"""docs/screens/ 스크린샷을 실제 빌드 산출물(site/)에서 다시 찍는다.

    python3 scripts/build_site.py --site-url https://tlsql1184-cpu.github.io/chaenggim --repo-url https://github.com/tlsql1184-cpu/chaenggim
    python3 scripts/capture_screens.py            # docs/screens/ 갱신
    python3 scripts/capture_screens.py --url https://tlsql1184-cpu.github.io/chaenggim/   # 배포본에서 찍기

Playwright(Chromium)가 필요하다. 휴대폰 390×844 · 320×568 · 데스크톱 1280×900 뷰포트를 쓴다.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import shutil
import socketserver
import sys
import tempfile
import threading
from pathlib import Path

os.environ.setdefault(
    "LD_LIBRARY_PATH",
    "/workspace/.lo/root/usr/lib/x86_64-linux-gnu:/workspace/.cache/apt/sysroot/usr/lib/x86_64-linux-gnu",
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "screens"
sys.path.insert(0, str(ROOT / "scripts"))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(directory):
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(directory)))
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}/"


def shot(page, name, full=False):
    page.screenshot(path=str(OUT / name), full_page=full)
    print(" ", name)


def scroll_to(page, selector):
    page.locator(selector).first.scroll_into_view_if_needed()
    page.wait_for_timeout(250)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="", help="배포 URL (없으면 site/를 로컬 서버로 띄워 찍는다)")
    args = ap.parse_args()

    from playwright.sync_api import sync_playwright

    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.png"):
        old.unlink()

    httpd = None
    if args.url:
        base = args.url.rstrip("/") + "/"
    else:
        site = ROOT / "site"
        if not (site / "index.html").exists():
            raise SystemExit("site/ 가 없습니다. 먼저 scripts/build_site.py 를 실행하세요.")
        httpd, base = serve(site)

    # a temporary build with a fallback notice, for the "sync failed" banner screenshot
    fb_tmp = Path(tempfile.mkdtemp(prefix="chaenggim-fb-"))
    fb_httpd = fb_base = None
    try:
        import datetime as dt
        import build_site
        ds = json.loads((ROOT / "data" / "dataset.json").read_text(encoding="utf-8"))
        ds["fallback_notice"] = ("마지막 동기화(2027-01-04)가 실패해 마지막 성공 데이터(2027-01-01)로 보여 드려요. "
                                 "사유: 429 on /runs. 새 측정을 받으면 자동으로 다시 빌드됩니다.")
        build_site.Builder(ds, fb_tmp, dt.date(2027, 1, 4), site_url="https://tlsql1184-cpu.github.io/chaenggim").build()
        fb_httpd, fb_base = serve(fb_tmp)

        with sync_playwright() as p:
            b = p.chromium.launch(args=["--no-sandbox"])
            mob = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True,
                       has_touch=True, locale="ko-KR", timezone_id="Asia/Seoul", accept_downloads=True)

            # ---------- mobile 390×844 ----------
            ctx = b.new_context(**mob)
            page = ctx.new_page()
            page.goto(base, wait_until="networkidle")
            page.wait_for_timeout(400)
            shot(page, "01-home-mobile.png")
            page.locator("#plan").scroll_into_view_if_needed()
            page.wait_for_timeout(250)
            shot(page, "02-plan-mobile.png")
            scroll_to(page, '[data-step="pick"]')
            page.evaluate("window.scrollBy(0, 120)")
            page.wait_for_timeout(200)
            shot(page, "03-two-track-mobile.png")

            page.locator("#hint-open").click()
            page.wait_for_timeout(250)
            scroll_to(page, "#blind-panel")
            shot(page, "04-blind-card-panel-mobile.png")

            page.locator('[data-track="hidden"]').click()
            page.wait_for_timeout(150)
            scroll_to(page, ".track-row")
            shot(page, "05-hidden-track-mobile.png")

            page.locator('[data-track="safe"]').click()
            page.fill("#cand-search", "없는이름zzz")
            page.wait_for_timeout(200)
            scroll_to(page, ".cand-search")
            shot(page, "06-empty-search-mobile.png")
            page.locator("[data-reset-cand]").click()

            scroll_to(page, "#facts")
            shot(page, "07-discoveries-mobile.png")
            scroll_to(page, "#changes")
            shot(page, "08-weekly-changes-mobile.png")
            scroll_to(page, "#agreement")
            shot(page, "09-agreement-mobile.png")
            page.close()

            # hint card page
            hint_url = base + "hint/?rel=parents&to=" + "%EC%96%B4%EB%A8%B8%EB%8B%88" + "&date=2027-01-22"
            h = ctx.new_page()
            h.goto(hint_url, wait_until="networkidle")
            h.wait_for_timeout(300)
            shot(h, "10-hint-card-mobile.png")
            h.locator(".hint-opt").first.click()
            h.wait_for_timeout(250)
            shot(h, "11-hint-answer-mobile.png")
            back = h.locator("#hint-return").input_value()
            h.close()

            g = ctx.new_page()
            g.goto(back, wait_until="networkidle")
            g.wait_for_timeout(300)
            scroll_to(g, '[data-step="pick"]')
            shot(g, "12-hint-arrived-mobile.png")
            g.close()
            ctx.close()

            # ---------- 320×568 ----------
            ctx320 = b.new_context(viewport={"width": 320, "height": 568}, device_scale_factor=2, is_mobile=True,
                                   has_touch=True, locale="ko-KR", timezone_id="Asia/Seoul")
            p320 = ctx320.new_page()
            p320.goto(base, wait_until="networkidle")
            p320.wait_for_timeout(400)
            shot(p320, "13-home-320.png")
            scroll_to(p320, '[data-step="pick"]')
            shot(p320, "14-pick-320.png")
            ctx320.close()

            # ---------- question / category / analysis / how (mobile) ----------
            ctx = b.new_context(**mob)
            q = ctx.new_page()
            q.goto(base + "q/food-wine-best-wine-gift/", wait_until="networkidle")
            q.wait_for_timeout(300)
            shot(q, "15-question-mobile.png")
            scroll_to(q, ".callout.v2 >> nth=1")
            shot(q, "16-question-weekly-mobile.png")
            scroll_to(q, "text=4주 흐름")
            shot(q, "17-question-series-mobile.png")
            q.goto(base + "c/products-fashion-jewelry/", wait_until="networkidle")
            q.wait_for_timeout(250)
            shot(q, "18-category-mobile.png")
            q.goto(base + "analysis/", wait_until="networkidle")
            q.wait_for_timeout(300)
            shot(q, "19-analysis-mobile.png")
            scroll_to(q, "#surfaces")
            q.evaluate("window.scrollBy(0, 520)")
            q.wait_for_timeout(200)
            shot(q, "20-analysis-surfaces-mobile.png")
            q.goto(base + "how/", wait_until="networkidle")
            q.wait_for_timeout(250)
            shot(q, "21-how-mobile.png")
            ctx.close()

            # ---------- desktop 1280×900 ----------
            ctxd = b.new_context(viewport={"width": 1280, "height": 900}, locale="ko-KR", timezone_id="Asia/Seoul")
            d = ctxd.new_page()
            d.goto(base, wait_until="networkidle")
            d.wait_for_timeout(400)
            shot(d, "22-home-desktop.png")
            scroll_to(d, "#facts")
            shot(d, "23-facts-desktop.png")
            scroll_to(d, "#changes")
            shot(d, "24-changes-desktop.png")
            scroll_to(d, '[data-step="pick"]')
            d.locator('[data-track="hidden"]').click()
            d.wait_for_timeout(200)
            shot(d, "25-two-track-desktop.png")
            d.goto(base + "q/food-wine-best-wine-gift/", wait_until="networkidle")
            d.wait_for_timeout(300)
            shot(d, "26-question-desktop.png")
            d.goto(base + "analysis/", wait_until="networkidle")
            d.wait_for_timeout(300)
            shot(d, "27-analysis-desktop.png")
            ctxd.close()

            # ---------- visible error / empty states ----------
            # offline
            ctx = b.new_context(**mob)
            o = ctx.new_page()
            o.goto(base, wait_until="networkidle")
            ctx.set_offline(True)
            o.wait_for_timeout(500)
            shot(o, "28-state-offline-mobile.png")
            ctx.set_offline(False)
            ctx.close()
            # localStorage blocked
            ctx = b.new_context(**mob)
            ctx.add_init_script("Storage.prototype.setItem = function(){ throw new Error('blocked'); };")
            s = ctx.new_page()
            s.goto(base, wait_until="networkidle")
            s.wait_for_timeout(300)
            shot(s, "29-state-storage-blocked-mobile.png")
            ctx.close()
            # broken embedded dataset
            ctx = b.new_context(**mob)
            html = None
            if not args.url:
                html = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
            if html:
                import re
                broken = re.sub(r'(<script id="dataset" type="application/json">).*?(</script>)', r"\1{broken\2", html, count=1, flags=re.S)
                ctx.route(base + "?*", lambda route: route.fulfill(status=200, content_type="text/html; charset=utf-8", body=broken))
                e = ctx.new_page()
                e.goto(base + "?rel=parents", wait_until="networkidle")
                e.wait_for_timeout(300)
                shot(e, "30-state-data-error-mobile.png")
            ctx.close()
            # past date
            ctx = b.new_context(**mob)
            pd = ctx.new_page()
            pd.goto(base + "?rel=parents&date=2020-03-02", wait_until="networkidle")
            pd.wait_for_timeout(300)
            scroll_to(pd, '[data-step="day"]')
            shot(pd, "31-state-past-date-mobile.png")
            ctx.close()
            # hidden track with no single-AI pick (fallback note)
            ctx = b.new_context(**mob)
            hf = ctx.new_page()
            hf.goto(base + "?rel=partner&q=fashion-accessories-best-scarf-2", wait_until="networkidle")
            hf.locator('[data-track="hidden"]').click()
            hf.wait_for_timeout(200)
            scroll_to(hf, ".track-row")
            shot(hf, "32-state-hidden-fallback-mobile.png")
            ctx.close()
            # sync-failed fallback banner
            ctx = b.new_context(**mob)
            fb = ctx.new_page()
            fb.goto(fb_base, wait_until="networkidle")
            fb.wait_for_timeout(300)
            shot(fb, "33-state-fallback-banner-mobile.png")
            ctx.close()

            b.close()
    finally:
        if httpd:
            httpd.shutdown()
            httpd.server_close()
        if fb_httpd:
            fb_httpd.shutdown()
            fb_httpd.server_close()
        shutil.rmtree(fb_tmp, ignore_errors=True)
    print(f"wrote {len(list(OUT.glob('*.png')))} screens to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
