"""v3 검증: README 6KB급 압축(8KB 이하·첫 100줄 필수 항목) · 첫 화면 h1 2줄·떠보기 CTA ·
모든 페이지 출처 표기·noindex 0·비밀 키 0건.

    python3 -m unittest tests.test_v3 -v
"""
import datetime as dt
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_site  # noqa: E402

FIXTURE = json.loads((ROOT / "data" / "fixture" / "dataset.json").read_text(encoding="utf-8"))
REAL_PATH = ROOT / "data" / "dataset.json"
TODAY = dt.date(2027, 1, 1)


def build(dataset, **kw):
    tmp = Path(tempfile.mkdtemp(prefix="chaenggim-v3-"))
    b = build_site.Builder(dataset, tmp, TODAY, **kw)
    b.build()
    return tmp, b


class ReadmeV3Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / "README.md").read_bytes()
        cls.text = cls.raw.decode("utf-8")
        cls.lines = cls.text.splitlines()
        cls.head = "\n".join(cls.lines[:100])

    def test_readme_is_compressed_under_8kb(self):
        self.assertLessEqual(len(self.raw), 8 * 1024, f"README {len(self.raw)} bytes — 8KB 이하 필요")
        self.assertGreaterEqual(len(self.raw), 3000, "핵심 내용이 빠질 만큼 너무 작음")

    def test_first_100_lines_hold_every_required_item(self):
        h = self.head
        required = [
            # 한 줄 정의 + 떠보기 카드
            "눈치 안 채고 떠보기 카드", "/hint/", "4주", "합의도",
            # 실행 방법 (복붙 가능한 명령)
            "python3 -m venv", "pip install", "fetch_data.py", "build_site.py", "unittest",
            # GenRank API v2 경로 + 주간 자동 재빌드
            "/questions/{slug}/results", "/runs", "/models", "/entities/{id}/overview",
            ".github/workflows/deploy.yml", "0 21 * * 0", "06:00 KST", "GENRANK_API_KEY",
            # 핵심 실데이터 숫자
            "24개 질문", "775", "설화수", "Hermès", "0.26%", "706", "91%", "512", "484", "107",
            # 모바일 화면·디자인 명세(본문 텍스트)
            "390×844", "320×568", "44px", "Noto Serif KR", "Pretendard",
            "#F3EEE3", "#221D17", "#A3352A", "카드", "8종",
            # 테스트·검증 URL 표
            "https://tlsql1184-cpu.github.io/chaenggim/",
            "https://tlsql1184-cpu.github.io/chaenggim/hint/",
            "https://tlsql1184-cpu.github.io/chaenggim/analysis/",
            "https://tlsql1184-cpu.github.io/chaenggim/q/food-wine-best-wine-gift/",
            "https://tlsql1184-cpu.github.io/chaenggim/c/products-fashion-jewelry/",
            "https://tlsql1184-cpu.github.io/chaenggim/b/j-estina/",
            # 상세 문서 분리 링크
            "docs/screens/README.md", "docs/v2-changes.md",
        ]
        missing = [t for t in required if t not in h]
        self.assertEqual(missing, [], f"README 첫 100줄에 빠진 항목: {missing}")

    def test_readme_embeds_only_four_representative_images(self):
        imgs = re.findall(r'src="(docs/screens/[^"]+)"', self.text)
        self.assertEqual(len(imgs), 4, imgs)
        for img in imgs:
            self.assertTrue((ROOT / img).exists(), img)
        self.assertEqual(len(list((ROOT / "docs" / "screens").glob("*.png"))), 33)

    def test_detail_docs_exist_and_are_linked(self):
        for rel in ("docs/screens/README.md", "docs/v2-changes.md", "ai-usage.md"):
            self.assertTrue((ROOT / rel).exists(), rel)
            self.assertIn(rel, self.text)

    def test_readme_has_no_plaintext_api_key(self):
        self.assertNotIn("grk_", self.text)


@unittest.skipUnless(REAL_PATH.exists(), "실데이터 data/dataset.json 없음 (sync 후 실행)")
class FirstScreenV3Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds = json.loads(REAL_PATH.read_text(encoding="utf-8"))
        cls.site, cls.builder = build(cls.ds, site_url="https://tlsql1184-cpu.github.io/chaenggim",
                                      repo_url="https://github.com/tlsql1184-cpu/chaenggim")
        cls.index = (cls.site / "index.html").read_text(encoding="utf-8")
        m = re.search(r'<section class="hero">(.*?)</section>', cls.index, re.S)
        cls.hero = m.group(1) if m else ""

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.site, ignore_errors=True)

    def test_hero_is_two_line_h1_and_one_sentence_lede(self):
        self.assertTrue(self.hero, "hero 섹션 없음")
        h1 = re.search(r"<h1>(.*?)</h1>", self.hero, re.S).group(1)
        self.assertEqual(h1.count("<br>"), 1, h1)
        lines = [re.sub(r"<[^>]+>", "", x).strip() for x in h1.split("<br>")]
        self.assertEqual(len(lines), 2, lines)
        self.assertIn("어머니 생신 D-21", lines[0])
        self.assertTrue(all(lines), lines)
        lede = re.search(r'<p class="lede">(.*?)</p>', self.hero, re.S).group(1)
        lede_text = re.sub(r"<[^>]+>", "", lede).strip()
        self.assertEqual(lede_text.count("."), 1, lede_text)
        self.assertTrue(lede_text.endswith("."), lede_text)

    def test_hero_diet_drops_old_three_line_heading(self):
        self.assertNotIn("AI 6곳이 가장 많이 부른 선물부터 챙겨요", self.hero)
        self.assertNotIn("관계와 날짜를 넣으면 오늘 할 일을", self.hero)

    def test_hint_cta_leads_and_points_to_hint_card(self):
        m = re.search(r'<a[^>]*id="hero-hint"[^>]*>(.*?)</a>', self.hero, re.S)
        self.assertIsNotNone(m, "첫 화면 떠보기 CTA 버튼 없음")
        self.assertEqual(re.sub(r"<[^>]+>", "", m.group(1)).strip(), "브랜드 이름 없이 3초 만에 취향 떠보기")
        tag = m.group(0)
        self.assertIn('href="hint/?rel=parents', tag)
        self.assertIn("date=2027-01-22", tag)  # today(2027-01-01) + 21일
        self.assertIn("btn-accent", tag)
        # CTA comes before the date/relationship form in the document
        self.assertLess(self.index.index('id="hero-hint"'), self.index.index('id="plan-form"'))

    def test_plan_form_and_dday_flow_remain_below(self):
        self.assertIn('id="plan-form"', self.index)
        self.assertIn('id="plan"', self.index)
        self.assertIn("D-21", self.index)
        self.assertIn("떠보기 카드 만들기", self.index)
        self.assertIn("안전빵", self.index)
        self.assertIn("히든픽", self.index)

    def test_all_pages_have_source_mark_week_and_no_noindex(self):
        htmls = list(self.site.rglob("*.html"))
        self.assertGreaterEqual(len(htmls), 116)
        for p in htmls:
            text = p.read_text(encoding="utf-8")
            self.assertIn("출처: GenRank.com", text, str(p))
            self.assertIn(self.builder.week_label, text, str(p))
            self.assertNotIn("noindex", text, str(p))

    def test_no_plaintext_key_anywhere(self):
        for p in self.site.rglob("*"):
            if p.is_file() and p.suffix in (".html", ".js", ".css", ".json", ".xml", ".txt"):
                self.assertNotIn("grk_", p.read_text(encoding="utf-8", errors="ignore"), str(p))


if __name__ == "__main__":
    unittest.main()
