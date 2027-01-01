#!/usr/bin/env python3
"""Read GenRank.com API responses and write data/dataset.json for 챙김.

Usage:
    python3 scripts/fetch_data.py probe     # discover gift questions / categories (small call budget)
    python3 scripts/fetch_data.py sync      # fetch the latest completed week and assemble dataset.json
    python3 scripts/fetch_data.py sync --week 2026-12-27

The API key comes only from the GENRANK_API_KEY environment variable.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import assemble as asm  # noqa: E402
from genrank_api import GenRankClient, GenRankError  # noqa: E402

CONFIG = ROOT / "config" / "sources.json"
CACHE = ROOT / "data" / "cache"
DATASET = ROOT / "data" / "dataset.json"
PROBE = CACHE / "probe.json"


def load_config():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def _rel(p):
    try:
        return str(Path(p).relative_to(ROOT))
    except ValueError:
        return str(p)


def now_utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def discover(client, cfg, max_category_questions=10):
    """Find gift categories and questions. Returns probe dict (also saved)."""
    runs = client.get("/runs", {"language": "ko", "scope": "national", "weeks": 8})
    completed = sorted((r.get("week_start") for r in runs.get("runs", [])
                        if r.get("status") == "completed" and r.get("week_start")), reverse=True)
    run = client.latest_completed_week()
    week = run["week_start"]
    models = client.models()
    surfaces = [{"model_id": m["model_id"], "name": m.get("name") or m["model_id"],
                 "provider": m.get("provider") or "", "weight": m.get("weight")}
                for m in models.get("models", [])]

    candidates = {}
    for q in cfg["category_queries"]:
        try:
            res = client.categories(q=q)
        except GenRankError as e:
            print(f"[probe] categories q={q} failed: {e}", file=sys.stderr)
            continue
        for c in res.get("categories", [])[:12]:
            item = candidates.setdefault(c["key"], {
                "key": c["key"], "name_ko": c.get("name_ko") or c["key"],
                "questions": c.get("questions", 0), "brands": c.get("brands", 0),
                "level": c.get("level"), "queries": [],
                "leaders": [l.get("name") for l in (c.get("leaders") or [])],
            })
            if q not in item["queries"]:
                item["queries"].append(q)

    # Prefer categories with many questions; read their question lists within budget.
    ranked = sorted(candidates.values(), key=lambda c: (-(c["questions"] or 0), c["name_ko"]))
    keywords = cfg["question_keywords"]
    question_hits = []
    checked = []
    for c in ranked[:max_category_questions]:
        try:
            qres = client.category_questions(c["key"])
        except GenRankError as e:
            print(f"[probe] questions of {c['key']} failed: {e}", file=sys.stderr)
            continue
        checked.append(c["key"])
        c["matched"] = []
        for q in qres.get("questions", []):
            if q.get("status") != "active":
                continue
            hits = [k for k in keywords if k in q.get("text", "")]
            if hits:
                c["matched"].append(q["slug"])
                question_hits.append({
                    "slug": q["slug"], "text": q.get("text", ""), "intent": q.get("intent"),
                    "category": c["key"], "category_name": c["name_ko"],
                    "hits": hits, "weeks_measured": q.get("weeks_measured"),
                    "gate": q.get("gate"),
                })
    probe = {
        "generated_at": now_utc(),
        "week_start": week,
        "week_run": run,
        "completed_weeks": completed,
        "methodology_version": (run.get("methodology_version") or ""),
        "surfaces": surfaces,
        "categories_checked": checked,
        "candidates": ranked,
        "questions": question_hits,
    }
    PROBE.parent.mkdir(parents=True, exist_ok=True)
    PROBE.write_text(json.dumps(probe, ensure_ascii=False, indent=1), encoding="utf-8")
    return probe


def completed_weeks(client, probe):
    """Completed week starts known to the probe, or read from /runs once when an old probe lacks them."""
    weeks = probe.get("completed_weeks")
    if weeks:
        return sorted(weeks, reverse=True)
    try:
        runs = client.get("/runs", {"language": "ko", "scope": "national", "weeks": 8})
    except GenRankError as e:
        print(f"[sync] /runs unavailable for history weeks: {e}", file=sys.stderr)
        return [probe["week_start"]]
    weeks = sorted({r.get("week_start") for r in runs.get("runs", [])
                    if r.get("status") == "completed" and r.get("week_start")}, reverse=True)
    probe["completed_weeks"] = weeks
    try:
        PROBE.write_text(json.dumps(probe, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError:
        pass
    return weeks


def cmd_probe(args):
    cfg = load_config()
    client = GenRankClient(cache_dir=str(CACHE), min_interval=args.interval, max_requests=args.max_requests)
    probe = discover(client, cfg, max_category_questions=args.category_questions)
    print(f"week_start: {probe['week_start']}  methodology: {probe['methodology_version']}")
    print(f"surfaces: {', '.join(s['name'] for s in probe['surfaces'])}")
    print(f"categories checked: {len(probe['categories_checked'])} / candidates {len(probe['candidates'])}")
    print(f"gift question hits: {len(probe['questions'])}")
    for q in probe["questions"][:40]:
        print(f"  - [{q['category_name']}] {q['text']}  ({q['slug']})")
    print(f"requests used: {client.requests_made}  limits: {client.limits}")
    print(f"saved: {_rel(PROBE)}")


def pick_questions(probe, cfg):
    max_q = int(cfg.get("max_questions", 24))
    # one entry per question slug; prefer questions measured for more weeks
    seen = set()
    uniq = []
    for q in probe["questions"]:
        if q["slug"] in seen:
            continue
        seen.add(q["slug"])
        uniq.append(q)
    uniq.sort(key=lambda q: (-(q.get("weeks_measured") or 0), q["text"]))
    return uniq[:max_q]


def cmd_sync(args):
    cfg = load_config()
    client = GenRankClient(cache_dir=str(CACHE), min_interval=args.interval, max_requests=args.max_requests)
    if not getattr(args, "discover", False) and PROBE.exists():
        probe = json.loads(PROBE.read_text(encoding="utf-8"))
        print(f"[sync] reusing probe {_rel(PROBE)} generated {probe.get('generated_at')} (pass --discover to search again)")
    else:
        probe = discover(client, cfg, max_category_questions=args.category_questions)
    week = args.week or probe["week_start"]
    print(f"[sync] week {week}: building from probe ({len(probe['questions'])} question hits)")

    picked = pick_questions(probe, cfg)
    if not picked:
        raise SystemExit("선물 질문을 찾지 못했습니다. config/sources.json의 question_keywords를 넓혀 보세요.")
    if len(picked) < 3:
        print(f"[sync] 경고: 질문이 {len(picked)}개뿐입니다. 앱은 계속 동작하지만 후보가 적습니다.", file=sys.stderr)

    # 1) question results
    questions = {}
    for q in picked:
        try:
            raw = client.question_results(q["slug"], week=None)
        except GenRankError as e:
            print(f"[sync] skip {q['slug']}: {e}", file=sys.stderr)
            continue
        built = asm.build_question(raw)
        if built["week_start"] and built["week_start"] != week:
            print(f"[sync] note: {q['slug']} answered for {built['week_start']} (wanted {week})")
        if not built["tally"]:
            continue
        questions[built["slug"]] = built

    if not questions:
        raise SystemExit("질문 결과에 브랜드가 하나도 없습니다. probe 결과를 확인하세요.")

    # 1-b) previous completed weeks for the same questions (week-over-week + multi-week series)
    hist_weeks = completed_weeks(client, probe)
    hist_weeks = [w for w in hist_weeks if w < week][:int(cfg.get("history_weeks", 3))]
    history_by_slug = {}
    for w in hist_weeks:
        for slug in questions:
            try:
                raw = client.question_results(slug, week=w)
            except GenRankError as e:
                print(f"[sync] history {w} {slug} failed: {e}", file=sys.stderr)
                continue
            hist = asm.build_question(raw)
            if not hist["tally"] or hist.get("week_start") != w:
                continue
            history_by_slug.setdefault(slug, []).append(asm.summarize_week(hist))
    print(f"[sync] history weeks {hist_weeks}: {sum(len(v) for v in history_by_slug.values())} question-weeks loaded")

    # 2) top brands across the picked questions -> entity overview (website, categories)
    score = {}
    for q in questions.values():
        for t in q["tally"]:
            s = score.setdefault(t["id"], {"surface": 0, "named": 0, "slug": t["slug"], "name": t["name"]})
            s["surface"] += t["surface_count"]
            s["named"] += t["named_count"]
    # Brands to fetch overviews for: the top few of every question first (so the candidates a
    # visitor picks from have a brand page and, when GenRank has it, their official website),
    # then fill up to max_entities with the most-named brands overall.
    per_q_k = int(cfg.get("entities_per_question", 3))
    picked_ids = []
    for q in questions.values():
        for t in q["tally"][:per_q_k]:
            if t["id"] not in picked_ids:
                picked_ids.append(t["id"])
    limit = int(cfg.get("max_entities", 18))
    if len(picked_ids) < limit:
        for eid, _meta in sorted(score.items(), key=lambda kv: (-kv[1]["surface"], -kv[1]["named"])):
            if eid not in picked_ids:
                picked_ids.append(eid)
            if len(picked_ids) >= limit:
                break
    picked_ids = picked_ids[:limit]
    top_entities = [(eid, score[eid]) for eid in picked_ids]
    brands = {}
    for eid, meta in top_entities:
        overview = {}
        try:
            # Entity metadata (name, website, category list) changes rarely; reuse the cached copy when we have one.
            overview = client.entity_overview(eid, refresh=False)
        except GenRankError as e:
            print(f"[sync] overview {eid} failed: {e}", file=sys.stderr)
            overview = {"entity": {"id": eid, "slug": meta["slug"], "name": meta["name"], "website": ""}, "categories": []}
        b = asm.build_brand({"id": eid, "slug": meta["slug"], "name": meta["name"]}, overview)
        if b["slug"]:
            brands[b["slug"]] = b

    # 3) categories of the picked questions
    cat_keys = []
    for q in questions.values():
        for k in q.get("categories", []):
            if k not in cat_keys:
                cat_keys.append(k)
    if not cat_keys:
        cat_keys = [c["key"] for c in probe["candidates"] if c.get("matched")][:int(cfg.get("max_categories", 8))]
    categories = {}
    for key in cat_keys[:int(cfg.get("max_categories", 8))]:
        try:
            craw = client.category_rankings(key, week=None, limit=10)
        except GenRankError as e:
            print(f"[sync] rankings {key} failed: {e}", file=sys.stderr)
            continue
        cat = asm.build_category(craw, week)
        cat["question_slugs"] = [q["slug"] for q in questions.values() if key in q.get("categories", [])]
        if cat["top"]:
            categories[key] = cat

    dataset = asm.assemble(
        week_start=week,
        methodology_version=probe.get("methodology_version") or next(iter(questions.values()))["methodology_version"],
        surfaces=probe["surfaces"],
        questions=questions,
        categories=categories,
        brands=brands,
        relations_cfg=cfg["relations"],
        is_fixture=False,
        history_by_slug=history_by_slug,
        history_weeks=hist_weeks,
        questions_per_relation=int(cfg.get("questions_per_relation", 3)),
    )
    dataset["generated_at"] = now_utc()
    dataset["edition_date"] = None  # filled by the site builder from week_start
    DATASET.parent.mkdir(parents=True, exist_ok=True)
    DATASET.write_text(json.dumps(dataset, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[sync] wrote {_rel(DATASET)}: questions={len(questions)} brands={len(brands)} "
          f"categories={len(categories)} answers={dataset['stats']['answers_ok']}/{dataset['stats']['answers_total']}")
    for r in dataset["relations"]:
        print(f"   relation {r['key']:<9} -> {r['question_slugs'] or ('(fallback ' + str(r['fallback']) + ')')}")
    print(f"[sync] requests this run: {client.requests_made}  limits: {client.limits}")


STATUS = ROOT / "data" / "sync_status.json"


def write_status(ok, message=""):
    """Remember how the last sync ended so the site builder can show a visible fallback notice."""
    try:
        STATUS.parent.mkdir(parents=True, exist_ok=True)
        STATUS.write_text(json.dumps({"ok": bool(ok), "failed_at": now_utc() if not ok else None,
                                      "ok_at": now_utc() if ok else None, "message": (message or "")[:300]},
                                     ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("probe")
    p.add_argument("--interval", type=float, default=None)
    p.add_argument("--max-requests", type=int, default=120)
    p.add_argument("--category-questions", type=int, default=10)
    p.set_defaults(func=cmd_probe)
    s = sub.add_parser("sync")
    s.add_argument("--week", default=None)
    s.add_argument("--interval", type=float, default=None)
    s.add_argument("--max-requests", type=int, default=260)
    s.add_argument("--category-questions", type=int, default=10)
    s.add_argument("--discover", action="store_true",
                   help="search categories again instead of reusing data/cache/probe.json")
    s.set_defaults(func=cmd_sync)
    args = ap.parse_args()
    try:
        args.func(args)
    except GenRankError as e:
        write_status(False, f"GenRank API error: {e}")
        raise SystemExit(f"GenRank API error: {e}")
    except SystemExit as e:
        write_status(False, str(e.code))
        raise
    except Exception as e:  # noqa: BLE001 - record any failure so the site shows the fallback banner
        write_status(False, f"{type(e).__name__}: {e}")
        raise
    write_status(True)


if __name__ == "__main__":
    main()
