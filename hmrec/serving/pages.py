"""상점 화면. 쿠키 uid 로 방문자를 구분하고, 상품 상세에 들어오면 click 을 저장한다."""
import re
import time
import uuid
from pathlib import Path

import redis
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from hmrec.artifacts import BANDS
from hmrec.types import Event, age_band

TEMPLATES = Jinja2Templates(directory=Path(__file__).parent / "templates")
UID_RE = re.compile(r"^[A-Za-z0-9:_-]{1,64}$")
KIND_LABEL = {"click": "본 상품", "cart": "장바구니", "purchase": "구매"}
COOKIE = dict(max_age=86400 * 30, httponly=True, samesite="lax")


def _uid(request: Request) -> tuple[str, bool]:
    uid = request.cookies.get("uid", "")
    return (uid, False) if UID_RE.match(uid) else (uuid.uuid4().hex, True)


def persona_menu(personas: dict, per_band: int = 2) -> list[dict]:
    """나이대마다 per_band 명씩, 나이대 순서대로."""
    names = sorted(personas, key=lambda n: int(n.split(":")[1]))
    menu = []
    for band in BANDS:
        picked = [n for n in names if age_band(personas[n][0]) == band][:per_band]
        menu += [{"name": n, "label": f"고객 {n.split(':')[1]}", "band": band} for n in picked]
    return menu


def register_pages(app: FastAPI) -> None:
    art, store = app.state.art, app.state.store
    personas_menu = persona_menu(art.personas)
    split_uid = app.state.split_uid

    def render(request: Request, template: str, uid: str, new: bool, **ctx) -> HTMLResponse:
        ctx.update(uid=uid, personas=personas_menu, is_persona=uid.startswith("persona:"))
        resp = TEMPLATES.TemplateResponse(request, template, ctx)
        if new:
            resp.set_cookie("uid", uid, **COOKIE)
        return resp

    def card(aid: int, reason: str = "") -> dict:
        return app.state.card(aid, reason)

    def history(events: list[Event], n: int = 10) -> list[dict]:
        return [{**card(e.article_id), "kind": KIND_LABEL[e.kind]} for e in reversed(events[-n:])]

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request):
        uid, new = _uid(request)
        body = app.state.recommend_for(uid, 12)
        popular = [card(a, "인기") for a in art.lists.popular[:12]]
        return render(request, "home.html", uid, new, recs=body["items"], popular=popular,
                      history=history(body["events"]), timings=body["timings_ms"],
                      degraded=body["degraded"], model=body["model"])

    @app.get("/type/{type_no}", response_class=HTMLResponse)
    def type_page(request: Request, type_no: int):
        names = {a["product_type_no"]: a["product_type_name"] for a in art.catalog.values()}
        if type_no not in names:
            raise HTTPException(404, "없는 유형")
        uid, new = _uid(request)
        ids = art.lists.by_type.get(type_no) or [a for a, t in art.article_type.items() if t == type_no][:48]
        return render(request, "list.html", uid, new, title=names[type_no], items=[card(a) for a in ids])

    @app.get("/item/{article_id}", response_class=HTMLResponse)
    def item_page(request: Request, article_id: int):
        if article_id not in art.catalog:
            raise HTTPException(404, "없는 상품")
        uid, new = _uid(request)
        _, own = split_uid(uid)
        try:
            if own:
                store.add(own, Event(article_id, "click", time.time()))
        except redis.exceptions.RedisError:
            pass  # 저장소가 죽어도 상세 화면은 보여준다
        t = art.article_type[article_id]
        same = [card(a, "같은 유형 인기") for a in art.lists.by_type.get(t, []) if a != article_id][:6]
        a = art.catalog[article_id]
        return render(request, "item.html", uid, new, item=card(article_id), desc=a["detail_desc"] or "",
                      type_no=t, group=a["product_group_name"], same=same)

    @app.get("/cart", response_class=HTMLResponse)
    def cart_page(request: Request):
        uid, new = _uid(request)
        _, own = split_uid(uid)
        try:
            events = store.recent(own) if own else []
        except redis.exceptions.RedisError:
            events = []
        cart: list[int] = []
        for e in events:
            if e.kind == "cart" and e.article_id not in cart:
                cart.append(e.article_id)
            elif e.kind == "purchase" and e.article_id in cart:
                cart.remove(e.article_id)
        return render(request, "cart.html", uid, new, items=[card(a) for a in cart])

    @app.get("/persona/{name}")
    def persona(name: str):
        if name not in art.personas:
            raise HTTPException(404, "없는 페르소나")
        resp = RedirectResponse("/", status_code=303)
        resp.set_cookie("uid", f"{name}:{uuid.uuid4().hex[:12]}", **COOKIE)  # 원본 위에 덧붙이는 내 세션
        return resp

    @app.get("/reset")
    def reset():
        resp = RedirectResponse("/", status_code=303)
        resp.set_cookie("uid", uuid.uuid4().hex, **COOKIE)
        return resp
