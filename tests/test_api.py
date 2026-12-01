import redis

from hmrec.serving.store import EventStore
from tests.conftest import A1, NO_IMAGE_AID


def test_click_changes_recommendation(client):
    before = client.get("/api/recommend", params={"uid": "u1"}).json()
    assert client.post("/api/events", json={"uid": "u1", "article_id": A1, "kind": "click"}).status_code == 204
    after = client.get("/api/recommend", params={"uid": "u1"}).json()
    assert after["items"][0]["reason"] == "본 상품과 같은 유형 인기"
    assert [i["article_id"] for i in before["items"]] != [i["article_id"] for i in after["items"]]


def test_new_visitor_12_items(client):
    body = client.get("/api/recommend", params={"uid": "new"}).json()
    assert len(body["items"]) == 12 and body["degraded"] is False and body["model"] == "baseline-v1"
    assert set(body["timings_ms"]) >= {"read_events", "recommend", "total"}
    assert set(body["items"][0]) == {"article_id", "name", "type", "colour", "price_index", "image", "reason"}


def test_bad_event_rejected_and_not_stored(client, store):
    assert client.post("/api/events", json={"uid": "u2", "article_id": 999999999, "kind": "click"}).status_code == 422
    assert client.post("/api/events", json={"uid": "u2", "article_id": A1, "kind": "like"}).status_code == 422
    assert store.recent("u2") == []


def test_missing_image_uses_placeholder(client):
    items = client.get("/api/recommend", params={"uid": "new", "k": 50}).json()["items"]
    assert [i["image"] for i in items if i["article_id"] == NO_IMAGE_AID] == ["/static/noimg.svg"]
    assert items[0]["image"].startswith("/img/")


def raise_redis_error(*a, **kw):
    raise redis.exceptions.ConnectionError("down")


def test_redis_down_degrades(client, monkeypatch):
    monkeypatch.setattr(EventStore, "recent", raise_redis_error)
    body = client.get("/api/recommend", params={"uid": "u1"}).json()
    assert body["degraded"] is True and len(body["items"]) == 12
    assert "rec_store_errors_total" in client.get("/metrics").text


def test_event_store_down_returns_503(client, monkeypatch):
    monkeypatch.setattr(EventStore, "add", raise_redis_error)
    assert client.post("/api/events", json={"uid": "u3", "article_id": A1, "kind": "click"}).status_code == 503


def test_metrics_has_stage_histogram(client):
    client.get("/api/recommend", params={"uid": "u1"})
    assert 'rec_stage_seconds_bucket{le="0.005",stage="recommend"}' in client.get("/metrics").text


def test_healthz(client):
    assert client.get("/healthz").json() == {"ok": True, "artifacts": "v1"}


def test_persona_history_loaded_at_startup(client):
    body = client.get("/api/recommend", params={"uid": "persona:0"}).json()
    assert body["items"][0]["reason"] == "재구매"


def test_post_event_to_bare_persona_rejected(client):
    assert client.post("/api/events", json={"uid": "persona:0", "article_id": A1, "kind": "click"}).status_code == 422


def test_persona_session_overlays_own_clicks(client, art_type):
    uid = "persona:1:abc"
    assert client.post("/api/events", json={"uid": uid, "article_id": A1, "kind": "click"}).status_code == 204
    items = client.get("/api/recommend", params={"uid": uid}).json()["items"]
    assert items[0]["reason"] == "재구매"
    assert any(art_type[i["article_id"]] == art_type[A1] for i in items)


def test_redis_down_keeps_persona_base(client, monkeypatch):
    monkeypatch.setattr(EventStore, "recent", raise_redis_error)
    body = client.get("/api/recommend", params={"uid": "persona:0:x"}).json()
    assert body["degraded"] is True and body["items"][0]["reason"] == "재구매"


def _count(text: str, endpoint: str, status: str) -> float:
    for line in text.splitlines():
        if line.startswith("rec_requests_total{") and f'endpoint="{endpoint}"' in line and f'status="{status}"' in line:
            return float(line.rsplit(" ", 1)[1])
    return 0.0


def test_unhandled_error_counted_as_500(app, monkeypatch):
    from fastapi.testclient import TestClient

    c = TestClient(app, raise_server_exceptions=False)
    before = _count(c.get("/metrics").text, "/api/recommend", "500")
    def boom(*a, **kw):
        raise RuntimeError("boom")

    monkeypatch.setattr(app.state.rec, "recommend", boom)
    assert c.get("/api/recommend", params={"uid": "u1"}).status_code == 500
    assert _count(c.get("/metrics").text, "/api/recommend", "500") == before + 1


def test_unknown_api_path_uses_one_label(client):
    client.get("/api/does-not-exist-1")
    client.get("/api/does-not-exist-2")
    text = client.get("/metrics").text
    assert "does-not-exist" not in text
