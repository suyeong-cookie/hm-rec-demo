"""추천 API. 실행: uvicorn hmrec.serving.app:app (환경변수 ARTIFACTS_DIR, REDIS_URL, IMAGES_DIR)."""
import os
import re
import time
from pathlib import Path
from typing import Literal

import redis
from redis.backoff import NoBackoff
from redis.retry import Retry
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field
from starlette.routing import Match

from hmrec.artifacts import load_artifacts
from hmrec.data.images import image_relpath
from hmrec.recommend.baseline import BaselineRecommender
from hmrec.serving.pages import register_pages
from hmrec.serving.store import EventStore
from hmrec.serving.timing import DEGRADED, REQUESTS, STORE_ERRORS, Stages
from hmrec.config import MAX_EVENTS
from hmrec.types import Event, age_band

HERE = Path(__file__).parent
NOIMG = "/static/noimg.svg"


class EventIn(BaseModel):
    uid: str = Field(min_length=1, max_length=64)
    article_id: int
    kind: Literal["click", "cart", "purchase"]


REDIS_SOCKET_TIMEOUT_S = 0.1   # 추천 한 번에 쓸 수 있는 Redis 시간. 넘으면 기록 없이(degraded) 답한다.
REDIS_CONNECT_TIMEOUT_S = 0.2


def make_redis(url: str) -> redis.Redis:
    """느리거나 멈춘 Redis 를 기다리지 않도록 시간 제한을 걸고 재시도를 끈 클라이언트."""
    return redis.Redis.from_url(
        url,
        socket_timeout=REDIS_SOCKET_TIMEOUT_S,
        socket_connect_timeout=REDIS_CONNECT_TIMEOUT_S,
        retry=Retry(NoBackoff(), 0),
        retry_on_timeout=False,
    )


PERSONA_UID = re.compile(r"^(persona:\d+)(?::([A-Za-z0-9]+))?$")


def split_uid(uid: str) -> tuple[str | None, str | None]:
    """(페르소나 이름, 이 방문자 행동을 쓸 키). persona:N 은 읽기 전용, persona:N:xxx 는 그 위에 덧붙이는 세션."""
    m = PERSONA_UID.match(uid)
    if not m:
        return None, uid
    return m.group(1), uid if m.group(2) else None


def create_app(artifacts_dir: Path, redis_client: redis.Redis, images_dir: Path) -> FastAPI:
    art = load_artifacts(artifacts_dir)
    store = EventStore(redis_client)
    rec = BaselineRecommender(art.lists, art.article_type)
    model_name = f"baseline-{art.version}"

    app = FastAPI(title="H&M 추천 데모")
    app.state.art, app.state.store, app.state.rec, app.state.model = art, store, rec, model_name
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    app.mount("/img", StaticFiles(directory=images_dir, check_dir=False), name="img")

    def route_label(request: Request) -> str:
        # 라벨은 실제 경로가 아니라 라우트 틀로(없는 경로는 "other") 해서 시계열이 늘어나지 않게 한다.
        for r in app.router.routes:
            if isinstance(r, APIRoute) and r.matches(request.scope)[0] == Match.FULL:
                return r.path
        return "other"

    @app.middleware("http")
    async def count_requests(request: Request, call_next):
        status = "500"  # 처리 안 된 예외로 빠져나가도 500 으로 센다
        try:
            response = await call_next(request)
            status = str(response.status_code)
            return response
        finally:
            if request.url.path.startswith("/api/"):
                REQUESTS.labels(route_label(request), status).inc()

    def card(aid: int, reason: str) -> dict:
        a = art.catalog[aid]
        return {
            "article_id": aid, "name": a["prod_name"], "type": a["product_type_name"],
            "colour": a["colour_group_name"], "price_index": a["price_index"],
            "image": f"/img/{image_relpath(aid)}" if a["has_image"] else NOIMG, "reason": reason,
        }

    def recommend_for(uid: str, k: int) -> dict:
        st = Stages()
        degraded = False
        with st.track("total"):
            base_name, own = split_uid(uid)
            age, base = art.personas.get(base_name, (None, [])) if base_name else (None, [])
            with st.track("read_events"):
                try:
                    mine = store.recent(own) if own else []
                except redis.exceptions.RedisError:
                    STORE_ERRORS.inc()
                    DEGRADED.inc()
                    mine, degraded = [], True
            events = (base + mine)[-MAX_EVENTS:]
            with st.track("recommend"):
                recs = rec.recommend(events, age_band(age) if age is not None else None, k)
            with st.track("render"):
                items = [card(r.article_id, r.reason) for r in recs]
        return {"items": items, "timings_ms": st.ms, "degraded": degraded, "model": model_name, "events": events}

    app.state.recommend_for = recommend_for
    app.state.card = card
    app.state.split_uid = split_uid

    @app.post("/api/events", status_code=204)
    def post_event(ev: EventIn) -> Response:
        if ev.article_id not in art.catalog:
            raise HTTPException(422, "카탈로그에 없는 상품")
        _, own = split_uid(ev.uid)
        if own is None:
            raise HTTPException(422, "페르소나 원본 기록은 바꿀 수 없음")
        try:
            store.add(own, Event(ev.article_id, ev.kind, time.time()))
        except redis.exceptions.RedisError:
            STORE_ERRORS.inc()
            raise HTTPException(503, "행동 저장소 오류")
        return Response(status_code=204)

    @app.get("/api/recommend")
    def get_recommend(uid: str = Query(min_length=1, max_length=64), k: int = Query(12, ge=1, le=100)) -> dict:
        body = recommend_for(uid, k)
        body.pop("events")
        return body

    @app.get("/metrics")
    def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/healthz")
    def healthz() -> dict:
        return {"ok": True, "artifacts": art.version}

    register_pages(app)
    return app


def __getattr__(name: str):
    # uvicorn hmrec.serving.app:app 으로 띄울 때만 환경변수로 앱을 만든다(시험은 create_app 을 직접 부름).
    if name == "app":
        app = create_app(
            Path(os.environ["ARTIFACTS_DIR"]),
            make_redis(os.environ["REDIS_URL"]),
            Path(os.environ["IMAGES_DIR"]),
        )
        globals()["app"] = app
        return app
    raise AttributeError(name)
