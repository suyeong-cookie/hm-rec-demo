# 1차 구현 중 내린 판단과 미룬 항목

1차 계획(docs/superpowers/plans/2026-12-01-part1-baseline-demo.md)을 실행하며 계획과 다르게 정한 것, 최종 검토에서 고친 것과 미룬 것을 진행 기록에서 옮겼다.

## 판단 (계획과 다르게 정한 것)

- Setup: Ruling: 워크트리 대신 같은 체크아웃에서 브랜치 feat/part1-baseline — data/(약 30GB+)가 저장소 안 gitignore 폴더라 워크트리마다 다시 받을 수 없음 — 틀려도 브랜치만 지우면 됨
- Setup: Ruling: 원격 저장소가 아직 없어(404) push 는 저장소·배포 키가 준비되면 한 번에 — 계획의 "작업마다 push" 와 다름 — 그 전까지 원격 백업 없음
- Task 1: Ruling: 실제 데이터 받기·변환(Step 5·6)은 다운로드(28.7GB) 끝난 뒤 하고 그동안 Task 2·3 코드 진행 — 기다리는 시간 절약 — 틀려도 순서만 바뀜
- Task 1: Ruling: 계획에 없는 시험 2개 추가(test_resize_all_shrinks_and_skips_existing, test_link_into_makes_symlinks_and_is_idempotent) — 새 함수마다 시험 — 비용 없음
- Task 2: Ruling: 시험 1개 추가(test_ap_only_first_k_count) — 상위 k 밖 정답은 세지 않는지 확인 — 비용 없음
- Task 3: Ruling: 시험 6개 추가(두 유형 번갈아, score, recent_purchases, popular 창·동점, 나이대별, 유형별) — 계획의 새 함수마다 시험 — 비용 없음
- Task 3: Ruling: 실제 점수(Step 6)는 데이터 준비 뒤 — Task 1 과 같은 이유
- Task 4: Ruling: 유형별 인기 창은 평가와 같은 7일 — 화면 추천과 MAP 표가 같은 목록을 쓰게 — 최근 1주 판매 없는 유형은 목록이 비므로 Task 7 유형 화면은 카탈로그로 채움
- Task 4: Ruling: 실제 산출물 만들기(Step 5)는 데이터 준비 뒤
- Task 5: Ruling: 시험 3개 추가(필드 왕복, 나이 없는 페르소나, 없는 uid) — 비용 없음
- Task 6: Ruling: 시험용 산출물은 tests/fixtures/artifacts 에 파일로 두지 않고 conftest 가 write_artifacts 로 만듦 — 쓰기 함수와 형식이 어긋날 일이 없음 — 비용 없음
- Task 6: Ruling: 지표 라벨 순서는 계획 점검 때 고친 {stage,le} 가 틀렸고 실제 출력은 {le,stage} — 원래 계획 문자열로 되돌림 — 비용 없음
- Task 6: Ruling: 진입점 hmrec.serving.app:app 은 모듈 __getattr__ 로 처음 접근할 때만 환경변수로 만듦 — 시험이 같은 모듈을 import 해도 환경변수 없이 됨 — 비용 없음
- Task 6: Ruling: 지표 rec_degraded_total 추가, 시험 3개 추가(저장 실패 503, healthz, 페르소나 기동 때 적재) — 대시보드 degraded 비율에 필요 — 비용 없음
- Task 7: Ruling: 화면 경로는 app.py 가 아니라 serving/pages.py 의 register_pages 로 분리 — 파일 하나가 한 가지 일 — 비용 없음
- Task 7: Ruling: 시험 4개 추가(새 uid, 없는 상품 404, 장바구니→구매 시 빠짐, 디버그 칸) — test_unknown_persona_404·test_unknown_item_404 는 경로가 없을 때도 404 라 구현 전에 통과했음(경로 생긴 뒤 의미 있음)
- Task 7: Ruling: 실제 데이터로 띄워 보기(Step 5)는 데이터 준비 뒤
- Task 8: Ruling: 호스트 포트를 127.0.0.1 에만 염 — 여러 사람이 쓰는 서버라 익명 Grafana 를 밖에 노출하지 않음 — 브라우저는 VS Code 포트 전달로 봐야 함
- Task 8: Ruling: 띄우기·확인(Step 2~4)은 산출물 준비 뒤
- Task 9: Ruling: locust 컨테이너를 호스트 사용자 번호로 실행(HOST_UID) — 컨테이너 기본 1000 과 호스트 1006 이 달라 결과 파일을 못 씀 — 비용 없음
- Task 9: Ruling: 시험 1개 추가(test_plot_writes_png_and_summary) — 비용 없음
- Task 9: Ruling: 실제 측정(Step 5·6)은 compose 가 실제 산출물로 뜬 뒤
- Task 7: Ruling: Step 5(로컬 uvicorn+임시 Redis)는 Task 8 compose 로 같은 앱을 띄워 같은 확인을 함 — 같은 이미지·같은 산출물이라 중복 — 비용 없음
- Task 9: Ruling: Grafana 화면 캡처 대신 Prometheus 질의 결과(server_stage_p95.json)를 남김 — 이 세션의 브라우저 도구(playwright) 연결 실패 — README 녹화 때 다시 캡처 필요
- Final: Ruling: 페르소나를 Redis 에 적재하지 않고 메모리 읽기 전용으로 바꾸면서 EventStore.load_personas·get_age 와 기동 재시도를 지움 — 쓰는 곳이 없어짐, 검토 Minor 15(기동 재시도가 ConnectionError 만 잡음)도 함께 사라짐 — 부하 보고서의 read_events 는 이제 Redis 왕복 1번(전엔 2번)이라 새로 재야 함
- Final: Ruling: 검토 Minor 15(기동 재시도가 ConnectionError 만 잡음)는 페르소나를 메모리로 옮기며 기동 때 Redis 를 쓰지 않게 되어 해당 없음 — 비용 없음

## 최종 검토에서 고친 것

- Critical hmrec/data 미커밋 — test_package_sources_are_not_gitignored RED→GREEN, 새로 푼 저장소 시험 53 passed 1 skipped
- Important 페르소나 기록 공유·영구 변경 — test_persona_base_is_read_only, test_post_event_to_bare_persona_rejected, test_persona_session_overlays_own_clicks, test_redis_down_keeps_persona_base, test_ttl_set_for_every_uid RED→GREEN, suite 57/57
- Important 페르소나 메뉴가 모두 ~24 — test_persona_menu_two_per_band RED→GREEN, suite 57/57
- Important Redis 무응답 시 요청마다 5초 대기 — test_silent_redis_degrades_fast, test_silent_redis_item_page_fast RED→GREEN, suite 59/59
- Important 500 미집계·라벨 폭증 — test_unhandled_error_counted_as_500, test_unknown_api_path_uses_one_label RED→GREEN, suite 61/61
- Important(재등급) 부하 보고서 수치가 스크립트로 재현 안 됨·구간 불일치 — test_server_quantiles_from_metric_diff, test_plot_adds_server_stages_when_metrics_present RED→GREEN, suite 63/63, run_load.sh 가 단계마다 /metrics 전후 저장·-r=u

## 2차 계획으로 미룬 것 (검토 Minor)

- 상세·장바구니 화면의 Redis 오류를 rec_store_errors_total 에 세지 않음(pages.py)
- test_redis_down_degrades 가 카운터 증가를 보지 않음, 장바구니 상품이 추천에서 빠지는지 시험 없음
- pick_personas 의 join 순서가 보장되지 않아 같은 날 구매의 순서가 다시 만들 때 달라질 수 있음
- 같은 상세를 새로고침하면 행동 기록에 같은 상품이 계속 쌓임
- 카탈로그에 없는 상품이 Redis 에 남아 있으면 홈의 행동 기록에서 KeyError(500)
- IMAGES_DIR 이 틀려도 알 수 없음(check_dir=False, img onerror 없음)
- Grafana 관리자 비밀번호 기본값 admin(127.0.0.1 에만 열림, 같은 서버 사용자는 접근 가능)
- 유형 화면이 요청마다 카탈로그 10만 5천 개를 돎(약 20~30ms)
