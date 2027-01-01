# 챙김 — 생신·기념일 D-day에 맞춰 AI가 가장 많이 부른 선물을 챙기는 준비표

> **"어머니 생신 D-21, AI 6곳이 이번 주 가장 많이 부른 선물부터 챙겨요."**

GenRank.com 개발 트랙 출품작. 부모님·배우자·친구의 생신/기념일 날짜를 넣으면, **GenRank.com이 이번 주 AI 서비스 6곳에 선물 질문을 묻고 받은 답변**에서 가장 많이 함께 불린 브랜드를 근거와 함께 보여 주고, 그날까지 할 일(후보 정하기 → 주문 → 자리·케이크 → 카드 → 전달)을 D-day 순서로 안내합니다. 카드 PNG 저장, 소리로 읽기, 캘린더 알림(.ics)까지 브라우저 안에서 끝납니다.

- 실서비스(정적): **https://tlsql1184-cpu.github.io/chaenggim/** — GitHub Pages
- 저장소: **https://github.com/tlsql1184-cpu/chaenggim**
- 데이터 출처: **출처: GenRank.com** (측정 주 `2026-53주` / 2026-12-27 에디션 · 방법론 v7.3)
- 실데이터 동기화 결과(2027-01-01): 선물 질문 **24개**(답변 144/144 정상), 관련 카테고리 8개, 브랜드 80개(질문마다 상위 3개 우선 — 그중 19개는 GenRank에 공식 홈페이지 주소가 있음)
- 화면 미리보기: `docs/screens/` (샘플 데이터로 빌드한 화면) · 실데이터 화면은 위 실서비스 주소

---

## 무엇을 하는가

| 단계 | 언제 | 화면에서 하는 일 |
|---|---|---|
| 1 후보 정하기 | D-21 ~ D-15 | 관계(부모님·배우자·친구·아이·동료·누구에게나)의 선물 질문에서 **AI 6곳 중 몇 곳이 그 이름을 불렀는지**, 답변 몇 개에서 나왔는지, 평균 순위를 보여 주고 하나를 고릅니다. |
| 2 주문하기 | D-14 ~ D-4 | 고른 브랜드의 **공식 홈페이지**(GenRank 엔티티의 `website`)를 열고 주문 체크. |
| 3 자리·케이크 | D-10 ~ D-2 | 예약 체크, 가족 단체방에 보낼 날짜 문구 복사. |
| 4 마음 준비 | D-3 ~ D-1 | 이름·관계·문구를 넣어 **생신 카드 PNG** 저장, **기기 목소리로 읽기**, 문구 복사. |
| 5 전달 | D-day | 전달 체크. 지난 날짜면 다음 해로 다시 계산. |

- 준비표는 주소에 담깁니다: `?rel=parents&date=2027-02-05&to=어머니` → 링크를 가족에게 보내면 같은 화면이 열립니다.
- 체크·고른 후보·쓴 문구는 이 기기 브라우저(localStorage)에만 저장됩니다. 서버 없음.
- `.ics`로 D-21·D-10·D-4·D-1·D-day 다섯 일정(09:00 KST, 15분 전 알림)을 캘린더에 담습니다.

### 순위표에는 없는, 데이터에서 찾은 것
질문 하나의 답변을 AI 서비스별로 세어 **"6곳 모두가 부른 이름은 몇 개뿐인지"**, **"단 한 곳만 부른 이름은 몇 개인지"**, **"과반이 함께 부른 이름은 몇 개인지"**를 계산해 화면에 근거(측정 주·GenRank 질문 링크)와 함께 보여 줍니다. 준비표는 이 중 ‘많이 함께 불린’ 이름부터 앞에 놓습니다.

### 다른 데이터·기능과 엮은 것
날짜(D-day)와 캘린더(.ics), 카드 이미지(canvas PNG), 음성 낭독(SpeechSynthesis), 공유 주소, 공식 홈페이지 연결 — 모두 화면 안에서 이어집니다.

---

## 실행 방법

Python 3.10+ 표준 라이브러리만 있으면 됩니다(Pillow·fontTools·brotli가 있으면 공유 그림·글꼴 서브셋까지).

```bash
# 1) 키 없이 화면 보기 — 샘플 데이터로 빌드 (화면에 "샘플 데이터" 배지가 뜸)
python3 scripts/make_fixture.py
python3 scripts/build_site.py --out site
# → site/index.html 을 열면 됩니다. 로컬 서버: python3 -m http.server -d site 8000

# 2) 실제 GenRank.com 데이터로 빌드
export GENRANK_API_KEY=grk_...          # 저장소·화면에 절대 쓰지 않음
python3 scripts/fetch_data.py probe     # 선물 질문·카테고리 탐색 (호출 ~76회) → data/cache/probe.json
python3 scripts/fetch_data.py sync      # 저장된 probe 재사용, 최신 완료 주 질문 결과·엔티티·카테고리 수집 (첫 회 ~94회, 이후 ~32회) → data/dataset.json
python3 scripts/build_site.py --site-url https://<user>.github.io/<repo> \
    --repo-url https://github.com/<user>/<repo>

# 3) 검사
python3 -m unittest discover -s tests -v
```

### 환경 변수
| 이름 | 뜻 |
|---|---|
| `GENRANK_API_KEY` | GenRank.com API 키(`grk_…`). 빌드 서버 환경변수에만. 저장소·화면·브라우저에 넣지 않음 |
| `GENRANK_MIN_INTERVAL` | 요청 간 최소 간격(초). 기본 2.2(30/분 한도 대응). 기본 키는 6.5 권장 |
| `GENRANK_MAX_REQUESTS` | 한 실행의 최대 호출 수 안전장치 |

---

## 구조

```
config/sources.json     선물 질문·관계 키워드·수집 상한
scripts/genrank_api.py  GenRank API v2 클라이언트 (캐시·한도·429/503 재시도·ETag)
scripts/fetch_data.py   probe(탐색) / sync(최신 완료 주 수집 → data/dataset.json)
scripts/assemble.py     응답 → 화면 데이터 (질문별 집계·관계 매핑·사실 계산)
scripts/make_fixture.py 샘플 데이터 생성
scripts/build_site.py   정적 사이트 생성 (site/)
scripts/setup_fonts.sh  CI용 빌드 도구·한글 글꼴 설치 (로컬은 /workspace/.fonts 사용)
scripts/ci_build.sh     CI용 빌드 (GITHUB_REPOSITORY로 site URL을 만들어 build_site.py 실행)
assets/style.css|app.js 화면 디자인·동작 (의존성 0)
data/cache/             주별 API 응답 원본 캐시 (다음 빌드에서 재사용)
data/fixture/           샘플 데이터 (실측 아님)
data/dataset.json       화면에 쓰는 가공 데이터 (sync가 생성)
site/                   배포 산출물 (정적 HTML·CSS·JS·OG 그림·글꼴)
tests/test_build.py     산출물 불변식 검사 21개
.github/workflows/deploy.yml  월요일 06:00 KST 주간 재빌드 + Pages 배포
```

### 주소
| 주소 | 내용 |
|---|---|
| `/` | 준비표 앱 + 이번 주 선물 질문 + 사실 목록 |
| `/q/{slug}/` | 질문 하나: 질문 원문, AI 6곳이 부른 이름 순위, AI별 답, 인용 출처, 이 질문만의 사실 |
| `/c/{key}/` | 카테고리: 상위 10개와 점수·지난 에디션 순위, 이 카테고리의 선물 질문 |
| `/b/{slug}/` | 브랜드: 이 이름을 부른 선물 질문, 카테고리 순위, 공식 홈페이지 |
| `/how/` | 계산 원칙·출처·라이선스·한계·AI 사용 범위 |
| `/sitemap.xml`, `/robots.txt`, `/404.html` | 색인·안내 |

모든 페이지는 **첫 HTML에 본문이 들어 있는 정적 HTML**입니다(서버 렌더링 불필요). 페이지마다 `title`·`meta description`·`canonical`·`og:*`·`twitter:card`·1200×630 PNG 공유 그림이 따로 있습니다. 런타임 API 호출은 0회입니다.

### 디자인
종이(한지) 바탕 `#F3EEE3` · 먹 `#221D17` · 인주 `#A3352A` · 솔잎 `#3F5A45`. 그라데이션·이모지 아이콘·색 띠 카드·숫자 상자 격자·빛나는 유리 상자 없음. 제목 Noto Serif KR(서브셋), 본문 Pretendard(서브셋). 320px부터 한 칸, 900px 이상 두 칸. 누르는 칸 44px 이상.

---

## 쓴 GenRank.com API v2 경로

| 경로 | 쓰는 곳 |
|---|---|
| `GET /runs?language=ko&scope=national&weeks=4` | 가장 최근에 **완료**된 측정 주 확인 |
| `GET /models?language=ko` | AI 서비스 6곳의 표시 이름 |
| `GET /categories?language=ko&q={키워드}` | 선물 관련 카테고리 찾기 |
| `GET /categories/{key}/questions?language=ko` | 카테고리의 질문 목록·질문 원문 |
| `GET /questions/{slug}/results?language=ko` | 질문별 AI 답변의 이름(`responses[].entities`)·인용(`citations`) → 후보 순위·사실 계산 |
| `GET /entities/{id}/overview?language=ko` | 브랜드 공식 홈페이지(`entity.website`)·카테고리 순위 |
| `GET /categories/{key}/rankings?language=ko&limit=10` | 카테고리 상위 10개·점수·지난 순위 |

### 한도·갱신
- 개발 트랙 키: 30회/분 · 1,000회/일 · 10,000회/월(2027-01-19까지). 일요일(KST)은 주간 측정일이라 분·일 한도가 기본값(10/분·100/일)으로 내려갑니다.
- 그래서 주간 동기화는 **월요일 06:00 KST**(워크플로 cron `0 21 * * 0` UTC)에 돕니다. 첫 동기화는 질문 24 + 엔티티 80 + 카테고리 8 = **94회**(2027-01-01 실측), 이후 주간 갱신은 엔티티 정보를 `data/cache`에서 재사용해 질문 24 + 카테고리 8 = **약 32회**입니다.
- 질문·카테고리 탐색(`probe`)은 약 76회를 쓰므로 따로 돌려 `data/cache/probe.json` 결과를 저장해 두고, `sync`는 기본으로 그 결과를 재사용합니다(새로 찾을 때만 `sync --discover`). 그래서 대회 뒤 기본 한도(100/일·1,000/월)에서도 주 1회 갱신이 됩니다.
- `/runs`로 새 주가 `completed`인지 확인한 뒤 그 주 값을 읽습니다. 응답은 `data/cache/shared/…` 에 원본 그대로 저장됩니다(로그·키·개인정보 없음).
- `429`/`503`은 `Retry-After`(또는 `retry_after_seconds`)만큼 기다렸다가 재시도하고, 그래도 실패하면 그 질문만 건너뛰고 나머지로 빌드합니다.
- 대회 후 기본 한도(100/일·1,000/월)로 돌아가도 주 1회 갱신(약 32회)은 계속 됩니다.

### 라이선스 준수 (GenRank.com Data, 이용약관 3조)
- 화면 곳곳에 **출처: GenRank.com** + 측정 주 + 원문 링크.
- 지수 전체를 재배포하지 않습니다. **선물 관련 질문(최대 24개)과 그 질문이 속한 카테고리(최대 8개), 각 질문의 상위 3개 이름을 중심으로 한 최대 80개 브랜드** 만 다룹니다.
- GenRank.com이 브랜드를 보증한다는 표현 금지, "AI 추천은 품질 순위가 아니다"를 계산 원칙·바닥글에 명시.
- 사이트 화면을 긁지 않고 API만 사용. 키는 한 계정 것만 사용(공유·다계정 없음).

---

## 안정성·상태 처리
- **키**: `GENRANK_API_KEY` 환경변수에서만 읽고, 사이트 산출물·저장소 어디에도 없습니다(테스트가 `grk_` 패턴을 검사). 브라우저는 API를 부르지 않습니다(`fetch(` 없음).
- **빈 결과**: 관계에 맞는 질문이 없으면 ‘누구에게나’ 질문으로 대신하고 화면에 그 사실을 적습니다. 질문에 이름이 없으면 "아직 AI가 부른 이름이 없어요".
- **오래된 측정**: 측정 주가 오늘보다 10일 넘게 지났으면 준비표 위에 "N일 전 측정" 안내.
- **답변 실패**: 질문 페이지의 AI별 목록에 "빈 답변"/"호출 실패"를 표시(샘플 데이터 빌드에서 확인 · 실데이터 2026-53주는 144/144 답변 정상).
- **지난 날짜/먼 날짜**: 지난 날짜에는 "다음 해로 바꾸기", 400일 넘으면 안내.
- **브라우저 기능 미지원**: 클립보드·음성·캔버스 저장이 막히면 대체 문구 안내.
- **빌드 실패**: 이전 `data/dataset.json`을 지우지 않으므로, 다음 빌드가 실패해도 마지막 성공 데이터로 배포본이 유지됩니다(워크플로는 build 실패 시 배포를 건너뜀).

---

## 배포 (GitHub Pages)

1. 공개 저장소(**https://github.com/tlsql1184-cpu/chaenggim**)에 이 폴더를 푸시합니다.
2. 저장소 Settings → Pages → Source: **GitHub Actions**.
3. Secrets → Actions → `GENRANK_API_KEY` 에 GenRank에서 발급받은 키를 넣습니다.
4. `.github/workflows/deploy.yml` 이 `main` 푸시 때와 매주 월요일 06:00 KST 에 `fetch_data.py sync` → `build_site.py --site-url https://tlsql1184-cpu.github.io/chaenggim` → 테스트 → Pages 배포를 실행합니다. (로컬에서 만든 `site/`를 그대로 올려도 동작합니다.)

> `--site-url` 은 canonical·og:image 절대 주소에 쓰입니다. 공개 주소가 정해지면 넣어 다시 빌드하세요.

## 알려진 한계
- AI 추천은 품질 순위가 아닙니다. 후보는 ‘이번 주 AI가 얼마나 많이 불렀는가’의 결과이고 가격·배송일·재고는 공식 홈페이지에서 확인해야 합니다.
- 관계마다 질문이 다 있는 것은 아니라서, 없을 때는 ‘누구에게나’ 질문으로 대체합니다(화면에 표기).
- 상태 저장은 브라우저 localStorage라 기기를 바꾸면 옮겨지지 않습니다 → 준비표 주소 복사로 공유.
- 캘린더 파일(.ics)의 시간대는 `Asia/Seoul` 고정입니다.

## AI 도구 사용
제출 시 정직하게 기재합니다 — `ai-usage.md` 참고.

## 데이터 출처
- 순위·답변·인용 수치: **GenRank.com API v2** (출처: GenRank.com, 측정 주 2026-53주 / 2026-12-27 에디션, 방법론 v7.3). 이용약관 3조(https://www.genrank.com/terms#data-license).
- 글꼴: Pretendard(SIL OFL 1.1), Noto Serif KR(SIL OFL 1.1) — 사용 글자만 서브셋.
- 그 밖에 자동 수집한 외부 데이터는 없습니다.
