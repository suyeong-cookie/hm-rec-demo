"""단계별 시간을 재서 Prometheus 히스토그램과 응답의 timings_ms 에 같이 남긴다."""
import time
from contextlib import contextmanager

from prometheus_client import Counter, Histogram

BUCKETS = (0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2)
STAGE_SECONDS = Histogram("rec_stage_seconds", "추천 요청 단계별 시간(초)", ["stage"], buckets=BUCKETS)
STORE_ERRORS = Counter("rec_store_errors_total", "Redis 오류 수")
REQUESTS = Counter("rec_requests_total", "요청 수", ["endpoint", "status"])
DEGRADED = Counter("rec_degraded_total", "기록 없이 답한 추천 요청 수")


class Stages:
    def __init__(self) -> None:
        self.ms: dict[str, float] = {}

    @contextmanager
    def track(self, stage: str):
        t = time.perf_counter()
        try:
            yield
        finally:
            dt = time.perf_counter() - t
            STAGE_SECONDS.labels(stage).observe(dt)
            self.ms[stage] = round(dt * 1000, 3)
