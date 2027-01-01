"""Turn cached GenRank API responses into the small dataset the site renders.

Only gift-related questions, a few related categories and the brands named in
those questions are kept. Nothing here invents values: every number is copied
or counted from an API response.
"""
from __future__ import annotations

from collections import defaultdict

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
        },
        "genrank_url": genrank_question_url({"slug": q["slug"]}, is_fixture),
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
    """Attach the best matching question slugs to each relation."""
    out = []
    qlist = list(questions.values())
    for key, cfg in relations_cfg.items():
        kws = cfg.get("keywords") or []
        matched = []
        if key == "any":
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
        picked = matched[:max_per_relation]
        out.append({
            "key": key,
            "label": cfg.get("label", key),
            "call": cfg.get("call", cfg.get("label", key)),
            "question_slugs": [q["slug"] for q in picked],
            "fallback": None if picked else ("any" if key != "any" else None),
        })
    return out


def assemble(week_start, methodology_version, surfaces, questions, categories, brands, relations_cfg, is_fixture=False):
    rels = relation_questions(relations_cfg, questions)
    stats = {
        "questions": len(questions),
        "categories": len(categories),
        "brands": len(brands),
        "answers_total": sum(q["answers_total"] for q in questions.values()),
        "answers_ok": sum(q["answers_ok"] for q in questions.values()),
        "surfaces": len(surfaces),
    }
    return {
        "schema": 1,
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
    }
