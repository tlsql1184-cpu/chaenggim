# 챙김 v3 — 눈치 안 채고 떠보기 카드로 좁히고, AI 6곳 실데이터로 D-day 선물을 정하는 생신·기념일 준비표

**한 줄 정의**: 「눈치 안 채고 떠보기 카드」(`/hint/`)로 상대 취향을 먼저 좁히고 → GenRank.com AI 6곳 실데이터의 합의도·4주 변화로 D-day 선물을 결정하는 생신·기념일 준비 도구. (GenRank 2027 개발 트랙 · 참가 번호 1202 · v3 2027-01-01)

- 라이브: https://tlsql1184-cpu.github.io/chaenggim/ · 저장소: https://github.com/tlsql1184-cpu/chaenggim · 시연 영상: https://youtu.be/Zlwk73GJfDE
- 데이터: **출처: GenRank.com** · 측정 주 `2026-53주` (2026-12-27 에디션, 방법론 7.3) · 질문 24개 · 답변 144/144 · 브랜드 80 · 카테고리 8 · 정적 페이지 116개
- 테스트: **73개 통과** = 단위 60 (`test_build.py` 21 + `test_v2.py` 28 + `test_v3.py` 11) + Playwright E2E 13 (`test_e2e.py`) — 390×844·320×568·1280×900 실동작
- 상세: 전체 화면 33장·상태·계산식은 [`docs/screens/README.md`](docs/screens/README.md), v2 변경 이력은 [`docs/v2-changes.md`](docs/v2-changes.md), AI 사용은 [`ai-usage.md`](ai-usage.md)

## v3 첫 화면 — 다이어트 + 떠보기 카드가 주인공
- h1 **2줄** + lede **1문장**: `어머니 생신 D-21,` / `눈치 안 채고 떠보기부터.` — "브랜드 이름 없이 3초 만에 상대 취향을 떠보고, AI 6곳이 가장 많이 부른 선물부터 D-day 준비표·카드·캘린더 알림까지 한 화면에서 끝내요."
- 스크롤 없이 첫 화면(Above the Fold)에 빨간 CTA **「브랜드 이름 없이 3초 만에 취향 떠보기」** → `/hint/?rel=parents&to=어머니&date=…` 원클릭(390×844 CTA 아래끝 359px · 320×568 400px, E2E 검사). 로그인·관계·날짜 입력 없이 바로 체험.
- 그 바로 아래에 기존 D-day 준비표: 관계·날짜 폼(`#plan-form`) → 두 갈래 후보(안전빵·히든픽) → 공식 홈페이지 → 카드 PNG → `.ics` 5개 → `/analysis/`.

## 실행 방법 (복붙)
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export GENRANK_API_KEY=...            # 실제 키는 환경변수·Actions Secret에만. 없으면 저장된 data/dataset.json 사용
python3 scripts/fetch_data.py sync && python3 scripts/build_site.py --site-url https://tlsql1184-cpu.github.io/chaenggim --repo-url https://github.com/tlsql1184-cpu/chaenggim
python3 -m unittest discover -s tests -v
```
- 샘플만: `python3 scripts/make_fixture.py && python3 scripts/build_site.py --out site` · 탐색: `python3 scripts/fetch_data.py probe` · 화면 재촬영: `python3 scripts/capture_screens.py` (Playwright).
- 핵심은 Python 3.10+ 표준 라이브러리, `requirements.txt`는 OG 그림·글꼴 서브셋용 선택 패키지(Pillow·fontTools·brotli).

## GenRank API v2 경로 · 주간 자동 재빌드
- 경로: `GET /runs?language=ko&scope=national&weeks=8` · `GET /models?language=ko` · `GET /categories?language=ko&q=` · `GET /categories/{key}/questions` · `GET /questions/{slug}/results?language=ko`(과거 주는 `&week=YYYY-MM-DD`) · `GET /entities/{id}/overview?language=ko` · `GET /categories/{key}/rankings?language=ko&limit=10`
- 자동 재빌드: [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml) — `main` push + **매주 월요일 06:00 KST** (`cron: 0 21 * * 0` UTC)에 `fetch_data.py sync` → `build_site.py` → 테스트 → GitHub Pages 배포. 키는 Actions Secret `GENRANK_API_KEY`만 사용(평문 0건, 브라우저 런타임 API 호출 0회, 캐시·실패 시 지난 데이터 폴백 배너).

## 핵심 실데이터 발견 — 24개 질문 · 4주(2026-12-06~12-27)
- **775개 이름 중 AI 6곳 공통은 설화수·Hermès 단 2개(0.26%)** · **단독 추천 706개(91%)** · AI 쌍 자카드 2.4~9.0% · 질문별 합의도 0~39%
- 지난 주 대비 **신규 512 / 이탈 484 / 4주 연속 107**
- 이 숫자가 준비표의 **안전빵**(다수 합의) vs **히든픽**(단 한 AI 1순위) 두 갈래와 떠보기 답에 따른 후보 전환의 근거. 전체 표는 `/analysis/`.

## 휴대전화 화면·디자인 명세 (본문 텍스트)
- 뷰포트 `390×844` / `320×568` 가로 넘침 0(E2E 검사), 900px 이상 2칸 그리드.
- 최소 터치 영역 **44px**(버튼·칩·입력·CTA 54px), 카드형 배치, 한지 종이결 바탕.
- 글꼴: **`Noto Serif KR`**(제목) + **`Pretendard`**(본문, Noto Sans 계열) woff2 서브셋.
- 팔레트: 한지 `#F3EEE3` · 먹 `#221D17` · 인주 `#A3352A` · 솔잎 `#3F5A45` · 금 `#A7864C` · 종이 `#FAF6EE`. 그라데이션·유리 상자·이모지 아이콘 없음.
- 빈/오류 상태 **8종**: ①검색 0건+초기화 ②히든픽 없음 대체 안내 ③빈 질문 ④오프라인 배너 ⑤localStorage 차단 ⑥데이터 손상 ⑦지난 날짜·먼 날짜·잘못된 주소 ⑧동기화 실패 배너(모든 페이지).

## 대표 실화면 4장 (전체 33장 갤러리 → [`docs/screens/README.md`](docs/screens/README.md))
| 390×844 첫 화면 | 320×568 첫 화면 | 1280×900 데스크톱 | /hint/ 떠보기 카드 |
|---|---|---|---|
| <img src="docs/screens/01-home-mobile.png" width="240" alt="390×844 첫 화면"> | <img src="docs/screens/13-home-320.png" width="180" alt="320×568 첫 화면"> | <img src="docs/screens/22-home-desktop.png" width="420" alt="1280×900 데스크톱 첫 화면"> | <img src="docs/screens/10-hint-card-mobile.png" width="240" alt="떠보기 카드"> |

## 검증 URL 표 (모든 페이지 정적 HTML·`출처: GenRank.com`·측정 주·noindex 0건)
| 주소 | 내용 |
|---|---|
| https://tlsql1184-cpu.github.io/chaenggim/ | 첫 화면(떠보기 CTA·준비표·발견·질문 24) |
| https://tlsql1184-cpu.github.io/chaenggim/hint/ | 떠보기 카드(브랜드·AI 이름 없이 3지 → 답 링크) |
| https://tlsql1184-cpu.github.io/chaenggim/analysis/ | AI 6곳 합의 지도·자카드·4주 변화 |
| https://tlsql1184-cpu.github.io/chaenggim/q/food-wine-best-wine-gift/ | 질문 페이지(24개) — 순위·지난 주 비교·4주 흐름 |
| https://tlsql1184-cpu.github.io/chaenggim/c/products-fashion-jewelry/ | 카테고리 페이지(8개) |
| https://tlsql1184-cpu.github.io/chaenggim/b/j-estina/ | 브랜드 페이지(80개) |
| https://tlsql1184-cpu.github.io/chaenggim/how/ | 계산 원칙·출처·한계 |
| https://tlsql1184-cpu.github.io/chaenggim/sitemap.xml | 116개 주소 |

## 테스트 통과 수치
- `python3 -m unittest discover -s tests -v` → **73 tests OK** (단위 60 + Playwright E2E 13). CI(Playwright 미설치)는 E2E 13개 자동 skip, 단위 60개 통과.
- v3 새 검증: 첫 화면 h1 2줄·lede 1문장, 떠보기 CTA가 폼보다 먼저이며 390×844·320×568 첫 화면 안(클릭 → `/hint/`), README 8KB 이하·첫 100줄 필수 항목, 모든 페이지 출처·측정 주·noindex 0·API 키 평문 0건.
- 기존: 떠보기 카드에 브랜드·AI 이름 비노출, 두 갈래·빈 상태·오프라인·저장 차단·손상·지난 날짜·429/503 재시도·부분 실패 폴백, 카드 PNG·.ics 5일정·주소 복사.

## 데이터 출처·라이선스
순위·답변·인용·4주 패널: **GenRank.com API v2** (출처: GenRank.com, 2026-53주 / 2026-12-27 에디션, 방법론 v7.3; 이전 주 2026-12-20 v7.2·12-13·12-06). 이용약관 3조에 따라 인용·요약하며, AI 추천은 품질 순위가 아니고 GenRank.com의 브랜드 보증이 아닙니다. 글꼴: Noto Serif KR·Pretendard(SIL OFL 1.1) 서브셋. 외부 긁기 없음.
