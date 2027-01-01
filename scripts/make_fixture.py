#!/usr/bin/env python3
"""Build data/fixture/dataset.json — sample data for developing without an API key.

Every brand, category key and domain in the fixture is invented. The site shows
a "샘플 데이터" banner whenever this dataset is used, and all GenRank links point
to the GenRank.com home page instead of invented addresses.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import assemble as asm  # noqa: E402

WEEK = "2026-12-27"
METHOD = "v7.3"

SURFACES = [
    {"model_id": "fixture/gpt", "name": "ChatGPT", "provider": "OpenAI", "weight": 0.2},
    {"model_id": "fixture/claude", "name": "Claude", "provider": "Anthropic", "weight": 0.2},
    {"model_id": "fixture/gemini", "name": "Gemini", "provider": "Google", "weight": 0.2},
    {"model_id": "fixture/naver-briefing", "name": "네이버 AI 브리핑", "provider": "NAVER", "weight": 0.15},
    {"model_id": "fixture/naver-tab", "name": "네이버 AI탭", "provider": "NAVER", "weight": 0.15},
    {"model_id": "fixture/google-aio", "name": "구글 AI 개요", "provider": "Google", "weight": 0.1},
]
SURFACE_IDS = [s["model_id"] for s in SURFACES]

BRANDS = {
    "fixture-jeongdam-redginseng": ("정담홍삼", "홍삼 선물세트", "https://example.com/jeongdam"),
    "fixture-dadam-bojagi": ("다담보자기", "보자기 포장", "https://example.com/dadam"),
    "fixture-dalbit-teahouse": ("달빛찻집", "차 선물세트", "https://example.com/dalbit"),
    "fixture-maeum-postcard": ("마음엽서", "엽서·편지지", "https://example.com/maeum"),
    "fixture-solsup-therapy": ("솔숲테라피", "리커버리 기기", "https://example.com/solsup"),
    "fixture-gaon-gallery": ("가온갤러리", "액자·아트 프린트", "https://example.com/gaon"),
    "fixture-onsaemiro-flower": ("온새미로꽃집", "꽃다발", "https://example.com/onsaemiro"),
    "fixture-goldentime-watch": ("골든타임워치", "손목시계", "https://example.com/goldentime"),
    "fixture-bamgoyang-candle": ("밤고양이양초", "캔들", "https://example.com/bamgoyang"),
    "fixture-chambit-wine": ("참빛와인", "와인", "https://example.com/chambit"),
    "fixture-byeolhaneul-scope": ("별하늘천체망원경", "천체망원경", "https://example.com/byeolhaneul"),
    "fixture-aisom-play": ("아이손놀이", "원목 장난감", "https://example.com/aisom"),
    "fixture-jongisae-craft": ("종이새공방", "종이 공예 키트", "https://example.com/jongisae"),
    "fixture-cheongsol-hangwa": ("청솔한과", "전통과자", "https://example.com/cheongsol"),
    "fixture-nalgae-bookshop": ("날개책방", "그림책", "https://example.com/nalgae"),
    "fixture-ongi-sleep": ("온기수면", "수면 용품", "https://example.com/ongi"),
}
BRAND_IDS = {slug: f"fixture-id-{i:02d}" for i, slug in enumerate(BRANDS)}
ID_TO_SLUG = {v: k for k, v in BRAND_IDS.items()}

# Each surface answer lists brand slugs in rank order (some answers are empty on purpose).
QUESTIONS = [
    {
        "slug": "fixture-parents-gift",
        "text": "부모님 선물로 인기 있는 브랜드 추천해 줘",
        "intent": "best",
        "categories": ["fixture-gift-sets", "fixture-redginseng"],
        "answers": [
            ["fixture-jeongdam-redginseng", "fixture-cheongsol-hangwa", "fixture-dalbit-teahouse"],
            ["fixture-jeongdam-redginseng", "fixture-dalbit-teahouse", "fixture-solsup-therapy"],
            ["fixture-jeongdam-redginseng", "fixture-cheongsol-hangwa", "fixture-dadam-bojagi"],
            ["fixture-dalbit-teahouse", "fixture-jeongdam-redginseng", "fixture-gaon-gallery"],
            ["fixture-jeongdam-redginseng", "fixture-dalbit-teahouse"],
            ["fixture-jeongdam-redginseng", "fixture-solsup-therapy", "fixture-cheongsol-hangwa", "fixture-dadam-bojagi"],
        ],
    },
    {
        "slug": "fixture-mother-birthday",
        "text": "어머니 생신 선물 추천해 줘",
        "intent": "best",
        "categories": ["fixture-gift-sets", "fixture-flower"],
        "answers": [
            ["fixture-onsaemiro-flower", "fixture-jeongdam-redginseng", "fixture-dalbit-teahouse"],
            ["fixture-jeongdam-redginseng", "fixture-dadam-bojagi", "fixture-onsaemiro-flower"],
            ["fixture-dalbit-teahouse", "fixture-onsaemiro-flower", "fixture-solsup-therapy"],
            ["fixture-jeongdam-redginseng", "fixture-dalbit-teahouse", "fixture-gaon-gallery"],
            [],
            [],
        ],
    },
    {
        "slug": "fixture-anniversary-gift",
        "text": "결혼기념일 선물 추천해 줘",
        "intent": "best",
        "categories": ["fixture-gift-sets", "fixture-jewelry"],
        "answers": [
            ["fixture-goldentime-watch", "fixture-chambit-wine", "fixture-bamgoyang-candle"],
            ["fixture-goldentime-watch", "fixture-bamgoyang-candle", "fixture-dalbit-teahouse"],
            ["fixture-chambit-wine", "fixture-goldentime-watch", "fixture-onsaemiro-flower"],
            ["fixture-goldentime-watch", "fixture-dalbit-teahouse", "fixture-chambit-wine"],
            ["fixture-bamgoyang-candle", "fixture-goldentime-watch"],
            ["fixture-goldentime-watch", "fixture-chambit-wine"],
        ],
    },
    {
        "slug": "fixture-friend-birthday",
        "text": "친구 생일 선물 추천해 줘",
        "intent": "best",
        "categories": ["fixture-gift-sets", "fixture-candle"],
        "answers": [
            ["fixture-bamgoyang-candle", "fixture-maeum-postcard", "fixture-dalbit-teahouse"],
            ["fixture-bamgoyang-candle", "fixture-jongisae-craft", "fixture-dalbit-teahouse"],
            ["fixture-maeum-postcard", "fixture-bamgoyang-candle", "fixture-nalgae-bookshop"],
            ["fixture-bamgoyang-candle", "fixture-maeum-postcard"],
            ["fixture-dalbit-teahouse", "fixture-bamgoyang-candle", "fixture-jongisae-craft"],
            ["fixture-bamgoyang-candle", "fixture-maeum-postcard", "fixture-nalgae-bookshop"],
        ],
    },
    {
        "slug": "fixture-child-birthday",
        "text": "아이 생일 선물 추천해 줘",
        "intent": "best",
        "categories": ["fixture-toys", "fixture-gift-sets"],
        "answers": [
            ["fixture-aisom-play", "fixture-nalgae-bookshop", "fixture-byeolhaneul-scope"],
            ["fixture-aisom-play", "fixture-jongisae-craft", "fixture-nalgae-bookshop"],
            ["fixture-aisom-play", "fixture-byeolhaneul-scope"],
            ["fixture-nalgae-bookshop", "fixture-aisom-play", "fixture-jongisae-craft"],
            ["fixture-aisom-play", "fixture-byeolhaneul-scope"],
            ["fixture-aisom-play", "fixture-nalgae-bookshop"],
        ],
    },
    {
        "slug": "fixture-teacher-gift",
        "text": "선생님께 드릴 감사 선물 추천해 줘",
        "intent": "best",
        "categories": ["fixture-gift-sets", "fixture-stationery"],
        "answers": [
            ["fixture-maeum-postcard", "fixture-dalbit-teahouse", "fixture-onsaemiro-flower"],
            ["fixture-dalbit-teahouse", "fixture-maeum-postcard", "fixture-cheongsol-hangwa"],
            ["fixture-maeum-postcard", "fixture-dalbit-teahouse"],
            ["fixture-onsaemiro-flower", "fixture-maeum-postcard"],
            ["fixture-dalbit-teahouse", "fixture-cheongsol-hangwa"],
            ["fixture-maeum-postcard", "fixture-dalbit-teahouse", "fixture-onsaemiro-flower"],
        ],
    },
    {
        "slug": "fixture-popular-gift",
        "text": "요즘 인기 있는 선물 추천해 줘",
        "intent": "best",
        "categories": ["fixture-gift-sets"],
        "answers": [
            ["fixture-jeongdam-redginseng", "fixture-solsup-therapy", "fixture-bamgoyang-candle"],
            ["fixture-jeongdam-redginseng", "fixture-dalbit-teahouse", "fixture-maeum-postcard"],
            ["fixture-solsup-therapy", "fixture-jeongdam-redginseng", "fixture-bamgoyang-candle"],
            ["fixture-dalbit-teahouse", "fixture-jeongdam-redginseng", "fixture-dadam-bojagi"],
            ["fixture-jeongdam-redginseng", "fixture-solsup-therapy"],
            ["fixture-jeongdam-redginseng", "fixture-bamgoyang-candle", "fixture-dalbit-teahouse"],
        ],
    },
]

DOMAINS = [("blog.example.com", "포털"), ("shop.example.com", "쇼핑몰"), ("news.example.org", "언론"),
           ("cafe.example.net", "커뮤니티"), ("guide.example.kr", "그 외")]


def raw_question(spec, rnd, week=WEEK, answers=None, with_cells=True, gone=()):
    answers = spec["answers"] if answers is None else answers
    responses = []
    named_ids = set()
    for i, sid in enumerate(SURFACE_IDS):
        names = answers[i]
        if not names:
            status = "failed" if i == 5 else "empty"
            responses.append({"model_id": sid, "status": status, "entities": [], "citations": []})
            continue
        entities = [{"id": BRAND_IDS[s], "slug": s, "name": BRANDS[s][0], "rank": r + 1, "role": "answer"}
                    for r, s in enumerate(names)]
        named_ids.update(e["id"] for e in entities)
        cites = []
        for k in range(rnd.randint(1, 3)):
            dom, typ = DOMAINS[rnd.randrange(len(DOMAINS))]
            cites.append({"url": f"https://{dom}/{spec['slug']}/{k}", "domain": dom, "type": typ,
                          "title": f"샘플 인용 {k + 1}"})
        responses.append({"model_id": sid, "status": "ok", "entities": entities, "citations": cites})
    out = {
        "question": {"id": "fixture-q-" + spec["slug"], "slug": spec["slug"], "text": spec["text"],
                     "status": "active", "intent": spec["intent"], "topic": "선물",
                     "categories": spec["categories"]},
        "week_start": week,
        "methodology_version": METHOD,
        "models": [{"model_id": s["model_id"], "name": s["name"], "provider": s["provider"],
                    "weight": s["weight"]} for s in SURFACES],
        "responses": responses,
    }
    if with_cells:
        # A 4-week panel shaped like GenRank's cells_4w: top names were called every week,
        # later names only once, and a few older names are gone this week.
        cells = []
        seen = []
        for r in responses:
            for e in r.get("entities", []):
                if e["id"] not in seen:
                    seen.append(e["id"])
        for idx, eid in enumerate(seen):
            mentions = 4 if idx < 2 else 1
            for r in responses:
                if any(e["id"] == eid for e in r.get("entities", [])):
                    cells.append({"entity_id": eid, "model_id": r["model_id"], "trials": 4,
                                  "mentions": mentions, "mean_rank": 3.0, "cited": None})
        for g in gone:
            cells.append({"entity_id": BRAND_IDS[g], "model_id": SURFACE_IDS[0], "trials": 4,
                          "mentions": 1, "mean_rank": 6.0, "cited": None})
        out["cells_4w"] = {"from_week": "2026-12-06", "to_week": WEEK, "cells": cells}
        out["entities"] = [{"id": BRAND_IDS[s], "slug": s, "name": BRANDS[s][0]} for s in BRANDS]
    return out


def prev_answers(spec, shift):
    """A plausible older week: some names missing, one older name swapped in."""
    all_slugs = list(BRANDS)
    out = []
    for i, names in enumerate(spec["answers"]):
        cur = list(names)
        if len(cur) > 1:
            cur = cur[:-1]
        if i == 0 and cur:
            alt = all_slugs[(all_slugs.index(spec["answers"][0][0]) + 7 + shift) % len(all_slugs)]
            cur = [alt] + cur[1:]
        out.append(cur)
    return out


CATEGORIES = [
    ("fixture-gift-sets", "선물 세트", 52, ["fixture-jeongdam-redginseng", "fixture-dalbit-teahouse",
                                            "fixture-dadam-bojagi", "fixture-cheongsol-hangwa",
                                            "fixture-bamgoyang-candle", "fixture-gaon-gallery"]),
    ("fixture-redginseng", "홍삼", 31, ["fixture-jeongdam-redginseng", "fixture-cheongsol-hangwa", "fixture-dalbit-teahouse"]),
    ("fixture-flower", "꽃", 44, ["fixture-onsaemiro-flower", "fixture-dalbit-teahouse"]),
    ("fixture-candle", "캔들", 28, ["fixture-bamgoyang-candle", "fixture-maeum-postcard", "fixture-jeongdam-redginseng"]),
    ("fixture-toys", "원목 장난감", 37, ["fixture-aisom-play", "fixture-jongisae-craft", "fixture-nalgae-bookshop"]),
    ("fixture-stationery", "문구", 63, ["fixture-maeum-postcard", "fixture-jongisae-craft", "fixture-dalbit-teahouse"]),
]


def main():
    rnd = random.Random(20270101)
    questions = {}
    history_by_slug = {}
    for spec in QUESTIONS:
        all_ids = [BRAND_IDS[s] for s in BRANDS]
        cur_ids = {BRAND_IDS[s] for ans in spec["answers"] for s in ans}
        gone = [all_slugs for all_slugs in BRANDS if BRAND_IDS[all_slugs] not in cur_ids][:1]
        q = asm.build_question(raw_question(spec, rnd, gone=gone), is_fixture=True)
        questions[q["slug"]] = q
        older = []
        for shift, w in ((1, "2026-12-20"), (2, "2026-12-13")):
            pq = asm.build_question(raw_question(spec, rnd, week=w, answers=prev_answers(spec, shift),
                                                 with_cells=False), is_fixture=True)
            older.append(asm.summarize_week(pq))
        history_by_slug[q["slug"]] = older

    categories = {}
    for key, name, total, order in CATEGORIES:
        rows = []
        for i, b in enumerate(order):
            prev = i + 1 + (1 if i == 0 and key == "fixture-gift-sets" else 0)
            rows.append({"id": BRAND_IDS[b], "slug": b, "name": BRANDS[b][0], "rank": i + 1,
                         "score": round(90 - i * 17.3 + i * i, 1),
                         "previous_rank": prev if prev <= len(order) else None})
        categories[key] = {
            "key": key, "name_ko": name, "level": 2, "week_start": WEEK, "previous_week": "2026-12-20",
            "methodology_version": METHOD, "total": total, "top": rows,
            "question_slugs": [s for s, q in questions.items() if key in q["categories"]],
            "genrank_url": asm.genrank_category_url(key, is_fixture=True),
        }

    brands = {}
    for i, (slug, (name, typ, site)) in enumerate(BRANDS.items()):
        brands[slug] = {
            "id": BRAND_IDS[slug], "slug": slug, "name": name, "type": "제품", "website": site,
            "description": "", "category_ranks": [], "co_mentions": [],
            "genrank_url": asm.genrank_entity_url(slug, is_fixture=True),
        }
    for key, cat in categories.items():
        for row in cat["top"]:
            b = brands[row["slug"]]
            b["category_ranks"].append({"key": key, "name_ko": cat["name_ko"], "rank": row["rank"], "total": cat["total"]})
    for slug, b in brands.items():
        b["category_ranks"].sort(key=lambda c: c["rank"])

    cfg = json.loads((ROOT / "config" / "sources.json").read_text(encoding="utf-8"))
    dataset = asm.assemble(WEEK, METHOD, SURFACES, questions, categories, brands, cfg["relations"], is_fixture=True,
                           history_by_slug=history_by_slug, history_weeks=["2026-12-20", "2026-12-13"],
                           questions_per_relation=1)
    dataset["generated_at"] = "fixture"
    out = ROOT / "data" / "fixture" / "dataset.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(dataset, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)}: {len(questions)} questions, {len(brands)} brands, {len(categories)} categories")
    for r in dataset["relations"]:
        print(f"  relation {r['key']:<9} -> {r['question_slugs']} fallback={r['fallback']}")


if __name__ == "__main__":
    main()
