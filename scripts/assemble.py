"""Turn cached GenRank API responses into the small dataset the site renders.

Only gift-related questions, a few related categories and the brands named in
those questions are kept. Nothing here invents values: every number is copied
or counted from an API response.
"""
from __future__ import annotations

from collections import defaultdict
from itertools import combinations

GENRANK = "https://www.genrank.com"
SITE = {
    "name": "GenRank.com",
    "home": GENRANK + "/ko-kr",
    "api": GENRANK + "/api/v2",
    "category": GENRANK + "/ko-kr/c/{key}",
    "question": GENRANK + "/ko-kr/q/{slug}",
    "entity": GENRANK + "/ko-kr/e/{slug}",
    "data_license": GENRANK + "/terms#data-license",
}


def genrank_question_url(q, is_fixture=False):
    if is_fixture:
        return SITE["home"]
    return SITE["question"].format(slug=q["slug"])


def genrank_category_url(key, is_fixture=False):
    return SITE["home"] if is_fixture else SITE["category"].format(key=key)


def genrank_entity_url(slug, is_fixture=False):
    return SITE["home"] if is_fixture else SITE["entity"].format(slug=slug)


def build_question(qraw, is_fixture=False):
    """Count, for one question, which brands each AI surface named."""
    q = qraw["question"]
    models = {m["model_id"]: m for m in qraw.get("models", [])}
    surfaces = []
    per_brand_surfaces = defaultdict(set)
    per_brand_ranks = defaultdict(list)
    per_brand_named = defaultdict(int)
    domain_answers = defaultdict(set)
    domain_type = {}
    answers_ok = 0

    for r in qraw.get("responses", []):
        mid = r.get("model_id")
        model = models.get(mid, {})
        status = r.get("status", "ok")
        named = []
        if status == "ok":
            answers_ok += 1
        seen_in_response = set()
        for e in r.get("entities", []) or []:
            eid = e.get("id")
            if not eid or eid in seen_in_response:
                continue
            seen_in_response.add(eid)
            named.append({"id": eid, "slug": e.get("slug", ""), "name": e.get("name", ""),
                          "rank": e.get("rank")})
            per_brand_surfaces[eid].add(mid)
            per_brand_ranks[eid].append(e.get("rank") or 99)
            per_brand_named[eid] += 1
        cites = []
        for c in r.get("citations", []) or []:
            dom = c.get("domain")
            if not dom:
                continue
            cites.append({"domain": dom, "type": c.get("type"), "title": c.get("title", ""),
                          "url": c.get("url", "")})
            domain_answers[dom].add(mid)
            if c.get("type"):
                domain_type[dom] = c.get("type")
        surfaces.append({
            "model_id": mid,
            "name": model.get("name") or mid,
            "provider": model.get("provider") or "",
            "status": status,
            "named": named,
            "citations": cites[:12],
        })

    names = {}
    for s in surfaces:
        for e in s["named"]:
            names[e["id"]] = (e["slug"], e["name"])
    tally = []
    for eid, surface_ids in per_brand_surfaces.items():
        slug, name = names.get(eid, ("", ""))
        ranks = per_brand_ranks[eid]
        tally.append({
            "id": eid,
            "slug": slug,
            "name": name,
            "surface_count": len(surface_ids),
            "named_count": per_brand_named[eid],
            "mean_rank": round(sum(ranks) / len(ranks), 1),
            "best_rank": min(ranks),
            "by_surface": {sid: sorted(ranks[i] for i in range(len(ranks))) for sid in surface_ids},
        })
    tally.sort(key=lambda t: (-t["surface_count"], -t["named_count"], t["mean_rank"], t["name"]))

    panel = build_panel4w(qraw)
    for item in tally:
        info = panel["by_id"].get(item["id"])
        item["weeks_4w"] = info["max_model"] if info else 0
        item["calls_4w"] = info["total"] if info else 0
        item["is_steady"] = bool(panel["trials"] and info and info["max_model"] >= panel["trials"])
        # "이번 주 처음" = was named by some AI exactly once in the 4-week panel and is in this week's answers.
        item["is_new_4w"] = bool(info and info["total"] == 1)
    panel_public = {k: v for k, v in panel.items() if k != "by_id"}
    panel_public["gone_entities"] = sum(1 for eid in panel["by_id"] if eid not in per_brand_surfaces)

    cited = sorted(
        ({"domain": d, "answers": len(s), "type": domain_type.get(d)} for d, s in domain_answers.items()),
        key=lambda c: (-c["answers"], c["domain"]))[:8]

    intent_labels = {"best": "추천", "compare": "비교", "choose": "선택", "transactional": "거래"}
    return {
        "slug": q["slug"],
        "text": q["text"],
        "status": q.get("status", "active"),
        "intent": q.get("intent", ""),
        "intent_label": intent_labels.get(q.get("intent", ""), q.get("intent", "")),
        "topic": q.get("topic", ""),
        "categories": q.get("categories", []) or [],
        "week_start": qraw.get("week_start", ""),
        "methodology_version": qraw.get("methodology_version", ""),
        "surfaces": surfaces,
        "tally": tally,
        "cited_domains": cited,
        "answers_total": len(qraw.get("responses", [])),
        "answers_ok": answers_ok,
        "insight": {
            "total_brands": len(tally),
            "surfaces_total": len(surfaces),
            "all_surfaces": sum(1 for t in tally if tally and t["surface_count"] == len(surfaces)),
            "majority": sum(1 for t in tally if t["surface_count"] * 2 > len(surfaces)),
            "single_surface": sum(1 for t in tally if t["surface_count"] == 1),
            "multi_surface": sum(1 for t in tally if t["surface_count"] >= 2),
            "hidden_picks": sum(1 for t in tally if t["surface_count"] == 1 and t["best_rank"] == 1),
        },
        "panel4w": panel_public,
        "genrank_url": genrank_question_url({"slug": q["slug"]}, is_fixture),
    }


def build_panel4w(qraw):
    """Summarise the 4-week per-(entity, AI) cells GenRank returns with each question result."""
    c4 = qraw.get("cells_4w") or {}
    cells = c4.get("cells") or []
    per_entity = {}
    trials = 0
    for c in cells:
        trials = max(trials, int(c.get("trials") or 0))
        m = int(c.get("mentions") or 0)
        if m <= 0:
            continue
        eid = c.get("entity_id")
        if not eid:
            continue
        e = per_entity.setdefault(eid, {"total": 0, "max_model": 0, "models": 0})
        e["total"] += m
        e["max_model"] = max(e["max_model"], m)
        e["models"] += 1
    return {
        "from_week": c4.get("from_week"),
        "to_week": c4.get("to_week"),
        "trials": trials,
        "entities": len(per_entity),
        "steady_entities": sum(1 for v in per_entity.values() if trials and v["max_model"] >= trials),
        "once_entities": sum(1 for v in per_entity.values() if v["total"] == 1),
        "by_id": per_entity,
    }


def summarize_week(q):
    """Small per-week record kept for the week-over-week series (no full answer text)."""
    return {
        "week_start": q.get("week_start", ""),
        "total_brands": len(q.get("tally", [])),
        "answers_ok": q.get("answers_ok", 0),
        "answers_total": q.get("answers_total", 0),
        "all_surfaces": sum(1 for t in q["tally"] if t["surface_count"] == len(q.get("surfaces", []))),
        "majority": sum(1 for t in q["tally"] if t["surface_count"] * 2 > len(q.get("surfaces", []))),
        "multi_surface": sum(1 for t in q["tally"] if t["surface_count"] >= 2),
        "single_surface": sum(1 for t in q["tally"] if t["surface_count"] == 1),
        "top": [{"slug": t["slug"], "name": t["name"], "surface_count": t["surface_count"],
                 "best_rank": t["best_rank"], "mean_rank": t["mean_rank"]} for t in q["tally"][:3]],
        "names": {t["id"]: {"slug": t["slug"], "name": t["name"], "surface_count": t["surface_count"],
                             "named_count": t["named_count"], "best_rank": t["best_rank"],
                             "mean_rank": t["mean_rank"]} for t in q["tally"]},
    }


def attach_history(questions, history_by_slug, weeks_newest_first):
    """Add a week-over-week comparison and a multi-week series to every question.

    history_by_slug: {slug: [summarize_week(q) for older weeks, newest first]}
    """
    weeks_newest_first = list(weeks_newest_first)
    for slug, q in questions.items():
        cur = summarize_week(q)
        older = history_by_slug.get(slug) or []
        series = [cur] + older
        series.sort(key=lambda w: w["week_start"], reverse=True)
        prev = None
        diff = None
        if older:
            prev = older[0]
            cur_names, prev_names = cur["names"], prev["names"]
            new = [dict(v, id=k) for k, v in cur_names.items() if k not in prev_names]
            dropped = [dict(v, id=k) for k, v in prev_names.items() if k not in cur_names]
            up, down = [], []
            for k, v in cur_names.items():
                if k in prev_names and v["surface_count"] != prev_names[k]["surface_count"]:
                    row = dict(v, id=k, prev_surface_count=prev_names[k]["surface_count"])
                    (up if v["surface_count"] > prev_names[k]["surface_count"] else down).append(row)
            new.sort(key=lambda t: (-t["surface_count"], t["best_rank"], t["name"]))
            dropped.sort(key=lambda t: (-t["surface_count"], t["best_rank"], t["name"]))
            up.sort(key=lambda t: (-(t["surface_count"] - t["prev_surface_count"]), t["name"]))
            down.sort(key=lambda t: (t["surface_count"] - t["prev_surface_count"], t["name"]))
            diff = {
                "prev_week": prev["week_start"],
                "new_count": len(new), "dropped_count": len(dropped),
                "new": new[:10], "dropped": dropped[:10],
                "up": up[:6], "down": down[:6],
                "kept": sum(1 for k in cur_names if k in prev_names),
            }
            for t in q["tally"]:
                pv = prev_names.get(t["id"])
                t["is_new_week"] = pv is None
                if pv is not None:
                    t["prev_surface_count"] = pv["surface_count"]
        else:
            for t in q["tally"]:
                t["is_new_week"] = None
        # series without the bulky name maps
        public_series = [{k: v for k, v in w.items() if k != "names"} for w in series]
        q["history"] = {
            "weeks": [w["week_start"] for w in series],
            "series": public_series,
            "prev_week": prev["week_start"] if prev else None,
            "diff": diff,
            "first_measured": slug not in history_by_slug,
        }
    return questions


def cross_analysis(questions, surfaces, surface_order=None):
    """Facts that only exist by reading all gift questions together."""
    surface_ids = [s["model_id"] for s in surfaces]
    surface_names = {s["model_id"]: s.get("name") or s["model_id"] for s in surfaces}
    n = len(surface_ids)

    per_surface = {sid: {"model_id": sid, "name": surface_names[sid], "pairs": 0, "solo": 0,
                         "top1": 0, "rank_sum": 0.0, "rank_n": 0} for sid in surface_ids}
    sets = {sid: set() for sid in surface_ids}
    brand_questions = defaultdict(set)
    brand_names = {}
    unique_names = set()
    all6, majority, multi = [], [], 0
    agreement = []
    total_pairs = 0
    for slug, q in questions.items():
        tally = q.get("tally", [])
        ins = q.get("insight", {})
        multi += ins.get("multi_surface", sum(1 for t in tally if t["surface_count"] >= 2))
        for t in tally:
            eid = t["id"]
            unique_names.add(eid)
            brand_questions[eid].add(slug)
            brand_names[eid] = t["name"]
            total_pairs += t["surface_count"]
            if t["surface_count"] == n:
                all6.append({"name": t["name"], "slug": t["slug"], "question_slug": slug,
                             "question_text": q["text"], "mean_rank": t["mean_rank"]})
            if t["surface_count"] * 2 > n:
                majority.append({"name": t["name"], "slug": t["slug"], "question_slug": slug,
                                 "question_text": q["text"], "surface_count": t["surface_count"],
                                 "mean_rank": t["mean_rank"]})
            for sid, ranks in (t.get("by_surface") or {}).items():
                if sid not in per_surface:
                    per_surface[sid] = {"model_id": sid, "name": surface_names.get(sid, sid), "pairs": 0,
                                        "solo": 0, "top1": 0, "rank_sum": 0.0, "rank_n": 0}
                    sets[sid] = set()
                ps = per_surface[sid]
                ps["pairs"] += 1
                sets[sid].add((slug, eid))
                if t["surface_count"] == 1:
                    ps["solo"] += 1
                if ranks and min(ranks) == 1:
                    ps["top1"] += 1
                if ranks:
                    ps["rank_sum"] += sum(ranks) / len(ranks)
                    ps["rank_n"] += 1
        agreement.append({
            "slug": slug, "text": q["text"],
            "total_brands": ins.get("total_brands", len(tally)),
            "multi_surface": ins.get("multi_surface", sum(1 for t in tally if t["surface_count"] >= 2)),
            "single_surface": ins.get("single_surface", 0),
            "all_surfaces": ins.get("all_surfaces", 0),
            "majority": ins.get("majority", 0),
            "hidden_picks": ins.get("hidden_picks", 0),
            "agreed_ratio": round((ins.get("multi_surface", 0) / len(tally)) if tally else 0.0, 3),
        })

    for ps in per_surface.values():
        ps["solo_rate"] = round(ps["solo"] / ps["pairs"], 3) if ps["pairs"] else 0.0
        ps["top1_rate"] = round(ps["top1"] / ps["pairs"], 3) if ps["pairs"] else 0.0
        ps["avg_rank"] = round(ps["rank_sum"] / ps["rank_n"], 2) if ps["rank_n"] else None
    surface_rows = sorted(per_surface.values(), key=lambda x: (-x["solo_rate"], x["name"]))

    pairwise = []
    order = [s for s in (surface_order or surface_ids) if s in sets]
    for a, b in combinations(order, 2):
        inter = len(sets[a] & sets[b])
        union = len(sets[a] | sets[b])
        pairwise.append({"a": a, "a_name": surface_names.get(a, a), "b": b, "b_name": surface_names.get(b, b),
                         "shared": inter, "union": union, "jaccard": round(inter / union, 3) if union else 0.0})
    pairwise.sort(key=lambda p: -p["jaccard"])

    agreement.sort(key=lambda a: (-a["agreed_ratio"], a["text"]))
    multi_brand = sorted(((len(v), brand_names[k], k) for k, v in brand_questions.items() if len(v) >= 2),
                         key=lambda x: (-x[0], x[1]))

    # week-over-week totals from attached history
    new_total = dropped_total = 0
    changed_q = 0
    steady_4w = 0
    new_questions = []
    for slug, q in questions.items():
        h = q.get("history") or {}
        d = h.get("diff")
        if d:
            new_total += d["new_count"]
            dropped_total += d["dropped_count"]
            if d["new_count"] or d["dropped_count"]:
                changed_q += 1
        p = q.get("panel4w") or {}
        steady_4w += p.get("steady_entities", 0)
        if h.get("first_measured"):
            new_questions.append(slug)

    ev = agreement[-1]["slug"] if agreement else None
    top_agree = agreement[0] if agreement else None
    top_split = agreement[-1] if agreement else None
    most_solo = surface_rows[0] if surface_rows else None
    most_shared_pair = pairwise[0] if pairwise else None
    least_shared_pair = pairwise[-1] if pairwise else None
    return {
        "surfaces": surface_rows,
        "pairwise": pairwise,
        "agreement": agreement,
        "totals": {
            "unique_names": len(unique_names),
            "multi_surface": multi,
            "single_surface": sum(a["single_surface"] for a in agreement),
            "all_surfaces": len(all6),
            "majority": len(majority),
            "names_in_multiple_questions": len(multi_brand),
            "total_pairs": total_pairs,
        },
        "all_surface_names": sorted(all6, key=lambda x: (x["mean_rank"], x["name"])),
        "majority_names": sorted(majority, key=lambda x: (-x["surface_count"], x["mean_rank"], x["name"])),
        "multi_question_names": [{"name": n_, "slug": s_, "questions": c} for c, n_, s_ in multi_brand[:10]],
        "weekly": {"new_total": new_total, "dropped_total": dropped_total, "questions_changed": changed_q,
                   "steady_4w": steady_4w, "new_questions": new_questions,
                   "kept_total": sum((q.get("history", {}).get("diff") or {}).get("kept", 0) for q in questions.values())},
        "highlights": {
            "most_agreed": top_agree, "most_split": top_split,
            "most_solo_surface": most_solo,
            "closest_pair": most_shared_pair, "furthest_pair": least_shared_pair,
        },
    }


def build_category(craw, week_start, is_fixture=False):
    cat = craw["category"]
    rows = craw.get("rankings", [])[:10]
    return {
        "key": cat["key"],
        "name_ko": cat.get("name_ko") or cat["key"],
        "level": cat.get("level"),
        "week_start": craw.get("week_start", week_start),
        "previous_week": craw.get("previous_week"),
        "methodology_version": craw.get("methodology_version", ""),
        "total": craw.get("total", len(rows)),
        "top": [{"id": r["id"], "slug": r["slug"], "name": r["name"], "rank": r["rank"],
                 "score": r["score"], "previous_rank": r.get("previous_rank")} for r in rows],
        "genrank_url": genrank_category_url(cat["key"], is_fixture),
    }


def build_brand(entity, overview, is_fixture=False):
    e = overview.get("entity", entity)
    slug = e.get("slug") or entity.get("slug", "")
    cats = [{"key": c["key"], "name_ko": c.get("name_ko") or c["key"], "rank": c.get("rank"),
             "total": c.get("total")} for c in (overview.get("categories", []) or [])]
    cats.sort(key=lambda c: (c["rank"] is None, c["rank"] or 999))
    return {
        "id": e.get("id") or entity.get("id"),
        "slug": slug,
        "name": e.get("name") or entity.get("name", ""),
        "type": e.get("type", ""),
        "website": e.get("website") or entity.get("website") or "",
        "description": e.get("description") or "",
        "category_ranks": cats[:6],
        "co_mentions": [{"slug": c.get("slug"), "name": c.get("name"), "answers": c.get("answers", 0)}
                        for c in (overview.get("co_mentions", []) or [])[:6]],
        "genrank_url": genrank_entity_url(slug, is_fixture),
    }


def relation_questions(relations_cfg, questions, max_per_relation=1):
    """Attach the matching question slugs to each relation.

    A relation lists its `preferred` gift question slugs (curated for that person).
    When none of them exist in the dataset (for example with the fixture data),
    the older keyword match is used so the mapping still resolves.
    """
    out = []
    qlist = list(questions.values())
    for key, cfg in relations_cfg.items():
        kws = cfg.get("keywords") or []
        preferred = [s for s in (cfg.get("preferred") or []) if s in questions]
        matched = []
        if preferred:
            matched = [questions[s] for s in preferred]
        elif key == "any":
            matched = [q for q in qlist if "선물" in q["text"]]
        else:
            scored = []
            for q in qlist:
                hits = sum(1 for k in kws if k in q["text"])
                if hits:
                    scored.append((hits, q))
            scored.sort(key=lambda x: (-x[0], -len(x[1]["tally"])))
            matched = [q for _, q in scored]
            # prefer the question with the most answers/brands
            matched.sort(key=lambda q: (-len(q["tally"]), q["text"]))
        if not preferred and key == "any":
            matched.sort(key=lambda q: (-len(q["tally"]), q["text"]))
        picked = matched[:max_per_relation]
        out.append({
            "key": key,
            "label": cfg.get("label", key),
            "call": cfg.get("call", cfg.get("label", key)),
            "question_slugs": [q["slug"] for q in picked],
            "fallback": None if picked else ("any" if key != "any" else None),
        })
    return out


def assemble(week_start, methodology_version, surfaces, questions, categories, brands, relations_cfg,
             is_fixture=False, history_by_slug=None, history_weeks=None, questions_per_relation=1):
    rels = relation_questions(relations_cfg, questions, max_per_relation=questions_per_relation)
    if history_by_slug:
        attach_history(questions, history_by_slug, history_weeks or [])
    stats = {
        "questions": len(questions),
        "categories": len(categories),
        "brands": len(brands),
        "answers_total": sum(q["answers_total"] for q in questions.values()),
        "answers_ok": sum(q["answers_ok"] for q in questions.values()),
        "surfaces": len(surfaces),
    }
    analysis = cross_analysis(questions, surfaces,
                              surface_order=[s["model_id"] for s in surfaces])
    if history_weeks:
        analysis["weekly"]["prev_week"] = history_weeks[0]
        analysis["weekly"]["weeks"] = list(history_weeks)
    return {
        "schema": 2,
        "is_fixture": is_fixture,
        "index": "ko",
        "week_start": week_start,
        "methodology_version": methodology_version,
        "generated_at": "",
        "site": SITE,
        "surfaces": surfaces,
        "relations": rels,
        "questions": questions,
        "categories": categories,
        "brands": brands,
        "stats": stats,
        "analysis": analysis,
        "fallback_notice": None,
    }
