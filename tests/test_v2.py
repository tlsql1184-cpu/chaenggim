"""v2 검증: 떠보기 카드·두 갈래 후보·주별 비교·합의 분석·빈 결과/오류 상태.

    python3 -m unittest discover -s tests -v
"""
import copy
import datetime as dt
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import assemble as asm  # noqa: E402
import build_site  # noqa: E402
import fetch_data  # noqa: E402
import genrank_api  # noqa: E402

FIXTURE = json.loads((ROOT / "data" / "fixture" / "dataset.json").read_text(encoding="utf-8"))
REAL_PATH = ROOT / "data" / "dataset.json"
TODAY = dt.date(2027, 1, 1)


def build(dataset, **kw):
    tmp = Path(tempfile.mkdtemp(prefix="chaenggim-v2-"))
    b = build_site.Builder(dataset, tmp, TODAY, **kw)
    b.build()
    return tmp, b


class V2PagesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site, cls.builder = build(FIXTURE, site_url="https://example.github.io/chaenggim")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.site, ignore_errors=True)

    def read(self, *parts):
        return (self.site.joinpath(*parts)).read_text(encoding="utf-8")

    def test_hint_and_analysis_pages_exist_and_are_indexed(self):
        self.assertTrue((self.site / "hint" / "index.html").exists())
        self.assertTrue((self.site / "analysis" / "index.html").exists())
        xml = self.read("sitemap.xml")
        self.assertIn("/chaenggim/hint/", xml)
        self.assertIn("/chaenggim/analysis/", xml)
        self.assertIn("출처: GenRank.com", self.read("hint", "index.html"))
        self.assertNotIn("noindex", self.read("hint", "index.html"))

    def test_hint_page_hides_brand_and_ai_names(self):
        html = self.read("hint", "index.html")
        self.assertIn('id="hint-data"', html)
        m = re.search(r'<script id="hint-data" type="application/json">(.*?)</script>', html, re.S)
        data = json.loads(m.group(1).replace("<\\/", "</"))
        self.assertIn("relations", data)
        self.assertTrue(any(r["slots"] for r in data["relations"].values()))
        for r in data["relations"].values():
            for slot in r["slots"]:
                self.assertIn(slot["slug"], FIXTURE["questions"])
                self.assertTrue(slot["phrase"])
        # no brand / AI names visible on the blind card
        visible = re.sub(r"<script.*?</script>", "", html, flags=re.S)
        for b in FIXTURE["brands"].values():
            self.assertNotIn(b["name"], visible)
        for s in FIXTURE["surfaces"]:
            self.assertNotIn(s["name"], visible)

    def test_analysis_page_has_tables(self):
        html = self.read("analysis", "index.html")
        self.assertIn("자카드", html)
        self.assertIn("질문별 합의도", html)
        self.assertIn("지난 주와 이번 주", html)
        for s in FIXTURE["surfaces"]:
            self.assertIn(s["name"], html)
        self.assertIn("data-table", html)
        self.assertNotIn("Traceback", html)

    def test_index_has_v2_sections(self):
        html = self.read("index.html")
        for word in ("떠보기", "안전빵", "히든픽", "이번 주 AI가 새로 갈아탄 선물",
                     "AI 6곳은 얼마나 같이 고르나", "순위표로는 안 보이는 것"):
            self.assertIn(word, html, word)
        self.assertIn('id="net-banner"', html)
        self.assertIn('id="store-banner"', html)
        self.assertIn('id="data-error"', html)
        self.assertIn("<noscript>", html)
        self.assertIn("hint/?rel=parents", html)

    def test_question_page_has_v2_sections(self):
        html = self.read("q", "fixture-parents-gift", "index.html")
        for word in ("두 갈래로 보기", "지난 주와 비교", "4주 흐름", "이 질문에서 어떻게 갈렸나", "이번 주 새로"):
            self.assertIn(word, html, word)
        self.assertIn("지난 주 2곳", html)  # up/down badge or prev comparison text
        # four-week series table lists older week
        self.assertIn("2026-12-20", html)

    def test_embedded_dataset_has_history_and_blind(self):
        html = self.read("index.html")
        m = re.search(r'<script id="dataset" type="application/json">(.*?)</script>', html, re.S)
        data = json.loads(m.group(1).replace("<\\/", "</"))
        self.assertIn("blind", data)
        q = data["questions"]["fixture-parents-gift"]
        self.assertIn("history", q)
        self.assertTrue(q["history"]["series"])
        self.assertIn("weekly", data["analysis"])
        self.assertGreater(data["analysis"]["totals"]["unique_names"], 0)

    def test_css_flags_empty_state_and_no_gradient(self):
        css = self.read("assets", "style.css")
        self.assertIn(".empty-state", css)
        self.assertIn(".state-banner", css)
        self.assertNotIn("gradient", css)
        self.assertNotIn("backdrop-filter", css)
        js = self.read("assets", "app.js")
        for word in ("조건에 맞는 후보가 없어요", "단 한 곳만 부른 이름이 없어요", "아직 AI가 이 질문에서 부른 이름이 없어요",
                     "net-banner", "store-banner", "data-error"):
            self.assertIn(word, js, word)
        self.assertIn("화면 데이터를 읽지 못했어요", self.read("index.html"))
        hint_js = self.read("assets", "hint.js")
        self.assertIn("hint", hint_js)
        self.assertNotIn("fetch(", js)
        self.assertNotIn("fetch(", hint_js)


class FallbackAndEmptyTest(unittest.TestCase):
    def test_fallback_notice_banner_on_every_page(self):
        ds = copy.deepcopy(FIXTURE)
        ds["fallback_notice"] = "이번 주 새 측정을 받지 못해 지난 주 데이터로 보여 드려요."
        site, _ = build(ds)
        try:
            pages = list(site.rglob("*.html"))
            self.assertGreater(len(pages), 10)
            for p in pages:
                self.assertIn("지난 측정으로 보여 드려요", p.read_text(encoding="utf-8"), p.name)
        finally:
            shutil.rmtree(site, ignore_errors=True)

    def test_empty_dataset_still_builds_with_visible_message(self):
        ds = copy.deepcopy(FIXTURE)
        ds["questions"] = {}
        ds["categories"] = {}
        ds["brands"] = {}
        ds["relations"] = [dict(r, question_slugs=[]) for r in ds["relations"]]
        ds["analysis"] = {}
        site, b = build(ds)
        try:
            self.assertTrue((site / "index.html").exists())
            html = (site / "index.html").read_text(encoding="utf-8")
            self.assertIn("아직 질문 데이터가 없습니다", html)
            self.assertIn("선물 질문 데이터가 아직 없습니다", html)
            analysis = (site / "analysis" / "index.html").read_text(encoding="utf-8")
            self.assertIn("아직 계산할 질문 데이터가 없어요", analysis)
            for p in site.rglob("*.html"):
                self.assertIn("출처: GenRank.com", p.read_text(encoding="utf-8"), p.name)
        finally:
            shutil.rmtree(site, ignore_errors=True)

    def test_question_with_empty_tally_builds_with_empty_state(self):
        ds = copy.deepcopy(FIXTURE)
        q = ds["questions"]["fixture-parents-gift"]
        q["tally"] = []
        q["insight"] = {"total_brands": 0, "surfaces_total": 6, "all_surfaces": 0, "majority": 0,
                        "single_surface": 0, "multi_surface": 0, "hidden_picks": 0}
        for s in q.get("surfaces", []):
            s["status"] = "failed" if s["status"] == "ok" else s["status"]
            s["named"] = []
        ds["analysis"] = {}
        site, _ = build(ds)
        try:
            html = (site / "q" / "fixture-parents-gift" / "index.html").read_text(encoding="utf-8")
            self.assertIn("이번 주 답변에는 이름이 없었어요", html)
            self.assertIn("이 질문에는 아직 AI가 부른 이름이 없어요", html)
            self.assertIn("호출 실패", html)
            self.assertIn("출처: GenRank.com", html)
        finally:
            shutil.rmtree(site, ignore_errors=True)

    def test_unmeasured_history_question_shows_first_measured(self):
        ds = copy.deepcopy(FIXTURE)
        q = ds["questions"]["fixture-parents-gift"]
        q["history"] = {"weeks": [q["week_start"]], "series": [{"week_start": q["week_start"], "total_brands": 6,
                         "multi_surface": 5, "single_surface": 1, "all_surfaces": 1, "top": []}],
                        "prev_week": None, "diff": None, "first_measured": True}
        site, _ = build(ds)
        try:
            html = (site / "q" / "fixture-parents-gift" / "index.html").read_text(encoding="utf-8")
            self.assertIn("이번 주에 처음 측정됐어요", html)
            self.assertIn("지난 주 비교 없음", (site / "analysis" / "index.html").read_text(encoding="utf-8"))
        finally:
            shutil.rmtree(site, ignore_errors=True)


class AssembleV2Test(unittest.TestCase):
    def _q(self, answers, week="2026-12-27", models=("m0", "m1", "m2"), cells=None):
        responses = []
        ids = {}
        for mi, mid in enumerate(models):
            ents = []
            for r, (eid, name) in enumerate(answers[mi], start=1):
                ids[eid] = name
                ents.append({"id": eid, "slug": name.lower(), "name": name, "rank": r})
            responses.append({"model_id": mid, "status": "ok", "entities": ents, "citations": []})
        raw = {"question": {"slug": "q1", "text": "부모님 선물 추천", "status": "active", "intent": "best",
                            "topic": "선물", "categories": []},
               "week_start": week, "methodology_version": "v7.3",
               "models": [{"model_id": m, "name": m.upper(), "provider": "x"} for m in models],
               "responses": responses}
        if cells is not None:
            raw["cells_4w"] = {"from_week": "2026-12-06", "to_week": week, "cells": cells}
        return raw

    def test_hidden_pick_and_multi_surface_counts(self):
        q = asm.build_question(self._q([
            [("e1", "A"), ("e2", "B")],
            [("e1", "A"), ("e3", "C")],
            [("e4", "D"), ("e2", "B")],
        ]))
        ins = q["insight"]
        self.assertEqual(ins["total_brands"], 4)
        self.assertEqual(ins["single_surface"], 2)  # C and D
        self.assertEqual(ins["multi_surface"], 2)
        # D is single-surface AND rank 1 for m2 -> a hidden pick
        self.assertEqual(ins["hidden_picks"], 1)
        t = {x["name"]: x for x in q["tally"]}
        self.assertEqual(t["A"]["surface_count"], 2)
        self.assertEqual(t["D"]["best_rank"], 1)

    def test_panel4w_steady_once_and_gone(self):
        cells = [
            {"entity_id": "e1", "model_id": "m0", "trials": 4, "mentions": 4, "mean_rank": 1.2},
            {"entity_id": "e2", "model_id": "m1", "trials": 4, "mentions": 1, "mean_rank": 3.0},
            {"entity_id": "e9", "model_id": "m0", "trials": 4, "mentions": 2, "mean_rank": 2.0},
        ]
        raw = self._q([[("e1", "A"), ("e2", "B")], [("e1", "A")], [("e1", "A")]], cells=cells)
        q = asm.build_question(raw)
        p = q["panel4w"]
        self.assertEqual(p["trials"], 4)
        self.assertEqual(p["entities"], 3)
        self.assertEqual(p["steady_entities"], 1)   # e1 mentioned in 4 of 4 by m0
        self.assertEqual(p["once_entities"], 1)     # e2 total mentions 1
        self.assertEqual(p["gone_entities"], 1)     # e9 not in this week's tally
        t = {x["name"]: x for x in q["tally"]}
        self.assertTrue(t["A"]["is_steady"])
        self.assertTrue(t["B"]["is_new_4w"])
        self.assertFalse(t["A"]["is_new_4w"])

    def test_attach_history_new_dropped_up_down(self):
        cur = asm.build_question(self._q([[("e1", "A"), ("e2", "B")], [("e1", "A"), ("e2", "B")], [("e1", "A"), ("e3", "C")]]))
        prev = asm.build_question(self._q([[("e1", "A"), ("e2", "B")], [("e4", "X")], [("e1", "A")]], week="2026-12-20"))
        cur["surfaces"] = cur["surfaces"]
        qs = {"q1": cur}
        asm.attach_history(qs, {"q1": [asm.summarize_week(prev)]}, ["2026-12-20"])
        d = qs["q1"]["history"]["diff"]
        self.assertEqual(d["prev_week"], "2026-12-20")
        new_names = {x["name"] for x in d["new"]}
        dropped = {x["name"] for x in d["dropped"]}
        self.assertEqual(new_names, {"C"})     # present now, absent before
        self.assertEqual(dropped, {"X"})
        up = {x["name"]: (x["prev_surface_count"], x["surface_count"]) for x in d["up"]}
        self.assertEqual(up.get("B"), (1, 2))
        series = qs["q1"]["history"]["series"]
        self.assertEqual([w["week_start"] for w in series], ["2026-12-27", "2026-12-20"])
        t = {x["name"]: x for x in qs["q1"]["tally"]}
        self.assertTrue(t["C"]["is_new_week"])
        self.assertFalse(t["A"]["is_new_week"])
        self.assertEqual(t["B"]["prev_surface_count"], 1)
        self.assertFalse(qs["q1"]["history"]["first_measured"])
        # a question without any earlier week is flagged instead of crashing
        cur2 = asm.build_question(self._q([[("e1", "A")], [("e1", "A")], [("e1", "A")]]))
        asm.attach_history({"q2": cur2}, {}, ["2026-12-20"])
        self.assertTrue(cur2["history"]["first_measured"])
        self.assertIsNone(cur2["history"]["diff"])

    def test_cross_analysis_jaccard_and_solo(self):
        q1 = asm.build_question(self._q([[("e1", "A"), ("e2", "B")], [("e1", "A"), ("e2", "B")], [("e1", "A"), ("e3", "C")]]))
        q2 = asm.build_question(self._q([[("e9", "Z")], [("e9", "Z")], [("e9", "Z")]]))
        q2["slug"] = "q2"
        an = asm.cross_analysis({"q1": q1, "q2": q2},
                                [{"model_id": "m0", "name": "M0"}, {"model_id": "m1", "name": "M1"}, {"model_id": "m2", "name": "M2"}])
        self.assertEqual(an["totals"]["unique_names"], 4)  # A,B,C,Z
        self.assertEqual(an["totals"]["all_surfaces"], 2)  # A and Z called by all 3
        pw = {(p["a_name"], p["b_name"]): p for p in an["pairwise"]}
        p01 = pw[("M0", "M1")]
        self.assertEqual(p01["shared"], 3)   # (q1,A),(q1,B),(q2,Z)
        self.assertEqual(p01["union"], 3)
        self.assertEqual(p01["jaccard"], 1.0)
        p02 = pw[("M0", "M2")]
        self.assertEqual(p02["shared"], 2)   # (q1,A),(q2,Z)
        self.assertEqual(p02["union"], 4)    # + (q1,B),(q1,C)
        self.assertEqual(p02["jaccard"], 0.5)
        solo = {s["name"]: s for s in an["surfaces"]}
        self.assertEqual(solo["M2"]["pairs"], 3)   # M2: q1 A,C + q2 Z
        self.assertEqual(solo["M2"]["solo"], 1)    # only C


class FallbackDetectionTest(unittest.TestCase):
    def test_failed_sync_sets_notice(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            st = tmp / "sync_status.json"
            st.write_text(json.dumps({"ok": False, "failed_at": "2027-01-04T21:00:00Z", "message": "429 on /runs"}), encoding="utf-8")
            ds = {"generated_at": "2026-12-27T20:00:00Z"}
            note = build_site.detect_fallback_notice(ds, dt.date(2027, 1, 4), status_path=st)
            self.assertIn("실패", note)
            self.assertIn("429 on /runs", note)
            st.write_text(json.dumps({"ok": True}), encoding="utf-8")
            self.assertEqual(build_site.detect_fallback_notice(ds, dt.date(2027, 1, 4), status_path=st), "")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_stale_dataset_sets_notice(self):
        note = build_site.detect_fallback_notice({"generated_at": "2026-12-20T20:00:00Z"}, dt.date(2027, 1, 4),
                                                 status_path=Path(tempfile.mkdtemp()) / "none.json")
        self.assertIn("15일 전", note)
        fresh = build_site.detect_fallback_notice({"generated_at": "2027-01-01T04:00:00Z"}, dt.date(2027, 1, 4),
                                                  status_path=Path(tempfile.mkdtemp()) / "none.json")
        self.assertEqual(fresh, "")


class ClientResilienceTest(unittest.TestCase):
    def test_cache_only_without_entry_raises(self):
        c = genrank_api.GenRankClient(api_key="test-key", cache_dir=tempfile.mkdtemp())
        c.cache_only = True
        with self.assertRaises(genrank_api.GenRankError):
            c.get("/runs", {"language": "ko"})

    def test_corrupt_cache_is_ignored_and_refetched(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            c = genrank_api.GenRankClient(api_key="test-key", cache_dir=str(tmp), min_interval=0)
            c.cache_only = True
            target = tmp / "shared" / (genrank_api._slug_for("/runs", {"language": "ko", "scope": "national", "weeks": 4}) + ".json")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("{not-json", encoding="utf-8")
            with self.assertRaises(genrank_api.GenRankError):
                c.get("/runs", {"language": "ko", "scope": "national", "weeks": 4}, refresh=False)
            # with a live response the corrupt cache is replaced, not fatal
            c.cache_only = False
            body = {"runs": [{"week_start": "2026-12-27", "status": "completed"}]}
            with mock.patch.object(c, "_request", return_value=(200, {"ETag": "x"}, body)):
                out = c.get("/runs", {"language": "ko", "scope": "national", "weeks": 4}, refresh=False)
            self.assertEqual(out, body)
            self.assertIn("2026-12-27", target.read_text(encoding="utf-8"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_429_retries_then_succeeds(self):
        tmp = tempfile.mkdtemp()
        try:
            c = genrank_api.GenRankClient(api_key="test-key", cache_dir=tmp, min_interval=0, max_requests=5)
            calls = {"n": 0}

            def fake_request(path, params):
                calls["n"] += 1
                if calls["n"] == 1:
                    return 429, {"Retry-After": "1"}, {"retry_after_seconds": 1}
                if calls["n"] == 2:
                    return 503, {}, {}
                return 200, {}, {"ok": True}

            slept = []
            with mock.patch.object(c, "_request", side_effect=fake_request), \
                 mock.patch.object(genrank_api.time, "sleep", side_effect=lambda s: slept.append(s)):
                out = c.get("/runs", {"language": "ko"})
            self.assertEqual(out, {"ok": True})
            self.assertEqual(calls["n"], 3)
            self.assertEqual(len(slept), 2)
            self.assertLessEqual(slept[0], 95)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_500_exhausts_retries_and_raises_genrank_error(self):
        tmp = tempfile.mkdtemp()
        try:
            c = genrank_api.GenRankClient(api_key="test-key", cache_dir=tmp, min_interval=0, max_requests=10)
            with mock.patch.object(c, "_request", return_value=(500, {}, {"error": "boom"})), \
                 mock.patch.object(genrank_api.time, "sleep", return_value=None):
                with self.assertRaises(genrank_api.GenRankError) as cm:
                    c.get("/questions/x/results", {"language": "ko"})
            self.assertEqual(cm.exception.status, 500)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_request_budget_stops_before_network(self):
        c = genrank_api.GenRankClient(api_key="test-key", cache_dir=tempfile.mkdtemp(), min_interval=0, max_requests=0)
        with self.assertRaises(genrank_api.GenRankError):
            c.get("/runs", {"language": "ko"})

    def test_completed_weeks_falls_back_when_runs_fails(self):
        class FakeClient:
            def get(self, *a, **k):
                raise genrank_api.GenRankError("429 on /runs", status=429)
        with mock.patch.object(fetch_data, "PROBE", Path(tempfile.mkdtemp()) / "probe.json"):
            weeks = fetch_data.completed_weeks(FakeClient(), {"week_start": "2026-12-27"})
        self.assertEqual(weeks, ["2026-12-27"])

    def test_sync_skips_question_errors_and_still_writes_dataset(self):
        """A failing question/week is skipped with a warning; the rest still build."""
        tmp = Path(tempfile.mkdtemp())
        try:
            probe = {"week_start": "2026-12-27", "completed_weeks": ["2026-12-27", "2026-12-20"],
                     "methodology_version": "7.3",
                     "surfaces": [{"model_id": f"m{i}", "name": f"AI{i}", "provider": "x", "weight": 0.1} for i in range(6)],
                     "categories_checked": [], "candidates": [],
                     "questions": [{"slug": "ok-q", "text": "부모님 선물 추천", "intent": "best", "category": "c",
                                    "category_name": "선물", "hits": ["선물"], "weeks_measured": 2, "gate": None},
                                   {"slug": "bad-q", "text": "친구 선물 추천", "intent": "best", "category": "c",
                                    "category_name": "선물", "hits": ["선물"], "weeks_measured": 2, "gate": None}]}

            def raw(slug, week):
                answers = [["A", "B"], ["A", "C"], ["A"], ["B"], ["A", "C"], ["A"]]
                return {"question": {"slug": slug, "text": slug + " 선물 추천", "status": "active", "intent": "best",
                                     "topic": "선물", "categories": ["cat1"]},
                        "week_start": week, "methodology_version": "7.3",
                        "models": [{"model_id": f"m{i}", "name": f"AI{i}", "provider": "x"} for i in range(6)],
                        "responses": [{"model_id": f"m{i}", "status": "ok",
                                       "entities": [{"id": n, "slug": n.lower(), "name": n, "rank": r + 1}
                                                    for r, n in enumerate(ans)], "citations": []}
                                      for i, ans in enumerate(answers)],
                        "cells_4w": {"from_week": "2026-12-06", "to_week": week,
                                     "cells": [{"entity_id": "A", "model_id": "m0", "trials": 4, "mentions": 4}]}}

            class FakeClient:
                requests_made = 0
                limits = {}

                def __init__(self, *a, **k):
                    pass

                def question_results(self, slug, week=None):
                    if slug == "bad-q":
                        raise genrank_api.GenRankError("503 on results", status=503)
                    return raw(slug, week or "2026-12-27")

                def entity_overview(self, eid, refresh=True):
                    raise genrank_api.GenRankError("404")

                def category_rankings(self, key, week=None, limit=10):
                    return {"category": {"key": key, "name_ko": "선물"}, "rankings": [], "total": 0}

            out_probe = tmp / "probe.json"
            out_probe.write_text(json.dumps(probe, ensure_ascii=False), encoding="utf-8")
            out_dataset = tmp / "dataset.json"
            args = mock.Mock(interval=0.0, max_requests=100, category_questions=1, discover=False, week=None)

            with mock.patch.object(fetch_data, "PROBE", out_probe), \
                 mock.patch.object(fetch_data, "DATASET", out_dataset), \
                 mock.patch.object(fetch_data, "CACHE", tmp / "cache"), \
                 mock.patch.object(fetch_data, "GenRankClient", FakeClient), \
                 redirect_stdout(io.StringIO()), mock.patch("sys.stderr", io.StringIO()):
                fetch_data.cmd_sync(args)
            ds = json.loads(out_dataset.read_text(encoding="utf-8"))
            self.assertEqual(list(ds["questions"].keys()), ["ok-q"])
            self.assertEqual(ds["schema"], 2)
            self.assertIn("analysis", ds)
            h = ds["questions"]["ok-q"]["history"]
            self.assertEqual(h["weeks"], ["2026-12-27", "2026-12-20"])
            self.assertIsNotNone(h["diff"])
            self.assertEqual(h["diff"]["new_count"] + h["diff"]["dropped_count"], 0)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


@unittest.skipUnless(REAL_PATH.exists(), "실데이터 data/dataset.json 없음 (sync 후 실행)")
class RealDatasetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds = json.loads(REAL_PATH.read_text(encoding="utf-8"))

    def test_real_dataset_shape(self):
        ds = self.ds
        self.assertEqual(ds["schema"], 2)
        self.assertEqual(len(ds["questions"]), 24)
        a = ds["analysis"]
        self.assertGreaterEqual(a["totals"]["unique_names"], 700)
        self.assertGreaterEqual(a["weekly"]["new_total"], 1)
        self.assertGreaterEqual(a["weekly"]["steady_4w"], 1)
        self.assertEqual(len(a["surfaces"]), 6)
        self.assertEqual(len(a["pairwise"]), 15)
        for p in a["pairwise"]:
            self.assertGreaterEqual(p["jaccard"], 0.0)
            self.assertLessEqual(p["jaccard"], 1.0)
        for slug, q in ds["questions"].items():
            self.assertIn("panel4w", q)
            self.assertIn("history", q)
            self.assertGreaterEqual(len(q["history"]["series"]), 1, slug)

    def test_real_blind_choices_cover_every_relation(self):
        cfg = json.loads((ROOT / "config" / "sources.json").read_text(encoding="utf-8"))
        blind = cfg["blind_choices"]
        for r in self.ds["relations"]:
            self.assertTrue(r["question_slugs"], r["key"])
            for slug in r["question_slugs"]:
                self.assertIn(slug, blind, slug)
        # blind phrases never contain a brand name or an AI name
        brands = [b["name"] for b in self.ds["brands"].values()]
        surfaces = [s["name"] for s in self.ds["surfaces"]]
        for slug, phrase in blind.items():
            for b in brands:
                if len(b) >= 2:
                    self.assertNotIn(b, phrase, (slug, b))
            for s in surfaces:
                self.assertNotIn(s, phrase, (slug, s))

    def test_readme_example_urls_exist_in_build(self):
        import re as _re
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        base = "https://tlsql1184-cpu.github.io/chaenggim/"
        urls = sorted({u.rstrip("*") for u in _re.findall(r"https://tlsql1184-cpu\.github\.io/chaenggim/[^\s)\]`\"<]*", readme)})
        self.assertGreater(len(urls), 5)
        site, _ = build(self.ds, site_url=base.rstrip("/"))
        try:
            for u in urls:
                path = u.split("#")[0].split("?")[0][len(base):]
                if path.endswith((".xml", ".txt")) or path.startswith("assets/"):
                    self.assertTrue((site / path).exists(), u)
                    continue
                target = site / path / "index.html" if path == "" or path.endswith("/") else site / path
                self.assertTrue(target.exists(), f"README의 예시 주소가 빌드에 없음: {u}")
            for img in _re.findall(r'src="(docs/screens/[^"]+)"', readme):
                self.assertTrue((ROOT / img).exists(), img)
        finally:
            shutil.rmtree(site, ignore_errors=True)

    def test_real_build_has_v2_sections_and_no_secrets(self):
        site, b = build(self.ds, site_url="https://tlsql1184-cpu.github.io/chaenggim")
        try:
            idx = (site / "index.html").read_text(encoding="utf-8")
            self.assertIn("이번 주 AI가 새로 갈아탄 선물", idx)
            self.assertIn("설화수", idx)
            self.assertIn("Hermès", idx)
            self.assertNotIn("샘플 데이터 미리보기", idx)
            hint = (site / "hint" / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("몬테스", re.sub(r"<script.*?</script>", "", hint, flags=re.S))
            for p in site.rglob("*"):
                if p.is_file() and p.suffix in (".html", ".js", ".css", ".json", ".xml", ".txt"):
                    self.assertNotIn("grk_", p.read_text(encoding="utf-8", errors="ignore"), str(p))
            self.assertGreaterEqual(len(b.pages), 116)
        finally:
            shutil.rmtree(site, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
