"""추천 API. 실행: uvicorn hmrec.serving.app:app (환경변수 ARTIFACTS_DIR, REDIS_URL, IMAGES_DIR)."""
import os
import time
from pathlib import Path
from typing import Literal

import redis
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, Field

from hmrec.artifacts import load_artifacts
from hmrec.data.images import image_relpath
from hmrec.recommend.baseline import BaselineRecommender
from hmrec.serving.pages import register_pages
from hmrec.serving.store import EventStore
from hmrec.serving.timing import DEGRADED, REQUESTS, STORE_ERRORS, Stages
from hmrec.types import Event, age_band

HERE = Path(__file__).parent
NOIMG = "/static/noimg.svg"


class EventIn(BaseModel):
    uid: str = Field(min_length=1, max_length=64)
    article_id: int
    kind: Literal["click", "cart", "purchase"]


def _load_personas_with_retry(store: EventStore, personas, wait_s: int = 30) -> None:
    for i in range(wait_s):
        try:
            store.load_personas(personas)
            return
        except redis.exceptions.ConnectionError:
            if i == wait_s - 1:
                raise
            time.sleep(1)


def create_app(artifacts_dir: Path, redis_client: redis.Redis, images_dir: Path) -> FastAPI:
    art = load_artifacts(artifacts_dir)
    store = EventStore(redis_client)
    _load_personas_with_retry(store, art.personas)
    rec = BaselineRecommender(art.lists, art.article_type)
    model_name = f"baseline-{art.version}"

    app = FastAPI(title="H&M 추천 데모")
    app.state.art, app.state.store, app.state.rec, app.state.model = art, store, rec, model_name
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    app.mount("/img", StaticFiles(directory=images_dir, check_dir=False), name="img")

    @app.middleware("http")
    async def count_requests(request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            REQUESTS.labels(request.url.path, str(response.status_code)).inc()
        return response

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
            with st.track("read_events"):
                try:
                    events, age = store.recent(uid), store.get_age(uid)
                except redis.exceptions.RedisError:
                    STORE_ERRORS.inc()
                    DEGRADED.inc()
                    events, age, degraded = [], None, True
            with st.track("recommend"):
                recs = rec.recommend(events, age_band(age) if age is not None else None, k)
            with st.track("render"):
                items = [card(r.article_id, r.reason) for r in recs]
        return {"items": items, "timings_ms": st.ms, "degraded": degraded, "model": model_name, "events": events}

    app.state.recommend_for = recommend_for
    app.state.card = card

    @app.post("/api/events", status_code=204)
    def post_event(ev: EventIn) -> Response:
        if ev.article_id not in art.catalog:
            raise HTTPException(422, "카탈로그에 없는 상품")
        try:
            store.add(ev.uid, Event(ev.article_id, ev.kind, time.time()))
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
            redis.Redis.from_url(os.environ["REDIS_URL"]),
            Path(os.environ["IMAGES_DIR"]),
        )
        globals()["app"] = app
        return app
    raise AttributeError(name)
