"""연결은 받고 답하지 않는 Redis 를 흉내 내서, 추천이 오래 기다리지 않고 degraded 로 답하는지 본다."""
import socket
import threading
import time

import pytest
from fastapi.testclient import TestClient

from hmrec.serving.app import create_app, make_redis


@pytest.fixture
def silent_redis_url():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen()
    conns = []
    stop = threading.Event()

    def accept():
        srv.settimeout(0.1)
        while not stop.is_set():
            try:
                conns.append(srv.accept()[0])  # 받기만 하고 아무 답도 안 함
            except OSError:
                pass

    th = threading.Thread(target=accept, daemon=True)
    th.start()
    yield f"redis://127.0.0.1:{srv.getsockname()[1]}/0"
    stop.set()
    th.join(1)
    for c in conns:
        c.close()
    srv.close()


def test_silent_redis_degrades_fast(artifacts_dir, tmp_path, silent_redis_url):
    client = TestClient(create_app(artifacts_dir, make_redis(silent_redis_url), tmp_path))
    t = time.perf_counter()
    body = client.get("/api/recommend", params={"uid": "u1"}).json()
    assert time.perf_counter() - t < 0.5
    assert body["degraded"] is True and len(body["items"]) == 12


def test_silent_redis_item_page_fast(artifacts_dir, tmp_path, silent_redis_url):
    from tests.conftest import A1

    client = TestClient(create_app(artifacts_dir, make_redis(silent_redis_url), tmp_path))
    t = time.perf_counter()
    assert client.get(f"/item/{A1}").status_code == 200
    assert time.perf_counter() - t < 0.5
