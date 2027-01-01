#!/usr/bin/env python3
"""챙김 정적 사이트 생성기 (Python 표준 라이브러리만 사용).

    python3 scripts/build_site.py                      # data/dataset.json 이 있으면 그것을, 없으면 fixture
    python3 scripts/build_site.py --data data/fixture/dataset.json --out site
    python3 scripts/build_site.py --site-url https://<user>.github.io/<repo>

모든 페이지는 첫 HTML에 본문이 들어 있는 정적 HTML이다. 런타임에 API를 부르지 않는다.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"


def _find_font(*candidates):
    """Resolve a font file from the repo's .fonts, CHAENGGIM_FONTS, /workspace/.fonts, or an absolute path."""
    bases = [Path(x) for x in os.environ.get("CHAENGGIM_FONTS", "").split(os.pathsep) if x]
    bases += [ROOT / ".fonts", Path("/workspace/.fonts")]
    for c in candidates:
        p = Path(c)
        if p.is_absolute():
            if p.exists():
                return p
            continue
        for base in bases:
            fp = base / c
            if fp.exists():
                return fp
    return Path(candidates[0])


FONT_SERIF = _find_font("kr/NotoSerifKR-Bold.ttf", "/workspace/.fonts/kr/NotoSerifKR-Bold.ttf",
                        "kr/NotoSerifKR-VF.ttf", "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
                        "/usr/share/fonts/opentype/noto/NotoSerifCJKkr-Bold.ttf",
                        "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf")
FONT_SANS = _find_font("Pretendard-Regular.otf", "/workspace/.fonts/Pretendard-Regular.otf",
                       "Pretendard-Regular.ttf", "NanumGothic-Regular.ttf",
                       "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
                       "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf")
FONT_SANS_BOLD = _find_font("NanumGothic-Bold.otf", "/workspace/.fonts/NanumGothic-Bold.otf",
                            "NanumGothic-Bold.ttf", "NanumGothicBold.ttf", "kr/NotoSansKR-Bold.ttf",
                            "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
                            "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf")
FONT_SANS_REG = _find_font("NanumGothic-Regular.otf", "/workspace/.fonts/NanumGothic-Regular.otf",
                           "NanumGothic-Regular.ttf", "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
                           "kr/NotoSansKR-Regular.ttf",
                           "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf")

WEEKDAYS = ["월", "화", "수", "목", "금", "토", "일"]


def esc(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def ko_date(d: dt.date) -> str:
    return f"{d.year}년 {d.month}월 {d.day}일 ({WEEKDAYS[d.weekday()]})"


def parse_iso(s):
    return dt.date.fromisoformat(s) if s else None


def week_label(week_start: dt.date) -> str:
    """GenRank.com 주 표기 (일요일 시작 주). 예: 2026-12-27 → 2026-53주."""
    iso = (week_start + dt.timedelta(days=1)).isocalendar()
    return f"{iso[0]}-{iso[1]:02d}주"


def slugify(s):
    s = str(s)
    base = re.sub(r"[^a-zA-Z0-9._-]+", "-", s).strip("-_")
    if base == s and base:
        return base
    # Names that need cleaning (e.g. Korean brand slugs) would collapse to the same file name,
    # so add a short stable hash to keep every OG image path distinct.
    digest = hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]
    return f"{base or 'page'}-{digest}"


# ───────────────────────────────────────────────────────────── fonts / og
def subset_fonts(fonts_dir: Path, text: str):
    """Subset Pretendard + Noto Serif KR to the characters the site uses."""
    fonts_dir.mkdir(parents=True, exist_ok=True)
    made = []
    try:
        from fontTools import subset
    except Exception as e:  # pragma: no cover
        print(f"[fonts] fontTools 없음 — 시스템 글꼴로 대체합니다 ({e})", file=sys.stderr)
        return made
    targets = [("Pretendard-Regular.woff2", FONT_SANS), ("NotoSerifKR-Bold.woff2", FONT_SERIF)]
    for out_name, src in targets:
        if not src.exists():
            print(f"[fonts] {src} 없음 — 건너뜀", file=sys.stderr)
            continue
        try:
            opts = subset.Options()
            opts.flavor = "woff2"
            opts.font_number = 0  # TTC collections (fonts-noto-cjk in CI) need an explicit face index
            opts.layout_features = ["*"]
            opts.name_IDs = ["*"]
            opts.notdef_outline = True
            opts.drop_tables += ["DSIG"]
            font = subset.load_font(str(src), opts)
            sub = subset.Subsetter(options=opts)
            sub.populate(text=text)
            sub.subset(font)
            subset.save_font(font, str(fonts_dir / out_name), opts)
            made.append(out_name)
        except Exception as e:  # pragma: no cover
            print(f"[fonts] {out_name} 생성 실패: {e}", file=sys.stderr)
    return made


class OgMaker:
    def __init__(self):
        try:
            from PIL import Image, ImageDraw, ImageFont
            self.Image, self.ImageDraw, self.ImageFont = Image, ImageDraw, ImageFont
            self.ok = True
        except Exception as e:  # pragma: no cover
            print(f"[og] Pillow 없음 — 공유 그림을 건너뜁니다 ({e})", file=sys.stderr)
            self.ok = False
        self._cache = {}

    def _font(self, path: Path, size):
        key = (str(path), size)
        if key not in self._cache:
            try:
                self._cache[key] = self.ImageFont.truetype(str(path), size)
            except Exception:
                self._cache[key] = self.ImageFont.load_default()
        return self._cache[key]

    def _wrap(self, draw, text, font, max_w):
        lines = []
        for para in str(text).split("\n"):
            line = ""
            for ch in para:
                if draw.textlength(line + ch, font=font) > max_w and line:
                    lines.append(line)
                    line = ch
                else:
                    line += ch
            lines.append(line)
        return lines

    def make(self, out_path: Path, title, eyebrow, foot):
        if not self.ok:
            return False
        W, H = 1200, 630
        img = self.Image.new("RGB", (W, H), "#F3EEE3")
        d = self.ImageDraw.Draw(img)
        d.rectangle([30, 30, W - 31, H - 31], outline="#221D17", width=4)
        d.rectangle([46, 46, W - 47, H - 47], outline="#B9AB92", width=2)
        d.rectangle([78, 78, 134, 134], fill="#A3352A")
        seal = self._font(FONT_SERIF, 34)
        d.text((106, 106), "챙", font=seal, fill="#F7F1E4", anchor="mm")
        f_word = self._font(FONT_SERIF, 40)
        d.text((152, 106), "챙김", font=f_word, fill="#221D17", anchor="lm")
        f_small = self._font(FONT_SANS_BOLD, 24)
        d.text((W - 78, 106), eyebrow, font=f_small, fill="#5B5245", anchor="rm")

        f_title = self._font(FONT_SERIF, 62)
        lines = self._wrap(d, title, f_title, W - 160)[:3]
        y = 220 if len(lines) <= 2 else 186
        for ln in lines:
            d.text((78, y), ln, font=f_title, fill="#221D17")
            y += 82
        d.line([78, H - 118, W - 78, H - 118], fill="#B9AB92", width=2)
        f_foot = self._font(FONT_SANS_REG, 26)
        d.text((78, H - 88), foot, font=f_foot, fill="#5B5245")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(out_path, "PNG", optimize=True)
        return True


# ───────────────────────────────────────────────────────────── builder
class Builder:
    def __init__(self, dataset, out_dir: Path, today: dt.date, site_url: str = "", repo_url: str = ""):
        self.d = dataset
        self.out = out_dir
        self.today = today
        self.site_url = (site_url or "").rstrip("/")
        self.repo_url = repo_url or ""
        self.is_fixture = bool(dataset.get("is_fixture"))
        ws = parse_iso(dataset.get("week_start") or "") or today
        self.week_start = ws
        self.week_label = week_label(ws)
        self.edition = ko_date(ws)
        self.edition_short = f"{ws.year}년 {ws.month}월 {ws.day}일"
        self.og = OgMaker()
        self.pages = []  # (path, changefreq, priority)
        self.og_jobs = []
        # enrich questions with display fields
        for slug, q in self.d.get("questions", {}).items():
            q["week_label"] = self.week_label
            q.setdefault("genrank_url", self.d["site"]["home"])
        self.surfaces_total = len(self.d.get("surfaces", []))

    # ---- shared pieces ------------------------------------------------
    def attr_line(self, extra=""):
        line = f"출처: GenRank.com · 측정 주 {esc(self.week_label)} ({esc(self.edition)} 에디션)"
        return f"{line}{(' · ' + extra) if extra else ''}"

    def og_path_for(self, key):
        return f"og/{slugify(key)}.png"

    def og_abs(self, key):
        p = self.og_path_for(key)
        return f"{self.site_url}/{p}" if self.site_url else p

    def layout(self, *, title, desc, path, root, body, og_key, og_title, og_eyebrow, jsonld=None, script=False):
        canonical = f"{self.site_url}/{path}" if self.site_url else ""
        og_image = self.og_abs(og_key)
        self.og_jobs.append((self.out / self.og_path_for(og_key), og_title, og_eyebrow,
                             f"출처: GenRank.com · {self.week_label} 측정"))
        ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>' if jsonld else ""
        banner = ""
        if self.is_fixture:
            banner = ('<div class="fixture-banner" role="note"><div class="wrap"><b>샘플 데이터 미리보기</b> — '
                      '지금 화면의 브랜드·수치는 실제 GenRank.com 측정값이 아닙니다. API 키로 실제 측정을 불러와 다시 빌드하면 '
                      '이 배지가 사라집니다.</div></div>')
        canon = f'<link rel="canonical" href="{esc(canonical)}">' if canonical else ""
        og_url = f'<meta property="og:url" content="{esc(canonical)}">' if canonical else ""
        return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="theme-color" content="#F3EEE3">
<meta name="robots" content="index,follow">
{canon}
<meta property="og:type" content="website">
<meta property="og:site_name" content="챙김">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{esc(og_image)}">
{og_url}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{esc(og_image)}">
<link rel="stylesheet" href="{root}assets/style.css">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='3' fill='%23A3352A'/%3E%3Ctext x='16' y='23' font-size='20' text-anchor='middle' fill='%23F7F1E4' font-family='serif' font-weight='700'%3E챙%3C/text%3E%3C/svg%3E">
{ld}
</head>
<body>
<a class="skip" href="#main">본문으로 바로 가기</a>
{banner}
<header class="top"><div class="wrap">
  <a class="wordmark" href="{root}"><span class="seal" aria-hidden="true">챙</span>챙김</a>
  <nav aria-label="안내"><a href="{root}how/">계산 원칙</a><a href="{root}#thisweek">이번 주 질문</a><a href="{esc(self.d['site']['home'])}" rel="noopener">GenRank.com</a></nav>
</div></header>
<main id="main" class="wrap">
{body}
</main>
<footer class="foot"><div class="wrap">
  <p class="src">출처: GenRank.com · 측정 주 {esc(self.week_label)} ({esc(self.edition)} 에디션, 방법론 {esc(self.d.get('methodology_version') or '')})</p>
  <p>GenRank.com Data 이용약관(3조)에 따라 순위·수치를 인용하고 요약합니다. AI 추천은 품질의 순위가 아니며, 브랜드에 대한 GenRank.com의 보증이 아닙니다.</p>
  <p>화면의 수치는 GenRank.com API v2 응답을 집계한 것입니다.{(' 저장소: ' + esc(self.repo_url)) if self.repo_url else ''}</p>
  <nav aria-label="바닥글"><a href="{root}">준비표 만들기</a><a href="{root}how/">계산 원칙과 출처</a><a href="{esc(self.d['site']['api'])}" rel="noopener">GenRank API 문서</a><a href="{esc(self.d['site']['data_license'])}" rel="noopener">데이터 이용약관</a></nav>
</div></footer>
{'<script src="' + root + 'assets/app.js" defer></script>' if script else ''}
</body>
</html>
"""

    # ---- index --------------------------------------------------------
    def build_index(self):
        d = self.d
        rels = d.get("relations", [])
        chips = []
        for r in rels:
            checked = " checked" if r["key"] == "parents" else ""
            chips.append(f'<label class="chip"><input type="radio" name="rel" value="{esc(r["key"])}"{checked}>'
                         f'<span>{esc(r["label"])}</span></label>')
        default_date = (self.today + dt.timedelta(days=21)).isoformat()
        form = f"""<form id="plan-form" class="form-col" novalidate>
  <h2>누구의 무슨 날인가요?</h2>
  <p class="hint">관계와 날짜만 넣으면 오늘 할 일을 순서대로 보여 줍니다.</p>
  <fieldset>
    <legend>관계</legend>
    <div class="chips">{''.join(chips)}</div>
  </fieldset>
  <div class="field">
    <label class="label" for="to">호칭 (선택)</label>
    <input id="to" type="text" maxlength="20" placeholder="예: 어머니, 엄마, 지수" autocomplete="off">
  </div>
  <div class="field">
    <label class="label" for="date">그날 날짜</label>
    <input id="date" type="date" value="{default_date}" min="2000-01-01" max="2099-12-31">
    <p class="sub">오늘({self.today.isoformat()})부터 21일 뒤를 기본으로 넣어 두었어요.</p>
  </div>
  <button type="submit" class="btn btn-accent btn-block">준비표 만들기</button>
  <section class="saved-people" id="saved-people" hidden>
    <h3>이 기기에 저장한 사람</h3>
    <ul id="saved-list"></ul>
  </section>
</form>"""

        # static first question of parents for no-JS / first paint
        q = None
        parents = next((r for r in rels if r["key"] == "parents"), rels[0] if rels else None)
        if parents and parents.get("question_slugs"):
            q = d["questions"].get(parents["question_slugs"][0])
        ssr = self._ssr_plan(q)

        # this week's questions
        qrows = []
        for slug, qq in d.get("questions", {}).items():
            top = qq.get("tally", [])[:3]
            names = ", ".join(f'<b>{esc(t["name"])}</b> (AI {self.surfaces_total}곳 중 {t["surface_count"]}곳)' for t in top)
            qrows.append(f"""<li class="qrow">
  <h3><a href="q/{esc(slug)}/">{esc(qq['text'])}</a></h3>
  <p class="qmeta">GenRank.com 질문 · {esc(self.week_label)} 측정 · 응답 {qq['answers_ok']}개 / {qq['answers_total']}개 · 브랜드 {qq['insight']['total_brands']}개</p>
  <p class="qnames">{names}</p>
  <p class="qlinks"><a href="q/{esc(slug)}/">이 질문의 AI 답 전체 보기</a><a href="{esc(qq['genrank_url'])}" rel="noopener">GenRank.com 원문</a></p>
</li>""")

        facts = []
        for slug, qq in list(d.get("questions", {}).items())[:6]:
            ins = qq.get("insight", {})
            n = ins.get("surfaces_total", self.surfaces_total)
            sentence = (f"‘{qq['text']}’ 질문에서 AI {n}곳은 모두 {ins.get('total_brands', 0)}개의 이름을 불렀어요. "
                        f"그중 {ins.get('single_surface', 0)}개는 단 한 곳의 AI만 불렀고, {n}곳 모두가 부른 이름은 "
                        f"{ins.get('all_surfaces', 0)}개예요.")
            facts.append(f'<li>{esc(sentence)}<small>근거: <a href="q/{esc(slug)}/">이 질문의 집계</a> · 출처: GenRank.com · {esc(self.week_label)} 측정</small></li>')

        stats = d.get("stats", {})
        body = f"""
<section class="hero">
  <p class="eyebrow">생신·기념일 준비 수첩 · <span class="week">{esc(self.week_label)} · {esc(self.edition_short)} 에디션</span></p>
  <h1>어머니 생신 D-21,<br>AI 6곳이 이번 주 가장 많이 부른 선물부터 챙겨요.</h1>
  <p class="lede">관계와 날짜를 넣으면 오늘 할 일을 순서대로 보여 줍니다. 후보는 GenRank.com이 이번 주 AI 6곳에 직접 묻고 센 답에서 나오고, 카드와 캘린더 알림까지 이 화면에서 끝나요.</p>
</section>
<section class="app" aria-label="준비표 만들기">
  {form}
  <div class="plan" id="plan" aria-live="polite">
    {ssr}
  </div>
</section>

<section class="section" id="thisweek">
  <h2>이번 주 AI가 선물 질문에서 부른 이름</h2>
  <p class="sub">GenRank.com이 이번 주({esc(self.week_label)}) AI 서비스 {self.surfaces_total}곳에 선물 질문 {stats.get('questions', len(d.get('questions', {})))}개를 물어 받은 답변 {stats.get('answers_ok', 0)}개(전체 {stats.get('answers_total', 0)}개)에서, 이름이 나온 횟수를 셌습니다.</p>
  <ul class="qlist">{''.join(qrows) or '<li class="qrow">아직 질문 데이터가 없습니다.</li>'}</ul>
</section>

<section class="section" id="facts">
  <h2>순위표에는 없는 것</h2>
  <p class="sub">질문별 답변 원문에서 브랜드 이름을 세어 보면, AI 6곳이 얼마나 같은 이름을 부르는지가 보입니다. 후보를 고를 때 이 숫자를 먼저 봤어요.</p>
  <ol class="factlist">{''.join(facts) or '<li>아직 계산할 질문이 없습니다.</li>'}</ol>
</section>
"""
        embed = self._embed_dataset()
        script_json = f'<script id="dataset" type="application/json">{json.dumps(embed, ensure_ascii=False).replace("</", "<\\/")}</script>'
        body += script_json
        desc = (f"어머니 생신 D-21. GenRank.com이 이번 주 AI {self.surfaces_total}곳에 물은 선물 질문 답변에서 가장 많이 불린 "
                f"브랜드를 근거와 함께 보여 주고, D-day 준비표·생신 카드·캘린더 알림(.ics)까지 만들어 줍니다.")
        jsonld = {"@context": "https://schema.org", "@type": "WebApplication", "name": "챙김",
                  "inLanguage": "ko", "applicationCategory": "LifestyleApplication",
                  "operatingSystem": "Any", "description": desc,
                  "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"}}
        page = self.layout(title="챙김 — 어머니 생신 D-21, AI 6곳이 이번 주 가장 많이 부른 선물부터 챙겨요",
                           desc=desc, path="", root="", body=body, og_key="home",
                           og_title="어머니 생신 D-21, AI가 이번 주 부른 선물부터 챙겨요",
                           og_eyebrow=f"생신 준비 수첩 · {self.week_label}", jsonld=jsonld, script=True)
        (self.out / "index.html").write_text(page, encoding="utf-8")
        self.pages.append(("", "daily", "1.0"))

    def _ssr_plan(self, q):
        """Server-rendered first paint / no-JS preview for the parents question."""
        d = self.d
        default_date = self.today + dt.timedelta(days=21)
        picks = ""
        fact = ""
        if q:
            rows = []
            for i, t in enumerate(q.get("tally", [])[:4], start=1):
                b = d.get("brands", {}).get(t["slug"], {})
                url = b.get("genrank_url") or q["genrank_url"]
                rows.append(f"""<li class="pick"><div class="pick-row"><span class="pick-order">{i}</span>
<a class="pick-name" href="b/{esc(t['slug'])}/">{esc(t['name'])}</a>
<span class="pick-count">AI {self.surfaces_total}곳 중 {t['surface_count']}곳</span></div>
<p class="pick-ev">AI {self.surfaces_total}곳 중 {t['surface_count']}곳이 이름을 불렀어요. 답변 {t['named_count']}개에서 불렸고 평균 {t['mean_rank']}위. · {esc(self.week_label)} 측정</p>
<p class="pick-links"><a href="{esc(url)}" rel="noopener">GenRank.com에서 이 브랜드 보기</a><a href="q/{esc(q['slug'])}/">이 질문의 AI 답 전체</a></p></li>""")
            ins = q.get("insight", {})
            n = ins.get("surfaces_total", self.surfaces_total)
            fact = (f"<p class='fact'><b>이 질문에서 AI {n}곳은 모두 {ins.get('total_brands', 0)}개의 이름을 불렀어요. "
                    f"그중 {ins.get('single_surface', 0)}개는 단 한 곳의 AI만 불렀고, {n}곳 모두가 부른 이름은 {ins.get('all_surfaces', 0)}개예요.</b>"
                    f"<span class='src'>출처: GenRank.com · {esc(self.week_label)} 측정 · <a href='q/{esc(q['slug'])}/'>질문 원문</a></span></p>")
            picks = f"<ul class='picks'>{''.join(rows)}</ul>{fact}"
        else:
            picks = "<p class='notice'>선물 질문 데이터가 아직 없습니다.</p>"
        return f"""<div class="plan-head">
  <p class="dday"><strong>D-21</strong><span class="who">부모님 생신</span></p>
  <p class="plan-when">{ko_date(default_date)} · 정적 미리보기 ({self.today.isoformat()} 기준)</p>
  <p class="now-line">오늘 할 일: <b>후보 정하기</b> — D-21 ~ D-15 사이. 날짜나 관계를 바꾸면 자바스크립트가 다시 계산합니다.</p>
</div>
<ol class="steps">
  <li class="step is-now" data-step="pick">
    <div class="step-head"><span class="step-no">1</span><h3>후보 정하기</h3><span class="step-tag">오늘 할 일</span><span class="when">D-21 ~ D-15</span></div>
    <p class="step-guide">AI 6곳이 이번 주 가장 많이 함께 부른 이름부터 보세요. 마음에 드는 후보를 하나 정하면 다음 단계가 열립니다.</p>
    {picks}
  </li>
  <li class="step" data-step="order"><div class="step-head"><span class="step-no">2</span><h3>주문하기</h3><span class="when">D-14 ~ D-4</span></div>
    <p class="step-guide">고른 후보의 공식 홈페이지에서 가격과 배송일을 확인하고 주문합니다.</p></li>
  <li class="step" data-step="book"><div class="step-head"><span class="step-no">3</span><h3>자리·케이크</h3><span class="when">D-10 ~ D-2</span></div>
    <p class="step-guide">식사 자리와 케이크를 예약하고, 가족에게 날짜를 알립니다.</p></li>
  <li class="step" data-step="letter"><div class="step-head"><span class="step-no">4</span><h3>마음 준비</h3><span class="when">D-3 ~ D-1</span></div>
    <p class="step-guide">한 줄을 넣어 생신 카드를 저장하거나 기기 목소리로 읽어 줍니다.</p></li>
  <li class="step" data-step="day"><div class="step-head"><span class="step-no">5</span><h3>전달</h3><span class="when">D-day</span></div>
    <p class="step-guide">선물을 전하고 사진 한 장을 남깁니다.</p></li>
</ol>
<p class="plan-foot">자바스크립트가 켜지면 이 미리보기가 오늘 날짜·고른 관계에 맞는 준비표로 바뀝니다. 출처: GenRank.com · {esc(self.week_label)} 측정</p>"""

    def _embed_dataset(self):
        d = self.d
        qs = {}
        for slug, q in d.get("questions", {}).items():
            qs[slug] = {
                "slug": slug, "text": q["text"], "tally": q.get("tally", []), "insight": q.get("insight", {}),
                "week_label": self.week_label, "genrank_url": q.get("genrank_url", d["site"]["home"]),
            }
        brands = {s: {"name": b.get("name", s), "website": b.get("website", ""),
                      "genrank_url": b.get("genrank_url", d["site"]["home"])}
                  for s, b in d.get("brands", {}).items()}
        return {
            "week_start": d.get("week_start", ""), "week_label": self.week_label,
            "edition_date": self.edition, "is_fixture": self.is_fixture,
            "surfaces_total": self.surfaces_total,
            "relations": d.get("relations", []),
            "questions": qs, "brands": brands,
        }

    # ---- question page ------------------------------------------------
    def build_question(self, slug, q):
        d = self.d
        n = self.surfaces_total
        ins = q.get("insight", {})
        rows = []
        for i, t in enumerate(q.get("tally", []), start=1):
            b = d.get("brands", {}).get(t["slug"])
            name = (f'<a class="nm" href="../../b/{esc(t["slug"])}/">{esc(t["name"])}</a>' if b
                    else f'<span class="nm">{esc(t["name"])}</span>')
            surf_link = b["genrank_url"] if b else q["genrank_url"]
            rows.append(f"""<li class="rank-row"><span class="r">{i}</span>{name}
<span class="sc">AI {n}곳 중 {t['surface_count']}곳</span>
<p class="det">답변 {t['named_count']}개에서 이름이 나왔고, 나온 답변에서의 평균 순위는 {t['mean_rank']}위·가장 앞선 순위 {t['best_rank']}위예요. <a href="{esc(surf_link)}" rel="noopener">GenRank.com에서 이 브랜드 보기</a></p></li>""")
        surfaces = []
        for s in q.get("surfaces", []):
            if s.get("status") != "ok" or not s.get("named"):
                note = "빈 답변" if s.get("status") == "empty" else ("호출 실패" if s.get("status") == "failed" else "이름 없음")
                surfaces.append(f'<li><span class="sn">{esc(s["name"])}</span><span class="sv off">{note} — 이번 주에는 이름이 나오지 않았어요.</span></li>')
            else:
                names = ", ".join(f'{e["rank"]}위 {esc(e["name"])}' for e in s["named"][:8])
                surfaces.append(f'<li><span class="sn">{esc(s["name"])}</span><span class="sv">{names}</span></li>')
        cited = "".join(
            f'<li>{esc(c["domain"])} <span class="m">{esc(c.get("type") or "유형 미분류")} · 답변 {c["answers"]}개가 인용</span></li>'
            for c in q.get("cited_domains", [])) or "<li>이번 주 답변에는 인용 출처가 없었어요.</li>"

        rel_keys = [r["key"] for r in d.get("relations", []) if slug in (r.get("question_slugs") or [])]
        cta = ""
        if rel_keys:
            r = next(rr for rr in d["relations"] if rr["key"] == rel_keys[0])
            cta = (f'<p><a class="btn btn-accent" href="../../?rel={esc(r["key"])}">이 질문으로 {esc(r["label"])} '
                   f'{"생신" if r["key"] == "parents" else "생일"} 준비표 만들기</a></p>')
        cats = [d["categories"][k] for k in q.get("categories", []) if k in d.get("categories", {})]
        cat_links = "".join(f'<li><a href="../../c/{esc(c["key"])}/">{esc(c["name_ko"])}</a> <span class="m">이 카테고리 순위와 질문</span></li>' for c in cats)
        body = f"""
<div class="page-head">
  <p class="crumb"><a href="../../">챙김</a> / 질문 / {esc(self.week_label)}</p>
  <p class="eyebrow">GenRank.com 질문 · <span class="week">{esc(self.week_label)} · {esc(self.edition_short)} 에디션</span></p>
  <h1>{esc(q['text'])}</h1>
  <p class="lede">이 질문을 이번 주 AI 서비스 {n}곳에 물어 받은 답변 {q['answers_total']}개 가운데 {q['answers_ok']}개에서 이름이 나왔습니다. 이름이 나온 답변 수와 몇 곳의 AI가 불렀는지를 세었어요.</p>
</div>
<div class="callout">
  <h2>이 질문에서만 보이는 것</h2>
  <p>AI {n}곳은 모두 <b>{ins.get('total_brands', 0)}개</b>의 이름을 불렀어요. 그중 <b>{ins.get('single_surface', 0)}개</b>는 단 한 곳의 AI만, <b>{ins.get('majority', 0)}개</b>는 과반(4곳 이상)이, <b>{ins.get('all_surfaces', 0)}개</b>는 {n}곳 모두가 불렀습니다. 그래서 준비표는 ‘몇 곳이 함께 불렀는지’가 큰 이름부터 앞에 둡니다.</p>
  <p class="note">출처: GenRank.com · {esc(self.week_label)} 측정 · 질문 유형: {esc(q.get('intent_label') or q.get('intent') or '–')}</p>
</div>
{cta}
<h2 class="section" style="padding-bottom:0">AI {n}곳이 부른 이름</h2>
<p class="sub">‘AI {n}곳 중 N곳’은 이 질문의 답변 {q['answers_ok']}개에서 그 이름을 말한 AI 서비스 수예요.</p>
<ol class="rank-list">{''.join(rows) or '<li class="rank-row"><span class="r">–</span><span>이번 주 답변에는 이름이 없었어요.</span></li>'}</ol>

<h2 class="section" style="padding-bottom:0">어느 AI가 무엇을 말했나</h2>
<ul class="surfaces">{''.join(surfaces)}</ul>

<h2 class="section" style="padding-bottom:0">이 답변이 인용한 곳</h2>
<ul class="plain">{cited}</ul>
<p class="plan-foot">인용 수는 이 질문의 답변 중 그 도메인을 참고한 답변 수예요. 출처 유형은 GenRank.com 분류를 그대로 옮겼습니다.</p>

<h2 class="section" style="padding-bottom:0">같은 데이터 더 보기</h2>
<ul class="plain">
  <li><a href="{esc(q['genrank_url'])}" rel="noopener">GenRank.com의 이 질문 페이지</a><span class="m">원문 답변·주별 변화·지역 결과가 있어요</span></li>
  {cat_links}
</ul>
<p class="plan-foot">출처: GenRank.com · 측정 주 {esc(self.week_label)} · 이 페이지의 모든 수치는 GET /questions/{esc(slug)}/results 응답을 집계한 것입니다.</p>
"""
        title = f"{q['text']} — AI {n}곳이 부른 이름 | 챙김"
        desc = (f"GenRank.com {self.week_label} 측정. ‘{q['text']}’에 AI {n}곳이 부른 이름 {ins.get('total_brands', 0)}개 중 "
                f"{n}곳 모두가 부른 이름 {ins.get('all_surfaces', 0)}개. 답변 {q['answers_ok']}개에서 센 근거와 출처.")
        jsonld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{
            "@type": "Question", "name": q["text"],
            "acceptedAnswer": {"@type": "Answer", "text": f"GenRank.com {self.week_label} 측정 기준, AI {n}곳이 부른 이름은 {ins.get('total_brands', 0)}개이며 그중 {n}곳 모두가 부른 이름은 {ins.get('all_surfaces', 0)}개입니다."}}]}
        page = self.layout(title=title, desc=desc, path=f"q/{slug}/", root="../../", body=body,
                           og_key=f"q-{slug}", og_title=q["text"], og_eyebrow=f"AI {n}곳이 부른 이름 · {self.week_label}", jsonld=jsonld)
        (self.out / "q" / slug).mkdir(parents=True, exist_ok=True)
        (self.out / "q" / slug / "index.html").write_text(page, encoding="utf-8")
        self.pages.append((f"q/{slug}/", "weekly", "0.8"))

    # ---- category page ------------------------------------------------
    def build_category(self, key, c):
        rows = []
        for r in c.get("top", []):
            b = self.d.get("brands", {}).get(r["slug"])
            name = (f'<a class="nm" href="../../b/{esc(r["slug"])}/">{esc(r["name"])}</a>' if b
                    else f'<span class="nm">{esc(r["name"])}</span>')
            prev = r.get("previous_rank")
            if prev is None:
                delta = "지난 에디션에는 상위권 밖이었어요"
            elif prev == r["rank"]:
                delta = "지난 에디션과 같은 자리"
            else:
                delta = f"지난 에디션 {prev}위"
            rows.append(f"""<li class="rank-row"><span class="r">{r['rank']}</span>{name}
<span class="sc">점수 {r['score']}</span><p class="det">{delta} · {esc(self.week_label)} 측정</p></li>""")
        qs = [self.d["questions"][s] for s in c.get("question_slugs", []) if s in self.d.get("questions", {})]
        qli = "".join(f'<li><a href="../../q/{esc(q["slug"])}/">{esc(q["text"])}</a><span class="m">AI {self.surfaces_total}곳이 부른 이름 {q["insight"]["total_brands"]}개 · {esc(self.week_label)} 측정</span></li>' for q in qs)
        body = f"""
<div class="page-head">
  <p class="crumb"><a href="../../">챙김</a> / 카테고리 / {esc(self.week_label)}</p>
  <p class="eyebrow">GenRank.com 카테고리 · <span class="week">{esc(self.week_label)} · {esc(self.edition_short)} 에디션</span></p>
  <h1>{esc(c['name_ko'])}</h1>
  <p class="lede">이 카테고리 순위에 오른 이름 {c.get('total', 0)}개 가운데 상위 10개예요. 점수는 이 카테고리 질문들의 답변에서 이름이 얼마나 자주·앞에 나왔는지를 더한 값이라, 같은 카테고리 안에서만 비교할 수 있어요.</p>
</div>
<ol class="rank-list">{''.join(rows) or '<li class="rank-row"><span class="r">–</span><span>순위 자료가 없습니다.</span></li>'}</ol>
<h2 class="section" style="padding-bottom:0">이 카테고리의 선물 질문</h2>
<ul class="plain">{qli or '<li>이 카테고리에서 다룬 선물 질문이 아직 없어요.</li>'}</ul>
<h2 class="section" style="padding-bottom:0">같은 데이터 더 보기</h2>
<ul class="plain">
  <li><a href="{esc(c['genrank_url'])}" rel="noopener">GenRank.com의 이 카테고리 페이지</a><span class="m">전체 순위·주별 추이·AI별 언급·지역 결과가 있어요</span></li>
  <li><a href="../../">챙김 준비표로 돌아가기</a><span class="m">이 카테고리 선물 질문에서 뽑은 후보로 생신 준비표를 만들어요</span></li>
</ul>
<p class="plan-foot">출처: GenRank.com · 측정 주 {esc(self.week_label)} · GET /categories/{esc(key)}/rankings 응답을 요약했습니다. GenRank.com 순위는 AI 추천의 빈도를 잰 것이지 품질 순위가 아닙니다.</p>
"""
        title = f"{c['name_ko']} — AI가 부른 이름 상위 10개 ({self.week_label}) | 챙김"
        desc = f"GenRank.com {self.week_label} 측정. {c['name_ko']} 카테고리에서 AI {self.surfaces_total}곳이 가장 많이 부른 이름 상위 10개와 점수, 관련 선물 질문."
        page = self.layout(title=title, desc=desc, path=f"c/{key}/", root="../../", body=body,
                           og_key=f"c-{key}", og_title=f"{c['name_ko']} — AI가 부른 이름", og_eyebrow=f"카테고리 순위 · {self.week_label}",
                           jsonld={"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                               {"@type": "ListItem", "position": 1, "name": "챙김", "item": f"{self.site_url}/" if self.site_url else "챙김"},
                               {"@type": "ListItem", "position": 2, "name": c["name_ko"]}]})
        (self.out / "c" / key).mkdir(parents=True, exist_ok=True)
        (self.out / "c" / key / "index.html").write_text(page, encoding="utf-8")
        self.pages.append((f"c/{key}/", "weekly", "0.7"))

    # ---- brand page ---------------------------------------------------
    def build_brand(self, slug, b):
        mentioning = []
        for qs, q in self.d.get("questions", {}).items():
            for t in q.get("tally", []):
                if t["slug"] == slug:
                    mentioning.append((q, t))
                    break
        ev = "".join(
            f'<li><a href="../../q/{esc(q["slug"])}/">{esc(q["text"])}</a>'
            f'<span class="m">AI {self.surfaces_total}곳 중 {t["surface_count"]}곳이 이름을 부름 · 답변 {t["named_count"]}개에서 · 평균 {t["mean_rank"]}위 · {esc(self.week_label)} 측정</span></li>'
            for q, t in mentioning) or "<li>이번 주 선물 질문에서는 이름이 나오지 않았어요.</li>"
        ranks = "".join(f'<li><a href="../../c/{esc(c["key"])}/">{esc(c["name_ko"])}</a> <span class="m">GenRank.com 순위 {c["rank"]}위 / 전체 {c["total"]}개</span></li>'
                        for c in b.get("category_ranks", []) if c.get("rank")) or "<li>카테고리 순위 자료가 없습니다.</li>"
        site = (f'<p><a class="link-out" href="{esc(b["website"])}" rel="noopener nofollow" target="_blank">공식 홈페이지 열기</a></p>'
                if b.get("website") else '<p class="plan-when">공식 홈페이지 주소는 GenRank.com에 아직 등록되어 있지 않아요.</p>')
        rel = next((r["key"] for r in self.d.get("relations", []) if any(qs in (r.get("question_slugs") or []) for q, t in mentioning for qs in [q["slug"]])), None)
        cta = f'<p><a class="btn btn-accent" href="../../?rel={esc(rel)}">이 이름으로 생신 준비표 만들기</a></p>' if rel else ""
        desc_text = b.get("description") or ""
        body = f"""
<div class="page-head">
  <p class="crumb"><a href="../../">챙김</a> / 브랜드 / {esc(self.week_label)}</p>
  <p class="eyebrow">GenRank.com 브랜드 · <span class="week">{esc(self.week_label)} · {esc(self.edition_short)} 에디션</span></p>
  <h1>{esc(b['name'])}</h1>
  <p class="lede">{esc(desc_text) if desc_text else ('이 이름은 이번 주 GenRank.com 선물 질문의 AI 답변에서 이름이 나온 곳이에요.' if mentioning else '이번 주 선물 질문에서는 이름이 나오지 않았어요.')}</p>
  {site}
</div>
{cta}
<h2 class="section" style="padding-bottom:0">이 이름을 부른 선물 질문</h2>
<ul class="plain">{ev}</ul>
<h2 class="section" style="padding-bottom:0">GenRank.com 카테고리 순위</h2>
<ul class="plain">{ranks}</ul>
<h2 class="section" style="padding-bottom:0">같은 데이터 더 보기</h2>
<ul class="plain">
  <li><a href="{esc(b['genrank_url'])}" rel="noopener">GenRank.com의 이 브랜드 페이지</a><span class="m">전체 질문·함께 언급된 브랜드·인용 출처가 있어요</span></li>
  <li><a href="../../">챙김 준비표로 돌아가기</a></li>
</ul>
<p class="plan-foot">출처: GenRank.com · 측정 주 {esc(self.week_label)} · GET /entities/{esc(b.get('id') or slug)}/overview 와 /questions/{{slug}}/results 응답을 요약했습니다.</p>
"""
        title = f"{b['name']} — AI가 부른 선물 질문과 순위 ({self.week_label}) | 챙김"
        desc = f"GenRank.com {self.week_label} 측정. AI {self.surfaces_total}곳이 {b['name']}을(를) 부른 선물 질문 {len(mentioning)}개와 근거, 카테고리 순위."
        page = self.layout(title=title, desc=desc, path=f"b/{slug}/", root="../../", body=body,
                           og_key=f"b-{slug}", og_title=f"{b['name']} — AI가 부른 선물 질문", og_eyebrow=f"브랜드 · {self.week_label}")
        (self.out / "b" / slug).mkdir(parents=True, exist_ok=True)
        (self.out / "b" / slug / "index.html").write_text(page, encoding="utf-8")
        self.pages.append((f"b/{slug}/", "weekly", "0.6"))

    # ---- how page -----------------------------------------------------
    def build_how(self):
        d = self.d
        st = d.get("stats", {})
        surfaces = ", ".join(s.get("name", s.get("model_id", "")) for s in d.get("surfaces", []))
        qs = ", ".join(f'<code>{esc(k)}</code>' for k in list(d.get("questions", {}).keys())[:12]) or "–"
        body = f"""
<div class="page-head">
  <p class="crumb"><a href="../">챙김</a> / 계산 원칙</p>
  <p class="eyebrow">계산 원칙 · 출처 · 한계</p>
  <h1>이 숫자는 어디서 왔나</h1>
</div>
<div class="prose">
  <h2>무엇을 하는 곳인가</h2>
  <p>챙김은 부모님·배우자·친구의 생신이나 기념일을 앞두고, 그날까지 남은 날수(D-day)에 맞춰 할 일을 순서대로 보여 주는 준비표입니다. 1단계 ‘후보 정하기’의 이름과 근거는 GenRank.com이 이번 주 AI 서비스에 선물 질문을 묻고 받은 답변에서 직접 셉니다.</p>

  <h2>이번에 읽은 측정</h2>
  <dl class="kv">
    <dt>측정 주</dt><dd>{esc(self.week_label)} · {esc(self.edition)} 에디션 · 방법론 {esc(d.get('methodology_version') or '')}</dd>
    <dt>AI 서비스</dt><dd>{esc(surfaces)} ({st.get('surfaces', self.surfaces_total)}곳)</dd>
    <dt>선물 질문</dt><dd>{st.get('questions', 0)}개</dd>
    <dt>받은 답변</dt><dd>{st.get('answers_ok', 0)}개 (빈 답·실패 포함 전체 {st.get('answers_total', 0)}개)</dd>
    <dt>이름이 나온 브랜드</dt><dd>{st.get('brands', 0)}개</dd>
    <dt>카테고리</dt><dd>{st.get('categories', 0)}개</dd>
  </dl>

  <h2>어떻게 세나</h2>
  <ol>
    <li><b>몇 곳의 AI가 불렀나(surface_count)</b>: 질문 하나의 답변 {st.get('surfaces', self.surfaces_total)}개 중 그 이름을 말한 AI 서비스 수. 6곳 모두가 부르면 ‘함께 불린’ 이름으로 봅니다.</li>
    <li><b>답변 몇 개에서 나왔나(named_count)</b>: 같은 질문의 답변 중 이름이 등장한 답변 수.</li>
    <li><b>평균 순위(mean_rank)</b>: 답변이 이름을 나열한 순서(1위부터)의 평균. 답변마다 순위를 매기지 않은 경우는 뒤로 둡니다.</li>
    <li><b>후보 순서</b>: ‘몇 곳이 불렀나 → 몇 답변에서 나왔나 → 평균 순위 → 이름’ 순으로 정렬합니다.</li>
    <li><b>D-day</b>: 생일까지 남은 날수. D-21~15 후보 정하기, D-14~4 주문, D-10~2 자리·케이크, D-3~1 카드, D-day 전달의 다섯 단계로 나눕니다. 브라우저의 오늘 날짜로 계산하며 서버로 보내지 않습니다.</li>
  </ol>

  <h2>데이터 출처와 라이선스</h2>
  <p>모든 순위·수치는 <a href="{esc(d['site']['home'])}" rel="noopener">GenRank.com</a> Data(이용약관 3조)를 인용·요약한 것입니다. 출처: GenRank.com. GenRank.com은 특정 브랜드를 보증하지 않으며, 여기의 순위는 ‘AI가 얼마나 자주·앞에 그 이름을 말했는가’를 잰 값이지 제품의 품질 순위가 아닙니다.</p>
  <p>지수 전체를 다시 배포하지 않습니다. 선물 질문 {st.get('questions', 0)}개와 그 질문이 속한 카테고리 {st.get('categories', 0)}개, 그리고 그 답변에 나온 이름만 다룹니다.</p>

  <h2>쓴 GenRank.com API 경로</h2>
  <table>
    <thead><tr><th>경로</th><th>쓰는 곳</th></tr></thead>
    <tbody>
      <tr><td><code>GET /runs?language=ko</code></td><td>가장 최근에 끝난 측정 주 확인</td></tr>
      <tr><td><code>GET /models?language=ko</code></td><td>AI 서비스 6곳의 이름</td></tr>
      <tr><td><code>GET /categories?language=ko&amp;q=…</code></td><td>선물 관련 카테고리 찾기</td></tr>
      <tr><td><code>GET /categories/{{key}}/questions?language=ko</code></td><td>질문 목록과 질문 원문</td></tr>
      <tr><td><code>GET /questions/{{slug}}/results?language=ko</code></td><td>질문별 AI 답변의 이름·인용 출처 (준비표 후보·질문 페이지)</td></tr>
      <tr><td><code>GET /entities/{{id}}/overview?language=ko</code></td><td>브랜드 공식 홈페이지·카테고리 순위 (브랜드 페이지·주문 단계)</td></tr>
      <tr><td><code>GET /categories/{{key}}/rankings?language=ko</code></td><td>카테고리 상위 10개와 점수 (카테고리 페이지)</td></tr>
    </tbody>
  </table>
  <p class="note">API 키는 빌드 서버의 환경변수에만 있고 저장소·화면에는 없습니다. 브라우저는 API를 직접 부르지 않도록 모든 페이지를 정적 HTML로 미리 만듭니다.</p>

  <h2>이번에 읽은 질문</h2>
  <p class="note">{qs}</p>

  <h2>다시 갱신할 때</h2>
  <p>GenRank.com의 한국 지수는 매주 일요일 00:00(KST)에 새 주가 시작되고, 측정이 끝나면 그 주 값은 바뀌지 않습니다. 빌드 때 받은 응답은 주별로 저장해 두고, 새 측정 주가 ‘완료’된 것을 확인한 뒤 다시 받아 페이지를 새로 만듭니다.</p>

  <h2>AI 도구를 쓴 범위</h2>
  <p>이 작품은 GenRank.com 개발·영상 공모전 2027 출품작입니다. 코드·화면 설계·문구 초안·테스트·동기화 스크립트 작성에 AI 코딩 도구를 사용했습니다. 아이디어 선택과 범위, 최종 문구, 참가 등록·배포·제출 결정은 사람이 했습니다. 자세한 구분은 저장소의 <code>ai-usage.md</code>에 적었습니다.</p>

  <h2>한계</h2>
  <ul>
    <li>AI 추천은 품질 순위가 아닙니다. 후보는 ‘AI가 얼마나 많이 불렀는가’의 결과이고, 가격·배송일·재고·영업일은 여기서 알 수 없어 공식 홈페이지에서 확인하도록 안내합니다.</li>
    <li>질문에 ‘부모님’처럼 관계가 들어 있어도 모든 관계의 질문이 따로 있는 것은 아닙니다. 해당 관계의 질문이 없으면 ‘누구에게나’ 질문으로 대신하고 화면에 그 사실을 적습니다.</li>
    <li>측정 주가 오래되면 준비표 위에 “N일 전 측정”이라고 알려 줍니다.</li>
    <li>카드 저장·소리로 읽기·캘린더 파일·클립보드 복사는 브라우저 기능이라 기기에 따라 다르게 동작할 수 있으며, 안 될 때는 화면에 대체 방법을 적습니다.</li>
    <li>체크 표시·고른 후보·쓴 문구는 이 기기 브라우저(localStorage)에만 저장됩니다. 다른 기기로 옮기려면 준비표 주소를 복사해 보내면 됩니다.</li>
  </ul>
</div>
"""
        page = self.layout(title="계산 원칙과 출처 — 챙김", desc="챙김의 후보 순서와 D-day 단계를 어떻게 계산하는지, GenRank.com API 경로·측정 주·라이선스·한계·AI 사용 범위를 설명합니다.",
                           path="how/", root="../", body=body, og_key="how",
                           og_title="계산 원칙과 출처", og_eyebrow="챙김 · 계산 원칙")
        (self.out / "how").mkdir(parents=True, exist_ok=True)
        (self.out / "how" / "index.html").write_text(page, encoding="utf-8")
        self.pages.append(("how/", "monthly", "0.5"))

    def build_404(self):
        from urllib.parse import urlparse
        base = (urlparse(self.site_url).path.rstrip("/") + "/") if self.site_url else "/"
        if not base.startswith("/"):
            base = "/" + base
        body = f"""
<div class="page-head"><p class="eyebrow">404</p><h1>이 주소에는 페이지가 없어요</h1>
<p class="lede">주소가 바뀌었거나 질문이 정리되었을 수 있어요. 준비표 첫 화면이나 계산 원칙으로 돌아가세요.</p>
<p><a class="btn" href="{base}">준비표 만들기</a> <a class="btn btn-line" href="{base}how/">계산 원칙</a></p></div>
"""
        page = self.layout(title="페이지를 찾을 수 없습니다 — 챙김",
                           desc="찾으시는 주소의 페이지가 없습니다. 챙김 준비표 첫 화면이나 계산 원칙과 출처 페이지로 돌아가세요.",
                           path="404.html", root=base, body=body, og_key="404",
                           og_title="페이지를 찾을 수 없습니다", og_eyebrow="404")
        (self.out / "404.html").write_text(page, encoding="utf-8")

    # ---- robots / sitemap ---------------------------------------------
    def build_meta_files(self):
        robots = "User-agent: *\nAllow: /\n"
        if self.site_url:
            robots += f"\nSitemap: {self.site_url}/sitemap.xml\n"
        (self.out / "robots.txt").write_text(robots, encoding="utf-8")
        urls = []
        for path, freq, prio in self.pages:
            loc = f"{self.site_url}/{path}" if self.site_url else path
            urls.append(f"  <url><loc>{esc(loc)}</loc><lastmod>{self.today.isoformat()}</lastmod>"
                        f"<changefreq>{freq}</changefreq><priority>{prio}</priority></url>")
        sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                   + "\n".join(urls) + "\n</urlset>\n")
        (self.out / "sitemap.xml").write_text(sitemap, encoding="utf-8")

    # ---- run ----------------------------------------------------------
    def build(self):
        if self.out.exists():
            shutil.rmtree(self.out)
        self.out.mkdir(parents=True)
        shutil.copytree(ASSETS, self.out / "assets")
        self.build_index()
        for slug, q in self.d.get("questions", {}).items():
            self.build_question(slug, q)
        for key, c in self.d.get("categories", {}).items():
            self.build_category(key, c)
        for slug, b in self.d.get("brands", {}).items():
            self.build_brand(slug, b)
        self.build_how()
        self.build_404()
        self.build_meta_files()

        for out_path, title, eyebrow, foot in self.og_jobs:
            self.og.make(out_path, title, eyebrow, foot)

        # fonts: subset to the characters actually used on the site
        chars = set()
        for p in self.out.rglob("*.html"):
            chars.update(p.read_text(encoding="utf-8"))
        js = self.out / "assets" / "app.js"
        if js.exists():
            chars.update(js.read_text(encoding="utf-8"))
        chars.update(" 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz.,·—–~!?%()[]{}<>/\\'\"‘’“”")
        font_text = "".join(sorted(c for c in chars if ord(c) >= 32))
        made = subset_fonts(self.out / "assets" / "fonts", font_text)
        if made:
            css_path = self.out / "assets" / "style.css"
            css = css_path.read_text(encoding="utf-8")
            face = []
            if "Pretendard-Regular.woff2" in made:
                face.append('@font-face{font-family:"Pretendard";font-style:normal;font-weight:400 700;font-display:swap;'
                            'src:url("fonts/Pretendard-Regular.woff2") format("woff2")}')
            if "NotoSerifKR-Bold.woff2" in made:
                face.append('@font-face{font-family:"Noto Serif KR";font-style:normal;font-weight:700 900;font-display:swap;'
                            'src:url("fonts/NotoSerifKR-Bold.woff2") format("woff2")}')
            css_path.write_text("\n".join(face) + "\n" + css, encoding="utf-8")
        return len(self.pages)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=None, help="dataset.json (default: data/dataset.json, else fixture)")
    ap.add_argument("--out", default=str(ROOT / "site"))
    ap.add_argument("--today", default=None, help="YYYY-MM-DD (default: today)")
    ap.add_argument("--site-url", default="", help="public base URL for canonical / og:url")
    ap.add_argument("--repo-url", default="", help="public repository URL shown in footer/how")
    args = ap.parse_args()

    data_path = Path(args.data) if args.data else (ROOT / "data" / "dataset.json")
    if args.data is None and not data_path.exists():
        data_path = ROOT / "data" / "fixture" / "dataset.json"
        print(f"[build] data/dataset.json 없음 → fixture 사용 ({data_path.relative_to(ROOT)})", file=sys.stderr)
    dataset = json.loads(data_path.read_text(encoding="utf-8"))
    today = parse_iso(args.today) if args.today else dt.date.today()
    b = Builder(dataset, Path(args.out), today, site_url=args.site_url, repo_url=args.repo_url)
    n = b.build()
    print(f"[build] {n} pages → {args.out}  (fixture={b.is_fixture}, week={b.week_label})")


if __name__ == "__main__":
    main()
