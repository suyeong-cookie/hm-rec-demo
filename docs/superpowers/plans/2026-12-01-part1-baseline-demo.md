# H&M 추천 데모 1차 구현 계획: 기준선·화면·부하 시험 틀

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** H&M 데이터로 기준선 추천(재구매·유형별 인기·나이대 인기)의 MAP@12 를 재고, 상품을 누르면 추천이 바뀌는 상점 화면을 docker compose 로 띄우고, Locust·Prometheus·Grafana 로 첫 부하 측정을 남긴다.

**Architecture:** `hmrec` 파이썬 패키지 하나를 오프라인 스크립트와 서빙이 같이 쓴다. 오프라인은 원본 CSV 를 parquet 로 바꾸고 기준선 목록·상품표·페르소나를 `artifacts/v1/` 로 내보낸다. 서빙은 FastAPI 가 그 산출물을 읽고, 사용자 행동은 Redis 에 두며, 단계별 시간을 Prometheus 로 내보낸다.

**Tech Stack:** Python 3.11, uv, polars, numpy, FastAPI, Jinja2, redis-py, prometheus-client, Pillow, kagglehub, pytest, fakeredis, httpx, Locust, Docker Compose, Prometheus, Grafana.

**Spec:** `docs/superpowers/specs/2026-12-01-hm-rec-demo-design.md` (설계서 11장의 1~3단계를 이 계획이 맡는다. 4~8단계는 2차 계획.)

## Global Constraints

- 저장소 `hm-rec-demo`(GitHub `suyeong-cookie/hm-rec-demo`), Python 3.11, uv 가상환경, 데이터 처리는 polars.
- 기간: 학습 `t_dat < 2020-09-09`, 검증 `2020-09-09 ~ 2020-09-15`, 시험 `2020-09-16 ~ 2020-09-22`. 지표 MAP@12. 대회 정답 주간(09-23 ~ 29)은 쓰지 않는다.
- 캐글 데이터(원본, 줄인 사진, parquet, 산출물, 페르소나 기록)는 저장소에 넣지 않는다. `.gitignore` 에 `data/`, `artifacts/` 를 둔다.
- 화면 추천은 MAP 표에 올린 함수 그대로다. 오프라인 평가와 서빙이 같은 `BaselineRecommender.recommend` 를 부른다.
- 사용자 최근 행동은 50개까지만 쓴다. Redis 상한과 오프라인 평가 입력 길이가 같다.
- 서빙은 CPU 만 쓴다. 공유 GPU 를 건드리지 않는다.
- 호스트 포트: API 18000, Grafana 13000, Prometheus 19090, Locust 18089. Redis 는 호스트에 열지 않는다.
- 공유 서버라 컨테이너에 CPU 상한을 둔다: api 4코어, locust 4코어.
- README·보고서·화면 문구는 한국어로 쓰고, 문서와 생성 코드에 `<br>` 을 쓰지 않는다.
- 보고서 수치는 실측 결과 파일에서만 가져온다. 미리 적거나 지어내지 않는다.
- 작업이 끝날 때마다 커밋하고 `git push` 한다. 원격은 `git@github.com:suyeong-cookie/hm-rec-demo.git`, 인증은 이 저장소 전용 배포 키(`core.sshCommand` 로 지정)만 쓴다. 각 작업의 커밋 단계 끝에 `&& git push` 를 붙인다.

## Review Focus

- 사진 없는 상품: 화면이 깨지지 않고 대체 이미지가 나온다. Task 1 (`has_image`)과 Task 7 에서 시험.
- 기록 0개인 새 방문자: 오류 없이 인기 상품 12개가 나온다. Task 3, Task 6 에서 시험.
- 카탈로그에 없는 `article_id` 나 틀린 행동 종류로 보낸 이벤트: 422 로 거절하고 저장하지 않는다. Task 6 에서 시험.
- Redis 가 죽거나 느릴 때: API 가 500 을 내지 않고 인기 목록과 `"degraded": true` 로 답하며 오류 수를 센다. Task 6 에서 시험.
- 같은 상품을 여러 번 누를 때: 추천에 중복이 없고, 이미 본·담은 상품은 추천에서 빠지며, 저장 행동은 50개에서 잘린다. Task 3, Task 5 에서 시험.

---

## 파일 구조

```
hm-rec-demo/
  pyproject.toml, .gitignore, README.md(마지막 2차 계획에서 채움)
  hmrec/
    config.py            경로·날짜·상수
    types.py             Event, Rec, Article, age_band
    data/download.py     kagglehub 로 받기
    data/prepare.py      CSV → parquet
    data/images.py       사진 경로 규칙, 줄이기
    eval/split.py        기준일로 기록·정답 나누기
    eval/metrics.py      AP@k, MAP@k
    candidates/popular.py     인기·나이대 인기·유형별 인기
    candidates/repurchase.py  재구매
    recommend/baseline.py     BaselineLists, BaselineRecommender
    artifacts.py         산출물 쓰기·읽기
    serving/store.py     Redis 행동 저장소
    serving/timing.py    단계별 시간 + Prometheus
    serving/app.py       FastAPI (API + 화면)
    serving/templates/   base, home, list, item, cart
    serving/static/      app.js, style.css, noimg.svg
  scripts/eval_baseline.py, scripts/build_artifacts.py, scripts/run_load.sh, scripts/plot_load.py
  loadtest/locustfile.py
  docker/api.Dockerfile, docker-compose.yml
  ops/prometheus.yml, ops/grafana/provisioning/..., ops/grafana/dashboards/rec.json
  tests/ (fixtures/ 에 작은 가짜 CSV)
  docs/reports/
```

---

### Task 1: 데이터 받기와 parquet 변환

**Files:**
- Create: `pyproject.toml`, `.gitignore`, `hmrec/__init__.py`, `hmrec/config.py`, `hmrec/data/__init__.py`, `hmrec/data/download.py`, `hmrec/data/prepare.py`, `hmrec/data/images.py`
- Test: `tests/test_prepare.py`, `tests/fixtures/raw/{articles,customers,transactions_train}.csv`

**Interfaces:**
- Produces:
  - `hmrec.config`: `ROOT: Path`, `RAW = ROOT/"data/raw"`, `PARQUET = ROOT/"data/parquet"`, `IMAGES_SMALL = ROOT/"data/images_small"`, `ARTIFACTS = ROOT/"artifacts"`, `VALID_START = date(2020,9,9)`, `TEST_START = date(2020,9,16)`, `SERVE_CUTOFF = date(2020,9,23)`, `K = 12`, `MAX_EVENTS = 50`.
  - `image_relpath(article_id: int) -> str` — 10자리로 0 채운 번호 `s` 에 대해 `f"{s[:3]}/{s}.jpg"`.
  - `resize_all(src_dir: Path, dst_dir: Path, short_side: int = 256, workers: int = 32) -> int` (줄인 장수 반환, 이미 있는 파일은 건너뜀).
  - `prepare(raw_dir: Path, out_dir: Path, images_dir: Path) -> None` 이 쓰는 파일:
    - `articles.parquet`: `article_id:i64, prod_name, product_type_no:i32, product_type_name, product_group_name, colour_group_name, department_name, index_group_name, garment_group_name, detail_desc(null 허용), has_image:bool, price_index:i32`. `price_index = round(그 상품 구매 가격 중앙값 × 1000)`, 구매가 없으면 0.
    - `customers.parquet`: `customer_idx:i32(0부터), customer_id:str, age:i16(null 허용)`.
    - `transactions.parquet`: `t_dat:date, customer_idx:i32, article_id:i64, price:f64, sales_channel_id:i8`, `t_dat` 오름차순, 같은 날은 원본 순서 유지.

- [ ] **Step 1: 가짜 원본 CSV 와 실패하는 시험 쓰기**

`tests/fixtures/raw/` 에 원본과 같은 열 이름으로 상품 4개(그중 1개는 사진 없음), 고객 3명(1명은 나이 빈칸), 구매 10건을 둔다.

```python
def test_image_relpath():
    assert image_relpath(108775015) == "010/0108775015.jpg"

def test_prepare_tables(tmp_path):
    prepare(FIX / "raw", tmp_path, FIX / "images")
    a = pl.read_parquet(tmp_path / "articles.parquet")
    c = pl.read_parquet(tmp_path / "customers.parquet")
    t = pl.read_parquet(tmp_path / "transactions.parquet")
    assert a.height == 4 and a["has_image"].sum() == 3
    assert c["customer_idx"].to_list() == [0, 1, 2]
    assert c["age"].null_count() == 1
    assert t.height == 10 and t["t_dat"].is_sorted()
    assert set(t["customer_idx"]) <= set(c["customer_idx"])
    # 가짜 데이터의 첫 상품 구매가 0.01, 0.02, 0.03 → 중앙값 0.02 → 20
    assert a.filter(pl.col("article_id") == FIRST_AID)["price_index"][0] == 20
```

`tests/fixtures/images/` 에는 사진 있는 상품 3개의 작은 jpg 를 `image_relpath` 규칙대로 둔다.

- [ ] **Step 2: 시험이 실패하는지 확인**

Run: `uv run pytest tests/test_prepare.py -v`
Expected: FAIL (`ModuleNotFoundError: hmrec`)

- [ ] **Step 3: `pyproject.toml`, `.gitignore`, `config.py`, `images.py`, `prepare.py` 구현**

`pyproject.toml` 의존성: polars, pyarrow, numpy, fastapi, uvicorn[standard], jinja2, redis, prometheus-client, pillow, kagglehub. 개발용: pytest, fakeredis, httpx, locust, matplotlib. `.gitignore`: `data/`, `artifacts/`, `.venv/`, `__pycache__/`, `docs/reports/load/*/raw/`.

- [ ] **Step 4: 시험 통과 확인**

Run: `uv run pytest tests/test_prepare.py -v`
Expected: PASS

- [ ] **Step 5: `download.py` 구현과 실제 데이터 받기**

`download(raw_dir: Path) -> None`: `kagglehub.competition_download("h-and-m-personalized-fashion-recommendations")` 로 전체(사진 포함, 약 30GB)를 받고, CSV 3개와 `images/` 를 `data/raw/` 에 심볼릭 링크로 둔다. 인증은 `~/.kaggle/access_token` 을 쓴다(대회 규칙 동의는 끝나 있음).

Run: `uv run python -m hmrec.data.download`
Expected: `data/raw/articles.csv`, `customers.csv`, `transactions_train.csv`, `images/` 가 보인다.

- [ ] **Step 6: 실제 데이터 변환과 사진 줄이기**

Run: `uv run python -m hmrec.data.prepare && uv run python -m hmrec.data.images`
Expected: 상품 약 10만 5천, 고객 약 137만, 구매 약 3,180만 행이 출력되고, `data/images_small/` 에 사진 수가 출력된다. 실제 수를 커밋 메시지에 적는다.

- [ ] **Step 7: 커밋과 push**

```bash
git add -A && git commit -m "feat: H&M 데이터 받기와 parquet 변환" && git push
```

---

### Task 2: 평가 틀 (기간 나누기, MAP@12)

**Files:**
- Create: `hmrec/eval/__init__.py`, `hmrec/eval/split.py`, `hmrec/eval/metrics.py`
- Test: `tests/test_metrics.py`

**Interfaces:**
- Consumes: `transactions.parquet` 형식(Task 1).
- Produces:
  - `ap_at_k(pred: list[int], truth: set[int], k: int = 12) -> float` — 대회 정의: `sum(P(i)·rel(i) for i ≤ k) / min(len(truth), k)`.
  - `map_at_k(preds: dict[int, list[int]], truth: dict[int, set[int]], k: int = 12) -> float` — `truth` 에 있는 고객 전체의 평균. 예측이 없는 고객은 0점.
  - `split(tx: pl.DataFrame, cutoff: date, days: int = 7) -> tuple[pl.DataFrame, dict[int, set[int]]]` — 기록은 `t_dat < cutoff`, 정답은 `cutoff ≤ t_dat < cutoff + days` 의 고객별 상품 집합.

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_ap_basic():
    assert ap_at_k([1, 2, 3], {1, 3}) == pytest.approx((1/1 + 2/3) / 2)
def test_ap_empty_pred():
    assert ap_at_k([], {1}) == 0.0
def test_ap_truth_larger_than_k():
    assert ap_at_k(list(range(12)), set(range(20))) == pytest.approx(1.0)
def test_map_missing_customer_counts_zero():
    assert map_at_k({1: [5]}, {1: {5}, 2: {7}}) == pytest.approx(0.5)
def test_split_boundaries():
    # cutoff 당일은 정답, cutoff+7 일은 제외, cutoff 전날은 기록
    hist, lab = split(tx_fixture, date(2020, 9, 16))
    assert hist["t_dat"].max() == date(2020, 9, 15)
    assert lab == {0: {111}, 1: {222}}
```

- [ ] **Step 2: 실패 확인** — Run: `uv run pytest tests/test_metrics.py -v` / Expected: FAIL (import 오류)
- [ ] **Step 3: `metrics.py`, `split.py` 구현**
- [ ] **Step 4: 통과 확인** — Run: `uv run pytest tests/test_metrics.py -v` / Expected: PASS
- [ ] **Step 5: 커밋** — `git add hmrec/eval tests/test_metrics.py && git commit -m "feat: 기간 나누기와 MAP@12"`

---

### Task 3: 기준선 추천기와 오프라인 점수

**Files:**
- Create: `hmrec/types.py`, `hmrec/candidates/__init__.py`, `hmrec/candidates/popular.py`, `hmrec/candidates/repurchase.py`, `hmrec/recommend/__init__.py`, `hmrec/recommend/baseline.py`, `scripts/eval_baseline.py`
- Test: `tests/test_baseline.py`

**Interfaces:**
- Consumes: `split`, `map_at_k`(Task 2), parquet 3종(Task 1).
- Produces:
  - `hmrec.types`: `Event(article_id: int, kind: Literal["click","cart","purchase"], ts: float)`, `Rec(article_id: int, reason: str, score: float)`, `age_band(age: int | None) -> str` → `"~24" | "25-34" | "35-44" | "45-54" | "55~" | "unknown"`.
  - `popular(tx, cutoff: date, days: int = 7, k: int = 100) -> list[int]` (판매 건수 내림차순, 같으면 `article_id` 오름차순).
  - `popular_by_age(tx, customers, cutoff, days=7, k=100) -> dict[str, list[int]]`
  - `popular_by_type(tx, articles, cutoff, days=7, k=50) -> dict[int, list[int]]` (키는 `product_type_no`)
  - `recent_purchases(events: list[Event], k: int) -> list[int]` (최근 것부터, 중복 제거)
  - `BaselineLists(popular: list[int], by_age: dict[str, list[int]], by_type: dict[int, list[int]])`
  - `BaselineRecommender(lists: BaselineLists, article_type: dict[int, int], n_repurchase: int = 4, n_recent_types: int = 5)` 의 `.recommend(events: list[Event], age_band: str | None, k: int = 12) -> list[Rec]`
  - 이유 문구(화면에 그대로 나감): `"재구매"`, `"본 상품과 같은 유형 인기"`, `"나이대 인기"`, `"인기"`.

`recommend` 순서(시험이 정하는 규칙):
1. 구매 행동에서 최근 것부터 최대 `n_repurchase` 개, 이유 `"재구매"`.
2. 최근 행동(종류 무관) 중 서로 다른 유형을 최근 순으로 최대 `n_recent_types` 개 골라, 각 유형 인기 목록에서 돌아가며 하나씩 채운다. 이유 `"본 상품과 같은 유형 인기"`.
3. 남은 칸은 `age_band` 의 나이대 인기(이유 `"나이대 인기"`), 나이대가 없거나 `"unknown"` 이면 전체 인기(이유 `"인기"`).
4. 2·3 단계에서는 이미 넣은 상품과 클릭·장바구니만 한 상품을 건너뛴다. 결과는 항상 정확히 `k` 개, 중복 없음.
5. 입력 `events` 는 최근 `MAX_EVENTS` 개만 쓴다.
6. `Rec.score` 는 정렬에 쓰지 않는 참고값으로, 최종 순위 `i`(0부터)에 대해 `1 / (i + 1)`.

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_new_visitor_gets_popular():
    recs = rec.recommend([], None)
    assert [r.article_id for r in recs] == LISTS.popular[:12]
    assert {r.reason for r in recs} == {"인기"}
def test_click_moves_type_to_front():
    recs = rec.recommend([Event(A1, "click", 1.0)], None)
    assert recs[0].reason == "본 상품과 같은 유형 인기"
    assert ART_TYPE[recs[0].article_id] == ART_TYPE[A1]
def test_clicked_item_not_recommended_and_no_duplicates():
    ev = [Event(A1, "click", t) for t in range(5)]
    ids = [r.article_id for r in rec.recommend(ev, None)]
    assert A1 not in ids and len(ids) == len(set(ids)) == 12
def test_repurchase_first():
    recs = rec.recommend([Event(B1, "purchase", 1.0)], "25-34")
    assert recs[0] == Rec(B1, "재구매", recs[0].score)
def test_age_band_used():
    recs = rec.recommend([], "45-54")
    assert recs[0].article_id == LISTS.by_age["45-54"][0] and recs[0].reason == "나이대 인기"
def test_only_last_50_events_used():
    old = [Event(TYPE_X_ITEM, "click", 0.0)]
    new = [Event(TYPE_Y_ITEM, "click", float(t)) for t in range(1, 51)]
    types = {ART_TYPE[r.article_id] for r in rec.recommend(old + new, None)}
    assert TYPE_X not in types
def test_age_band_edges():
    assert age_band(None) == "unknown" and age_band(24) == "~24" and age_band(25) == "25-34" and age_band(55) == "55~"
```

시험용 `LISTS`, `ART_TYPE` 은 시험 파일 안에서 손으로 만든다(유형 3개, 유형마다 상품 20개).

- [ ] **Step 2: 실패 확인** — Run: `uv run pytest tests/test_baseline.py -v` / Expected: FAIL
- [ ] **Step 3: `types.py`, `popular.py`, `repurchase.py`, `baseline.py` 구현**
- [ ] **Step 4: 통과 확인** — Run: `uv run pytest tests/test_baseline.py -v` / Expected: PASS
- [ ] **Step 5: `scripts/eval_baseline.py` 구현**

검증(`VALID_START`)과 시험(`TEST_START`) 각각에 대해, 기준일 전 구매를 고객별 `Event(kind="purchase", ts=날짜의 epoch 초)` 로 바꿔 최근 50개만 넣고 `recommend` 를 부른다. 정답이 있는 고객만 예측한다. 아래 네 줄을 재서 `docs/reports/results.json` 에 `{"name", "split", "map12", "n_customers", "created"}` 목록으로 덧붙이고 표로 출력한다.
- `인기(전체)`: `n_repurchase=0, n_recent_types=0`, 나이대 None
- `인기(나이대)`: `n_repurchase=0, n_recent_types=0`
- `재구매+인기`: `n_recent_types=0`
- `기준선 전체`: 기본값

- [ ] **Step 6: 실제 점수 재기**

Run: `uv run python scripts/eval_baseline.py`
Expected: 검증·시험 각 4줄의 MAP@12 표가 출력되고 `results.json` 이 생긴다. `기준선 전체` 가 `인기(전체)` 보다 낮으면 멈추고 원인을 확인한다(재구매가 H&M 에서 강한 신호라 보통 더 높다).

- [ ] **Step 7: 커밋** — `git add hmrec scripts/eval_baseline.py tests/test_baseline.py docs/reports/results.json && git commit -m "feat: 기준선 추천기와 MAP@12 측정"`

---

### Task 4: 서빙용 산출물 만들기

**Files:**
- Create: `hmrec/artifacts.py`, `scripts/build_artifacts.py`
- Test: `tests/test_artifacts.py`

**Interfaces:**
- Consumes: `popular`, `popular_by_age`, `popular_by_type`, `BaselineLists`(Task 3), parquet(Task 1).
- Produces:
  - `artifacts/v1/` 안의 `catalog.parquet`(Task 1 `articles` 열 그대로), `lists.json`(`BaselineLists` 를 JSON 으로), `personas.parquet`(`persona:str, age:i16, article_id:i64, ts:f64`), `manifest.json`(`{"version": "v1", "cutoff": "2020-09-23", "created": ...}`).
  - `Artifacts(catalog: dict[int, dict], lists: BaselineLists, article_type: dict[int, int], personas: dict[str, tuple[int | None, list[Event]]], version: str)`
  - `write_artifacts(out_dir: Path, articles, lists: BaselineLists, personas: pl.DataFrame) -> None`
  - `load_artifacts(dir: Path) -> Artifacts`
  - `pick_personas(tx, customers, cutoff: date, per_band: int = 40, min_purchases: int = 10, seed: int = 0) -> pl.DataFrame` — 기준일 전 180일 안에 구매가 `min_purchases` 이상인 고객을 나이대 다섯 개(`unknown` 제외)에서 `per_band` 명씩 뽑아 최근 구매 50개를 남긴다. 이름은 `persona:0` 부터.

목록은 `SERVE_CUTOFF` 기준, 즉 전체 기간으로 만든다(서빙은 마지막 날 다음 날에 있다고 본다).

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_roundtrip(tmp_path):
    write_artifacts(tmp_path, ARTICLES, LISTS, PERSONAS)
    a = load_artifacts(tmp_path)
    assert a.lists == LISTS and a.version == "v1"
    assert a.catalog[A1]["prod_name"] == ARTICLES.filter(pl.col("article_id") == A1)["prod_name"][0]
    age, events = a.personas["persona:0"]
    assert all(e.kind == "purchase" for e in events) and len(events) <= 50
    assert [e.ts for e in events] == sorted(e.ts for e in events)
def test_pick_personas_bands_and_seed():
    p1 = pick_personas(TX, CUST, CUTOFF, per_band=1, min_purchases=2)
    p2 = pick_personas(TX, CUST, CUTOFF, per_band=1, min_purchases=2)
    assert p1.equals(p2)
    assert p1.group_by("persona").agg(pl.col("article_id").count())["article_id"].min() >= 2
```

- [ ] **Step 2: 실패 확인** — Run: `uv run pytest tests/test_artifacts.py -v` / Expected: FAIL
- [ ] **Step 3: `artifacts.py`, `pick_personas`, `scripts/build_artifacts.py` 구현**
- [ ] **Step 4: 통과 확인** — Run: `uv run pytest tests/test_artifacts.py -v` / Expected: PASS
- [ ] **Step 5: 실제 산출물 만들기** — Run: `uv run python scripts/build_artifacts.py` / Expected: `artifacts/v1/` 에 파일 4개, 페르소나 수 200 출력
- [ ] **Step 6: 커밋** — `git add hmrec/artifacts.py scripts/build_artifacts.py tests/test_artifacts.py && git commit -m "feat: 서빙용 산출물"`

---

### Task 5: Redis 행동 저장소

**Files:**
- Create: `hmrec/serving/__init__.py`, `hmrec/serving/store.py`
- Test: `tests/test_store.py` (fakeredis)

**Interfaces:**
- Consumes: `Event`(Task 3), `Artifacts.personas`(Task 4).
- Produces: `EventStore(client: redis.Redis, max_events: int = 50, ttl_s: int = 86400)`
  - `.add(uid: str, ev: Event) -> None` — 키 `ev:{uid}` 에 JSON 을 LPUSH, LTRIM 으로 50개 유지. `persona:` 로 시작하지 않는 uid 는 EXPIRE 86400.
  - `.recent(uid: str) -> list[Event]` — 오래된 것부터 최신 순.
  - `.get_age(uid: str) -> int | None`, `.load_personas(personas: dict[str, tuple[int | None, list[Event]]]) -> None` — 페르소나 키를 지우고 다시 쓴다, TTL 없음, 나이는 `age:{uid}`.

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_order_and_trim():
    for i in range(60):
        store.add("u1", Event(i, "click", float(i)))
    ev = store.recent("u1")
    assert len(ev) == 50 and ev[0].article_id == 10 and ev[-1].article_id == 59
def test_visitor_ttl_persona_none():
    store.add("u1", Event(1, "click", 1.0))
    store.load_personas({"persona:0": (40, [Event(2, "purchase", 1.0)])})
    assert 0 < r.ttl("ev:u1") <= 86400 and r.ttl("ev:persona:0") == -1
    assert store.get_age("persona:0") == 40 and store.get_age("u1") is None
def test_load_personas_is_idempotent():
    p = {"persona:0": (40, [Event(2, "purchase", 1.0)])}
    store.load_personas(p); store.load_personas(p)
    assert len(store.recent("persona:0")) == 1
```

- [ ] **Step 2: 실패 확인** — Run: `uv run pytest tests/test_store.py -v` / Expected: FAIL
- [ ] **Step 3: `store.py` 구현**
- [ ] **Step 4: 통과 확인** — Run: `uv run pytest tests/test_store.py -v` / Expected: PASS
- [ ] **Step 5: 커밋** — `git add hmrec/serving tests/test_store.py && git commit -m "feat: Redis 행동 저장소"`

---

### Task 6: 추천 API 와 단계별 시간 측정

**Files:**
- Create: `hmrec/serving/timing.py`, `hmrec/serving/app.py`
- Test: `tests/test_api.py` (fakeredis, `tests/fixtures/artifacts/` 에 작은 산출물)

**Interfaces:**
- Consumes: `load_artifacts`(Task 4), `EventStore`(Task 5), `BaselineRecommender`(Task 3).
- Produces:
  - `create_app(artifacts_dir: Path, redis_client: redis.Redis, images_dir: Path) -> FastAPI` (시작 때 `load_personas` 호출, Redis 가 아직 안 떴으면 1초 간격으로 30초까지 다시 시도하고 그래도 안 되면 기동 실패). 실행 진입점 `hmrec.serving.app:app` 은 환경변수 `ARTIFACTS_DIR`, `REDIS_URL`, `IMAGES_DIR` 로 `create_app` 을 부른다.
  - `Stages` — `with stages.track("read_events"):` 꼴. 끝나면 Prometheus 히스토그램 `rec_stage_seconds{stage}` 에 기록하고 `stages.ms: dict[str, float]` 에 남긴다. 버킷: 0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2. 단계 이름: `read_events`, `recommend`, `render`, `total`.
  - 카운터 `rec_store_errors_total`, `rec_requests_total{endpoint, status}`.
  - `POST /api/events` 본문 `{"uid": str, "article_id": int, "kind": "click"|"cart"|"purchase"}` → 204. 카탈로그에 없는 상품·틀린 종류는 422.
  - `GET /api/recommend?uid=..&k=12` → `{"items": [{"article_id", "name", "type", "colour", "price_index", "image", "reason"}], "timings_ms": {...}, "degraded": bool, "model": "baseline-v1"}`. `image` 는 사진이 있으면 `/img/{image_relpath}`, 없으면 `/static/noimg.svg`.
  - `GET /metrics`, `GET /healthz` → `{"ok": true, "artifacts": "v1"}`.
  - Redis 오류(`redis.exceptions.RedisError`)가 나면 기록 없이 추천하고 `degraded: true`, `rec_store_errors_total` 증가. 이벤트 저장 실패는 503.

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_click_changes_recommendation():
    before = client.get("/api/recommend", params={"uid": "u1"}).json()
    assert client.post("/api/events", json={"uid": "u1", "article_id": A1, "kind": "click"}).status_code == 204
    after = client.get("/api/recommend", params={"uid": "u1"}).json()
    assert after["items"][0]["reason"] == "본 상품과 같은 유형 인기"
    assert [i["article_id"] for i in before["items"]] != [i["article_id"] for i in after["items"]]
def test_new_visitor_12_items():
    body = client.get("/api/recommend", params={"uid": "new"}).json()
    assert len(body["items"]) == 12 and body["degraded"] is False
    assert set(body["timings_ms"]) >= {"read_events", "recommend", "total"}
def test_bad_event_rejected_and_not_stored():
    assert client.post("/api/events", json={"uid": "u2", "article_id": 999999999, "kind": "click"}).status_code == 422
    assert client.post("/api/events", json={"uid": "u2", "article_id": A1, "kind": "like"}).status_code == 422
    assert store.recent("u2") == []
def test_missing_image_uses_placeholder():
    items = client.get("/api/recommend", params={"uid": "new", "k": 50}).json()["items"]
    assert any(i["image"] == "/static/noimg.svg" for i in items if i["article_id"] == NO_IMAGE_AID)
def test_redis_down_degrades(monkeypatch):
    monkeypatch.setattr(EventStore, "recent", raise_redis_error)
    body = client.get("/api/recommend", params={"uid": "u1"}).json()
    assert body["degraded"] is True and len(body["items"]) == 12
    assert "rec_store_errors_total" in client.get("/metrics").text
def test_metrics_has_stage_histogram():
    client.get("/api/recommend", params={"uid": "u1"})
    assert 'rec_stage_seconds_bucket{stage="recommend",le="0.005"}' in client.get("/metrics").text
```

`NO_IMAGE_AID` 는 시험 산출물의 인기 목록 50개 안에 들어 있게 만든다.

- [ ] **Step 2: 실패 확인** — Run: `uv run pytest tests/test_api.py -v` / Expected: FAIL
- [ ] **Step 3: `timing.py`, `app.py` 의 API 부분 구현**
- [ ] **Step 4: 통과 확인** — Run: `uv run pytest tests/test_api.py -v` / Expected: PASS
- [ ] **Step 5: 커밋** — `git add hmrec/serving tests/test_api.py tests/fixtures/artifacts && git commit -m "feat: 추천 API와 단계별 시간 측정"`

---

### Task 7: 상점 화면

**Files:**
- Modify: `hmrec/serving/app.py` (화면 경로 추가)
- Create: `hmrec/serving/templates/{base,home,list,item,cart}.html`, `hmrec/serving/static/{app.js,style.css,noimg.svg}`
- Test: `tests/test_pages.py`

**Interfaces:**
- Consumes: Task 6 의 `create_app`, `/api/*`.
- Produces(화면 경로):
  - `GET /` — 쿠키 `uid` 가 없으면 `uuid4().hex` 로 만들어 심는다. "추천" 12칸(카드마다 사진·이름·유형·색·가격 지수·이유 배지)과 "지금 인기" 12칸, 위쪽에 페르소나 고르기(처음 10명, 나이대 표시)와 "새 방문자로 시작" 링크, 오른쪽에 "내 행동 기록"(최근 10개 작은 사진), 아래에 디버그 칸(`timings_ms`, `degraded`, `model`, 켜고 끔).
  - `GET /type/{product_type_no}` — 그 유형 인기 상품 목록(유형 이름은 URL 에 넣지 않는다. `/` 가 들어간 이름이 있음).
  - `GET /item/{article_id}` — 상세. 들어올 때 서버가 `click` 행동을 저장한다. "같은 유형 인기" 칸, 장바구니·구매 버튼(`app.js` 가 `POST /api/events`).
  - `GET /cart` — 장바구니에 담고 아직 사지 않은 상품.
  - `GET /persona/{name}` — 쿠키 `uid` 를 `persona:N` 으로 바꾸고 `/` 로 보낸다. 없는 이름은 404.
  - `GET /reset` — 새 uid 를 심고 `/` 로.
  - `/img/...` 는 `IMAGES_DIR` 를 StaticFiles 로 내준다.
  - 가격 표시는 `가격 지수 {price_index}`. 화폐 단위는 붙이지 않는다(원본 가격이 정규화된 값이라).

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_home_sets_cookie_and_shows_12_recs():
    r = client.get("/")
    assert "uid" in r.cookies and r.text.count('class="rec-card"') == 12
def test_item_view_records_click_and_home_changes():
    client.get(f"/item/{A1}")
    assert "본 상품과 같은 유형 인기" in client.get("/").text
def test_personas_differ():
    a = client.get("/persona/persona:0", follow_redirects=True).text
    b = client.get("/persona/persona:1", follow_redirects=True).text
    assert rec_ids(a) != rec_ids(b)
def test_unknown_persona_404():
    assert client.get("/persona/persona:999").status_code == 404
def test_missing_image_page_renders():
    assert "/static/noimg.svg" in client.get(f"/item/{NO_IMAGE_AID}").text
def test_type_page_by_number():
    assert client.get(f"/type/{TYPE_NO_WITH_SLASH}").status_code == 200
```

시험 산출물에서 `persona:0` 과 `persona:1` 은 서로 다른 유형만 산 것으로 만들고, 유형 하나는 이름에 `/` 를 넣는다(`TYPE_NO_WITH_SLASH`).

- [ ] **Step 2: 실패 확인** — Run: `uv run pytest tests/test_pages.py -v` / Expected: FAIL
- [ ] **Step 3: 화면 경로, 템플릿, `app.js`, `style.css`, `noimg.svg` 구현**
- [ ] **Step 4: 통과 확인** — Run: `uv run pytest -v` / Expected: 전체 PASS
- [ ] **Step 5: 실제 데이터로 띄워 보기**

Run: `docker run -d --rm --name hmrec-redis-dev -p 127.0.0.1:16379:6379 redis:7 && ARTIFACTS_DIR=artifacts/v1 IMAGES_DIR=data/images_small REDIS_URL=redis://127.0.0.1:16379/0 uv run uvicorn hmrec.serving.app:app --port 18000`
그다음 `curl -s -c /tmp/c -b /tmp/c localhost:18000/ | grep -c rec-card` → `12`, 상세 한 번 열고 다시 홈을 받아 `본 상품과 같은 유형 인기` 가 보이는지 확인. 브라우저로 http://localhost:18000 을 열어 사진이 보이는지는 사용자에게 확인을 부탁한다. 끝나면 `docker stop hmrec-redis-dev`.

- [ ] **Step 6: 커밋** — `git add hmrec/serving tests/test_pages.py && git commit -m "feat: 누르면 추천이 바뀌는 상점 화면"`

---

### Task 8: docker compose 와 대시보드

**Files:**
- Create: `docker/api.Dockerfile`, `docker-compose.yml`, `ops/prometheus.yml`, `ops/grafana/provisioning/datasources/prometheus.yml`, `ops/grafana/provisioning/dashboards/rec.yml`, `ops/grafana/dashboards/rec.json`, `.dockerignore`

**Interfaces:**
- Consumes: `hmrec.serving.app:app`(Task 6·7), `artifacts/v1`, `data/images_small`.
- Produces: 서비스 `redis`(redis:7, 호스트 포트 없음, `redis-cli ping` 헬스체크), `api`(`depends_on: redis: condition: service_healthy`, 포트 18000:8000, `cpus: 4`, `artifacts/` 와 `data/images_small/` 읽기 전용 마운트, uvicorn 워커 1개), `prometheus`(19090:9090, 5초마다 `api:8000/metrics`), `grafana`(13000:3000, 익명 보기 허용, 대시보드 uid `rec`). 대시보드 패널: 요청 p50·p95·p99, 단계별 p95(`rec_stage_seconds`), 초당 요청 수, 저장소 오류 수, `degraded` 비율.

워커를 1개로 두는 이유: prometheus-client 다중 프로세스 설정 없이 지표를 정확히 모으기 위해서다. 워커 늘리기는 2차 계획의 병목 고치기에서 다룬다.

- [ ] **Step 1: 파일 작성**
- [ ] **Step 2: 띄우기** — Run: `docker compose up -d --build` / Expected: 4개 서비스 `running`
- [ ] **Step 3: 확인**

Run:
```bash
curl -s localhost:18000/healthz
curl -s "localhost:18000/api/recommend?uid=t" | python3 -c "import json,sys; print(len(json.load(sys.stdin)['items']))"
curl -s localhost:19090/api/v1/targets | grep -o '"health":"up"' | head -1
curl -s localhost:13000/api/dashboards/uid/rec | grep -o '"uid":"rec"'
```
Expected: `{"ok":true,"artifacts":"v1"}`, `12`, `"health":"up"`, `"uid":"rec"`

- [ ] **Step 4: 재시작해도 페르소나가 살아 있는지 확인** — Run: `docker compose restart redis api && sleep 5 && curl -s "localhost:18000/api/recommend?uid=persona:0" | grep -c 재구매` / Expected: 1 이상
- [ ] **Step 5: 커밋** — `git add docker docker-compose.yml ops .dockerignore && git commit -m "feat: docker compose와 Grafana 대시보드"`

---

### Task 9: 부하 시험 틀과 기준선 첫 측정

**Files:**
- Create: `loadtest/locustfile.py`, `scripts/run_load.sh`, `scripts/plot_load.py`, `docs/reports/load-baseline.md`
- Modify: `docker-compose.yml` (`locust` 서비스, profile `load`, 18089:8089, `cpus: 4`)
- Test: `tests/test_plot_load.py`

**Interfaces:**
- Consumes: 실행 중인 compose(Task 8).
- Produces:
  - `VisitorUser`(Locust `HttpUser`, `wait_time = between(0.2, 1.0)`): 시작 때 새 uid. 할 일 비중: 추천 받기 5, 추천 중 하나 클릭(`POST /api/events` 후 추천 받기) 3, 장바구니 1. 사진·HTML 은 요청하지 않고 `/api/*` 만 친다.
  - `scripts/run_load.sh <이름>`: 동시 사용자 10, 50, 100, 200 을 단계마다 60초(생성 속도 10/초), headless 로 돌려 `docs/reports/load/<이름>/` 에 Locust CSV 를 단계별로 남긴다. 실행 직전·직후 `/metrics` 를 떠서 같은 폴더에 둔다.
  - `parse_stats(csv_path: Path) -> list[dict]` 와 `plot(run_dir: Path) -> Path` (`scripts/plot_load.py`): 동시 사용자별 p50·p95·p99·초당 요청 수 그래프 PNG 1장, 같은 폴더에 `summary.json`.

- [ ] **Step 1: 실패하는 시험 쓰기**

```python
def test_parse_stats_reads_aggregated_row():
    rows = parse_stats(FIX / "locust_stats.csv")
    agg = [r for r in rows if r["name"] == "Aggregated"][0]
    assert agg["p95_ms"] == 42.0 and agg["rps"] == pytest.approx(123.4)
```

`tests/fixtures/locust_stats.csv` 는 Locust `--csv` 출력과 같은 열 이름으로 손으로 만든다.

- [ ] **Step 2: 실패 확인** — Run: `uv run pytest tests/test_plot_load.py -v` / Expected: FAIL
- [ ] **Step 3: `locustfile.py`, `run_load.sh`, `plot_load.py` 구현, compose 에 locust 추가**
- [ ] **Step 4: 통과 확인** — Run: `uv run pytest -v` / Expected: 전체 PASS
- [ ] **Step 5: 실제 측정**

Run: `bash scripts/run_load.sh baseline-v1 && uv run python scripts/plot_load.py docs/reports/load/baseline-v1`
Expected: 단계 4개의 CSV, PNG 1장, `summary.json`. 측정하는 동안 Grafana(http://localhost:13000/d/rec) 화면을 캡처해 같은 폴더에 둔다.

- [ ] **Step 6: `docs/reports/load-baseline.md` 작성**

측정 조건(api 4코어·워커 1개, 기준선 모델, 사용자 단계, 날짜)과 `summary.json` 의 수치 표, PNG, 단계별 p95 중 가장 큰 단계를 적는다. 해석은 측정에서 보인 것만 적고, 고칠 후보는 "2차 계획에서 확인할 것" 목록으로만 남긴다. 기준선은 계산이 가벼워 병목이 거의 없을 수 있다. 그렇다면 그렇다고 적는다.

- [ ] **Step 7: 커밋** — `git add loadtest scripts docs/reports tests/test_plot_load.py tests/fixtures/locust_stats.csv docker-compose.yml && git commit -m "feat: 부하 시험 틀과 기준선 첫 측정"`
