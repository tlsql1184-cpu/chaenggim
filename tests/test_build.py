"""검증: 빌드 산출물의 불변식(메타·출처·링크·키 비노출·정적 렌더)을 확인한다.

    python3 -m unittest discover -s tests -v
"""
import datetime as dt
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import assemble as asm  # noqa: E402
import build_site  # noqa: E402

FIXTURE = json.loads((ROOT / "data" / "fixture" / "dataset.json").read_text(encoding="utf-8"))
TODAY = dt.date(2027, 1, 1)


def build(dataset, **kw):
    tmp = Path(tempfile.mkdtemp(prefix="chaenggim-test-"))
    b = build_site.Builder(dataset, tmp, TODAY, **kw)
    b.build()
    return tmp, b


def all_html(site):
    return sorted(site.rglob("*.html"))


def strip_tags(s):
    return re.sub(r"<[^>]+>", " ", s)


class BuiltSiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site, cls.builder = build(FIXTURE, site_url="https://example.github.io/chaenggim")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.site, ignore_errors=True)

    # ---- 구조 ----------------------------------------------------------
    def test_required_pages_exist(self):
        self.assertTrue((self.site / "index.html").exists())
        self.assertTrue((self.site / "how" / "index.html").exists())
        self.assertTrue((self.site / "404.html").exists())
        self.assertTrue((self.site / "robots.txt").exists())
        self.assertTrue((self.site / "sitemap.xml").exists())
        for slug in FIXTURE["questions"]:
            self.assertTrue((self.site / "q" / slug / "index.html").exists(), slug)
        for key in FIXTURE["categories"]:
            self.assertTrue((self.site / "c" / key / "index.html").exists(), key)
        for slug in FIXTURE["brands"]:
            self.assertTrue((self.site / "b" / slug / "index.html").exists(), slug)

    def test_no_secrets_or_runtime_api(self):
        for p in self.site.rglob("*"):
            if p.is_file() and p.suffix in (".html", ".js", ".css", ".json", ".txt", ".xml", ".md"):
                text = p.read_text(encoding="utf-8", errors="ignore")
                self.assertNotIn("grk_", text, f"API key pattern in {p}")
        js = (self.site / "assets" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("/api/v2", js)
        self.assertNotIn("fetch(", js)
        for p in self.site.rglob("*.html"):
            self.assertNotRegex(p.read_text(encoding="utf-8"), r"<script[^>]+src=\"https?://")

    def test_robots_allows_indexing(self):
        robots = (self.site / "robots.txt").read_text(encoding="utf-8")
        self.assertIn("Allow: /", robots)
        self.assertNotIn("Disallow", robots)
        self.assertIn("Sitemap: https://example.github.io/chaenggim/sitemap.xml", robots)

    def test_sitemap_lists_every_page(self):
        xml = (self.site / "sitemap.xml").read_text(encoding="utf-8")
        locs = re.findall(r"<loc>([^<]+)</loc>", xml)
        self.assertEqual(len(locs), len(self.builder.pages))
        self.assertIn("https://example.github.io/chaenggim/", locs)
        self.assertIn("https://example.github.io/chaenggim/q/fixture-parents-gift/", locs)

    # ---- 메타·출처 -----------------------------------------------------
    def test_every_page_has_meta_and_attribution(self):
        for p in all_html(self.site):
            html = p.read_text(encoding="utf-8")
            self.assertIn('<html lang="ko">', html, p.name)
            self.assertRegex(html, r"<title>[^<]{6,}</title>", p.name)
            self.assertRegex(html, r'<meta name="description" content="[^"]{20,}">', p.name)
            self.assertRegex(html, r'<meta property="og:image" content="[^"]+\.png">', p.name)
            self.assertIn('name="twitter:card" content="summary_large_image"', html)
            self.assertNotIn("noindex", html, p.name)
            self.assertIn("출처: GenRank.com", html, p.name)
        # og images actually exist
        for p in all_html(self.site):
            m = re.search(r'<meta property="og:image" content="(https://example\.github\.io/chaenggim/)?([^"]+)"', p.read_text(encoding="utf-8"))
            self.assertIsNotNone(m, p.name)
            self.assertTrue((self.site / m.group(2)).exists(), m.group(2))

    def test_titles_and_descriptions_differ_between_pages(self):
        titles = {}
        for p in all_html(self.site):
            if p.name != "index.html" and p.parent == self.site:
                continue
            if p.name == "index.html" or p.parent.name not in ("how",):
                html = p.read_text(encoding="utf-8")
                m = re.search(r"<title>([^<]+)</title>", html)
                titles.setdefault(m.group(1), []).append(str(p.relative_to(self.site)))
        for t, pages in titles.items():
            self.assertEqual(len(pages), 1, f"duplicate title {t}: {pages}")

    def test_question_page_has_data_and_links(self):
        slug = "fixture-parents-gift"
        html = (self.site / "q" / slug / "index.html").read_text(encoding="utf-8")
        q = FIXTURE["questions"][slug]
        self.assertIn(q["text"], html)
        self.assertIn("2026-53주", html)
        for t in q["tally"][:4]:
            self.assertIn(t["name"], html)
            self.assertIn(f"AI 6곳 중 {t['surface_count']}곳", html)
        self.assertIn("GenRank.com의 이 질문 페이지", html)
        self.assertIn("GET /questions/" + slug + "/results", html)
        self.assertIn("답변 6개 가운데 6개에서 이름이 나왔습니다", html)
        self.assertIn('href="../../?rel=parents"', html)

    def test_question_page_empty_and_failed_answers_are_shown(self):
        html = (self.site / "q" / "fixture-mother-birthday" / "index.html").read_text(encoding="utf-8")
        self.assertIn("호출 실패", html)
        self.assertIn("빈 답변", html)
        self.assertIn("답변 6개 가운데 4개에서 이름이 나왔습니다", html)

    def test_category_page_lists_top_and_prev(self):
        html = (self.site / "c" / "fixture-gift-sets" / "index.html").read_text(encoding="utf-8")
        for row in FIXTURE["categories"]["fixture-gift-sets"]["top"]:
            self.assertIn(row["name"], html)
        self.assertIn("GenRank.com의 이 카테고리 페이지", html)
        self.assertIn("GET /categories/fixture-gift-sets/rankings", html)

    def test_brand_page_lists_questions(self):
        html = (self.site / "b" / "fixture-jeongdam-redginseng" / "index.html").read_text(encoding="utf-8")
        self.assertIn("정담홍삼", html)
        self.assertIn("fixture-parents-gift", html)
        self.assertIn("공식 홈페이지 열기", html)
        self.assertIn("https://example.com/jeongdam", html)

    def test_internal_links_resolve(self):
        href_re = re.compile(r'(?:href|src)="([^"]+)"')
        checked = 0
        for p in all_html(self.site):
            html = p.read_text(encoding="utf-8")
            for href in href_re.findall(html):
                href = href.strip()
                if href.startswith(("http://", "https://", "mailto:", "tel:", "data:", "#")):
                    continue
                raw = unquote(href.split("#")[0].split("?")[0])
                if raw == "":
                    continue
                if raw.startswith("/"):
                    rel = raw.lstrip("/")
                    if rel.startswith("chaenggim/"):
                        rel = rel[len("chaenggim/"):]
                    target = (self.site / rel)
                    if raw.endswith("/") or rel == "":
                        target = target / "index.html"
                    self.assertTrue(target.exists(), f"{p.relative_to(self.site)} -> {href}")
                    checked += 1
                    continue
                target = (p.parent / raw).resolve()
                if raw.endswith("/"):
                    target = target / "index.html"
                self.assertTrue(target.exists(), f"{p.relative_to(self.site)} -> {href}")
                checked += 1
        self.assertGreater(checked, 100)

    def test_index_embeds_dataset_for_script(self):
        html = (self.site / "index.html").read_text(encoding="utf-8")
        m = re.search(r'<script id="dataset" type="application/json">(.*?)</script>', html, re.S)
        self.assertIsNotNone(m)
        data = json.loads(m.group(1).replace("<\\/", "</"))
        self.assertEqual(data["week_label"], "2026-53주")
        self.assertEqual(len(data["relations"]), len(FIXTURE["relations"]))
        self.assertEqual(data["surfaces_total"], 6)
        for r in data["relations"]:
            self.assertTrue(r["question_slugs"] or r["fallback"], r["key"])

    def test_index_server_rendered_content(self):
        html = (self.site / "index.html").read_text(encoding="utf-8")
        self.assertIn("어머니 생신 D-21", html)
        self.assertIn("부모님 생신", html)
        self.assertIn("정담홍삼", html)          # first paint has real data
        self.assertIn("<html lang=\"ko\">", html)
        self.assertIn('href="q/fixture-parents-gift/"', html)

    def test_how_page_lists_endpoints(self):
        html = (self.site / "how" / "index.html").read_text(encoding="utf-8")
        for ep in ("/runs", "/models", "/categories", "/questions/{slug}/results",
                   "/entities/{id}/overview", "/categories/{key}/rankings"):
            self.assertIn(ep, html, ep)
        self.assertIn("출처: GenRank.com", html)
        self.assertIn("ai-usage.md", html)

    def test_fixture_banner_and_links(self):
        html = (self.site / "index.html").read_text(encoding="utf-8")
        self.assertIn("샘플 데이터 미리보기", html)
        # fixture genrank links must not point at invented slugs
        self.assertNotIn("/ko-kr/q/fixture-", html)
        self.assertNotIn("/ko-kr/e/fixture-", html)

    def test_design_avoids_common_ai_look(self):
        css = (self.site / "assets" / "style.css").read_text(encoding="utf-8")
        self.assertNotIn("gradient", css)
        self.assertNotIn("backdrop-filter", css)
        self.assertIn("@media (min-width:900px)", css)
        self.assertIn("min-height:44px", css)
        for word in ("한눈에", "인사이트", "스마트한"):
            self.assertNotIn(word, (self.site / "index.html").read_text(encoding="utf-8"))

    def test_og_image_size(self):
        try:
            from PIL import Image
        except Exception:
            self.skipTest("Pillow 없음")
        with Image.open(self.site / "og" / "home.png") as im:
            self.assertEqual(im.size, (1200, 630))


class RealDatasetVariantTest(unittest.TestCase):
    def test_non_fixture_build_has_no_sample_banner_and_uses_genrank_urls(self):
        ds = json.loads(json.dumps(FIXTURE))
        ds["is_fixture"] = False
        for q in ds["questions"].values():
            q["genrank_url"] = "https://www.genrank.com/ko-kr/q/" + q["slug"]
        for b in ds["brands"].values():
            b["genrank_url"] = "https://www.genrank.com/ko-kr/e/" + b["slug"]
        for c in ds["categories"].values():
            c["genrank_url"] = "https://www.genrank.com/ko-kr/c/" + c["key"]
        site, _ = build(ds)
        try:
            html = (site / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("샘플 데이터 미리보기", html)
            self.assertIn("https://www.genrank.com/ko-kr/q/fixture-parents-gift", html)
            self.assertIn("https://www.genrank.com/ko-kr/e/fixture-jeongdam-redginseng", html)
        finally:
            shutil.rmtree(site, ignore_errors=True)


class AssembleUnitTest(unittest.TestCase):
    def raw(self):
        models = [{"model_id": f"m{i}", "name": f"AI{i}", "provider": "x"} for i in range(6)]
        def resp(i, names, status="ok"):
            return {"model_id": f"m{i}", "status": status,
                    "entities": [{"id": n, "slug": n.lower(), "name": n, "rank": r + 1} for r, n in enumerate(names)],
                    "citations": [{"url": "https://a.example/x", "domain": "a.example", "type": "포털", "title": "t"}] if status == "ok" else []}
        responses = [resp(0, ["A", "B"]), resp(1, ["A"]), resp(2, ["A", "C"]), resp(3, ["B"]),
                     resp(4, [], "empty"), resp(5, [], "failed")]
        return {"question": {"slug": "q1", "text": "부모님 선물 추천", "status": "active", "intent": "best",
                             "topic": "선물", "categories": ["cat1"]},
                "week_start": "2026-12-27", "methodology_version": "v7.3", "models": models, "responses": responses}

    def test_tally_and_insight(self):
        q = asm.build_question(self.raw())
        t = {x["name"]: x for x in q["tally"]}
        self.assertEqual(t["A"]["surface_count"], 3)
        self.assertEqual(t["A"]["named_count"], 3)
        self.assertEqual(t["A"]["best_rank"], 1)
        self.assertAlmostEqual(t["A"]["mean_rank"], (1 + 1 + 1) / 3, places=1)
        self.assertEqual(t["B"]["surface_count"], 2)
        self.assertEqual(q["tally"][0]["name"], "A")
        self.assertEqual(q["answers_total"], 6)
        self.assertEqual(q["answers_ok"], 4)
        self.assertEqual(q["insight"]["total_brands"], 3)
        self.assertEqual(q["insight"]["all_surfaces"], 0)
        self.assertEqual(q["insight"]["single_surface"], 1)  # C
        self.assertEqual(q["cited_domains"][0]["domain"], "a.example")
        self.assertEqual(q["cited_domains"][0]["answers"], 4)

    def test_week_label(self):
        self.assertEqual(build_site.week_label(dt.date(2026, 12, 27)), "2026-53주")
        self.assertEqual(build_site.week_label(dt.date(2027, 1, 3)), "2027-01주")

    def test_relation_mapping_prefers_keyword_matches(self):
        qs = {
            "a": {"slug": "a", "text": "친구 생일 선물 추천", "tally": [{}]},
            "b": {"slug": "b", "text": "어머니 생신 선물 추천", "tally": [{}]},
            "c": {"slug": "c", "text": "요즘 인기 있는 선물", "tally": [{}, {}]},
        }
        cfg = json.loads((ROOT / "config" / "sources.json").read_text(encoding="utf-8"))["relations"]
        rels = {r["key"]: r for r in asm.relation_questions(cfg, qs)}
        self.assertEqual(rels["parents"]["question_slugs"], ["b"])
        self.assertEqual(rels["friend"]["question_slugs"], ["a"])
        self.assertEqual(rels["any"]["question_slugs"], ["c"])
        self.assertEqual(rels["partner"]["fallback"], "any")


if __name__ == "__main__":
    unittest.main()
