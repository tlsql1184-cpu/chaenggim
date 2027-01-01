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
CONFIG = ROOT / "config" / "sources.json"


def load_blind_choices():
    """Plain-language blind-hint phrases per question slug (config/sources.json blind_choices)."""
    try:
        cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        return {k: str(v) for k, v in (cfg.get("blind_choices") or {}).items()}
    except Exception:
        return {}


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
        self.analysis = dataset.get("analysis") or {}
        self.blind = load_blind_choices()
        self.fallback_notice = dataset.get("fallback_notice") or ""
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
        if self.fallback_notice:
            banner += ('<div class="fallback-banner" role="alert"><div class="wrap"><b>지난 측정으로 보여 드려요</b> — '
                       + esc(self.fallback_notice) + '</div></div>')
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
<noscript><div class="state-banner warn"><div class="wrap">자바스크립트를 켜면 날짜·관계에 맞춘 준비표와 떠보기 카드가 동작합니다. 지금도 이 화면의 이번 주 질문·후보·근거는 그대로 읽을 수 있어요.</div></div></noscript>
<div class="state-banner" id="net-banner" role="status" hidden><div class="wrap">인터넷 연결이 끊겼어요. 이 화면은 이미 내려받은 데이터로 계속 계산되니 준비표·카드·캘린더 파일은 그대로 쓸 수 있어요.</div></div>
<div class="state-banner" id="store-banner" role="status" hidden><div class="wrap">이 브라우저에서는 저장(localStorage)이 막혀 있어요. 체크·고른 후보는 이번 화면에서만 유지되고, 새로고침하면 사라집니다. 준비표 주소를 복사해 두면 다시 열 수 있어요.</div></div>
<header class="top"><div class="wrap">
  <a class="wordmark" href="{root}"><span class="seal" aria-hidden="true">챙</span>챙김</a>
  <nav aria-label="안내"><a href="{root}how/">계산 원칙</a><a href="{root}analysis/">합의 지도</a><a href="{root}#thisweek">질문</a><a href="{esc(self.d['site']['home'])}" rel="noopener">GenRank.com</a></nav>
</div></header>
<main id="main" class="wrap">
{body}
</main>
<footer class="foot"><div class="wrap">
  <p class="src">출처: GenRank.com · 측정 주 {esc(self.week_label)} ({esc(self.edition)} 에디션, 방법론 {esc(self.d.get('methodology_version') or '')})</p>
  <p>GenRank.com Data 이용약관(3조)에 따라 순위·수치를 인용하고 요약합니다. AI 추천은 품질의 순위가 아니며, 브랜드에 대한 GenRank.com의 보증이 아닙니다.</p>
  <p>화면의 수치는 GenRank.com API v2 응답을 집계한 것입니다.{(' 저장소: ' + esc(self.repo_url)) if self.repo_url else ''}</p>
  <nav aria-label="바닥글"><a href="{root}">준비표 만들기</a><a href="{root}how/">계산 원칙과 출처</a><a href="{root}analysis/">이번 주 데이터 읽기</a><a href="{esc(self.d['site']['api'])}" rel="noopener">GenRank API 문서</a><a href="{esc(self.d['site']['data_license'])}" rel="noopener">데이터 이용약관</a></nav>
</div></footer>
{'<script src="' + root + 'assets/app.js" defer></script>' if script else ''}
</body>
</html>
"""

    # ---- index --------------------------------------------------------
    def _dots(self, on, total):
        out = ['<span class="dots" aria-hidden="true">']
        for i in range(total):
            out.append(f'<span class="dot{" on" if i < on else ""}"></span>')
        out.append("</span>")
        return "".join(out)

    def _pct(self, a, b):
        return f"{round(a / b * 100)}%" if b else "0%"

    def _blind_for(self, relation):
        """Question slots a blind-hint card offers for a relation."""
        rows = []
        for slug in (relation.get("question_slugs") or [])[:3]:
            phrase = self.blind.get(slug)
            if phrase:
                rows.append({"slug": slug, "phrase": phrase})
        return rows

    def _discoveries(self):
        """Evidence-backed findings computed in assemble.cross_analysis (real numbers only)."""
        a = self.analysis or {}
        t = a.get("totals") or {}
        w = a.get("weekly") or {}
        if not t.get("unique_names"):
            return []
        qs = self.d.get("questions", {})
        n = self.surfaces_total
        items = []

        all6 = a.get("all_surface_names") or []
        all6_links = ", ".join(
            f'<a href="q/{esc(x["question_slug"])}/">{esc(x["name"])}</a>' for x in all6[:4]) or "없음"
        items.append(("all6", (
            f"선물 질문 {len(qs)}개에서 AI {n}곳이 부른 이름은 모두 <b>{t['unique_names']:,}개</b>. "
            f"그중 <b>{n}곳 모두가 같은 이름을 부른 선물은 <b>{t['all_surfaces']}개</b>뿐</b> — {all6_links}."),
            f'<a href="analysis/#surfaces">AI별 합의 지도</a>'))

        solo = t.get("single_surface", 0)
        pw = (a.get("pairwise") or [{}])
        close = pw[0] if pw else {}
        far = pw[-1] if pw else {}
        items.append(("solo", (
            f"이름 <b>{t['unique_names']:,}개 가운데 <b>{solo:,}개({self._pct(solo, t['unique_names'])})</b>는 단 한 곳의 AI만 불렀어요. "
            f"AI 두 곳이 함께 부른 이름의 비율(자카드)은 가장 가까운 짝 "
            f"<b>{esc(close.get('a_name', ''))}×{esc(close.get('b_name', ''))} {round((close.get('jaccard') or 0) * 100)}%</b>, "
            f"가장 먼 짝 {esc(far.get('a_name', ''))}×{esc(far.get('b_name', ''))} {round((far.get('jaccard') or 0) * 100)}%뿐이에요."),
            '<a href="analysis/#surfaces">AI 6곳 성향표</a>'))

        if w.get("new_total") or w.get("dropped_total"):
            prev = w.get("prev_week") or "지난 주"
            cur_pairs = sum(q.get("insight", {}).get("total_brands", 0) for q in qs.values())
            items.append(("weekly", (
                f"지난 주({esc(prev)})와 견주면 이번 주 이름 <b>{w.get('new_total', 0):,}개</b>가 새로 등장하고 "
                f"<b>{w.get('dropped_total', 0):,}개</b>가 빠졌어요(이번 주 {cur_pairs:,}개 중 {self._pct(w.get('new_total', 0), cur_pairs)}가 새 얼굴). "
                f"4주 내내 한 AI 이상이 이름을 부른 ‘스테디셀러’는 <b>{w.get('steady_4w', 0):,}개</b>."),
                '<a href="analysis/#weekly">주별 변화</a>'))

        ag = a.get("agreement") or []
        if len(ag) >= 2:
            hi, lo = ag[0], ag[-1]
            items.append(("agree", (
                f"질문마다 합의도는 극과 극 — ‘{esc(hi['text'])}’ 질문은 {hi['total_brands']}개 중 <b>{hi['multi_surface']}개({self._pct(hi['multi_surface'], hi['total_brands'])})</b>를 둘 이상이 함께 불렀고, "
                f"‘{esc(lo['text'])}’ 질문은 이름 <b>{lo['total_brands']}개가 모두 단 한 곳만</b> 불렀어요(합의 0%)."),
                f'<a href="q/{esc(hi["slug"])}/">가장 합의가 큰 질문</a> · <a href="q/{esc(lo["slug"])}/">가장 갈리는 질문</a>'))

        hidden_top = sorted([x for x in ag if x.get("hidden_picks")], key=lambda x: (-x["hidden_picks"], x["text"]))
        if hidden_top:
            h = hidden_top[0]
            items.append(("hidden", (
                f"‘{esc(h['text'])}’ 질문은 {h['total_brands']}개 이름 중 <b>{h['hidden_picks']}개</b>가 "
                f"‘단 한 AI만 부르고, 그 AI가 1순위로 꼽은’ 이름이에요. 그래서 챙김은 후보를 "
                f"<b>안전빵</b>(여러 AI가 함께 부른 순)과 <b>히든픽</b>(한 곳만의 1순위) 두 갈래로 보여 줍니다."),
                f'<a href="q/{esc(h["slug"])}/">이 질문의 히든픽</a>'))

        mq = a.get("multi_question_names") or []
        if mq:
            top = mq[0]
            items.append(("multi", (
                f"<b>{t.get('names_in_multiple_questions', len(mq))}개</b> 이름은 서로 다른 선물 질문에서도 반복해 불렸어요. "
                f"가장 여러 번 불린 이름은 <b>{esc(top['name'])}</b>({top['questions']}개 질문)."),
                '<a href="analysis/#weekly">질문을 가로질러 불린 이름</a>'))
        return items

    def _weekly_changes(self):
        qs = self.d.get("questions", {})
        news, dropped, ups, steady = [], [], [], []
        for slug, q in qs.items():
            h = q.get("history") or {}
            df = h.get("diff") or {}
            for x in df.get("new") or []:
                news.append({"slug": slug, "text": q["text"], "name": x["name"], "brand_slug": x.get("slug", ""),
                             "sc": x["surface_count"], "best": x.get("best_rank")})
            for x in df.get("dropped") or []:
                dropped.append({"slug": slug, "text": q["text"], "name": x["name"], "sc": x["surface_count"]})
            for x in df.get("up") or []:
                ups.append({"slug": slug, "text": q["text"], "name": x["name"], "brand_slug": x.get("slug", ""),
                            "sc": x["surface_count"], "prev": x["prev_surface_count"]})
            for t in q.get("tally", []):
                if t.get("is_steady") and t["surface_count"] >= 3:
                    steady.append({"slug": slug, "text": q["text"], "name": t["name"], "brand_slug": t.get("slug", ""),
                                   "sc": t["surface_count"], "named": t["named_count"]})
        news.sort(key=lambda x: (-x["sc"], x["best"] or 99, x["name"]))
        dropped.sort(key=lambda x: (-x["sc"], x["name"]))
        ups.sort(key=lambda x: (-(x["sc"] - x["prev"]), x["name"]))
        steady.sort(key=lambda x: (-x["sc"], -x["named"], x["name"]))
        return news, dropped, ups, steady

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
  <h2>준비표 만들기</h2>
  <p class="hint">관계와 날짜만 고르면 오늘 할 일을 순서대로 보여 드려요.</p>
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
        ssr = self._ssr_plan(q, parents)

        # this week's questions
        qrows = []
        for slug, qq in d.get("questions", {}).items():
            top = qq.get("tally", [])[:3]
            names = ", ".join(f'<b>{esc(t["name"])}</b> (AI {self.surfaces_total}곳 중 {t["surface_count"]}곳)' for t in top)
            hist = qq.get("history") or {}
            df = hist.get("diff") or {}
            wnote = ""
            if hist.get("first_measured"):
                wnote = f" · 이번 주 처음 측정"
            elif df:
                wnote = f" · 지난 주 대비 새 이름 {df['new_count']}개·빠진 이름 {df['dropped_count']}개"
            qrows.append(f"""<li class="qrow">
  <h3><a href="q/{esc(slug)}/">{esc(qq['text'])}</a></h3>
  <p class="qmeta">GenRank.com 질문 · {esc(self.week_label)} 측정 · 응답 {qq['answers_ok']}개 / {qq['answers_total']}개 · 브랜드 {qq['insight']['total_brands']}개{esc(wnote)}</p>
  <p class="qnames">{names}</p>
  <p class="qlinks"><a href="q/{esc(slug)}/">이 질문의 AI 답·지난 주 비교 보기</a><a href="{esc(qq['genrank_url'])}" rel="noopener">GenRank.com 원문</a></p>
</li>""")

        disc = self._discoveries()
        fact_labels = {"all6": "6곳 모두", "solo": "단독 픽", "weekly": "주별 변화", "agree": "합의도", "hidden": "히든픽", "multi": "반복 등장"}
        disc_html = "".join(
            f'<li><span class="fact-k">{esc(fact_labels.get(k, ""))}</span> {body}<small>{src} · 출처: GenRank.com · {esc(self.week_label)} 측정</small></li>'
            for k, body, src in [(x[0], x[1], x[2]) for x in disc]) or '<li>아직 계산할 질문 데이터가 없습니다.</li>'

        # weekly changes
        news, dropped, ups, steady = self._weekly_changes()
        w = (self.analysis or {}).get("weekly") or {}
        cur_pairs = sum(qq.get("insight", {}).get("total_brands", 0) for qq in d.get("questions", {}).values())

        def wli(rows, fmt, limit=6):
            out = []
            for x in rows[:limit]:
                out.append(f'<li><a href="q/{esc(x["slug"])}/">{esc(x["name"])}</a> <span class="m">{fmt(x)} · '
                           f'<span class="qt">{esc(x["text"])}</span></span></li>')
            return "".join(out)

        if w.get("new_total"):
            changes_html = f"""
<section class="section" id="changes">
  <h2>이번 주 AI가 새로 갈아탄 선물</h2>
  <p class="sub">지난 주({esc(w.get('prev_week', ''))})와 이번 주({esc(self.week_start.isoformat())}) 질문별 답변을 이름 단위로 맞대어 봤어요. {w.get('questions_changed', 0)}개 질문에서 이름이 바뀌었고, 이번 주 {cur_pairs}개 이름 중 <b>{w.get('new_total', 0)}개({self._pct(w.get('new_total', 0), cur_pairs)})</b>가 지난 주에는 없던 이름입니다. <a href="analysis/#weekly">질문별 주별 변화 전체 보기</a></p>
  <div class="change-cols">
    <div><h3>새로 등장한 이름 <span class="cnt">{w.get('new_total', 0)}개</span></h3>
      <ul class="plain">{wli(news, lambda x: f'AI {self.surfaces_total}곳 중 {x["sc"]}곳') or '<li>지난 주와 달라진 이름이 없어요.</li>'}</ul></div>
    <div><h3>함께 부르는 곳이 늘어난 이름 <span class="cnt">{len(ups)}개</span></h3>
      <ul class="plain">{wli(ups, lambda x: f'AI {x["prev"]}곳 → {x["sc"]}곳') or '<li>이번 주에 순위가 오른 이름이 없어요.</li>'}</ul></div>
    <div><h3>이번 주 빠진 이름 <span class="cnt">{w.get('dropped_total', 0)}개</span></h3>
      <ul class="plain">{wli(dropped, lambda x: f'지난 주 AI {x["sc"]}곳이 불렀어요') or '<li>이번 주에 빠진 이름이 없어요.</li>'}</ul></div>
    <div><h3>4주 연속 스테디셀러 <span class="cnt">{w.get('steady_4w', 0)}개</span></h3>
      <ul class="plain">{wli(steady, lambda x: f'4주 내내 · AI {x["sc"]}곳 · 답변 {x["named"]}개', 5) or '<li>4주 연속으로 불린 이름이 없어요.</li>'}</ul></div>
  </div>
  <p class="plan-foot">비교는 같은 질문의 이번 주 결과와 2026-12-06~2026-12-20 완료 주 결과를 GenRank.com API v2에서 주별로 받아 이름 id로 맞댄 것입니다. 출처: GenRank.com · 측정 주 {esc(self.week_label)}.</p>
</section>"""
        else:
            changes_html = f"""
<section class="section" id="changes">
  <h2>이번 주 AI가 새로 갈아탄 선물</h2>
  <p class="sub">지난 주와 견준 응답이 아직 없어 이번 주 결과만 보여 드려요. <a href="q/{esc(next(iter(d.get('questions', {})), ''))}/">질문별 4주 흐름</a>은 각 질문 페이지에 있어요.</p>
  <p class="plan-foot">출처: GenRank.com · 측정 주 {esc(self.week_label)} · 주별 비교는 이전 완료 주 응답이 있으면 자동으로 켜집니다.</p>
</section>"""

        # agreement teaser
        ag = (self.analysis or {}).get("agreement") or []
        ag_html = ""
        if ag:
            def agrow(x):
                wd = round(x["agreed_ratio"] * 100)
                return (f'<li><a href="q/{esc(x["slug"])}/">{esc(x["text"])}</a>'
                        f'<span class="m">이름 {x["total_brands"]}개 중 둘 이상이 함께 부른 이름 {x["multi_surface"]}개({wd}%) · '
                        f'단독 {x["single_surface"]}개 · 6곳 모두 {x["all_surfaces"]}개</span></li>')
            hi = "".join(agrow(x) for x in ag[:3])
            lo = "".join(agrow(x) for x in reversed(ag[-3:]))
            surf = (self.analysis or {}).get("surfaces") or []
            srow = "".join(
                f'<li><b>{esc(s["name"])}</b> <span class="m">부른 이름 {s["pairs"]}개 중 단독 픽 {s["solo"]}개({round(s["solo_rate"] * 100)}%) · 1순위 픽 {s["top1"]}개({round(s["top1_rate"] * 100)}%) · 평균 순위 {s["avg_rank"]}</span></li>'
                for s in surf[:3])
            ag_html = f"""
<section class="section" id="agreement">
  <h2>AI 6곳은 얼마나 같이 고르나</h2>
  <p class="sub">후보를 ‘함께 불린 순(안전빵)’과 ‘한 곳만의 1순위(히든픽)’로 나눠 보여 주는 근거예요. 질문마다 AI 6곳의 합의 정도가 이렇게 다릅니다. <a href="analysis/">24개 질문 전체 합의 지도와 AI별 성향표</a></p>
  <div class="change-cols two">
    <div><h3>가장 합의가 큰 질문</h3><ul class="plain">{hi}</ul></div>
    <div><h3>가장 갈리는 질문</h3><ul class="plain">{lo}</ul></div>
  </div>
  <h3 class="mini-h">유독 혼자만의 이름을 부르는 AI</h3>
  <ul class="plain">{srow}</ul>
  <p class="plan-foot">단독 픽 비율 = 그 AI가 부른 (질문×이름) 쌍 가운데 AI 6곳 중 그 AI만 부른 비율. 출처: GenRank.com · {esc(self.week_label)} 측정.</p>
</section>"""

        hero_sub = ("생신·기념일 준비 수첩")
        hint_href = f"hint/?rel=parents&amp;to=%EC%96%B4%EB%A8%B8%EB%8B%88&amp;date={default_date}"
        body = f"""
<section class="hero">
  <p class="eyebrow">{hero_sub} · <span class="week">{esc(self.week_label)} · {esc(self.edition_short)} 에디션</span></p>
  <h1>어머니 생신 D-21,<br>눈치 안 채고 떠보기부터.</h1>
  <p class="lede">브랜드 이름 없이 3초 만에 상대 취향을 떠보고, AI 6곳이 가장 많이 부른 선물부터 D-day 준비표·카드·캘린더 알림까지 한 화면에서 끝내요.</p>
  <p class="hero-cta"><a class="btn btn-accent btn-hero" id="hero-hint" href="{hint_href}">브랜드 이름 없이 3초 만에 취향 떠보기</a></p>
  <p class="hero-sub">로그인 없이 바로 · <a href="#plan-form">날짜부터 준비표 만들기</a></p>
</section>
<section class="app" aria-label="준비표 만들기">
  {form}
  <div class="plan" id="plan" aria-live="polite">
    <div class="state-banner warn" id="data-error" role="alert" hidden>화면 데이터를 읽지 못했어요. 아래 ‘이번 주 질문’ 목록과 각 질문 페이지는 그대로 볼 수 있고, 새로고침하면 대개 해결됩니다.</div>
    {ssr}
  </div>
</section>

<section class="section" id="facts">
  <h2>순위표로는 안 보이는 것 — 이번 주 데이터에서 찾은 것</h2>
  <p class="sub">GenRank.com API v2 응답만으로 24개 선물 질문을 가로질러 계산한 사실입니다. 모든 숫자 옆에 측정 주와 근거 링크를 달았어요.</p>
  <ol class="factlist">{disc_html}</ol>
</section>
{changes_html}
{ag_html}

<section class="section" id="thisweek">
  <h2>이번 주 AI가 선물 질문에서 부른 이름</h2>
  <p class="sub">GenRank.com이 이번 주({esc(self.week_label)}) AI 서비스 {self.surfaces_total}곳에 선물 질문 {len(d.get('questions', {}))}개를 물어 받은 답변 {d.get('stats', {}).get('answers_ok', 0)}개(전체 {d.get('stats', {}).get('answers_total', 0)}개)에서, 이름이 나온 횟수를 셌습니다.</p>
  <ul class="qlist">{''.join(qrows) or '<li class="qrow">아직 질문 데이터가 없습니다.</li>'}</ul>
</section>
"""
        embed = self._embed_dataset()
        script_json = f'<script id="dataset" type="application/json">{json.dumps(embed, ensure_ascii=False).replace("</", "<\\/")}</script>'
        body += script_json
        desc = (f"어머니 생신 D-21. 브랜드 이름 없이 상대 취향을 떠보는 카드로 선물 방향을 고르고, GenRank.com이 이번 주 AI {self.surfaces_total}곳에 물은 "
                f"선물 답변에서 가장 많이 불린 ‘안전빵’과 한 곳만의 1순위 ‘히든픽’을 근거와 함께 보여 주고, D-day 준비표·생신 카드·캘린더 알림(.ics)까지 만들어 줍니다.")
        jsonld = {"@context": "https://schema.org", "@type": "WebApplication", "name": "챙김",
                  "inLanguage": "ko", "applicationCategory": "LifestyleApplication",
                  "operatingSystem": "Any", "description": desc,
                  "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"}}
        page = self.layout(title="챙김 — 어머니 생신 D-21, 눈치 안 채고 떠보기부터 (AI 6곳 선물 준비표)",
                           desc=desc, path="", root="", body=body, og_key="home",
                           og_title="어머니 생신 D-21, 눈치 안 채고 떠보고 선물 챙기기",
                           og_eyebrow=f"생신 준비 수첩 · {self.week_label}", jsonld=jsonld, script=True)
        (self.out / "index.html").write_text(page, encoding="utf-8")
        self.pages.append(("", "daily", "1.0"))

    def _ssr_plan(self, q, relation=None):
        """Server-rendered first paint / no-JS preview for the parents question."""
        d = self.d
        default_date = self.today + dt.timedelta(days=21)
        picks = ""
        fact = ""
        blind_block = ""
        if relation is not None:
            slots = self._blind_for(relation)
            if slots:
                blind_block = ('<div class="blind-cta"><p class="lbl">눈치 안 채고 떠보기</p>'
                               f'<p class="blind-desc">브랜드 이름도 AI 이야기도 빼고, 선물의 결만 세 가지로 물어보는 카드를 보내 보세요. '
                               f'상대가 고른 방향으로 후보가 바뀝니다.</p>'
                               f'<p><a class="btn btn-line" href="hint/?rel={esc(relation["key"])}&amp;date={default_date.isoformat()}">떠보기 카드 만들기</a></p></div>')
        if q:
            rows = []
            for i, t in enumerate(q.get("tally", [])[:4], start=1):
                b = d.get("brands", {}).get(t["slug"], {})
                url = b.get("genrank_url") or q["genrank_url"]
                name = (f'<a class="pick-name" href="b/{esc(t["slug"])}/">{esc(t["name"])}</a>'
                        if b else f'<span class="pick-name">{esc(t["name"])}</span>')
                badges = ""
                if t.get("is_new_week"):
                    badges += '<span class="badge new">이번 주 새로</span>'
                if t.get("is_steady"):
                    badges += '<span class="badge steady">4주 연속</span>'
                rows.append(f"""<li class="pick"><div class="pick-row"><span class="pick-order">{i}</span>
{name}
<span class="pick-count">AI {self.surfaces_total}곳 중 {t['surface_count']}곳{self._dots(t['surface_count'], self.surfaces_total)}</span></div>
<p class="pick-ev">AI {self.surfaces_total}곳 중 {t['surface_count']}곳이 이름을 불렀어요. 답변 {t['named_count']}개에서 불렸고 평균 {t['mean_rank']}위. {badges} · {esc(self.week_label)} 측정</p>
<p class="pick-links"><a href="{esc(url)}" rel="noopener">GenRank.com에서 이 브랜드 보기</a><a href="q/{esc(q['slug'])}/">이 질문의 AI 답 전체</a></p></li>""")
            ins = q.get("insight", {})
            n = ins.get("surfaces_total", self.surfaces_total)
            fact = (f"<p class='fact'><b>이 질문에서 AI {n}곳은 모두 {ins.get('total_brands', 0)}개의 이름을 불렀어요. "
                    f"그중 {ins.get('single_surface', 0)}개는 단 한 곳의 AI만 불렀고, {n}곳 모두가 부른 이름은 {ins.get('all_surfaces', 0)}개예요.</b>"
                    f"<span class='src'>출처: GenRank.com · {esc(self.week_label)} 측정 · <a href='q/{esc(q['slug'])}/'>질문 원문</a></span></p>")
            picks = f"<ul class='picks'>{''.join(rows)}</ul>{fact}"
        else:
            picks = "<p class='notice'>선물 질문 데이터가 아직 없습니다. 이번 주 질문 목록에서 다른 질문을 골라 보세요.</p>"
        who = ((relation or {}).get("label") or "부모님") + (" 생신" if (relation or {}).get("key", "parents") == "parents" else " 생일")
        return f"""<div class="plan-head">
  <p class="dday"><strong>D-21</strong><span class="who">{esc(who)}</span></p>
  <p class="plan-when">{ko_date(default_date)} · 정적 미리보기 ({self.today.isoformat()} 기준)</p>
  <p class="now-line">오늘 할 일: <b>후보 정하기</b> — D-21 ~ D-15 사이. 날짜나 관계를 바꾸면 자바스크립트가 다시 계산합니다.</p>
</div>
<ol class="steps">
  <li class="step is-now" data-step="pick">
    <div class="step-head"><span class="step-no">1</span><h3>후보 정하기</h3><span class="step-tag">오늘 할 일</span><span class="when">D-21 ~ D-15</span></div>
    <p class="step-guide">먼저 떠보기 카드로 상대가 끌리는 선물의 결을 살짝 알아보고, AI 6곳이 많이 함께 부른 이름(안전빵)이나 한 곳만의 1순위(히든픽) 중에서 골라 보세요.</p>
    {blind_block}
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
            h = q.get("history") or {}
            df = h.get("diff") or None
            qs[slug] = {
                "slug": slug, "text": q["text"], "tally": q.get("tally", []), "insight": q.get("insight", {}),
                "panel4w": q.get("panel4w", {}),
                "history": {"weeks": h.get("weeks", []),
                            "series": h.get("series", []),
                            "prev_week": h.get("prev_week"),
                            "first_measured": bool(h.get("first_measured")),
                            "diff": ({"prev_week": df.get("prev_week"), "new_count": df.get("new_count"),
                                      "dropped_count": df.get("dropped_count"), "kept": df.get("kept")} if df else None)},
                "week_label": self.week_label, "genrank_url": q.get("genrank_url", d["site"]["home"]),
            }
        brands = {s: {"name": b.get("name", s), "website": b.get("website", ""),
                      "genrank_url": b.get("genrank_url", d["site"]["home"])}
                  for s, b in d.get("brands", {}).items()}
        blind = {slug: self.blind[slug] for slug in qs if self.blind.get(slug)}
        an = self.analysis or {}
        return {
            "week_start": d.get("week_start", ""), "week_label": self.week_label,
            "edition_date": self.edition, "is_fixture": self.is_fixture,
            "surfaces_total": self.surfaces_total,
            "surfaces": [{"id": s.get("model_id"), "name": s.get("name", "")} for s in d.get("surfaces", [])],
            "relations": d.get("relations", []),
            "questions": qs, "brands": brands,
            "blind": blind,
            "analysis": {"totals": an.get("totals") or {}, "weekly": an.get("weekly") or {}},
            "fallback_notice": self.fallback_notice,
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
            badges = ""
            if t.get("is_new_week"):
                badges += '<span class="badge new">이번 주 새로</span>'
            if t.get("is_new_week") is False and t.get("prev_surface_count") is not None and t["prev_surface_count"] != t["surface_count"]:
                updown = "▲" if t["surface_count"] > t["prev_surface_count"] else "▼"
                badges += f'<span class="badge move">지난 주 {t["prev_surface_count"]}곳 {updown}</span>'
            if t.get("is_steady"):
                badges += '<span class="badge steady">4주 연속</span>'
            rows.append(f"""<li class="rank-row"><span class="r">{i}</span>{name}
<span class="sc">AI {n}곳 중 {t['surface_count']}곳</span>
<p class="det">답변 {t['named_count']}개에서 이름이 나왔고, 나온 답변에서의 평균 순위는 {t['mean_rank']}위·가장 앞선 순위 {t['best_rank']}위예요. {badges} <a href="{esc(surf_link)}" rel="noopener">GenRank.com에서 이 브랜드 보기</a></p></li>""")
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

        # ---- v2: two tracks, week-over-week, 4-week series, per-AI split
        tally = q.get("tally", [])
        def _tname(t):
            b = d.get("brands", {}).get(t["slug"])
            return (f'<a href="../../b/{esc(t["slug"])}/">{esc(t["name"])}</a>' if b else esc(t["name"]))
        safe = sorted(tally, key=lambda t: (-t["surface_count"], -t["named_count"], t["mean_rank"], t["name"]))[:3]
        hidden = sorted([t for t in tally if t["surface_count"] == 1 and t["best_rank"] == 1],
                        key=lambda t: (t["mean_rank"], t["name"]))[:3]
        hidden_fallback = False
        if not hidden:
            hidden = sorted([t for t in tally if t["surface_count"] == 1],
                            key=lambda t: (t["best_rank"], t["mean_rank"], t["name"]))[:3]
            hidden_fallback = bool(hidden)
        safe_li = "".join(f'<li><b>{_tname(t)}</b> <span class="m">AI {n}곳 중 {t["surface_count"]}곳 · 답변 {t["named_count"]}개 · 평균 {t["mean_rank"]}위</span></li>' for t in safe) or "<li>이 질문에는 아직 AI가 부른 이름이 없어요.</li>"
        if hidden:
            hnote = ("한 곳만 부른 이름이 없어, 단 한 곳만 부른 이름 중 가장 앞선 순위로 대신했어요."
                     if hidden_fallback else "단 한 AI만 부르고, 그 AI가 1순위로 꼽은 이름이에요.")
            hidden_li = "".join(f'<li><b>{_tname(t)}</b> <span class="m">AI {n}곳 중 1곳 · 그 AI의 {t["best_rank"]}순위 · 답변 {t["named_count"]}개</span></li>' for t in hidden)
        else:
            hnote = "이 질문은 모든 이름을 두 곳 이상의 AI가 불렀어요."
            hidden_li = "<li>단 한 곳만 부른 이름이 없어요.</li>"

        h = q.get("history") or {}
        df = h.get("diff") or {}
        if h.get("first_measured"):
            week_html = "<p class='notice neutral'>이 질문은 이번 주에 처음 측정됐어요. 지난 주와 견줄 결과는 아직 없습니다.</p>"
        elif df:
            def _nm(x, extra=""):
                return f"<b>{esc(x['name'])}</b> <span class=\"m\">AI {x['surface_count']}곳{extra}</span>"
            new_li = "".join(f"<li>{_nm(x)}</li>" for x in (df.get("new") or [])[:6]) or "<li>새로 등장한 이름이 없어요.</li>"
            drop_li = "".join(f"<li>{_nm(x)}</li>" for x in (df.get("dropped") or [])[:6]) or "<li>빠진 이름이 없어요.</li>"
            up_li = "".join(f"<li><b>{esc(x['name'])}</b> <span class=\"m\">AI {x['prev_surface_count']}곳 → {x['surface_count']}곳</span></li>" for x in (df.get("up") or [])[:5]) or "<li>함께 부르는 곳이 늘어난 이름이 없어요.</li>"
            down_li = "".join(f"<li><b>{esc(x['name'])}</b> <span class=\"m\">AI {x['prev_surface_count']}곳 → {x['surface_count']}곳</span></li>" for x in (df.get("down") or [])[:5]) or "<li>함께 부르는 곳이 줄어든 이름이 없어요.</li>"
            week_html = f"""
<div class="callout v2">
  <h2>지난 주와 비교 — {esc(df.get('prev_week', ''))} → {esc(self.week_start.isoformat())}</h2>
  <p>이 질문의 이번 주 이름 <b>{ins.get('total_brands', 0)}개</b> 가운데 <b>{df.get('new_count', 0)}개</b>가 지난 주에는 없던 이름이고, <b>{df.get('dropped_count', 0)}개</b>가 이번 주에 빠졌어요. 지난 주에도 있던 이름은 {df.get('kept', 0)}개입니다.</p>
  <div class="change-cols two">
    <div><h3>이번 주 새로 등장</h3><ul class="plain">{new_li}</ul></div>
    <div><h3>이번 주 빠진 이름</h3><ul class="plain">{drop_li}</ul></div>
    <div><h3>함께 부르는 곳이 늘어남</h3><ul class="plain">{up_li}</ul></div>
    <div><h3>함께 부르는 곳이 줄어듦</h3><ul class="plain">{down_li}</ul></div>
  </div>
  <p class="note">출처: GenRank.com · {esc(self.week_label)} 측정 · 지난 주는 이전 완료 주({esc(df.get('prev_week', ''))}) GET /questions/{esc(slug)}/results?week=… 응답과 이름 id로 맞댔습니다.</p>
</div>"""
        else:
            week_html = "<p class='notice neutral'>이전 완료 주 응답이 아직 없어 지난 주 비교를 만들 수 없어요. 이번 주 결과만 보여 드립니다.</p>"

        series = h.get("series") or []
        if len(series) > 1:
            srows = []
            for i, sw in enumerate(series):
                top = ", ".join(f"{x['name']}({x['surface_count']}곳)" for x in sw.get("top", [])[:3])
                srows.append(f'<tr><td>{"이번 주" if i == 0 else esc(sw["week_start"])}</td><td>{sw["total_brands"]}</td>'
                             f'<td>{sw["multi_surface"]}</td><td>{sw["single_surface"]}</td><td>{sw["all_surfaces"]}</td><td>{esc(top)}</td></tr>')
            series_html = f"""
<h2 class="section" style="padding-bottom:0">4주 흐름</h2>
<p class="sub">같은 질문을 주별로 받아 이름이 몇 개였는지, 그중 몇 개를 둘 이상의 AI가 함께 불렀는지 세었어요.</p>
<div class="table-scroll"><table class="data-table"><thead><tr><th>측정 주</th><th>이름</th><th>둘 이상 함께</th><th>단독</th><th>{n}곳 모두</th><th>상위 3</th></tr></thead><tbody>{''.join(srows)}</tbody></table></div>"""
        else:
            series_html = ""

        tmap = {t["id"]: t for t in tally}
        ai_rows = []
        for sf in q.get("surfaces", []):
            named = sf.get("named") or []
            solo = sum(1 for e in named if (tmap.get(e.get("id")) or {}).get("surface_count") == 1)
            ranks = [e.get("rank") for e in named if e.get("rank")]
            avg = round(sum(ranks) / len(ranks), 1) if ranks else "–"
            status = "" if sf.get("status") == "ok" else ("빈 답변" if sf.get("status") == "empty" else "호출 실패")
            ai_rows.append(f'<tr><td>{esc(sf.get("name", ""))}</td><td>{len(named) if status == "" else status}</td><td>{solo if status == "" else "–"}</td><td>{avg}</td>'
                           f'<td>{round(solo / len(named) * 100) if named else 0}%</td></tr>')
        ai_split = f"""
<h2 class="section" style="padding-bottom:0">AI {n}곳은 이 질문에서 어떻게 갈렸나</h2>
<div class="table-scroll"><table class="data-table"><thead><tr><th>AI</th><th>부른 이름</th><th>이 AI만 부른 이름</th><th>평균 순위</th><th>단독 비율</th></tr></thead><tbody>{''.join(ai_rows)}</tbody></table></div>
<p class="note">‘이 AI만 부른 이름’이 많을수록 그 AI만의 취향이 강한 답을 냈다는 뜻이에요. <a href="../../analysis/#surfaces">AI 6곳 성향표와 자카드 행렬 전체 보기</a></p>"""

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
<div class="callout v2">
  <h2>두 갈래로 보기 — 안전빵과 히든픽</h2>
  <div class="change-cols two">
    <div><h3>안전빵 <span class="cnt">여러 AI가 많이 함께 부른 순</span></h3><ul class="plain">{safe_li}</ul></div>
    <div><h3>히든픽 <span class="cnt">한 곳만의 1순위</span></h3><p class="note">{esc(hnote)}</p><ul class="plain">{hidden_li}</ul></div>
  </div>
  <p class="note">출처: GenRank.com · {esc(self.week_label)} 측정 · <a href="../../analysis/">24개 질문 전체 합의 지도</a></p>
</div>
{week_html}
{series_html}
{ai_split}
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

  <h2>v2에서 더한 계산 — 왜 ‘두 갈래’와 ‘떠보기 카드’인가</h2>
  <p>질문 하나의 순위표만으로는 “왜 이 후보를 골라야 하나”가 약합니다. 그래서 이번 주 응답과 이전 완료 주 응답을 함께 읽어, 후보를 두 갈래로 나눠 보여 줍니다.</p>
  <ol>
    <li><b>안전빵</b>: AI {st.get('surfaces', 6)}곳 중 <b>많이 함께 부른</b> 이름부터. ‘몇 곳이 불렀나(surface_count) → 답변 몇 개에서 나왔나(named_count) → 평균 순위 → 이름’ 순으로 정렬합니다.</li>
    <li><b>히든픽</b>: <b>AI 한 곳만 부르고, 그 AI가 1순위로 꼽은</b> 이름(surface_count = 1이고 best_rank = 1). 한 곳만 불렀다면 그 AI만의 취향이 강하게 반영됐을 수 있고, 여러 AI가 함께 부른 이름보다 검증은 적다는 점을 화면에 함께 적습니다. 그런 이름이 없으면 단 한 곳만 부른 이름 중 가장 앞선 순위로 대신하고, 그것도 없으면 “없어요” 상태를 보여 줍니다.</li>
    <li><b>합의도</b>: 질문의 이름 가운데 둘 이상의 AI가 함께 부른 이름의 비율. 질문마다 0%에서 39%까지 크게 다르며, 이 차이가 두 갈래를 나눠 보여 주는 근거입니다.</li>
    <li><b>단독 픽 비율과 자카드 유사도</b>: AI별로 ‘그 AI만 부른 이름 ÷ 그 AI가 부른 이름’을 세고, 두 AI가 부른 (질문×이름) 쌍의 합집합 가운데 공통 이름의 비율을 계산합니다. AI 서로가 얼마나 다른 이름을 부르는지 보여 주는 숫자입니다.</li>
    <li><b>4주 패널</b>: GenRank.com 응답에 함께 오는 <code>cells_4w</code>({esc((next(iter(d.get('questions', {}).values()), {}).get('panel4w') or {}).get('from_week', '') or '4주')}~{esc((next(iter(d.get('questions', {}).values()), {}).get('panel4w') or {}).get('to_week', '') or '')})의 이름×AI별 4주 언급 횟수를 읽어, ‘4주 내내 한 AI 이상이 부른 스테디셀러’와 ‘4주 동안 한 번만 불린 이름’을 셉니다.</li>
    <li><b>주별 비교</b>: 이전 완료 주(최대 3주)의 같은 질문 결과를 <code>week=</code> 파라미터로 받아 이름 id로 맞댑니다. 이번 주에만 나온 이름(새로 등장), 이번 주에 빠진 이름, 함께 부르는 AI 수가 늘거나 줄어든 이름을 계산합니다.</li>
    <li><b>떠보기 카드</b>: 브랜드 이름과 AI 이야기를 빼고, 선물 질문 {st.get('questions', 0)}개를 쉬운 말의 ‘선물의 결’ 세 가지로 바꿔 상대에게 보여 줍니다. 상대가 고른 방향의 질문을 골라 그 질문의 AI 답변 집계로 후보를 보여 줍니다. 선택지 문구는 사람이 쓴 큐레이션이고, 후보·수치는 전부 GenRank.com 응답에서 나옵니다.</li>
  </ol>
  <p class="note">이 계산식은 <a href="../analysis/">이번 주 데이터 읽기</a> 페이지에서 실제 숫자와 함께 확인할 수 있습니다.</p>

  <h2>데이터 출처와 라이선스</h2>
  <p>모든 순위·수치는 <a href="{esc(d['site']['home'])}" rel="noopener">GenRank.com</a> Data(이용약관 3조)를 인용·요약한 것입니다. 출처: GenRank.com. GenRank.com은 특정 브랜드를 보증하지 않으며, 여기의 순위는 ‘AI가 얼마나 자주·앞에 그 이름을 말했는가’를 잰 값이지 제품의 품질 순위가 아닙니다.</p>
  <p>지수 전체를 다시 배포하지 않습니다. 선물 질문 {st.get('questions', 0)}개와 그 질문이 속한 카테고리 {st.get('categories', 0)}개, 그리고 그 답변에 나온 이름만 다룹니다.</p>

  <h2>쓴 GenRank.com API 경로</h2>
  <table>
    <thead><tr><th>경로</th><th>쓰는 곳</th></tr></thead>
    <tbody>
      <tr><td><code>GET /runs?language=ko&amp;weeks=8</code></td><td>가장 최근에 끝난 측정 주와 이전 완료 주 목록 확인(주별 비교용)</td></tr>
      <tr><td><code>GET /models?language=ko</code></td><td>AI 서비스 6곳의 이름</td></tr>
      <tr><td><code>GET /categories?language=ko&amp;q=…</code></td><td>선물 관련 카테고리 찾기</td></tr>
      <tr><td><code>GET /categories/{{key}}/questions?language=ko</code></td><td>질문 목록과 질문 원문</td></tr>
      <tr><td><code>GET /questions/{{slug}}/results?language=ko</code></td><td>질문별 AI 답변의 이름·인용 출처·4주 패널(cells_4w) (준비표 후보·질문 페이지)</td></tr>
      <tr><td><code>GET /questions/{{slug}}/results?language=ko&amp;week={{YYYY-MM-DD}}</code></td><td>이전 완료 주의 같은 질문 결과 (지난 주 비교·4주 흐름)</td></tr>
      <tr><td><code>GET /entities/{{id}}/overview?language=ko</code></td><td>브랜드 공식 홈페이지·카테고리 순위 (브랜드 페이지·주문 단계)</td></tr>
      <tr><td><code>GET /categories/{{key}}/rankings?language=ko</code></td><td>카테고리 상위 10개와 점수 (카테고리 페이지)</td></tr>
    </tbody>
  </table>
  <p class="note">API 키는 빌드 서버의 환경변수에만 있고 저장소·화면에는 없습니다. 브라우저는 API를 직접 부르지 않도록 모든 페이지를 정적 HTML로 미리 만듭니다.</p>

  <h2>이번에 읽은 질문</h2>
  <p class="note">{qs}</p>

  <h2>다시 갱신할 때</h2>
  <p>GenRank.com의 한국 지수는 매주 일요일 00:00(KST)에 새 주가 시작되고, 측정이 끝나면 그 주 값은 바뀌지 않습니다. 빌드 때 받은 응답은 주별로 저장해 두고, 새 측정 주가 ‘완료’된 것을 확인한 뒤 다시 받아 페이지를 새로 만듭니다. 이전 주 응답도 주별 캐시에 남아 다음 빌드에서 다시 쓰고, 새 주가 완료되면 4주 흐름이 한 칸씩 밀립니다.</p>

  <h2>빈 결과·오류·느린 응답 때 화면</h2>
  <p>정적 사이트라 브라우저가 GenRank.com API를 부르지는 않지만, 데이터가 비었거나 브라우저 기능이 막힐 때를 대비해 눈에 보이는 안내 상태를 두었습니다.</p>
  <ul>
    <li><b>빈 결과</b>: 후보 검색에 맞는 이름이 없으면 “조건에 맞는 후보가 없어요” 안내와 [전체 후보 보기] 초기화 버튼을 보여 줍니다. 히든픽이 없는 질문은 “단 한 곳만 부른 이름이 없어요”와 다른 갈래로 바꾸는 버튼을 보여 줍니다. 질문 데이터 자체가 비면 “아직 AI가 부른 이름이 없어요”라고 적습니다.</li>
    <li><b>저장 오류</b>: 브라우저 저장소(localStorage)가 막히거나 값이 손상되면 화면 위에 “저장이 막혀 있어요” 안내를 띄우고 이번 화면에서만 동작합니다.</li>
    <li><b>오프라인</b>: 인터넷 연결이 끊기면 “이미 내려받은 데이터로 계속 계산돼요” 안내를 띄웁니다(정적 HTML·CSS·JS라 오프라인에서도 동작).</li>
    <li><b>데이터 읽기 실패</b>: 화면에 넣은 데이터를 읽지 못하면 “화면 데이터를 읽지 못했어요” 안내를 띄우고, 첫 HTML에 이미 들어 있는 이번 주 질문 목록은 그대로 남습니다.</li>
    <li><b>느린 응답·동기화 실패</b>: 주간 동기화가 429/503이면 Retry-After만큼 기다렸다 최대 3번 재시도하고, 그래도 실패한 질문은 건너뛰어 나머지로 빌드합니다. 새 주를 받지 못하면 마지막 성공 데이터로 배포하면서 모든 페이지 위에 “지난 측정으로 보여 드려요” 배너를 띄웁니다. 10일이 넘은 측정은 준비표에 “N일 전 측정”이라고 따로 알려 줍니다.</li>
    <li><b>날짜 오류</b>: 지난 날짜는 “다음 해로 바꾸기” 버튼, 400일 넘게 남은 날짜는 알림을 다시 받으라는 안내를 보여 줍니다. 잘못된 주소 값은 기본값으로 되돌립니다.</li>
  </ul>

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
<p class="lede">주소가 바뀌었거나 질문이 정리되었을 수 있어요. 준비표 첫 화면이나 계산 원칙으로 돌아가세요. 찾는 선물 질문이 있으면 <a href="{base}analysis/">이번 주 데이터 읽기</a>에서 24개 질문을 모아 볼 수 있어요.</p>
<p><a class="btn" href="{base}">준비표 만들기</a> <a class="btn btn-line" href="{base}how/">계산 원칙</a></p></div>
"""
        page = self.layout(title="페이지를 찾을 수 없습니다 — 챙김",
                           desc="찾으시는 주소의 페이지가 없습니다. 챙김 준비표 첫 화면이나 계산 원칙과 출처 페이지로 돌아가세요.",
                           path="404.html", root=base, body=body, og_key="404",
                           og_title="페이지를 찾을 수 없습니다", og_eyebrow="404")
        (self.out / "404.html").write_text(page, encoding="utf-8")

    # ---- hint page (blind taste card) ---------------------------------
    def build_hint(self):
        d = self.d
        rels = d.get("relations", [])
        hints = {}
        for r in rels:
            hints[r["key"]] = {"label": r.get("label", r["key"]), "call": r.get("call", r.get("label", r["key"])),
                               "slots": self._blind_for(r)}
        payload = {"relations": hints, "week_label": self.week_label, "edition": self.edition_short,
                   "week_start": self.week_start.isoformat()}
        body = f"""
<section class="hint-page">
  <p class="eyebrow">챙김 · 눈치 안 채고 떠보기 카드</p>
  <div class="hint-card" id="hint-card" aria-live="polite">
    <p class="hint-for" id="hint-for">어머니께</p>
    <h1 id="hint-title">이 중에 더 끌리는 쪽 하나만 살짝 골라 주세요</h1>
    <p class="hint-lede" id="hint-lede">생신 선물, 아무거나 사 주고 싶진 않은데 직접 물어보긴 어색해서요. 브랜드 이름 없이 분위기만 세 가지로 여쭤볼게요.</p>
    <ol class="hint-options" id="hint-options"></ol>
    <p class="hint-foot" id="hint-foot">고르면 선물 준비하는 사람에게만 이 방향이 전해져요. 출처: GenRank.com · {esc(self.week_label)} 측정.</p>
  </div>
  <div class="hint-result" id="hint-result" hidden></div>
  <noscript><p class="notice">자바스크립트를 켜야 떠보기 카드를 고를 수 있어요.</p></noscript>
  <p class="plan-foot">이 카드의 선택지 문구는 챙김이 GenRank.com 선물 질문을 브랜드 이름 없이 쉬운 말로 바꿔 쓴 것입니다. 상대가 고른 방향의 후보는 그 질문의 AI 답변 집계에서 나옵니다. 출처: GenRank.com · 측정 주 {esc(self.week_label)} ({esc(self.edition)} 에디션).</p>
  <p><a href="../">챙김 준비표로 가기</a></p>
</section>
<script id="hint-data" type="application/json">{json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")}</script>
<script src="../assets/hint.js" defer></script>
"""
        page = self.layout(title="떠보기 카드 — 어머니께 몰래 여쭤보는 선물 취향 | 챙김",
                           desc="브랜드 이름도 AI 이야기도 없이 선물의 결만 세 가지로 물어보는 떠보기 카드. 상대가 고른 방향으로 생신·기념일 선물 후보가 바뀝니다.",
                           path="hint/", root="../", body=body, og_key="hint",
                           og_title="눈치 안 채고 떠보는 선물 취향 카드",
                           og_eyebrow=f"떠보기 카드 · {self.week_label}", script=False)
        (self.out / "hint").mkdir(parents=True, exist_ok=True)
        (self.out / "hint" / "index.html").write_text(page, encoding="utf-8")
        self.pages.append(("hint/", "weekly", "0.6"))

    # ---- analysis page -------------------------------------------------
    def build_analysis(self):
        d = self.d
        a = self.analysis or {}
        t = a.get("totals") or {}
        w = a.get("weekly") or {}
        qs = d.get("questions", {})
        n = self.surfaces_total
        if not t:
            body = ('<div class="page-head"><p class="crumb"><a href="../">챙김</a> / 데이터 읽기</p>'
                    '<h1>이번 주 데이터 읽기</h1><p class="lede">아직 계산할 질문 데이터가 없어요. '
                    '<a href="../">준비표 첫 화면</a>으로 돌아가세요.</p></div>')
            page = self.layout(title="이번 주 데이터 읽기 — 계산할 데이터 없음 | 챙김",
                               desc="GenRank.com 선물 질문 응답으로 계산한 합의 지도와 주별 변화입니다.",
                               path="analysis/", root="../", body=body, og_key="analysis",
                               og_title="이번 주 데이터 읽기", og_eyebrow="챙김 · 데이터 읽기")
            (self.out / "analysis").mkdir(parents=True, exist_ok=True)
            (self.out / "analysis" / "index.html").write_text(page, encoding="utf-8")
            self.pages.append(("analysis/", "weekly", "0.6"))
            return

        cur_pairs = sum(q.get("insight", {}).get("total_brands", 0) for q in qs.values())
        # AI profile table
        srows = []
        for s in a.get("surfaces", []):
            srows.append(
                f'<tr><td>{esc(s["name"])}</td><td>{s["pairs"]}</td><td>{s["solo"]}</td>'
                f'<td>{round(s["solo_rate"] * 100)}%</td><td>{s["top1"]}</td><td>{round(s["top1_rate"] * 100)}%</td>'
                f'<td>{s["avg_rank"] if s["avg_rank"] is not None else "–"}</td></tr>')
        surf_names = [s["name"] for s in a.get("surfaces", [])]
        pw = {(p["a_name"], p["b_name"]): p for p in a.get("pairwise", [])}
        matrix_head = "".join(f"<th>{esc(nm)}</th>" for nm in surf_names)
        matrix_rows = []
        for ra in surf_names:
            cells = []
            for rb in surf_names:
                if ra == rb:
                    cells.append('<td class="self">—</td>')
                else:
                    p = pw.get((ra, rb)) or pw.get((rb, ra))
                    cells.append(f'<td>{round(p["jaccard"] * 100)}%<span class="m">{p["shared"]}개 공통</span></td>' if p else "<td>–</td>")
            matrix_rows.append(f"<tr><th>{esc(ra)}</th>{''.join(cells)}</tr>")
        close = (a.get("pairwise") or [{}])[0]
        far = (a.get("pairwise") or [{}])[-1]

        # agreement table
        ag_rows = []
        for x in a.get("agreement", []):
            pct = round(x["agreed_ratio"] * 100)
            ag_rows.append(
                f'<tr><td><a href="../q/{esc(x["slug"])}/">{esc(x["text"])}</a></td><td>{x["total_brands"]}</td>'
                f'<td>{x["multi_surface"]}</td><td>{x["single_surface"]}</td><td>{x["all_surfaces"]}</td><td>{x["hidden_picks"]}</td>'
                f'<td><span class="bar" aria-hidden="true"><span style="width:{pct}%"></span></span> {pct}%</td></tr>')

        # weekly table
        wk_rows = []
        for slug, q in qs.items():
            h = q.get("history") or {}
            df = h.get("diff") or {}
            p4 = q.get("panel4w") or {}
            if h.get("first_measured"):
                wk_rows.append(f'<tr><td><a href="../q/{esc(slug)}/">{esc(q["text"])}</a></td><td colspan="5">이번 주에 처음 측정된 질문이에요(지난 주 비교 없음).</td></tr>')
                continue
            wk_rows.append(
                f'<tr><td><a href="../q/{esc(slug)}/">{esc(q["text"])}</a></td><td>{q["insight"]["total_brands"]}</td>'
                f'<td>{df.get("new_count", "–")}</td><td>{df.get("dropped_count", "–")}</td><td>{df.get("kept", "–")}</td>'
                f'<td>{p4.get("steady_entities", "–")}</td></tr>')

        # series for top 3 questions by change
        series_blocks = []
        for slug, q in qs.items():
            h = q.get("history") or {}
            if not h.get("series") or len(h["series"]) < 2:
                continue
            rows = []
            for i, s in enumerate(h["series"]):
                tag = "이번 주" if i == 0 else f"{s['week_start']}"
                top = ", ".join(f"{x['name']}({x['surface_count']}곳)" for x in s["top"][:3])
                rows.append(f'<tr><td>{esc(tag)}</td><td>{s["week_start"]}</td><td>{s["total_brands"]}</td>'
                            f'<td>{s["multi_surface"]}</td><td>{s["single_surface"]}</td><td>{top}</td></tr>')
            series_blocks.append((slug, q, "".join(rows)))
        series_blocks.sort(key=lambda b: (-(b[1]["history"]["diff"] or {}).get("new_count", 0), b[1]["text"]))
        series_html = ""
        for slug, q, rows in series_blocks[:6]:
            series_html += (f'<h3>{esc(q["text"])} <a class="m" href="../q/{esc(slug)}/">질문 페이지</a></h3>'
                            f'<div class="table-scroll"><table class="data-table"><thead><tr><th>구분</th><th>주 시작</th><th>이름</th>'
                            f'<th>둘 이상 함께</th><th>단독</th><th>상위 3</th></tr></thead><tbody>{rows}</tbody></table></div>')

        mq = a.get("multi_question_names") or []
        mq_html = "".join(f'<li><b>{esc(x["name"])}</b> <span class="m">서로 다른 {x["questions"]}개 질문에서 불렸어요</span></li>' for x in mq[:10])
        new_q = w.get("new_questions") or []
        new_q_links = ", ".join(f'<a href="../q/{esc(s)}/">{esc(qs[s]["text"])}</a>' for s in new_q if s in qs)

        body = f"""
<div class="page-head">
  <p class="crumb"><a href="../">챙김</a> / 이번 주 데이터 읽기</p>
  <p class="eyebrow">GenRank.com 선물 질문 {len(qs)}개 교차 분석 · <span class="week">{esc(self.week_label)} · {esc(self.edition_short)} 에디션</span></p>
  <h1>AI 6곳은 얼마나 같이 고르고,<br>한 주 사이 무엇이 바뀌었나</h1>
  <p class="lede">질문 하나의 순위표가 아니라, {len(qs)}개 질문과 {1 + len(w.get('weeks') or [])}개 측정 주를 가로질러 계산한 사실입니다. 모든 표는 GenRank.com API v2 응답만으로 만들었고, 측정 주와 원문 링크를 함께 답니다. 이 숫자들이 준비표의 ‘안전빵·히든픽’ 두 갈래와 ‘떠보기 카드’의 근거예요.</p>
</div>

<dl class="kv">
  <dt>AI 서비스</dt><dd>{n}곳</dd>
  <dt>선물 질문</dt><dd>{len(qs)}개</dd>
  <dt>AI가 부른 이름</dt><dd>{t.get('unique_names', 0):,}개 (질문×이름 쌍 {cur_pairs:,}개)</dd>
  <dt>{n}곳 모두가 부른 이름</dt><dd>{t.get('all_surfaces', 0)}개</dd>
  <dt>과반(4곳 이상)이 부른 이름</dt><dd>{t.get('majority', 0)}개</dd>
  <dt>단 한 곳만 부른 이름</dt><dd>{t.get('single_surface', 0):,}개 ({self._pct(t.get('single_surface', 0), t.get('unique_names', 0))})</dd>
  <dt>지난 주 대비 새 이름 / 빠진 이름</dt><dd>{w.get('new_total', 0):,}개 / {w.get('dropped_total', 0):,}개 (지난 주 {esc(w.get('prev_week', '–'))})</dd>
  <dt>4주 내내 이름을 부른 스테디셀러</dt><dd>{w.get('steady_4w', 0):,}개</dd>
</dl>

<h2 class="section" id="surfaces">AI 6곳 성향표 — 누가 혼자만의 이름을 부르나</h2>
<p class="sub">‘부른 이름’은 그 AI가 어느 질문에서든 이름을 말한 (질문×이름) 쌍의 수예요. ‘단독 픽’은 그중 AI {n}곳 가운데 그 AI만 부른 이름, ‘1순위 픽’은 답변에서 1순위로 꼽은 이름의 비율입니다.</p>
<div class="table-scroll"><table class="data-table">
  <thead><tr><th>AI</th><th>부른 이름(쌍)</th><th>단독 픽</th><th>단독 비율</th><th>1순위 픽</th><th>1순위 비율</th><th>평균 순위</th></tr></thead>
  <tbody>{''.join(srows)}</tbody>
</table></div>
<h3>두 AI가 같은 이름을 부른 비율 (자카드 유사도)</h3>
<p class="sub">두 AI가 부른 (질문×이름) 쌍의 합집합 가운데 공통 이름의 비율이에요. 100%에 가까울수록 같은 이름을 함께 부르고, 0%에 가까울수록 서로 다른 이름만 부릅니다.</p>
<div class="table-scroll"><table class="data-table matrix">
  <thead><tr><th>AI</th>{matrix_head}</tr></thead>
  <tbody>{''.join(matrix_rows)}</tbody>
</table></div>
<p class="note">가장 가까운 짝: <b>{esc(close.get('a_name', ''))}×{esc(close.get('b_name', ''))} {round((close.get('jaccard') or 0) * 100)}%</b>(공통 {close.get('shared', 0)}개) · 가장 먼 짝: <b>{esc(far.get('a_name', ''))}×{esc(far.get('b_name', ''))} {round((far.get('jaccard') or 0) * 100)}%</b>(공통 {far.get('shared', 0)}개). 그래서 챙김은 ‘많이 함께 부른 이름(안전빵)’과 ‘한 곳만의 1순위(히든픽)’를 나눠 보여 줍니다.</p>

<h2 class="section" id="agreement">질문별 합의도 — 가장 합의가 큰 질문부터</h2>
<p class="sub">합의도 = 그 질문의 이름 가운데 둘 이상의 AI가 함께 부른 이름의 비율. ‘6곳 모두’는 AI {n}곳이 똑같이 부른 이름, ‘히든픽’은 단 한 AI만 부르면서 그 AI가 1순위로 꼽은 이름이에요.</p>
<div class="table-scroll"><table class="data-table">
  <thead><tr><th>질문</th><th>이름</th><th>둘 이상 함께</th><th>단독</th><th>{n}곳 모두</th><th>히든픽</th><th>합의도</th></tr></thead>
  <tbody>{''.join(ag_rows)}</tbody>
</table></div>

<h2 class="section" id="weekly">지난 주와 이번 주 — AI가 새로 갈아탄 선물</h2>
<p class="sub">이번 주({esc(self.week_start.isoformat())}) 결과와 이전 완료 주({esc(', '.join(w.get('weeks') or []))}) 결과를 같은 질문의 이름 id로 맞댔어요. {w.get('questions_changed', 0)}개 질문에서 이름이 바뀌었고, 이번 주 {cur_pairs:,}개 이름 중 {w.get('new_total', 0):,}개({self._pct(w.get('new_total', 0), cur_pairs)})가 지난 주에는 없던 이름입니다.{(' 이번 주에 처음 측정된 질문: ' + new_q_links + '.') if new_q_links else ''}</p>
<div class="table-scroll"><table class="data-table">
  <thead><tr><th>질문</th><th>이번 주 이름</th><th>새 이름</th><th>빠진 이름</th><th>지난 주에도 있던 이름</th><th>4주 연속 스테디셀러</th></tr></thead>
  <tbody>{''.join(wk_rows)}</tbody>
</table></div>
<p class="note">‘4주 연속 스테디셀러’는 GenRank.com 응답에 함께 오는 4주 패널(cells_4w, {esc((next(iter(qs.values())).get('panel4w') or {}).get('from_week', ''))}~{esc((next(iter(qs.values())).get('panel4w') or {}).get('to_week', ''))})에서 한 AI 이상이 4주 내내 그 이름을 부른 경우를 셌어요.</p>

<h3>질문별 4주 흐름 (많이 바뀐 질문 6개)</h3>
{series_html or '<p class="notice">주별 흐름을 계산할 이전 주 응답이 아직 없어요.</p>'}

<h3>질문을 가로질러 반복해 불린 이름</h3>
<p class="sub">{t.get('names_in_multiple_questions', 0)}개 이름은 서로 다른 질문에서도 불렸어요.</p>
<ul class="plain">{mq_html or '<li>여러 질문에서 불린 이름이 없어요.</li>'}</ul>

<p class="plan-foot">출처: GenRank.com · 측정 주 {esc(self.week_label)} ({esc(self.edition)} 에디션, 방법론 {esc(d.get('methodology_version') or '')}). 사용 경로: GET /questions/{{slug}}/results?language=ko&amp;week=… (이번 주·이전 주), GET /models, GET /runs. AI 추천은 품질 순위가 아니며 GenRank.com의 보증이 아닙니다.</p>
<p><a class="btn btn-accent" href="../">이 데이터로 준비표 만들기</a></p>
"""
        page = self.layout(title=f"AI 6곳 합의 지도와 주별 변화 — 이번 주 데이터 읽기 ({self.week_label}) | 챙김",
                           desc=f"GenRank.com 선물 질문 {len(qs)}개를 가로질러 계산한 AI {n}곳 성향표·자카드·질문별 합의도, 지난 주 대비 새 이름 {w.get('new_total', 0)}개와 빠진 이름 {w.get('dropped_total', 0)}개.",
                           path="analysis/", root="../", body=body, og_key="analysis",
                           og_title=f"AI 6곳 합의 지도와 주별 변화 · {self.week_label}",
                           og_eyebrow=f"챙김 · 데이터 읽기 · {self.week_label}")
        (self.out / "analysis").mkdir(parents=True, exist_ok=True)
        (self.out / "analysis" / "index.html").write_text(page, encoding="utf-8")
        self.pages.append(("analysis/", "weekly", "0.6"))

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
        self.build_hint()
        self.build_analysis()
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


def detect_fallback_notice(dataset, today, status_path=None, max_age_days=9):
    """Visible notice when the last weekly sync failed or the dataset has gone stale."""
    status_path = Path(status_path) if status_path else (ROOT / "data" / "sync_status.json")
    gen = dataset.get("generated_at") or ""
    gen_day = gen[:10]
    if status_path.exists():
        try:
            st = json.loads(status_path.read_text(encoding="utf-8"))
        except Exception:
            st = {}
        if st.get("ok") is False:
            failed = (st.get("failed_at") or "")[:10]
            msg = (st.get("message") or "").strip()
            return (f"마지막 동기화({failed or '최근'})가 실패해 마지막 성공 데이터({gen_day or '이전'})로 보여 드려요. "
                    + (f"사유: {msg[:120]}. " if msg else "")
                    + "새 측정을 받으면 자동으로 다시 빌드됩니다.")
    if gen and gen != "fixture" and len(gen_day) == 10:
        try:
            age = (today - dt.date.fromisoformat(gen_day)).days
        except ValueError:
            age = 0
        if age > max_age_days:
            return (f"마지막 동기화가 {age}일 전({gen_day})이라 새 측정을 받지 못한 상태예요. "
                    "지난 성공 데이터로 화면을 보여 드리며, 매주 월요일 06:00 KST에 다시 시도합니다.")
    return ""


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
    if not dataset.get("fallback_notice") and not dataset.get("is_fixture"):
        notice = detect_fallback_notice(dataset, today)
        if notice:
            dataset["fallback_notice"] = notice
    b = Builder(dataset, Path(args.out), today, site_url=args.site_url, repo_url=args.repo_url)
    n = b.build()
    print(f"[build] {n} pages → {args.out}  (fixture={b.is_fixture}, week={b.week_label})")


if __name__ == "__main__":
    main()
