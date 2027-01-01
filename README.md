# 챙김 v2 — 생신·기념일 D-day에, 눈치 안 채고 떠보고, AI 6곳이 가장 많이 부른 선물부터 챙기는 준비표

> **"어머니 생신 D-21. 브랜드 이름 없이 취향을 살짝 떠보고, AI 6곳이 가장 많이 부른 선물(안전빵)과 한 곳만의 1순위(히든픽) 중에서 골라요."**

GenRank.com 개발 트랙 출품작(참가 번호 1202, v2 재제출). 부모님·배우자·친구의 생신/기념일 날짜를 넣으면, **GenRank.com이 이번 주 AI 서비스 6곳에 선물 질문을 묻고 받은 답변**(2026-53주 · 2026-12-27 에디션, 방법론 7.3)을 **24개 질문 · 4개 측정 주(2026-12-06~12-27)** 로 가로질러 계산해, 오늘 할 일을 D-day 순서로 안내합니다. 카드 PNG 저장, 소리로 읽기, 캘린더 알림(.ics), 가족에게 보낼 준비표 주소 공유까지 브라우저 안에서 끝납니다.

- 실서비스(정적): **https://tlsql1184-cpu.github.io/chaenggim/** — GitHub Pages
- 저장소: **https://github.com/tlsql1184-cpu/chaenggim**
- 시연 영상: **https://youtu.be/Zlwk73GJfDE** (2027-01-01 공개 · 81.9초)
- 데이터 출처: **출처: GenRank.com** · 측정 주 `2026-53주` (`2026-12-27`) · 선물 질문 24개 · 답변 144/144 정상 · 브랜드 80개 · 카테고리 8개 · 정적 페이지 **116개** · 테스트 **61개**(단위 49 + Playwright E2E 12) 통과
- 실화면 갤러리: **[`docs/screens/`](docs/screens/)** (390×844 휴대폰 19장 · 320×568 2장 · 데스크톱 1280×900 6장 · 빈 결과·오류 상태 6장 = 33장) — 이 문서 아래에 그대로 실었습니다.

---

## v2에서 새로 만든 것 (1차 심사평 → 고친 곳)

1차 예선: **58.3 / 80** — 독창성 1.5 · 데이터의 새 쓰임 5 · 사용자와 문제 8.3 · 핵심 기능 10 · 디자인과 만듦새 7 · 검색 노출 9.5 · GenRank.com 연결 10 · 안정성 7. 감점이 나온 네 곳을 정면으로 다시 만들었고, 이미 10점/9.5점인 항목은 그대로 두었습니다. 자세한 대조표는 [`docs/v2-changes.md`](docs/v2-changes.md).

| 1차 심사평 (감점) | v2에서 바꾼 것 | 확인할 곳 |
|---|---|---|
| **독창성 1.5/10** — "D-day 준비표에 순위 화면을 더한 정도", "'AI 픽 도둑'과 결과가 겹침" | **눈치 안 채고 떠보기 카드**: 브랜드 이름·AI 이야기 없이 선물의 결 3가지를 보내 상대가 고르게 하고, 고른 방향의 질문으로 후보가 바뀌는 공유형 워크플로. **안전빵 vs 히든픽 두 갈래** 후보와 선물 방향 전환 칩. 단순 순위표가 아니라 '상대가 고른 방향 → 후보 → 주문 → 카드 → 알림'의 한 흐름 | [`/hint/`](https://tlsql1184-cpu.github.io/chaenggim/hint/) · [04](#4-눈치-안-채고-떠보기-카드) · [10](#4-눈치-안-채고-떠보기-카드) [11](#4-눈치-안-채고-떠보기-카드) [12](#4-눈치-안-채고-떠보기-카드) |
| **데이터의 새 쓰임 5/10** — "40개 중 36개 단독 집계는 새 소식으로 약함" | 24개 질문 **전체 교차 분석**(이름 775개 중 6곳 모두가 부른 선물은 **2개뿐** · 단독 706개(91%) · AI 쌍 자카드 최대 9.0%·최소 2.4% · 질문별 합의도 0~39%)과 **지난 주 비교**(새 이름 512개·빠진 이름 484개·4주 연속 스테디셀러 107개). 전부 `/analysis/`와 홈·질문 페이지에 근거 링크와 함께 | [`/analysis/`](https://tlsql1184-cpu.github.io/chaenggim/analysis/) · [07](#5-이번-주-데이터에서-찾은-것) [08](#6-지난-주와-이번-주--ai가-새로-갈아탄-선물) [09](#7-ai-6곳-합의-지도) |
| **안정성 7/10** — "빈 결과·느린 응답·API 오류 때 화면 안내 상태 미확인" | **눈에 보이는 상태 화면 8가지**: 검색 결과 0건·히든픽 없음 빈 상태 + 초기화 버튼, 오프라인 배너, localStorage 차단 배너, 데이터 읽기 실패 배너, 지난 측정/동기화 실패 배너, 지난 날짜·먼 날짜·잘못된 주소 안내, `.ics`/PNG 실패 문구. 429/503 재시도·실패 건너뛰기·캐시 손상 복구·부분 실패 동기화 테스트 포함 | [8장](#8-빈-결과오류느린-응답-화면) · [28](#8-빈-결과오류느린-응답-화면)~[33](#8-빈-결과오류느린-응답-화면) · [`tests/test_v2.py`](tests/test_v2.py) · [`tests/test_e2e.py`](tests/test_e2e.py) |
| **디자인과 만듦새 7/10** — "휴대전화 화면 자료가 없음" | **실제 빌드 화면을 휴대폰 390×844·320×568·데스크톱 1280×900에서 찍어** 이 README와 [`docs/screens/`](docs/screens/)에 전면 교체(33장). 두 갈래 토글·합의 점 표시·뱃지·떠보기 카드·데이터 표를 같은 한지/먹/인주 팔레트로 마무리, 누르는 칸 44px 이상 | [1장](#1-휴대폰-실화면-390844)~[3장](#3-디자인--320320-데스크톱) |
| **검색 노출 9.5/10** — "질문·카테고리 페이지 내용 확인 안 됨" | 질문 24 · 카테고리 8 · 브랜드 80 · 분석 · 떠보기 · 계산 원칙까지 **116개 정적 페이지**를 문서·화면·예시 URL로 정리. 모든 페이지 첫 HTML에 본문·제목·설명·og:image·`출처: GenRank.com`·측정 주, `noindex` 0건 | [11장](#11-검색-노출--페이지-지도와-예시-url) |

**그대로 지킨 강점**: API 키 평문 0건(테스트가 `grk_` 검사, 브라우저는 API 호출 0회), 모든 페이지 `출처: GenRank.com`·측정 주 표기, 실제 API 응답만 사용, 후보→공식 홈페이지→카드 PNG→소리로 읽기→`.ics`→주소 공유, 카테고리 순위·브랜드 페이지.

---

## 1. 휴대폰 실화면 (390×844)

실제 빌드 산출물(`site/`)을 Chromium 휴대폰 뷰포트 390×844(DIP, 2x)로 열어 찍은 화면입니다. 다시 찍는 명령: `python3 scripts/capture_screens.py`.

| 첫 화면 | 회원 관계·날짜 → 준비표 | 후보 정하기 (두 갈래) |
|---|---|---|
| <img src="docs/screens/01-home-mobile.png" width="260" alt="휴대폰 첫 화면"> | <img src="docs/screens/02-plan-mobile.png" width="260" alt="준비표"> | <img src="docs/screens/03-two-track-mobile.png" width="260" alt="후보 정하기 두 갈래"> |

| 떠보기 카드 만들기 (준비표 안) | 상대에게 보여 줄 떠보기 카드 | 상대가 고른 답 |
|---|---|---|
| <img src="docs/screens/04-blind-card-panel-mobile.png" width="260" alt="떠보기 카드 패널"> | <img src="docs/screens/10-hint-card-mobile.png" width="260" alt="떠보기 카드"> | <img src="docs/screens/11-hint-answer-mobile.png" width="260" alt="떠보기 답"> |

| 떠보기 답이 도착한 준비표 | 히든픽 갈래 | 검색 결과 0건 빈 상태 |
|---|---|---|
| <img src="docs/screens/12-hint-arrived-mobile.png" width="260" alt="떠보기 답 도착"> | <img src="docs/screens/05-hidden-track-mobile.png" width="260" alt="히든픽"> | <img src="docs/screens/06-empty-search-mobile.png" width="260" alt="빈 결과 상태"> |

| 이번 주 데이터에서 찾은 것 | 이번 주 AI가 새로 갈아탄 선물 | AI 6곳은 얼마나 같이 고르나 |
|---|---|---|
| <img src="docs/screens/07-discoveries-mobile.png" width="260" alt="데이터 발견"> | <img src="docs/screens/08-weekly-changes-mobile.png" width="260" alt="주별 변화"> | <img src="docs/screens/09-agreement-mobile.png" width="260" alt="합의 지도"> |

| 질문 페이지 (v2) | 질문: 지난 주 비교 | 질문: 4주 흐름 |
|---|---|---|
| <img src="docs/screens/15-question-mobile.png" width="260" alt="질문 페이지"> | <img src="docs/screens/16-question-weekly-mobile.png" width="260" alt="지난 주 비교"> | <img src="docs/screens/17-question-series-mobile.png" width="260" alt="4주 흐름"> |

| 카테고리 페이지 | 이번 주 데이터 읽기 (분석) | 계산 원칙 |
|---|---|---|
| <img src="docs/screens/18-category-mobile.png" width="260" alt="카테고리 페이지"> | <img src="docs/screens/19-analysis-mobile.png" width="260" alt="분석 페이지"> | <img src="docs/screens/21-how-mobile.png" width="260" alt="계산 원칙"> |

---

## 2. 무엇을 하는가 (v2 실행 흐름)

| 단계 | 언제 | 화면에서 하는 일 |
|---|---|---|
| 0 떠보기 (선택) | D-21 이전 | **떠보기 카드 만들기** → 브랜드 이름·AI 이야기 없이 선물의 결 3가지(예: "분위기 있게 한 잔 곁들일 와인 한 병" / "몸을 먼저 챙겨 드리는 건강한 선물" / "거울 앞에서 화사해지는 뷰티 선물")를 링크·카톡 문구로 보냄. 상대가 하나를 고르면 답 링크를 돌려받아 그 방향의 질문으로 후보가 열림 |
| 1 후보 정하기 | D-21 ~ D-15 | **안전빵**(여러 AI가 많이 함께 부른 순) / **히든픽**(단 한 AI만 부르고 그 AI가 1순위로 꼽은 이름) 두 갈래, 후보 이름 검색, 선물 방향 바꾸기 칩, AI 6곳 합의 점 표시, "이번 주 새로 / 지난 주 N곳 ▲ / 4주 연속" 뱃지 |
| 2 주문하기 | D-14 ~ D-4 | 고른 브랜드의 **공식 홈페이지**(GenRank 엔티티 `website`, 없으면 검색 안내) 열고 주문 체크 |
| 3 자리·케이크 | D-10 ~ D-2 | 예약 체크, 가족 단체방에 보낼 날짜 문구 복사 |
| 4 마음 준비 | D-3 ~ D-1 | 이름·관계·문구로 **생신 카드 PNG**(1080×1350) 저장, **기기 목소리로 읽기**, 문구 복사 |
| 5 전달 | D-day | 전달 체크. 지난 날짜면 "다음 해로 바꾸기" |

- 준비표는 주소에 담깁니다: `?rel=parents&date=2027-01-22&to=어머니&q=food-wine-best-wine-gift` / 떠보기 답이 돌아오면 `&hint=<질문>&picked=<번호>` → 링크를 보내면 같은 화면이 열립니다.
- 체크·고른 후보·쓴 문구는 이 기기 브라우저(localStorage)에만 저장됩니다. 서버 없음, 런타임 API 호출 0회.
- `.ics`로 D-21·D-10·D-4·D-1·D-day 다섯 일정(09:00 KST, 15분 전 알림).

---

## 3. 디자인 — 320·390·데스크톱

종이(한지) 바탕 `#F3EEE3` · 먹 `#221D17` · 인주 `#A3352A` · 솔잎 `#3F5A45` · 금 `#A7864C`. 제목 Noto Serif KR(서브셋), 본문 Pretendard(서브셋). 그라데이션·이모지 아이콘·색 띠 카드·숫자 상자 격자·빛나는 유리 상자 없음(CSS 테스트가 `gradient`·`backdrop-filter` 부재를 검사). 320px부터 한 칸, 900px 이상 두 칸. 누르는 칸은 모두 44px 이상(E2E 테스트가 320px에서 높이를 검사).

| 320×568 첫 화면 | 320×568 후보 정하기 | 데스크톱 1280×900 |
|---|---|---|
| <img src="docs/screens/13-home-320.png" width="200" alt="320 첫 화면"> | <img src="docs/screens/14-pick-320.png" width="200" alt="320 후보"> | <img src="docs/screens/22-home-desktop.png" width="640" alt="데스크톱 첫 화면"> |

| 데스크톱: 데이터 발견 | 데스크톱: 두 갈래 후보 | 데스크톱: 질문 페이지 |
|---|---|---|
| <img src="docs/screens/23-facts-desktop.png" width="420" alt="데스크톱 발견"> | <img src="docs/screens/25-two-track-desktop.png" width="420" alt="데스크톱 두 갈래"> | <img src="docs/screens/26-question-desktop.png" width="420" alt="데스크톱 질문"> |

| 데스크톱: 주별 변화 | 데스크톱: 합의 지도 | 분석: AI 6곳 성향표 |
|---|---|---|
| <img src="docs/screens/24-changes-desktop.png" width="420" alt="데스크톱 주별 변화"> | <img src="docs/screens/27-analysis-desktop.png" width="420" alt="데스크톱 분석"> | <img src="docs/screens/20-analysis-surfaces-mobile.png" width="260" alt="AI 6곳 성향표"> |

---

## 4. 눈치 안 채고 떠보기 카드

**왜 새롭나**: 기존 선물 추천은 "상대가 뭘 좋아할지 모르는 사람"에게 순위표를 더 줍니다. 챙김 v2는 순위표를 보여 주기 전에, **상대가 직접 고른 '선물의 결'**을 먼저 받아옵니다. 그런데 "뭘 받고 싶어?"라고 물으면 눈치가 보이죠. 그래서 카드에는 **브랜드 이름도, AI 이름도, 추천이라는 말도 없이** 선물 질문 24개를 쉬운 말 세 가지로 바꿔 담습니다.

```
[준비표] 떠보기 카드 만들기 → 세 가지 중 하나 고르기 (브랜드명 없음)
   ↓ 링크를 카톡으로 (또는 휴대폰을 건네고)
[상대]  /hint/?rel=parents&to=어머니&date=2027-01-22
   ① 분위기 있게 한 잔 곁들일 와인 한 병
   ② 몸을 먼저 챙겨 드리는 건강한 선물
   ③ 거울 앞에서 화사해지는 뷰티 선물
   → 하나를 고르면 "전달할 링크"가 만들어짐 (서버 없이 주소에 답을 담음)
   ↓ 그 링크를 돌려받아 열면
[준비표] "떠보기 답이 도착했어요. 어머니께서 고른 방향: 1번 ‘…와인 한 병’"
   → 그 방향의 GenRank.com 질문(food-wine-best-wine-gift)의 AI 답변 집계로 후보가 바뀜
   → 선물 방향 바꾸기 칩으로 언제든 다른 방향(건강·뷰티…)으로 전환
```

- 구현: [`scripts/build_site.py`](scripts/build_site.py)의 `build_hint` · [`assets/hint.js`](assets/hint.js) · [`assets/app.js`](assets/app.js)의 `blindPanel`/`hintBanner`.
- 선택지 문구는 `config/sources.json`의 `blind_choices`(질문 24개를 브랜드·AI 이름 없이 쉬운 말로 바꾼 사람이 쓴 큐레이션)이고, **후보·순위·수치는 전부 GenRank.com 응답**에서 나옵니다. 테스트가 떠보기 카드에 브랜드명·AI 이름이 보이지 않는지 검사합니다(`test_hint_page_hides_brand_and_ai_names`).
- 상태: 세 가지 모두 `/hint/` 정적 페이지에서 동작하고, 답 링크는 `/?rel=…&date=…&to=…&hint=<질문>&picked=<번호>` 형태로 답을 주소에 담습니다.

---

## 5. 이번 주 데이터에서 찾은 것 (실측 수치)

`/` 첫 화면 아래 **"순위표로는 안 보이는 것"** 과 [`/analysis/`](https://tlsql1184-cpu.github.io/chaenggim/analysis/)에 근거 링크와 함께 있습니다. 모두 GenRank.com API v2 응답만으로 계산했습니다(2026-53주 · 2026-12-27).

1. **6곳 모두가 같은 이름을 부른 선물은 2개뿐** — 선물 질문 24개에서 AI 6곳이 부른 이름은 모두 **775개**. 그중 6곳 모두가 부른 이름은 **설화수**(부모님 화장품)와 **Hermès**(실크 스카프) **2개**뿐입니다. 과반(4곳 이상)이 부른 이름도 **16개**뿐.
2. **단 한 곳만 부른 이름이 706개(91%)** — AI 두 곳이 함께 부른 이름의 비율(자카드)은 가장 가까운 짝 **Gemini 3.5 Flash-Lite × Google AI Overviews 9.0%**(공통 35개), 가장 먼 짝 **Claude Haiku 5.5 × Naver AI Tab 2.4%**(공통 8개)뿐입니다. AI 6곳은 사실상 서로 다른 이름을 부릅니다.
3. **이번 주 AI가 새로 갈아탄 선물 512개, 빠진 이름 484개** — 지난 주(2026-12-20)와 이름 id로 맞대면 이번 주 809개(질문×이름) 중 **512개(63%)가 지난 주에는 없던 이름**이고 268개가 지난 주에도 있던 이름입니다. 24개 질문 중 23개가 바뀌었고, 4주 내내 한 AI 이상이 이름을 부른 **스테디셀러는 107개**(예: Hermès·설화수 6곳, Gucci 5곳, 밍크뮤 5곳). 이번 주에 처음 측정된 질문 1개(결혼식 답례품 쿠키).
4. **질문마다 합의도가 극과 극** — ‘실크 스카프’는 18개 중 **7개(39%)**를 둘 이상이 함께 불렀고(1위 Hermès는 6곳 모두), ‘부모님 건강 선물’과 ‘기념일 꽃집’은 각각 26개·24개 이름이 **모두 단 한 곳만** 불렀습니다(합의 0%).
5. **한 곳만의 확신(히든픽)은 어디에 많나** — ‘기념일 오마카세’는 30개 중 **5개**가 단 한 AI만 부르고 그 AI가 1순위로 꼽은 이름입니다. 꽃다발 배달·답례품 쿠키·인테리어 소품·전통주·수건 세트·캐릭터 피규어도 4개씩. 그래서 후보를 안전빵과 히든픽 두 갈래로 나눠 보여 줍니다.
6. **질문을 가로질러 반복해 불린 이름 25개** — 예: 메이필드호텔 ‘봉래헌’과 신라호텔 ‘더 파크뷰’는 서로 다른 **4개 질문**에서 불렸습니다.

---

## 6. 지난 주와 이번 주 — AI가 새로 갈아탄 선물

`GET /questions/{slug}/results?week=YYYY-MM-DD`로 같은 질문의 이전 완료 주(2026-12-20·12-13·12-06)를 받아, 이름 id로 주별 비교합니다. 홈 `#changes`, 질문 페이지 “지난 주와 비교”·“4주 흐름”, `/analysis/#weekly`에 표로 있습니다.

- 새로 등장: 이번 주에만 나온 이름(예: **록시땅 시어 버터 핸드크림 75ml** — 지난 주엔 없던 이름인데 이번 주 AI 4곳이 함께 불러 바로 상위로; **팔선(서울 신라호텔 중식당)** 3곳).
- 함께 부르는 곳이 늘어난 이름: **Gucci 2곳→5곳**, **J.Estina 1곳→4곳**, **Estée Lauder 2곳→4곳**, **Hermès 4곳→6곳**, **Ilkwang Lighting 2곳→4곳**.
- 이번 주 빠진 이름: 지난 주 AI 5곳이 부르던 **록시땅 시어 버터 드라이 스킨 핸드 크림** 등 484개.
- 4주 패널: GenRank.com 응답에 함께 오는 `cells_4w`(이름×AI별 4주 언급 횟수, `trials=4`)에서 4주 내내 한 AI 이상이 부른 이름(스테디셀러)과 4주 동안 한 번만 불린 이름(1,364개)을 셉니다. 4주 패널 전체 등장 이름은 2,002개, 이번 주엔 빠진 이름이 1,193개.

---

## 7. AI 6곳 합의 지도

[`/analysis/`](https://tlsql1184-cpu.github.io/chaenggim/analysis/)에 전체 표가 있습니다.

- **질문별 합의도**(둘 이상의 AI가 함께 부른 이름 비율): 실크 스카프 39% > 화장품 38% > 어린이날 장난감 31% > 호텔 돌잔치 27% > … > 건강 선물 0% · 기념일 꽃집 0%. 24개 질문 표.
- **AI별 성향표**: Naver AI Tab은 부른 이름 125개 중 108개(86%)가 단독 픽, Claude Haiku 5.5 76%, Gemini 3.5 Flash-Lite 74%, Naver AI Briefing 69%, Google AI Overviews 64%, GPT-6 Luna 59%. 1순위 픽 비율은 GPT-6 Luna 26%·Naver AI Briefing 24%가 높습니다.
- **자카드 유사도 6×6 행렬**: 두 AI가 부른 (질문×이름) 쌍의 합집합 가운데 공통 이름 비율. 15쌍 전부 2.4%~9.0%.
- 이 숫자들은 화면 장식이 아니라 **안전빵/히든픽 두 갈래와 떠보기 카드의 근거**로 준비표 안에 연결됩니다.

---

## 8. 빈 결과·오류·느린 응답 화면

정적 사이트라 브라우저가 GenRank.com API를 부르지 않지만, 데이터가 비거나 브라우저 기능이 막힐 때를 대비해 **눈에 보이는 안내 상태**를 두었고, E2E·단위 테스트로 실제로 띄워 확인합니다.

| 상태 | 화면에 보이는 것 | 실제로 어떻게 보나 / 테스트 |
|---|---|---|
| 검색 결과 0건 (**빈 결과**) | "‘zzzz없는이름’ 이름이 든 후보가 없어요. 이 질문의 후보 40개 중에는 그런 이름이 없어요." + **[검색 지우고 전체 후보 보기]** 버튼 | 후보 검색창에 없는 이름 입력 · `test_two_track_switch_and_search_empty_state` · [06](#1-휴대폰-실화면-390844) |
| 다른 갈래에만 있는 이름 | "‘…’ 이름은 히든픽 갈래에는 없어요. 전체 후보 40개 중에는 있어요." + **[전체 후보에서 찾기]** | 히든픽에서 안전빵에만 있는 이름 검색 |
| 히든픽 없음 / 1순위 단독 없음 | "이 질문에는 단 한 곳만 부른 이름이 없어요" + **[안전빵 후보 보기]** / "단 한 곳만 부른 이름 중 가장 앞선 순위로 대신했어요" 안내 | [32](#1-휴대폰-실화면-390844) · `test_hidden_track_fallback_note_when_no_top1_single` |
| 질문에 이름이 없음 | "아직 AI가 이 질문에서 부른 이름이 없어요" + 다른 질문 안내, 표에는 "이번 주 답변에는 이름이 없었어요" | `test_question_with_empty_tally_builds_with_empty_state` |
| **오프라인** | 화면 맨 위 "인터넷 연결이 끊겼어요. 이 화면은 이미 내려받은 데이터로 계속 계산되니…" 배너 | `test_offline_banner` · [28](#8-빈-결과오류느린-응답-화면) |
| 저장(localStorage) 차단·손상 | "이 브라우저에서는 저장(localStorage)이 막혀 있어요. 체크·고른 후보는 이번 화면에서만 유지…" + 고를 때 "이번 화면에서만 유지돼요" | `test_storage_blocked_banner` · [29](#8-빈-결과오류느린-응답-화면) |
| 데이터 읽기 실패 | "화면 데이터를 읽지 못했어요. 아래 ‘이번 주 질문’ 목록과 각 질문 페이지는 그대로 볼 수 있고…" (첫 HTML의 이번 주 질문 목록은 그대로 남음) | `test_broken_dataset_shows_error_banner` · [30](#8-빈-결과오류느린-응답-화면) |
| 지난 날짜 / 400일 넘게 남음 / 잘못된 주소 | "보낼 날이 N일 지났어요" + **[다음 해로 바꾸기]** / "1년 넘게 남았어요" / 잘못된 관계·날짜·질문 값은 기본값으로 되돌림 | `test_past_far_and_bad_params` · [31](#8-빈-결과오류느린-응답-화면) |
| **느린 응답·동기화 실패** | 429/503이면 `Retry-After`만큼 기다려 최대 3번 재시도, 실패한 질문은 건너뛰고 나머지로 빌드. 새 주를 받지 못하면 마지막 성공 데이터로 배포하며 **모든 페이지 위에** "지난 측정으로 보여 드려요 — 마지막 동기화(…)가 실패해 …" 배너. 10일 넘은 측정은 준비표에 "N일 전 측정" 안내 | `test_429_retries_then_succeeds` · `test_500_exhausts_retries_and_raises_genrank_error` · `test_fallback_notice_banner_on_every_page` · `test_failed_sync_sets_notice` · `test_stale_dataset_sets_notice` · [33](#8-빈-결과오류느린-응답-화면) |
| 카드 PNG / .ics / 소리 / 복사 실패 | `#card-status`·`#savestate`에 대체 방법 문구 | `saveCard`·`downloadICS`·`speakCard`의 try/catch |

| 오프라인 배너 | 저장 차단 배너 | 데이터 읽기 실패 | 지난 날짜 | 히든픽 대체 안내 | 동기화 실패 배너(상태 예시*) |
|---|---|---|---|---|---|
| <img src="docs/screens/28-state-offline-mobile.png" width="160" alt="오프라인"> | <img src="docs/screens/29-state-storage-blocked-mobile.png" width="160" alt="저장 차단"> | <img src="docs/screens/30-state-data-error-mobile.png" width="160" alt="데이터 오류"> | <img src="docs/screens/31-state-past-date-mobile.png" width="160" alt="지난 날짜"> | <img src="docs/screens/32-state-hidden-fallback-mobile.png" width="160" alt="히든픽 대체"> | <img src="docs/screens/33-state-fallback-banner-mobile.png" width="160" alt="동기화 실패 배너"> |

\* 33번은 동기화가 실제로 실패했을 때 자동으로 뜨는 화면을 확인하려고, 같은 데이터셋에 실패 안내 문구를 넣어 빌드해 찍은 상태 예시입니다(평상시 배포본에는 뜨지 않습니다).

### 테스트 (61개 통과)

```bash
python3 -m unittest discover -s tests -v      # 단위 49 + Playwright E2E 12 = 61 tests OK (2027-01-01)
```

- [`tests/test_build.py`](tests/test_build.py) (21): 산출물 불변식 — 필수 페이지, `grk_` 키 비노출, 런타임 API 0회, robots·sitemap, 모든 페이지 메타·`출처: GenRank.com`·`noindex` 0건, 내부 링크, og:image, 디자인 금지 요소, 집계 단위 테스트.
- [`tests/test_v2.py`](tests/test_v2.py) (28): 떠보기 카드(브랜드·AI 이름 비노출), 두 갈래·주별 비교·4주 흐름 섹션, 동기화 실패 배너(모든 페이지), 빈 데이터셋·빈 질문 빌드, 첫 측정 질문, 4주 패널·주별 diff·자카드·단독 픽 계산, 캐시 손상 복구, 429→503 재시도 후 성공, 500 3회 후 GenRankError, 요청 예산, `/runs` 실패 폴백, 질문 실패를 건너뛰고 데이터셋을 쓰는 동기화, 실데이터(24질문·775이름·15쌍·떠보기 문구에 브랜드/AI 이름 없음).
- [`tests/test_e2e.py`](tests/test_e2e.py) (12, Playwright Chromium): 390×844·320×568 가로 넘침 0, 누르는 칸 44px 이상, 두 갈래 전환·검색 0건 빈 상태·초기화, 히든픽 대체 안내, 떠보기 카드 왕복(상대 선택 → 답 링크 → 준비표 반영 → 지우기), 후보 선택·새로고침 유지·.ics 5개 일정·카드 PNG 다운로드·주소 복사, 지난 날짜/먼 날짜/잘못된 주소, 오프라인 배너, 저장 차단 배너, 데이터 손상 배너, 떠보기 페이지 기본값.

> Playwright(Chromium)가 없는 환경(GitHub Actions 기본 실행)에서는 E2E 12개가 자동으로 건너뛰어지고 단위 49개가 돌아갑니다. 로컬에서는 `LD_LIBRARY_PATH`에 브라우저 라이브러리 경로를 잡아 61개 전부 통과했습니다.

---

## 9. 다른 데이터·기능과 엮은 것

날짜(D-day)와 캘린더(.ics) · 카드 이미지(canvas PNG) · 음성 낭독(SpeechSynthesis) · 공유 주소(떠보기 답을 주소에 담음) · 공식 홈페이지 연결 · localStorage · 오프라인/온라인 이벤트 · 4주 패널과 주별 비교. 모두 정적 사이트 안에서 이어집니다.

---

## 10. 구조

```
config/sources.json     선물 질문·관계별 선물 방향(preferred)·떠보기 문구(blind_choices)·수집 상한
scripts/genrank_api.py  GenRank API v2 클라이언트 (캐시·한도·429/503 재시도·요청 예산·캐시 전용 모드)
scripts/fetch_data.py   probe(탐색) / sync(이번 주 + 이전 3주 수집 → data/dataset.json, sync_status.json)
scripts/assemble.py     응답 → 화면 데이터 (질문별 집계·4주 패널 cells_4w·주별 diff·교차 분석)
scripts/make_fixture.py 샘플 데이터 생성 (이전 주·4주 패널 포함)
scripts/build_site.py   정적 사이트 생성 (site/) — 홈·질문·카테고리·브랜드·떠보기·분석·계산 원칙·404
scripts/capture_screens.py  docs/screens/ 스크린샷 재촬영 (Playwright)
assets/style.css|app.js|hint.js  화면 디자인·동작 (의존성 0)
data/cache/             주별 API 응답 원본 캐시 (다음 빌드에서 재사용)
data/fixture/           샘플 데이터 (실측 아님)
data/dataset.json       화면에 쓰는 가공 데이터 (sync가 생성)
site/                   배포 산출물 (정적 HTML·CSS·JS·OG 그림·글꼴)
docs/screens/           실화면 스크린샷 33장 (390·320·데스크톱·상태 화면)
docs/v2-changes.md      1차 심사평 → v2 반영 대조표
tests/                  test_build.py (21) · test_v2.py (28) · test_e2e.py (12)
.github/workflows/deploy.yml  월요일 06:00 KST 주간 재빌드 + Pages 배포
```

### 주소 (검색 노출 — 페이지 지도)

모든 페이지는 **첫 HTML에 본문이 들어 있는 정적 HTML**입니다(서버 렌더링 불필요). 페이지마다 `title`·`meta description`·`canonical`·`og:*`·`twitter:card`·1200×630 PNG 공유 그림이 따로 있고, `noindex` 0건·`robots.txt` 전체 허용·`sitemap.xml`에 116개 주소.

| 주소 | 내용 | 예시 (배포 URL 기준) |
|---|---|---|
| `/` | 준비표 앱 + 이번 주 발견 + 주별 변화 + 합의 지도 + 질문 24개 목록 | https://tlsql1184-cpu.github.io/chaenggim/ |
| `/hint/` | 떠보기 카드 (브랜드·AI 이름 없이 세 가지 선택지 → 답 링크) | https://tlsql1184-cpu.github.io/chaenggim/hint/?rel=parents |
| `/analysis/` | AI 6곳 성향표·자카드 6×6·질문별 합의도·주별 변화·4주 흐름 전체 표 | https://tlsql1184-cpu.github.io/chaenggim/analysis/ |
| `/q/{slug}/` (24개) | 질문 원문, AI 6곳이 부른 이름 순위(뱃지), 두 갈래, 지난 주 비교, 4주 흐름, AI별 분열표, 인용 출처 | https://tlsql1184-cpu.github.io/chaenggim/q/food-wine-best-wine-gift/ |
| `/c/{key}/` (8개) | 카테고리 상위 10개·점수·지난 에디션 순위, 이 카테고리의 선물 질문 | https://tlsql1184-cpu.github.io/chaenggim/c/products-fashion-jewelry/ |
| `/b/{slug}/` (80개) | 브랜드: 이 이름을 부른 선물 질문, 카테고리 순위, 공식 홈페이지 | https://tlsql1184-cpu.github.io/chaenggim/b/j-estina/ |
| `/how/` | 계산 원칙·출처·라이선스·한계·v2 계산식·상태 화면·AI 사용 범위 | https://tlsql1184-cpu.github.io/chaenggim/how/ |
| `/sitemap.xml`, `/robots.txt`, `/404.html` | 색인·안내 | https://tlsql1184-cpu.github.io/chaenggim/sitemap.xml |

116개 = 홈 1 + 떠보기 1 + 분석 1 + 계산 원칙 1 + 질문 24 + 브랜드 80 + 카테고리 8 (+ 404).

### 실행 방법

Python 3.10+ 표준 라이브러리만 있으면 됩니다(Pillow·fontTools·brotli가 있으면 공유 그림·글꼴 서브셋까지).

```bash
# 1) 키 없이 화면 보기 — 샘플 데이터로 빌드 (화면에 "샘플 데이터" 배지가 뜸)
python3 scripts/make_fixture.py
python3 scripts/build_site.py --out site
# → site/index.html 을 열면 됩니다. 로컬 서버: python3 -m http.server -d site 8000

# 2) 실제 GenRank.com 데이터로 빌드
export GENRANK_API_KEY=grk_...          # 저장소·화면에 절대 쓰지 않음
python3 scripts/fetch_data.py probe     # 선물 질문·카테고리 탐색 (호출 ~76회) → data/cache/probe.json
python3 scripts/fetch_data.py sync      # probe 재사용, 이번 주 질문 24 + 이전 3주 69 질문-주 + 엔티티 80 + 카테고리 8 → data/dataset.json
python3 scripts/build_site.py --site-url https://tlsql1184-cpu.github.io/chaenggim \
    --repo-url https://github.com/tlsql1184-cpu/chaenggim

# 3) 화면 다시 찍기 (Playwright Chromium)
python3 scripts/capture_screens.py

# 4) 검사
python3 -m unittest discover -s tests -v
```

### 환경 변수
| 이름 | 뜻 |
|---|---|
| `GENRANK_API_KEY` | GenRank.com API 키(`grk_…`). 빌드 서버 환경변수에만. 저장소·화면·브라우저에 넣지 않음 |
| `GENRANK_MIN_INTERVAL` | 요청 간 최소 간격(초). 기본 2.2(30/분 한도 대응). 기본 키는 6.5 권장 |
| `GENRANK_MAX_REQUESTS` | 한 실행의 최대 호출 수 안전장치 |
| `GENRANK_CACHE_ONLY` | `1`이면 캐시만 읽어 네트워크 호출 0회로 다시 빌드(오프라인·테스트용) |

---

## 11. 쓴 GenRank.com API v2 경로

| 경로 | 쓰는 곳 |
|---|---|
| `GET /runs?language=ko&scope=national&weeks=8` | 가장 최근에 **완료**된 측정 주와 이전 완료 주 목록(주별 비교용) |
| `GET /models?language=ko` | AI 서비스 6곳의 표시 이름 |
| `GET /categories?language=ko&q={키워드}` | 선물 관련 카테고리 찾기 |
| `GET /categories/{key}/questions?language=ko` | 카테고리의 질문 목록·질문 원문 |
| `GET /questions/{slug}/results?language=ko` | 질문별 AI 답변의 이름(`responses[].entities`)·인용(`citations`)·**4주 패널(`cells_4w`)** → 후보 순위·합의·단독 계산 |
| `GET /questions/{slug}/results?language=ko&week={YYYY-MM-DD}` | 이전 완료 주(2026-12-20·12-13·12-06)의 같은 질문 결과 → 지난 주 비교·4주 흐름 |
| `GET /entities/{id}/overview?language=ko` | 브랜드 공식 홈페이지(`entity.website`)·카테고리 순위 |
| `GET /categories/{key}/rankings?language=ko&limit=10` | 카테고리 상위 10개·점수·지난 순위 |

### 한도·갱신
- 개발 트랙 키: 30회/분 · 1,000회/일 · 10,000회/월(2027-01-19까지). 일요일(KST)은 주간 측정일이라 분·일 한도가 기본값(10/분·100/일)으로 내려갑니다.
- 그래서 주간 동기화는 **월요일 06:00 KST**(워크플로 cron `0 21 * * 0` UTC)에 돕니다. 2027-01-01 실측: 이번 주 질문 24 + 이전 3주 69 질문-주 + 엔티티 80 + 카테고리 8 (+ `/runs`) = **107회**, 하루 한도 1,000회 중 422회 남음.
- 질문·카테고리 탐색(`probe`)은 약 76회를 쓰므로 `data/cache/probe.json` 결과를 저장해 두고 `sync`는 그 결과를 재사용합니다. 주별 응답은 `data/cache/shared/…`에 해시 키(파라미터 포함)로 원본 그대로 저장되어, 같은 주를 다시 빌드할 때는 `GENRANK_CACHE_ONLY=1`로 호출 0회로 끝납니다.
- `/runs`로 새 주가 `completed`인지 확인한 뒤 그 주 값을 읽고, 이전 주는 `week=` 파라미터로 읽습니다. 404 `WEEK_NOT_MEASURED`(그 주에 측정 안 된 질문)는 그 주만 건너뜁니다.

### 라이선스 준수 (GenRank.com Data, 이용약관 3조)
- 화면 곳곳에 **출처: GenRank.com** + 측정 주 + 원문 링크.
- 지수 전체를 재배포하지 않습니다. **선물 관련 질문(24개)과 그 질문이 속한 카테고리(8개), 각 질문의 상위 3개 이름을 중심으로 한 80개 브랜드**와 그 답변에 나온 이름만 다룹니다.
- GenRank.com이 브랜드를 보증한다는 표현 금지, "AI 추천은 품질 순위가 아니다"를 계산 원칙·바닥글에 명시.
- 사이트 화면을 긁지 않고 API만 사용. 키는 한 계정 것만 사용(공유·다계정 없음).

---

## 12. 데이터 계산 방법 (v2)

1. **몇 곳의 AI가 불렀나(surface_count)** — 질문 하나의 답변 6개 중 그 이름을 말한 AI 서비스 수.
2. **답변 몇 개에서 나왔나(named_count)** — 이름이 등장한 답변 수.
3. **평균 순위(mean_rank)** — 답변이 이름을 나열한 순서(1위부터)의 평균. **가장 앞선 순위(best_rank)**.
4. **안전빵** — `surface_count` 큰 순 → `named_count` 큰 순 → `mean_rank` 작은 순 → 이름. 둘 이상 함께 부른 이름이 없으면 “모두 서로 다른 이름만 불렀어요”라고 밝히고 그래도 가장 겹친 순서로 보여 줌.
5. **히든픽** — `surface_count == 1` 이고 `best_rank == 1` 인 이름(단 한 AI만 부르고 그 AI가 1순위로 꼽은 이름). 없으면 `surface_count == 1` 중 `best_rank`가 앞선 이름으로 대신하고 화면에 “대신했어요”라고 표시, 그것도 없으면 빈 상태.
6. **합의도** — 그 질문의 이름 가운데 `surface_count ≥ 2` 인 이름의 비율. **과반**은 4곳 이상, **6곳 모두**는 6곳.
7. **단독 픽 비율 / 자카드** — AI별 `solo / pairs`(그 AI만 부른 이름 ÷ 그 AI가 부른 질문×이름 쌍), 두 AI의 `|A∩B| / |A∪B|`.
8. **4주 패널(cells_4w)** — 이름×AI별 `trials=4`, `mentions`(4주 중 그 AI가 부른 횟수). 한 AI 이상 `mentions == 4`면 **4주 연속(스테디셀러)**, 모든 AI 합쳐 `mentions == 1`이면 **4주 동안 한 번만 불린 이름**, 이번 주 tally에 없으면 **이번 주 빠진 이름(gone)**.
9. **주별 비교** — 이번 주 tally와 이전 완료 주 tally를 이름 id로 맞대 `new`(이번 주에만) · `dropped`(지난 주에만) · `up/down`(함께 부른 AI 수 변화) · `kept`(지난 주에도 있음).
10. **D-day** — 생일까지 남은 날수. D-21~15 후보 정하기, D-14~4 주문, D-10~2 자리·케이크, D-3~1 카드, D-day 전달. 브라우저의 오늘 날짜로 계산하며 서버로 보내지 않습니다.
11. **떠보기 카드** — 선택지 문구는 질문 24개를 사람이 쉬운 말로 바꾼 `blind_choices`(브랜드·AI 이름 없음). 상대가 고른 방향의 질문 slug가 답 링크(`hint=`)에 담기고, 그 질문의 4~10번 계산으로 후보가 정해집니다. 답은 서버가 아니라 주소로만 전달됩니다.

---

## 13. 알려진 한계

- AI 추천은 품질 순위가 아닙니다. 후보는 ‘이번 주 AI가 얼마나 많이 불렀는가’의 결과이고 가격·배송일·재고는 공식 홈페이지에서 확인해야 합니다.
- 히든픽은 한 AI만 부른 이름이라 취향이 맞으면 특별하지만 **검증은 적습니다**(화면에 함께 적음).
- 떠보기 선택지는 24개 질문을 쉬운 말로 바꾼 큐레이션이며, 관계마다 3개씩 보여 줍니다. 관계의 질문이 모자라면 다른 관계의 질문으로 대체하고 화면에 표시합니다.
- 상태 저장은 브라우저 localStorage라 기기를 바꾸면 옮겨지지 않습니다 → 준비표 주소 복사로 공유.
- 캘린더 파일(.ics)의 시간대는 `Asia/Seoul` 고정입니다.
- 주별 비교는 이전 완료 주 응답이 있는 질문만(24개 중 23개, 결혼식 답례품 쿠키는 이번 주 첫 측정) 계산됩니다.
- 측정 주가 오래되면(10일 초과) 준비표에 “N일 전 측정”, 동기화가 실패하면 모든 페이지 위에 “지난 측정으로 보여 드려요” 배너가 뜹니다.

## AI 도구 사용
제출 시 정직하게 기재합니다 — [`ai-usage.md`](ai-usage.md) 참고. v2의 떠보기 카드·두 갈래 후보·교차 분석·상태 화면·테스트·스크린샷 갱신에도 같은 AI 코딩 도우미(Claude, Pickle 앱 안에서 실행)를 사용했고, 아이디어 선택·범위·최종 문구·제출 결정은 사람이 했습니다.

## 데이터 출처
- 순위·답변·인용·4주 패널 수치: **GenRank.com API v2** (출처: GenRank.com, 측정 주 2026-53주 / 2026-12-27 에디션, 방법론 v7.3; 이전 주 2026-12-20 v7.2·2026-12-13·2026-12-06). 이용약관 3조(https://www.genrank.com/terms#data-license).
- 글꼴: Pretendard(SIL OFL 1.1), Noto Serif KR(SIL OFL 1.1) — 사용 글자만 서브셋.
- 그 밖에 자동 수집한 외부 데이터는 없습니다.
